"""Quiz, bài nộp file và chấm điểm (#19, #55). Owner: backend assessment và interaction.

Hợp đồng nằm ở docs/api/assessment.md. File này có phần soạn bài đánh giá, làm bài quiz,
chấm tự động, nộp/tải file assignment và chấm tay bài nộp file. Phần hỏi đáp nằm ở
app/api/interaction.py.
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import delete, exists, func, select
from sqlalchemy.orm import Session

from app import storage
from app.auth import CurrentUser, require_role
from app.db import get_session
from app.errors import ApiError
from app.models.assessment import (
    AnswerSelection,
    Assessment,
    AssessmentKind,
    Attempt,
    AttemptAnswer,
    AttemptStatus,
    Question,
    QuestionKind,
    QuestionOption,
)
from app.models.courses import Chapter, Course, CourseStatus, Enrolment, EnrolmentStatus
from app.models.interaction import NotificationKind
from app.models.recommender import QuestionTopic, Topic, TopicMastery
from app.models.users import Role, User
from app.notifications import assessment_link, notify
from app.pagination import Page, paginate
from app.recommender.mastery import Answer, MasteryState, update_topic_mastery
from app.schemas.assessment import (
    AssessmentAttemptListParams,
    AssessmentCreate,
    AssessmentDetailOut,
    AssessmentOut,
    AssessmentUpdate,
    AttemptAnswerOut,
    AttemptDetailOut,
    AttemptGradeIn,
    AttemptListOut,
    AttemptListParams,
    AttemptOut,
    AttemptUpdate,
    MyAttemptOut,
    OptionCreate,
    OptionInstructorOut,
    OptionOut,
    QuestionCreate,
    QuestionInstructorOut,
    QuestionOut,
    QuestionUpdate,
)

router = APIRouter(tags=["assessment"])

Authors = Annotated[User, Depends(require_role(Role.INSTRUCTOR, Role.ADMIN))]
Learner = Annotated[User, Depends(require_role(Role.LEARNER))]
DbSession = Annotated[Session, Depends(get_session)]


# ---------- Ai được làm gì ----------


def _manages(user: User, course: Course) -> bool:
    return user.role == Role.ADMIN or (
        user.role == Role.INSTRUCTOR and user.id == course.instructor_id
    )


def _require_manager(user: User, course: Course) -> None:
    if not _manages(user, course):
        raise ApiError(
            status.HTTP_403_FORBIDDEN, "not_course_owner", "Only the course owner can do this"
        )


def _learner_can_see(assessment: Assessment, course: Course) -> bool:
    return assessment.is_published and course.status == CourseStatus.PUBLISHED


def _is_enrolled(session: Session, user: User, course: Course, *, lock: bool = False) -> bool:
    stmt = select(Enrolment).where(
        Enrolment.user_id == user.id,
        Enrolment.course_id == course.id,
        Enrolment.status.in_((EnrolmentStatus.ACTIVE, EnrolmentStatus.COMPLETED)),
    )
    if lock:
        # Khoá dòng ghi danh để hai yêu cầu bắt đầu làm bài cùng lúc không tạo hai lượt dở dang.
        stmt = stmt.with_for_update()
    return session.scalar(stmt) is not None


def _assessment(session: Session, assessment_id: int) -> tuple[Assessment, Course]:
    row = session.execute(
        select(Assessment, Course)
        .join(Course, Course.id == Assessment.course_id)
        .where(Assessment.id == assessment_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Assessment not found")
    return row[0], row[1]


def _visible_assessment(
    session: Session, assessment_id: int, user: User
) -> tuple[Assessment, Course]:
    """Quiz chưa xuất bản, hay thuộc khoá chưa xuất bản, là 404 với người không quản lý khoá."""
    assessment, course = _assessment(session, assessment_id)
    if not _manages(user, course) and not _learner_can_see(assessment, course):
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Assessment not found")
    return assessment, course


def _question(session: Session, question_id: int, user: User) -> tuple[Question, Course]:
    row = session.execute(
        select(Question, Course)
        .join(Assessment, Assessment.id == Question.assessment_id)
        .join(Course, Course.id == Assessment.course_id)
        .where(Question.id == question_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Question not found")
    question, course = row[0], row[1]
    _require_manager(user, course)
    return question, course


def _attempt(session: Session, attempt_id: int, *, lock: bool = False) -> Attempt:
    attempt = session.get(Attempt, attempt_id, with_for_update=lock)
    if attempt is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Attempt not found")
    return attempt


def _require_attempt_owner(user: User, attempt: Attempt) -> None:
    if attempt.user_id != user.id:
        raise ApiError(
            status.HTTP_403_FORBIDDEN, "not_attempt_owner", "This attempt belongs to someone else"
        )


def _check_chapter(session: Session, course: Course, chapter_id: int | None) -> None:
    if chapter_id is None:
        return
    chapter = session.get(Chapter, chapter_id)
    if chapter is None or chapter.course_id != course.id:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "unknown_chapter",
            "Unknown chapter id for this course",
        )


def _deadline_passed(assessment: Assessment) -> bool:
    return assessment.due_at is not None and assessment.due_at < datetime.now(UTC)


# ---------- Đọc câu hỏi ----------


def _questions_out(
    session: Session, assessment_id: int, *, for_manager: bool
) -> list[QuestionOut] | list[QuestionInstructorOut]:
    questions = session.scalars(
        select(Question).where(Question.assessment_id == assessment_id).order_by(Question.position)
    ).all()
    ids = [q.id for q in questions]
    options: dict[int, list[QuestionOption]] = defaultdict(list)
    for option in session.scalars(
        select(QuestionOption)
        .where(QuestionOption.question_id.in_(ids))
        .order_by(QuestionOption.question_id, QuestionOption.position)
    ):
        options[option.question_id].append(option)
    topics: dict[int, list[int]] = defaultdict(list)
    for question_id, topic_id in session.execute(
        select(QuestionTopic.question_id, QuestionTopic.topic_id)
        .where(QuestionTopic.question_id.in_(ids))
        .order_by(QuestionTopic.question_id, QuestionTopic.topic_id)
    ):
        topics[question_id].append(topic_id)

    def common(q: Question) -> dict:
        return {
            "id": q.id,
            "assessment_id": q.assessment_id,
            "position": q.position,
            "kind": q.kind,
            "prompt": q.prompt,
            "points": q.points,
            "topic_ids": topics[q.id],
        }

    if for_manager:
        return [
            QuestionInstructorOut(
                **common(q),
                explanation=q.explanation,
                options=[
                    OptionInstructorOut(
                        id=o.id, position=o.position, text=o.text, is_correct=o.is_correct
                    )
                    for o in options[q.id]
                ],
            )
            for q in questions
        ]
    return [
        QuestionOut(
            **common(q),
            options=[OptionOut(id=o.id, position=o.position, text=o.text) for o in options[q.id]],
        )
        for q in questions
    ]


def _detail(session: Session, assessment: Assessment, *, for_manager: bool) -> AssessmentDetailOut:
    return AssessmentDetailOut(
        **AssessmentOut.model_validate(assessment).model_dump(),
        questions=_questions_out(session, assessment.id, for_manager=for_manager),
    )


def _question_out(session: Session, question: Question) -> QuestionInstructorOut:
    return next(
        q
        for q in _questions_out(session, question.assessment_id, for_manager=True)
        if q.id == question.id
    )


# ---------- Soạn câu hỏi ----------


def _check_correct_options(kind: QuestionKind, options: Sequence[OptionCreate]) -> None:
    correct = sum(o.is_correct for o in options)
    if (kind == QuestionKind.SINGLE_CHOICE and correct != 1) or correct == 0:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "no_correct_option",
            "A single choice question needs exactly one correct option, "
            "a multiple choice question at least one",
        )


def _check_topics(session: Session, topic_ids: list[int]) -> None:
    wanted = set(topic_ids)
    found = set(session.scalars(select(Topic.id).where(Topic.id.in_(wanted))))
    if wanted - found:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_topic", "Unknown topic id")


def _check_position_free(
    session: Session, assessment_id: int, position: int, question_id: int | None = None
) -> None:
    same_slot = select(Question).where(
        Question.assessment_id == assessment_id, Question.position == position
    )
    if question_id is not None:
        same_slot = same_slot.where(Question.id != question_id)
    if session.scalar(select(same_slot.exists())):
        raise ApiError(status.HTTP_409_CONFLICT, "position_taken", "Position already used")


def _check_no_attempts(session: Session, assessment_id: int) -> None:
    """Sửa hay xoá câu hỏi khi đã có người làm sẽ xoá mất lựa chọn trong lượt làm cũ (cascade)."""
    if session.scalar(select(exists().where(Attempt.assessment_id == assessment_id))):
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "assessment_has_attempts",
            "Learners have attempted this assessment, its questions can no longer change",
        )


def _replace_options(session: Session, question: Question, options: list[OptionCreate]) -> None:
    session.execute(delete(QuestionOption).where(QuestionOption.question_id == question.id))
    session.add_all(
        QuestionOption(
            question_id=question.id, position=o.position, text=o.text, is_correct=o.is_correct
        )
        for o in options
    )


def _replace_topics(session: Session, question: Question, topic_ids: list[int]) -> None:
    session.execute(delete(QuestionTopic).where(QuestionTopic.question_id == question.id))
    session.add_all(
        QuestionTopic(question_id=question.id, topic_id=topic_id) for topic_id in set(topic_ids)
    )


# ---------- Lượt làm bài ----------


def _answers_out(session: Session, attempt: Attempt) -> list[AttemptAnswerOut]:
    """Một dòng cho mỗi câu hỏi của quiz, theo thứ tự câu, kể cả câu chưa chọn gì."""
    questions = session.scalars(
        select(Question)
        .where(Question.assessment_id == attempt.assessment_id)
        .order_by(Question.position)
    ).all()
    answers = {
        a.question_id: a
        for a in session.scalars(
            select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)
        )
    }
    selected: dict[int, list[int]] = defaultdict(list)
    for question_id, option_id in session.execute(
        select(AttemptAnswer.question_id, AnswerSelection.option_id)
        .join(AnswerSelection, AnswerSelection.answer_id == AttemptAnswer.id)
        .where(AttemptAnswer.attempt_id == attempt.id)
        .order_by(AnswerSelection.option_id)
    ):
        selected[question_id].append(option_id)
    # Lời giải chỉ trả về sau khi đã nộp, để không lộ đáp án lúc đang làm.
    revealed = attempt.status != AttemptStatus.IN_PROGRESS

    result = []
    for q in questions:
        answer = answers.get(q.id)
        result.append(
            AttemptAnswerOut(
                question_id=q.id,
                selected_option_ids=selected[q.id],
                is_correct=answer.is_correct if answer else None,
                points_awarded=answer.points_awarded if answer else None,
                explanation=q.explanation if revealed else None,
            )
        )
    return result


def _attempt_detail(session: Session, attempt: Attempt) -> AttemptDetailOut:
    return AttemptDetailOut(
        **AttemptOut.model_validate(attempt).model_dump(),
        answers=_answers_out(session, attempt),
    )


def _grade(session: Session, attempt: Attempt) -> list[Answer]:
    """Chấm từng câu: đúng khi tập lựa chọn trùng khít tập đáp án đúng, được trọn điểm hoặc 0.

    Câu chưa chọn gì tính là sai. Trả về các câu trả lời theo topic để cập nhật mức nắm vững.
    """
    questions = session.scalars(
        select(Question).where(Question.assessment_id == attempt.assessment_id)
    ).all()
    ids = [q.id for q in questions]
    correct: dict[int, set[int]] = defaultdict(set)
    for question_id, option_id in session.execute(
        select(QuestionOption.question_id, QuestionOption.id).where(
            QuestionOption.question_id.in_(ids), QuestionOption.is_correct
        )
    ):
        correct[question_id].add(option_id)
    answers = {
        a.question_id: a
        for a in session.scalars(
            select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)
        )
    }
    selected: dict[int, set[int]] = defaultdict(set)
    for answer_id, option_id in session.execute(
        select(AnswerSelection.answer_id, AnswerSelection.option_id).where(
            AnswerSelection.answer_id.in_([a.id for a in answers.values()])
        )
    ):
        selected[answer_id].add(option_id)
    topic_slugs: dict[int, list[str]] = defaultdict(list)
    for question_id, slug in session.execute(
        select(QuestionTopic.question_id, Topic.slug)
        .join(Topic, Topic.id == QuestionTopic.topic_id)
        .where(QuestionTopic.question_id.in_(ids))
    ):
        topic_slugs[question_id].append(slug)

    score = Decimal(0)
    graded: list[Answer] = []
    for q in questions:
        answer = answers.get(q.id)
        if answer is None:
            answer = AttemptAnswer(attempt_id=attempt.id, question_id=q.id)
            session.add(answer)
        is_correct = answer.id is not None and selected[answer.id] == correct[q.id]
        answer.is_correct = is_correct
        answer.points_awarded = q.points if is_correct else Decimal(0)
        score += answer.points_awarded
        graded.extend(Answer(slug, is_correct) for slug in topic_slugs[q.id])

    attempt.score = score
    attempt.max_score = sum((q.points for q in questions), Decimal(0))
    attempt.status = AttemptStatus.GRADED
    attempt.graded_at = datetime.now(UTC)
    return graded


def _update_mastery(session: Session, user_id: int, answers: list[Answer]) -> None:
    """Gọi công thức của vùng 6 (app/recommender/mastery.py) trong cùng transaction với bài chấm."""
    if not answers:
        return
    slugs = {a.topic_slug for a in answers}
    topic_ids = dict(
        session.execute(select(Topic.slug, Topic.id).where(Topic.slug.in_(slugs))).all()
    )
    rows = {
        row.topic_id: row
        for row in session.scalars(
            select(TopicMastery)
            .where(
                TopicMastery.user_id == user_id, TopicMastery.topic_id.in_(list(topic_ids.values()))
            )
            .with_for_update()
        )
    }
    current = {
        slug: MasteryState(slug, row.mastery, row.answered_count, row.correct_count)
        for slug, topic_id in topic_ids.items()
        if (row := rows.get(topic_id)) is not None
    }
    for slug, state in update_topic_mastery(current, answers).items():
        row = rows.get(topic_ids[slug])
        if row is None:
            row = TopicMastery(user_id=user_id, topic_id=topic_ids[slug])
            session.add(row)
        row.mastery = state.mastery
        row.answered_count = state.evidence
        row.correct_count = state.correct_count


# ---------- Quiz ----------


@router.get("/courses/{course_id}/assessments", response_model=list[AssessmentOut])
def list_course_assessments(
    course_id: int, user: CurrentUser, session: DbSession
) -> Sequence[Assessment]:
    course = session.get(Course, course_id)
    manages = course is not None and _manages(user, course)
    if course is None or (not manages and course.status != CourseStatus.PUBLISHED):
        raise ApiError(status.HTTP_404_NOT_FOUND, "course_not_found", "Course not found")
    stmt = select(Assessment).where(Assessment.course_id == course_id).order_by(Assessment.id)
    if not manages:
        stmt = stmt.where(Assessment.is_published)
    return session.scalars(stmt).all()


@router.post(
    "/courses/{course_id}/assessments",
    response_model=AssessmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment(
    course_id: int, body: AssessmentCreate, user: Authors, session: DbSession
) -> Assessment:
    course = session.get(Course, course_id)
    if course is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "course_not_found", "Course not found")
    _require_manager(user, course)
    _check_chapter(session, course, body.chapter_id)
    assessment = Assessment(course_id=course.id, **body.model_dump())
    session.add(assessment)
    session.commit()
    return assessment


@router.get("/assessments/{assessment_id}", response_model=AssessmentDetailOut)
def read_assessment(
    assessment_id: int, user: CurrentUser, session: DbSession
) -> AssessmentDetailOut:
    assessment, course = _visible_assessment(session, assessment_id, user)
    return _detail(session, assessment, for_manager=_manages(user, course))


@router.patch("/assessments/{assessment_id}", response_model=AssessmentOut)
def update_assessment(
    assessment_id: int, body: AssessmentUpdate, user: Authors, session: DbSession
) -> Assessment:
    assessment, course = _assessment(session, assessment_id)
    _require_manager(user, course)
    changes = body.model_dump(exclude_unset=True)
    if "chapter_id" in changes:
        _check_chapter(session, course, changes["chapter_id"])
    for field, value in changes.items():
        setattr(assessment, field, value)
    session.commit()
    return assessment


@router.post(
    "/assessments/{assessment_id}/questions",
    response_model=QuestionInstructorOut,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    assessment_id: int, body: QuestionCreate, user: Authors, session: DbSession
) -> QuestionInstructorOut:
    assessment, course = _assessment(session, assessment_id)
    _require_manager(user, course)
    _check_correct_options(body.kind, body.options)
    _check_topics(session, body.topic_ids)
    _check_position_free(session, assessment.id, body.position)
    question = Question(
        assessment_id=assessment.id,
        position=body.position,
        kind=body.kind,
        prompt=body.prompt,
        points=body.points,
        explanation=body.explanation,
    )
    session.add(question)
    session.flush()
    _replace_options(session, question, body.options)
    _replace_topics(session, question, body.topic_ids)
    session.commit()
    return _question_out(session, question)


@router.patch("/questions/{question_id}", response_model=QuestionInstructorOut)
def update_question(
    question_id: int, body: QuestionUpdate, user: Authors, session: DbSession
) -> QuestionInstructorOut:
    question, _ = _question(session, question_id, user)
    _check_no_attempts(session, question.assessment_id)
    changes = body.model_dump(exclude_unset=True, exclude={"options", "topic_ids"})
    kind = changes.get("kind", question.kind)
    if body.options is not None:
        _check_correct_options(kind, body.options)
    elif "kind" in changes:
        current = session.scalars(
            select(QuestionOption).where(QuestionOption.question_id == question.id)
        ).all()
        _check_correct_options(
            kind,
            [
                OptionCreate(position=o.position, text=o.text, is_correct=o.is_correct)
                for o in current
            ],
        )
    if body.topic_ids is not None:
        _check_topics(session, body.topic_ids)
    if "position" in changes:
        _check_position_free(session, question.assessment_id, changes["position"], question.id)

    for field, value in changes.items():
        setattr(question, field, value)
    if body.options is not None:
        _replace_options(session, question, body.options)
    if body.topic_ids is not None:
        _replace_topics(session, question, body.topic_ids)
    session.commit()
    return _question_out(session, question)


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(question_id: int, user: Authors, session: DbSession) -> None:
    question, _ = _question(session, question_id, user)
    _check_no_attempts(session, question.assessment_id)
    session.delete(question)
    session.commit()


# ---------- Làm bài ----------


@router.get("/assessments/{assessment_id}/attempts", response_model=Page[AttemptListOut])
def list_attempts(
    assessment_id: int,
    user: CurrentUser,
    session: DbSession,
    params: Annotated[AssessmentAttemptListParams, Query()],
) -> dict:
    assessment, course = _visible_assessment(session, assessment_id, user)
    stmt = select(Attempt).where(Attempt.assessment_id == assessment.id).order_by(Attempt.id)
    if params.status is not None:
        stmt = stmt.where(Attempt.status == params.status)
    if not _manages(user, course):
        if user.role != Role.LEARNER:
            _require_manager(user, course)
        if not _is_enrolled(session, user, course):
            raise ApiError(status.HTTP_403_FORBIDDEN, "not_enrolled", "Not enrolled in course")
        stmt = stmt.where(Attempt.user_id == user.id)
    page = paginate(session, stmt, params)
    user_ids = {attempt.user_id for attempt in page["items"]}
    names = (
        dict(session.execute(select(User.id, User.full_name).where(User.id.in_(user_ids))).all())
        if user_ids
        else {}
    )
    page["items"] = [
        AttemptListOut(
            **AttemptOut.model_validate(attempt).model_dump(),
            learner_name=names.get(attempt.user_id),
        )
        for attempt in page["items"]
    ]
    return page


@router.get("/me/attempts", response_model=Page[MyAttemptOut])
def list_my_attempts(
    user: CurrentUser,
    session: DbSession,
    params: Annotated[AttemptListParams, Query()],
) -> dict:
    stmt = (
        select(Attempt, Assessment, Course)
        .join(Assessment, Assessment.id == Attempt.assessment_id)
        .join(Course, Course.id == Assessment.course_id)
        .where(Attempt.user_id == user.id)
        .order_by(Attempt.started_at.desc(), Attempt.id.desc())
    )
    if params.course_id is not None:
        stmt = stmt.where(Assessment.course_id == params.course_id)
    if params.status is not None:
        stmt = stmt.where(Attempt.status == params.status)

    total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = session.execute(
        stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)
    ).all()
    items = [
        MyAttemptOut(
            **AttemptOut.model_validate(attempt).model_dump(),
            assessment_title=assessment.title,
            assessment_kind=assessment.kind,
            course_id=course.id,
            course_title=course.title,
        )
        for attempt, assessment, course in rows
    ]
    return {"items": items, "total": total, "page": params.page, "page_size": params.page_size}


@router.post(
    "/assessments/{assessment_id}/attempts",
    response_model=AttemptOut,
    status_code=status.HTTP_201_CREATED,
)
def start_attempt(assessment_id: int, user: Learner, session: DbSession) -> Attempt:
    assessment, course = _visible_assessment(session, assessment_id, user)
    if not _is_enrolled(session, user, course, lock=True):
        raise ApiError(status.HTTP_403_FORBIDDEN, "not_enrolled", "Not enrolled in course")
    if _deadline_passed(assessment):
        raise ApiError(status.HTTP_409_CONFLICT, "deadline_passed", "The deadline has passed")
    mine = select(Attempt).where(Attempt.assessment_id == assessment.id, Attempt.user_id == user.id)
    if session.scalar(select(mine.where(Attempt.status == AttemptStatus.IN_PROGRESS).exists())):
        raise ApiError(
            status.HTTP_409_CONFLICT, "already_in_progress", "Finish the open attempt first"
        )
    used = session.scalar(select(func.count()).select_from(mine.subquery()))
    if assessment.max_attempts is not None and used >= assessment.max_attempts:
        raise ApiError(status.HTTP_409_CONFLICT, "max_attempts_reached", "No attempts left")
    attempt = Attempt(
        assessment_id=assessment.id,
        user_id=user.id,
        status=AttemptStatus.IN_PROGRESS,
        started_at=datetime.now(UTC),
    )
    session.add(attempt)
    session.commit()
    return attempt


@router.get("/attempts/{attempt_id}", response_model=AttemptDetailOut)
def read_attempt(attempt_id: int, user: CurrentUser, session: DbSession) -> AttemptDetailOut:
    attempt = _attempt(session, attempt_id)
    if user.role == Role.LEARNER:
        _require_attempt_owner(user, attempt)
    else:
        _, course = _assessment(session, attempt.assessment_id)
        _require_manager(user, course)
    return _attempt_detail(session, attempt)


@router.patch("/attempts/{attempt_id}", response_model=AttemptDetailOut)
def save_answers(
    attempt_id: int, body: AttemptUpdate, user: Learner, session: DbSession
) -> AttemptDetailOut:
    """Lưu nháp: danh sách `answer_ids` thay toàn bộ lựa chọn đã lưu trước đó của lượt này."""
    attempt = _attempt(session, attempt_id, lock=True)
    _require_attempt_owner(user, attempt)
    assessment, _ = _assessment(session, attempt.assessment_id)
    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise ApiError(
            status.HTTP_409_CONFLICT, "attempt_not_in_progress", "Attempt already submitted"
        )
    if _deadline_passed(assessment):
        raise ApiError(status.HTTP_409_CONFLICT, "deadline_passed", "The deadline has passed")

    wanted = set(body.answer_ids)
    question_of = dict(
        session.execute(
            select(QuestionOption.id, QuestionOption.question_id)
            .join(Question, Question.id == QuestionOption.question_id)
            .where(QuestionOption.id.in_(wanted), Question.assessment_id == assessment.id)
        ).all()
    )
    if wanted - question_of.keys():
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "invalid_option_for_assessment",
            "Some options do not belong to this assessment",
        )

    session.execute(delete(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id))
    by_question: dict[int, list[int]] = defaultdict(list)
    for option_id, question_id in question_of.items():
        by_question[question_id].append(option_id)
    for question_id, option_ids in by_question.items():
        answer = AttemptAnswer(attempt_id=attempt.id, question_id=question_id)
        session.add(answer)
        session.flush()
        session.add_all(AnswerSelection(answer_id=answer.id, option_id=o) for o in option_ids)
    session.commit()
    return _attempt_detail(session, attempt)


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptDetailOut)
def submit_attempt(attempt_id: int, user: Learner, session: DbSession) -> AttemptDetailOut:
    attempt = _attempt(session, attempt_id, lock=True)
    _require_attempt_owner(user, attempt)
    assessment, _ = _assessment(session, attempt.assessment_id)
    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise ApiError(
            status.HTTP_409_CONFLICT, "attempt_not_in_progress", "Attempt already submitted"
        )
    if _deadline_passed(assessment):
        raise ApiError(status.HTTP_409_CONFLICT, "deadline_passed", "The deadline has passed")
    if assessment.kind == AssessmentKind.ASSIGNMENT and not attempt.file_key:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "file_required",
            "Upload a file before submitting this assignment",
        )

    attempt.submitted_at = datetime.now(UTC)
    if assessment.kind == AssessmentKind.QUIZ:
        _update_mastery(session, user.id, _grade(session, attempt))
    else:
        attempt.status = AttemptStatus.SUBMITTED
    session.commit()
    return _attempt_detail(session, attempt)


# ---------- Bài nộp file và chấm tay (#55) ----------


def _commit_or_drop_file(session: Session, key: str) -> None:
    try:
        session.commit()
    except BaseException:
        storage.delete(key)
        raise


def _format_score(value: Decimal) -> str:
    rendered = format(value, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


@router.post("/attempts/{attempt_id}/file", response_model=AttemptOut)
def upload_attempt_file(
    attempt_id: int,
    file: UploadFile,
    user: Learner,
    session: DbSession,
) -> Attempt:
    attempt = _attempt(session, attempt_id, lock=True)
    _require_attempt_owner(user, attempt)
    assessment, _ = _assessment(session, attempt.assessment_id)
    if assessment.kind != AssessmentKind.ASSIGNMENT:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "not_an_assignment",
            "Only assignment attempts accept file uploads",
        )
    if attempt.status != AttemptStatus.IN_PROGRESS:
        raise ApiError(
            status.HTTP_409_CONFLICT, "attempt_not_in_progress", "Attempt already submitted"
        )
    if _deadline_passed(assessment):
        raise ApiError(status.HTTP_409_CONFLICT, "deadline_passed", "The deadline has passed")

    old_key = attempt.file_key
    new_key = storage.save_upload(file)
    attempt.file_key = new_key
    _commit_or_drop_file(session, new_key)
    if old_key:
        storage.delete(old_key)
    return attempt


@router.get("/attempts/{attempt_id}/file", response_class=FileResponse)
def download_attempt_file(
    attempt_id: int,
    user: CurrentUser,
    session: DbSession,
) -> FileResponse:
    attempt = _attempt(session, attempt_id)
    if user.role == Role.LEARNER:
        _require_attempt_owner(user, attempt)
    else:
        _, course = _assessment(session, attempt.assessment_id)
        _require_manager(user, course)
    if attempt.file_key is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Attempt has no file")
    return storage.download(attempt.file_key)


@router.post("/attempts/{attempt_id}/grade", response_model=AttemptDetailOut)
def grade_attempt(
    attempt_id: int,
    body: AttemptGradeIn,
    user: Authors,
    session: DbSession,
) -> AttemptDetailOut:
    attempt = _attempt(session, attempt_id, lock=True)
    assessment, course = _assessment(session, attempt.assessment_id)
    _require_manager(user, course)
    if assessment.kind != AssessmentKind.ASSIGNMENT:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "not_an_assignment",
            "Only assignment attempts can be graded manually",
        )
    if attempt.status != AttemptStatus.SUBMITTED:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "attempt_not_submitted",
            "Attempt must be submitted and ungraded before grading",
        )

    attempt.score = body.score
    attempt.max_score = body.max_score
    attempt.feedback = body.feedback
    attempt.graded_by_id = user.id
    attempt.graded_at = datetime.now(UTC)
    attempt.status = AttemptStatus.GRADED

    score_summary = f"Score: {_format_score(body.score)}"
    if body.max_score is not None:
        score_summary = f"{score_summary} / {_format_score(body.max_score)}"
    notify(
        session,
        user_id=attempt.user_id,
        kind=NotificationKind.RESULT,
        title=f"Graded: {assessment.title}",
        body=score_summary,
        link=assessment_link(assessment),
    )
    session.commit()
    return _attempt_detail(session, attempt)
