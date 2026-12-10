"""Quiz, bài nộp file và chấm điểm (#19, #55), chạy trên PostgreSQL thật."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import storage
from app.config import settings
from app.main import app
from app.models.assessment import (
    Assessment,
    AssessmentKind,
    Attempt,
    AttemptStatus,
    Question,
    QuestionKind,
    QuestionOption,
)
from app.models.courses import (
    Chapter,
    Course,
    CourseLevel,
    CourseStatus,
    Enrolment,
    EnrolmentStatus,
)
from app.models.interaction import Notification, NotificationKind
from app.models.recommender import QuestionTopic, Topic, TopicMastery
from app.models.users import AccountStatus, Role, User
from tests.conftest import needs_db

pytestmark = needs_db


@pytest.fixture
def client(db_session, dev_auth) -> TestClient:
    return TestClient(app)


def _user(session, name: str, role: Role = Role.LEARNER) -> User:
    user = User(
        email=f"{name}@assessment.test", password_hash="x", full_name=name.title(), role=role
    )
    session.add(user)
    session.flush()
    return user


def _course(session, instructor: User, slug: str, **extra) -> Course:
    fields = {
        "title": slug.title(),
        "summary": "",
        "level": CourseLevel.BEGINNER,
        "status": CourseStatus.PUBLISHED,
        "published_at": datetime(2026, 10, 1, tzinfo=UTC),
        **extra,
    }
    course = Course(instructor_id=instructor.id, slug=f"{slug}-assessment-test", **fields)
    session.add(course)
    session.flush()
    return course


def _topic(session, slug: str) -> Topic:
    topic = Topic(slug=f"test.{slug}", name=slug.title())
    session.add(topic)
    session.flush()
    return topic


def _enrol(session, learner: User, course: Course, status=EnrolmentStatus.ACTIVE) -> None:
    session.add(
        Enrolment(
            user_id=learner.id, course_id=course.id, status=status, enrolled_at=datetime.now(UTC)
        )
    )
    session.flush()


def _quiz(session, course: Course, **extra) -> Assessment:
    fields = {"kind": AssessmentKind.QUIZ, "title": "Quiz", "is_published": True, **extra}
    quiz = Assessment(course_id=course.id, **fields)
    session.add(quiz)
    session.flush()
    return quiz


def _question(
    session,
    quiz: Assessment,
    position: int,
    kind: QuestionKind,
    correct: set[int],
    topics: list[Topic],
    points: int = 1,
) -> tuple[Question, list[QuestionOption]]:
    """Câu hỏi bốn lựa chọn, `correct` là vị trí (1 đến 4) của các lựa chọn đúng."""
    question = Question(
        assessment_id=quiz.id,
        position=position,
        kind=kind,
        prompt=f"Question {position}",
        points=points,
        explanation=f"Why question {position}",
    )
    session.add(question)
    session.flush()
    options = [
        QuestionOption(
            question_id=question.id, position=p, text=f"Option {p}", is_correct=p in correct
        )
        for p in range(1, 5)
    ]
    session.add_all(options)
    session.add_all(QuestionTopic(question_id=question.id, topic_id=t.id) for t in topics)
    session.flush()
    return question, options


def _bearer(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer dev-{user.id}"}


@pytest.fixture
def world(db_session):
    """Một khoá đã xuất bản có giảng viên chủ khoá, một học viên đã ghi danh và một quiz hai câu.

    Câu 1 một đáp án (đúng là lựa chọn 2), gắn topic loops. Câu 2 nhiều đáp án (đúng là 1 và 3),
    gắn topic loops và functions, được 2 điểm.
    """
    owner = _user(db_session, "owner", Role.INSTRUCTOR)
    course = _course(db_session, owner, "python")
    learner = _user(db_session, "learner")
    _enrol(db_session, learner, course)
    loops = _topic(db_session, "loops")
    functions = _topic(db_session, "functions")
    quiz = _quiz(db_session, course)
    q1, o1 = _question(db_session, quiz, 1, QuestionKind.SINGLE_CHOICE, {2}, [loops])
    q2, o2 = _question(
        db_session, quiz, 2, QuestionKind.MULTIPLE_CHOICE, {1, 3}, [loops, functions], points=2
    )
    return {
        "owner": owner,
        "course": course,
        "learner": learner,
        "loops": loops,
        "functions": functions,
        "quiz": quiz,
        "q1": q1,
        "o1": o1,
        "q2": q2,
        "o2": o2,
    }


def _start(client, world) -> int:
    response = client.post(
        f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(world["learner"])
    )
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def _answer(client, world, attempt_id: int, option_ids: list[int]):
    return client.patch(
        f"/api/attempts/{attempt_id}",
        json={"answer_ids": option_ids},
        headers=_bearer(world["learner"]),
    )


def _submit(client, world, attempt_id: int):
    return client.post(f"/api/attempts/{attempt_id}/submit", headers=_bearer(world["learner"]))


# ---------- Giảng viên soạn quiz ----------


def test_owner_creates_quiz_and_question_with_topics(client, db_session):
    owner = _user(db_session, "owner", Role.INSTRUCTOR)
    course = _course(db_session, owner, "authoring", status=CourseStatus.DRAFT, published_at=None)
    chapter = Chapter(course_id=course.id, position=1, title="Basics")
    db_session.add(chapter)
    db_session.flush()
    loops = _topic(db_session, "loops")

    created = client.post(
        f"/api/courses/{course.id}/assessments",
        json={"kind": "quiz", "title": "Chapter 1 quiz", "chapter_id": chapter.id},
        headers=_bearer(owner),
    )
    assert created.status_code == 201, created.json()
    quiz = created.json()
    assert quiz["course_id"] == course.id
    assert quiz["chapter_id"] == chapter.id
    assert quiz["is_published"] is False
    assert quiz["instructions"] == ""

    question = client.post(
        f"/api/assessments/{quiz['id']}/questions",
        json={
            "position": 1,
            "kind": "multiple_choice",
            "prompt": "Which loops exist in Python?",
            "points": 2,
            "explanation": "Python has for and while.",
            "options": [
                {"position": 1, "text": "for", "is_correct": True},
                {"position": 2, "text": "repeat", "is_correct": False},
                {"position": 3, "text": "while", "is_correct": True},
            ],
            "topic_ids": [loops.id],
        },
        headers=_bearer(owner),
    )
    assert question.status_code == 201, question.json()
    body = question.json()
    assert body["points"] == 2.0
    assert body["topic_ids"] == [loops.id]
    assert [o["is_correct"] for o in body["options"]] == [True, False, True]

    # Giảng viên chủ khoá đọc lại thấy cả đáp án đúng lẫn lời giải.
    detail = client.get(f"/api/assessments/{quiz['id']}", headers=_bearer(owner)).json()
    assert detail["questions"][0]["explanation"] == "Python has for and while."
    assert detail["questions"][0]["options"][0]["is_correct"] is True


@pytest.mark.parametrize(
    ("kind", "flags"),
    [
        ("single_choice", [True, True]),
        ("single_choice", [False, False]),
        ("multiple_choice", [False, False]),
    ],
)
def test_question_needs_valid_correct_options(client, world, kind, flags):
    response = client.post(
        f"/api/assessments/{world['quiz'].id}/questions",
        json={
            "position": 9,
            "kind": kind,
            "prompt": "?",
            "options": [
                {"position": i, "text": str(i), "is_correct": flag}
                for i, flag in enumerate(flags, start=1)
            ],
            "topic_ids": [],
        },
        headers=_bearer(world["owner"]),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "no_correct_option"


def test_question_with_unknown_topic_is_rejected(client, world):
    response = client.post(
        f"/api/assessments/{world['quiz'].id}/questions",
        json={
            "position": 9,
            "kind": "single_choice",
            "prompt": "?",
            "options": [
                {"position": 1, "text": "a", "is_correct": True},
                {"position": 2, "text": "b", "is_correct": False},
            ],
            "topic_ids": [world["loops"].id, 999_999_999],
        },
        headers=_bearer(world["owner"]),
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unknown_topic"


def test_assessment_with_unknown_chapter_is_rejected(client, world, db_session):
    other_course = _course(db_session, world["owner"], "other-chapters")
    foreign_chapter = Chapter(course_id=other_course.id, position=1, title="Other")
    db_session.add(foreign_chapter)
    db_session.flush()

    for chapter_id in (999_999_999, foreign_chapter.id):
        created = client.post(
            f"/api/courses/{world['course'].id}/assessments",
            json={"kind": "assignment", "title": "HW", "chapter_id": chapter_id},
            headers=_bearer(world["owner"]),
        )
        updated = client.patch(
            f"/api/assessments/{world['quiz'].id}",
            json={"chapter_id": chapter_id},
            headers=_bearer(world["owner"]),
        )
        for response in (created, updated):
            assert response.status_code == 422
            assert response.json()["error"]["code"] == "unknown_chapter"


def test_question_position_must_be_free(client, world):
    response = client.post(
        f"/api/assessments/{world['quiz'].id}/questions",
        json={
            "position": 1,
            "kind": "single_choice",
            "prompt": "?",
            "options": [
                {"position": 1, "text": "a", "is_correct": True},
                {"position": 2, "text": "b", "is_correct": False},
            ],
            "topic_ids": [],
        },
        headers=_bearer(world["owner"]),
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "position_taken"


def test_owner_replaces_options_and_topics(client, world):
    response = client.patch(
        f"/api/questions/{world['q1'].id}",
        json={
            "options": [
                {"position": 1, "text": "yes", "is_correct": False},
                {"position": 2, "text": "no", "is_correct": True},
            ],
            "topic_ids": [world["functions"].id],
        },
        headers=_bearer(world["owner"]),
    )
    assert response.status_code == 200, response.json()
    body = response.json()
    assert [o["text"] for o in body["options"]] == ["yes", "no"]
    assert body["topic_ids"] == [world["functions"].id]


TWO_OPTIONS = [
    {"position": 1, "text": "a", "is_correct": True},
    {"position": 2, "text": "b", "is_correct": False},
]


def test_other_instructor_cannot_edit_quiz(client, world, db_session):
    stranger = _user(db_session, "stranger", Role.INSTRUCTOR)
    headers = _bearer(stranger)
    quiz_id = world["quiz"].id

    calls = [
        client.patch(f"/api/assessments/{quiz_id}", json={"title": "Mine"}, headers=headers),
        client.post(
            f"/api/assessments/{quiz_id}/questions",
            json={
                "position": 9,
                "kind": "single_choice",
                "prompt": "?",
                "options": TWO_OPTIONS,
                "topic_ids": [],
            },
            headers=headers,
        ),
        client.patch(f"/api/questions/{world['q1'].id}", json={"prompt": "x"}, headers=headers),
        client.delete(f"/api/questions/{world['q1'].id}", headers=headers),
        client.post(
            f"/api/courses/{world['course'].id}/assessments",
            json={"kind": "quiz", "title": "Mine"},
            headers=headers,
        ),
    ]

    for response in calls:
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "not_course_owner"
    assert db_session.get(Assessment, quiz_id).title == "Quiz"


def test_learner_cannot_author(client, world):
    response = client.post(
        f"/api/courses/{world['course'].id}/assessments",
        json={"kind": "quiz", "title": "Mine"},
        headers=_bearer(world["learner"]),
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden_role"


def test_questions_are_locked_once_someone_attempted(client, world):
    _start(client, world)

    edit = client.patch(
        f"/api/questions/{world['q1'].id}",
        json={"options": TWO_OPTIONS},
        headers=_bearer(world["owner"]),
    )
    delete = client.delete(f"/api/questions/{world['q1'].id}", headers=_bearer(world["owner"]))

    assert edit.status_code == 409
    assert edit.json()["error"]["code"] == "assessment_has_attempts"
    assert delete.status_code == 409


# ---------- Học viên xem quiz ----------


def test_learner_never_sees_correct_options_before_submitting(client, world):
    response = client.get(f"/api/assessments/{world['quiz'].id}", headers=_bearer(world["learner"]))

    assert response.status_code == 200
    questions = response.json()["questions"]
    assert [q["position"] for q in questions] == [1, 2]
    for question in questions:
        assert "explanation" not in question
        for option in question["options"]:
            assert "is_correct" not in option
    assert questions[1]["topic_ids"] == sorted([world["loops"].id, world["functions"].id])


def test_learner_list_hides_unpublished_quizzes(client, world, db_session):
    _quiz(db_session, world["course"], title="Draft quiz", is_published=False)

    learner_view = client.get(
        f"/api/courses/{world['course'].id}/assessments", headers=_bearer(world["learner"])
    ).json()
    owner_view = client.get(
        f"/api/courses/{world['course'].id}/assessments", headers=_bearer(world["owner"])
    ).json()

    assert [a["title"] for a in learner_view] == ["Quiz"]
    assert [a["title"] for a in owner_view] == ["Quiz", "Draft quiz"]


def test_unpublished_quiz_is_404_for_learner(client, world, db_session):
    draft = _quiz(db_session, world["course"], is_published=False)

    read = client.get(f"/api/assessments/{draft.id}", headers=_bearer(world["learner"]))
    start = client.post(f"/api/assessments/{draft.id}/attempts", headers=_bearer(world["learner"]))

    assert read.status_code == 404
    assert start.status_code == 404


# ---------- Làm bài, nộp bài, chấm tự động ----------


def test_full_attempt_is_graded_per_question(client, world):
    attempt_id = _start(client, world)
    o1, o2 = world["o1"], world["o2"]

    # Câu 1 chọn đúng; câu 2 chọn đúng đủ cả hai lựa chọn 1 và 3.
    saved = _answer(client, world, attempt_id, [o1[1].id, o2[0].id, o2[2].id])
    assert saved.status_code == 200, saved.json()
    draft = saved.json()
    assert draft["status"] == "in_progress"
    assert [a["is_correct"] for a in draft["answers"]] == [None, None]
    assert [a["explanation"] for a in draft["answers"]] == [None, None]

    result = _submit(client, world, attempt_id)

    assert result.status_code == 200, result.json()
    body = result.json()
    assert body["status"] == "graded"
    assert body["score"] == 3.0
    assert body["max_score"] == 3.0
    assert body["submitted_at"] is not None
    assert [a["is_correct"] for a in body["answers"]] == [True, True]
    assert [a["points_awarded"] for a in body["answers"]] == [1.0, 2.0]
    assert body["answers"][1]["selected_option_ids"] == [o2[0].id, o2[2].id]
    assert body["answers"][0]["explanation"] == "Why question 1"


@pytest.mark.parametrize(
    "picked",
    [
        [0],  # thiếu một đáp án đúng
        [0, 1, 2],  # đủ đáp án đúng nhưng chọn thêm một đáp án sai
        [1],  # chỉ chọn đáp án sai
    ],
)
def test_multiple_choice_needs_the_exact_set(client, world, picked):
    attempt_id = _start(client, world)
    _answer(client, world, attempt_id, [world["o2"][i].id for i in picked])

    body = _submit(client, world, attempt_id).json()

    q2 = body["answers"][1]
    assert q2["is_correct"] is False
    assert q2["points_awarded"] == 0.0


def test_unanswered_questions_count_as_wrong(client, world):
    attempt_id = _start(client, world)

    body = _submit(client, world, attempt_id).json()

    assert body["score"] == 0.0
    assert [a["is_correct"] for a in body["answers"]] == [False, False]
    assert [a["selected_option_ids"] for a in body["answers"]] == [[], []]


def test_submitting_updates_topic_mastery(client, world, db_session):
    learner, loops, functions = world["learner"], world["loops"], world["functions"]
    attempt_id = _start(client, world)
    # Câu 1 (loops) đúng, câu 2 (loops và functions) sai.
    _answer(client, world, attempt_id, [world["o1"][1].id, world["o2"][1].id])

    _submit(client, world, attempt_id)

    rows = {
        row.topic_id: row
        for row in db_session.scalars(
            select(TopicMastery).where(TopicMastery.user_id == learner.id)
        )
    }
    assert set(rows) == {loops.id, functions.id}
    assert (rows[loops.id].answered_count, rows[loops.id].correct_count) == (2, 1)
    assert rows[loops.id].mastery == pytest.approx(0.5)
    assert (rows[functions.id].answered_count, rows[functions.id].correct_count) == (1, 0)
    assert rows[functions.id].mastery == pytest.approx(0.0)

    # Lượt thứ hai đúng hết: mức nắm vững trộn với lịch sử theo công thức của vùng 6 (K = 4).
    second = _start(client, world)
    _answer(client, world, second, [world["o1"][1].id, world["o2"][0].id, world["o2"][2].id])
    _submit(client, world, second)

    db_session.expire_all()
    loops_row = db_session.get(TopicMastery, (learner.id, loops.id))
    assert (loops_row.answered_count, loops_row.correct_count) == (4, 3)
    assert loops_row.mastery == pytest.approx((4 / 6) * 0.5 + (2 / 6) * 1.0)


def test_submit_is_committed(client, world, db_session):
    attempt_id = _start(client, world)
    _submit(client, world, attempt_id)

    # Route chỉ flush mà quên commit thì rollback ở đây sẽ xoá mất lượt làm bài.
    db_session.rollback()

    attempt = db_session.get(Attempt, attempt_id)
    assert attempt is not None
    assert attempt.status == AttemptStatus.GRADED


def test_every_attempt_is_kept(client, world):
    first = _start(client, world)
    _submit(client, world, first)
    second = _start(client, world)

    page = client.get(
        f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(world["learner"])
    ).json()

    assert [a["id"] for a in page["items"]] == [first, second]
    assert [a["status"] for a in page["items"]] == ["graded", "in_progress"]


def test_owner_sees_all_attempts_and_learners_only_their_own(client, world, db_session):
    other = _user(db_session, "other")
    _enrol(db_session, other, world["course"])
    mine = _start(client, world)
    theirs = client.post(
        f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(other)
    ).json()["id"]

    as_learner = client.get(
        f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(world["learner"])
    ).json()
    as_owner = client.get(
        f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(world["owner"])
    ).json()

    assert [a["id"] for a in as_learner["items"]] == [mine]
    assert [a["id"] for a in as_owner["items"]] == [mine, theirs]
    # Giảng viên chấm bài thấy tên học viên chứ không chỉ id.
    assert [a["learner_name"] for a in as_owner["items"]] == [
        world["learner"].full_name,
        other.full_name,
    ]
    peek = client.get(f"/api/attempts/{theirs}", headers=_bearer(world["learner"]))
    assert peek.status_code == 403
    assert peek.json()["error"]["code"] == "not_attempt_owner"


# ---------- Các trường hợp bị từ chối ----------


def test_learner_must_be_enrolled_to_start(client, world, db_session):
    outsider = _user(db_session, "outsider")
    left = _user(db_session, "left")
    _enrol(db_session, left, world["course"], EnrolmentStatus.LEFT)

    for user in (outsider, left):
        response = client.post(
            f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(user)
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "not_enrolled"


def test_only_one_attempt_in_progress(client, world):
    _start(client, world)

    again = client.post(
        f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(world["learner"])
    )

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "already_in_progress"


def test_max_attempts_is_enforced(client, world, db_session):
    world["quiz"].max_attempts = 1
    db_session.flush()
    _submit(client, world, _start(client, world))

    again = client.post(
        f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(world["learner"])
    )

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "max_attempts_reached"


def test_deadline_blocks_start_and_submit(client, world, db_session):
    attempt_id = _start(client, world)
    world["quiz"].due_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.flush()

    submit = _submit(client, world, attempt_id)
    start = client.post(
        f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(world["learner"])
    )

    for response in (submit, start):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "deadline_passed"


def test_cannot_submit_twice(client, world):
    attempt_id = _start(client, world)
    _submit(client, world, attempt_id)

    again = _submit(client, world, attempt_id)
    edit = _answer(client, world, attempt_id, [world["o1"][0].id])

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "attempt_not_in_progress"
    assert edit.status_code == 409


def test_options_from_another_quiz_are_rejected(client, world, db_session):
    other_quiz = _quiz(db_session, world["course"], title="Other")
    _, foreign = _question(db_session, other_quiz, 1, QuestionKind.SINGLE_CHOICE, {1}, [])
    attempt_id = _start(client, world)

    response = _answer(client, world, attempt_id, [world["o1"][1].id, foreign[0].id])

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_option_for_assessment"


def test_instructor_cannot_take_quiz(client, world):
    response = client.post(
        f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(world["owner"])
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden_role"


# ---------- Lịch sử các lượt làm bài của học viên (#52) ----------


def test_my_attempts_returns_only_caller_attempts(client, world, db_session):
    other = _user(db_session, "other")
    _enrol(db_session, other, world["course"])
    mine = _start(client, world)
    _submit(client, world, mine)
    client.post(f"/api/assessments/{world['quiz'].id}/attempts", headers=_bearer(other))

    # Học viên rời khoá sau khi làm bài vẫn phải thấy lại lịch sử của mình.
    enrolment = db_session.scalar(
        select(Enrolment).where(
            Enrolment.user_id == world["learner"].id,
            Enrolment.course_id == world["course"].id,
        )
    )
    enrolment.status = EnrolmentStatus.LEFT
    db_session.flush()

    response = client.get("/api/me/attempts", headers=_bearer(world["learner"]))

    assert response.status_code == 200, response.json()
    page = response.json()
    assert page["total"] == 1
    assert [item["id"] for item in page["items"]] == [mine]
    item = page["items"][0]
    assert item["assessment_title"] == world["quiz"].title
    assert item["assessment_kind"] == "quiz"
    assert item["course_id"] == world["course"].id
    assert item["course_title"] == world["course"].title


def test_my_attempts_orders_and_filters(client, world, db_session):
    learner = world["learner"]
    second_course = _course(db_session, world["owner"], "sql")
    _enrol(db_session, learner, second_course)
    second_quiz = _quiz(db_session, second_course, title="SQL Quiz")

    t1 = datetime(2026, 10, 1, 8, 0, tzinfo=UTC)
    t2 = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)

    a1 = Attempt(
        assessment_id=world["quiz"].id,
        user_id=learner.id,
        status=AttemptStatus.GRADED,
        started_at=t1,
        submitted_at=t1,
        graded_at=t1,
    )
    a2 = Attempt(
        assessment_id=world["quiz"].id,
        user_id=learner.id,
        status=AttemptStatus.IN_PROGRESS,
        started_at=t2,
    )
    a3 = Attempt(
        assessment_id=second_quiz.id,
        user_id=learner.id,
        status=AttemptStatus.SUBMITTED,
        started_at=t2,
        submitted_at=t2,
    )
    db_session.add_all([a1, a2, a3])
    db_session.flush()

    # Mặc định: started_at giảm dần, nếu bằng nhau thì id giảm dần -> [a3, a2, a1].
    all_items = client.get("/api/me/attempts", headers=_bearer(learner)).json()["items"]
    assert [item["id"] for item in all_items] == [a3.id, a2.id, a1.id]

    course_url = f"/api/me/attempts?course_id={world['course'].id}"
    by_course = client.get(course_url, headers=_bearer(learner)).json()["items"]
    assert [item["id"] for item in by_course] == [a2.id, a1.id]

    status_url = "/api/me/attempts?status=in_progress"
    by_status = client.get(status_url, headers=_bearer(learner)).json()["items"]
    assert [item["id"] for item in by_status] == [a2.id]

    combined_url = f"/api/me/attempts?course_id={world['course'].id}&status=graded"
    combined = client.get(combined_url, headers=_bearer(learner)).json()["items"]
    assert [item["id"] for item in combined] == [a1.id]


def test_my_attempts_requires_active_user(client, db_session):
    unauth = client.get("/api/me/attempts")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "not_authenticated"

    banned = _user(db_session, "banned")
    banned.status = AccountStatus.SUSPENDED
    db_session.flush()

    suspended = client.get("/api/me/attempts", headers=_bearer(banned))
    assert suspended.status_code == 403
    assert suspended.json()["error"]["code"] == "account_suspended"


# ---------- Nộp file assignment và chấm tay (#55) ----------


@pytest.fixture
def storage_dir(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))
    return tmp_path


@pytest.fixture
def assignment_world(db_session, storage_dir):
    owner = _user(db_session, "asg-owner", Role.INSTRUCTOR)
    other_instructor = _user(db_session, "asg-other-inst", Role.INSTRUCTOR)
    admin = _user(db_session, "asg-admin", Role.ADMIN)
    course = _course(db_session, owner, "assignments")
    learner = _user(db_session, "asg-learner")
    peer = _user(db_session, "asg-peer")
    _enrol(db_session, learner, course)
    _enrol(db_session, peer, course)
    assignment = Assessment(
        course_id=course.id,
        kind=AssessmentKind.ASSIGNMENT,
        title="Mini Project",
        instructions="Submit a Python script",
        is_published=True,
    )
    db_session.add(assignment)
    db_session.flush()
    return {
        "owner": owner,
        "other_instructor": other_instructor,
        "admin": admin,
        "course": course,
        "learner": learner,
        "peer": peer,
        "assignment": assignment,
        "storage_dir": storage_dir,
    }


def _start_assignment(client, assignment: Assessment, user: User) -> int:
    response = client.post(f"/api/assessments/{assignment.id}/attempts", headers=_bearer(user))
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def _upload_file(client, attempt_id: int, user: User, name="main.py", data=b"print('ok')"):
    return client.post(
        f"/api/attempts/{attempt_id}/file",
        files={"file": (name, data, "application/octet-stream")},
        headers=_bearer(user),
    )


def test_assignment_upload_replace_submit_download_and_grade(client, db_session, assignment_world):
    assignment = assignment_world["assignment"]
    course = assignment_world["course"]
    learner = assignment_world["learner"]
    owner = assignment_world["owner"]
    attempt_id = _start_assignment(client, assignment, learner)

    empty_submit = client.post(f"/api/attempts/{attempt_id}/submit", headers=_bearer(learner))
    assert (empty_submit.status_code, empty_submit.json()["error"]["code"]) == (
        409,
        "file_required",
    )

    first_upload = _upload_file(client, attempt_id, learner, name="draft.py", data=b"v1")
    assert first_upload.status_code == 200, first_upload.json()
    first_body = first_upload.json()
    assert first_body["file_name"] == "draft.py"
    assert first_body["file_key"] is not None
    old_key = first_body["file_key"]
    assert storage.path_of(old_key).read_bytes() == b"v1"

    replaced = _upload_file(client, attempt_id, learner, name="Bài 1.py", data=b"print('v2')")
    assert replaced.status_code == 200, replaced.json()
    replaced_body = replaced.json()
    assert replaced_body["file_name"] == "Bài 1.py"
    new_key = replaced_body["file_key"]
    assert new_key != old_key
    assert not storage.path_of(old_key).exists()
    assert storage.path_of(new_key).read_bytes() == b"print('v2')"

    # Trước khi submit vẫn xem và tải được file nháp, sau đó mới chuyển sang submitted.
    own_download = client.get(f"/api/attempts/{attempt_id}/file", headers=_bearer(learner))
    assert own_download.status_code == 200
    assert own_download.content == b"print('v2')"
    assert "B%C3%A0i%201.py" in own_download.headers["content-disposition"]

    submitted = client.post(f"/api/attempts/{attempt_id}/submit", headers=_bearer(learner))
    assert submitted.status_code == 200, submitted.json()
    sub_body = submitted.json()
    assert sub_body["status"] == "submitted"
    assert sub_body["submitted_at"] is not None
    assert sub_body["file_name"] == "Bài 1.py"
    assert sub_body["answers"] == []

    # Giảng viên chủ khoá lọc danh sách bài nộp theo status và tải file về chấm.
    submitted_list = client.get(
        f"/api/assessments/{assignment.id}/attempts?status=submitted", headers=_bearer(owner)
    ).json()
    graded_list = client.get(
        f"/api/assessments/{assignment.id}/attempts?status=graded", headers=_bearer(owner)
    ).json()
    assert [a["id"] for a in submitted_list["items"]] == [attempt_id]
    assert graded_list["items"] == []

    owner_download = client.get(f"/api/attempts/{attempt_id}/file", headers=_bearer(owner))
    assert owner_download.status_code == 200
    assert owner_download.content == b"print('v2')"

    graded = client.post(
        f"/api/attempts/{attempt_id}/grade",
        json={"score": 8.5, "max_score": 10, "feedback": "  Clean implementation  "},
        headers=_bearer(owner),
    )
    assert graded.status_code == 200, graded.json()
    grade_body = graded.json()
    assert grade_body["status"] == "graded"
    assert grade_body["score"] == 8.5
    assert grade_body["max_score"] == 10.0
    assert grade_body["feedback"] == "Clean implementation"
    assert grade_body["graded_by_id"] == owner.id
    assert grade_body["graded_at"] is not None
    assert grade_body["file_name"] == "Bài 1.py"

    # Kiểm tra đã commit thật cả điểm chấm lẫn thông báo result.
    db_session.rollback()
    saved_attempt = db_session.get(Attempt, attempt_id)
    assert saved_attempt is not None
    assert saved_attempt.status == AttemptStatus.GRADED
    assert float(saved_attempt.score) == 8.5
    [notice] = db_session.scalars(
        select(Notification).where(Notification.user_id == learner.id)
    ).all()
    assert notice.kind == NotificationKind.RESULT
    assert notice.title == "Graded: Mini Project"
    assert notice.body == "Score: 8.5 / 10"
    assert notice.link == f"/courses/{course.id}/assignments/{assignment.id}"


def test_assignment_upload_permission_and_validation_errors(
    client, db_session, assignment_world, monkeypatch
):
    assignment = assignment_world["assignment"]
    learner = assignment_world["learner"]
    peer = assignment_world["peer"]
    owner = assignment_world["owner"]
    attempt_id = _start_assignment(client, assignment, learner)
    quiz = _quiz(db_session, assignment_world["course"], title="Quiz for upload check")
    quiz_attempt_id = _start_assignment(client, quiz, learner)

    unauth = client.post(
        f"/api/attempts/{attempt_id}/file",
        files={"file": ("a.py", b"x", "text/plain")},
    )
    as_owner = _upload_file(client, attempt_id, owner)
    as_peer = _upload_file(client, attempt_id, peer)
    missing = _upload_file(client, 999_999, learner)
    on_quiz = _upload_file(client, quiz_attempt_id, learner)
    missing_part = client.post(f"/api/attempts/{attempt_id}/file", headers=_bearer(learner))
    bad_ext = _upload_file(client, attempt_id, learner, name="script.html", data=b"<script>")
    empty = _upload_file(client, attempt_id, learner, name="empty.py", data=b"")

    assert unauth.status_code == 401
    assert (as_owner.status_code, as_owner.json()["error"]["code"]) == (403, "forbidden_role")
    assert (as_peer.status_code, as_peer.json()["error"]["code"]) == (403, "not_attempt_owner")
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not_found")
    assert (on_quiz.status_code, on_quiz.json()["error"]["code"]) == (409, "not_an_assignment")
    assert (missing_part.status_code, missing_part.json()["error"]["code"]) == (
        422,
        "validation_error",
    )
    assert (bad_ext.status_code, bad_ext.json()["error"]["code"]) == (
        422,
        "unsupported_file_type",
    )
    assert (empty.status_code, empty.json()["error"]["code"]) == (422, "empty_file")
    # Chưa có upload hợp lệ nào nên thư mục storage vẫn sạch.
    assert list(assignment_world["storage_dir"].iterdir()) == []

    # Upload hợp lệ rồi thử upload quá cỡ -> phải giữ lại file cũ.
    assert _upload_file(client, attempt_id, learner, name="ok.py", data=b"ok").status_code == 200
    old_key = db_session.get(Attempt, attempt_id).file_key
    monkeypatch.setattr(settings, "max_upload_bytes", 3)
    too_big = _upload_file(client, attempt_id, learner, name="big.py", data=b"1234")
    assert (too_big.status_code, too_big.json()["error"]["code"]) == (413, "file_too_large")
    assert storage.path_of(old_key).read_bytes() == b"ok"

    # Hết hạn không cho upload tiếp.
    assignment.due_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.flush()
    late = _upload_file(client, attempt_id, learner, name="late.py", data=b"x")
    assert (late.status_code, late.json()["error"]["code"]) == (409, "deadline_passed")

    # Đã nộp không cho upload đè.
    assignment.due_at = None
    db_session.flush()
    assert (
        client.post(f"/api/attempts/{attempt_id}/submit", headers=_bearer(learner)).status_code
        == 200
    )
    after_submit = _upload_file(client, attempt_id, learner, name="after.py", data=b"x")
    assert (after_submit.status_code, after_submit.json()["error"]["code"]) == (
        409,
        "attempt_not_in_progress",
    )


def test_assignment_download_permissions_and_missing_cases(client, assignment_world):
    assignment = assignment_world["assignment"]
    learner = assignment_world["learner"]
    peer = assignment_world["peer"]
    other_inst = assignment_world["other_instructor"]
    admin = assignment_world["admin"]
    attempt_id = _start_assignment(client, assignment, learner)

    no_file = client.get(f"/api/attempts/{attempt_id}/file", headers=_bearer(learner))
    assert (no_file.status_code, no_file.json()["error"]["code"]) == (404, "not_found")

    assert _upload_file(client, attempt_id, learner, data=b"solution").status_code == 200

    assert client.get(f"/api/attempts/{attempt_id}/file").status_code == 401
    as_peer = client.get(f"/api/attempts/{attempt_id}/file", headers=_bearer(peer))
    as_stranger = client.get(f"/api/attempts/{attempt_id}/file", headers=_bearer(other_inst))
    as_admin = client.get(f"/api/attempts/{attempt_id}/file", headers=_bearer(admin))
    missing = client.get("/api/attempts/999999/file", headers=_bearer(admin))

    assert (as_peer.status_code, as_peer.json()["error"]["code"]) == (403, "not_attempt_owner")
    assert (as_stranger.status_code, as_stranger.json()["error"]["code"]) == (
        403,
        "not_course_owner",
    )
    assert as_admin.status_code == 200 and as_admin.content == b"solution"
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not_found")


def test_assignment_grading_permissions_and_edge_cases(client, db_session, assignment_world):
    assignment = assignment_world["assignment"]
    learner = assignment_world["learner"]
    owner = assignment_world["owner"]
    other_inst = assignment_world["other_instructor"]
    admin = assignment_world["admin"]
    attempt_id = _start_assignment(client, assignment, learner)

    quiz = _quiz(db_session, assignment_world["course"], title="Quiz grade check")
    quiz_attempt_id = _start_assignment(client, quiz, learner)
    client.post(f"/api/attempts/{quiz_attempt_id}/submit", headers=_bearer(learner))

    on_quiz = client.post(
        f"/api/attempts/{quiz_attempt_id}/grade",
        json={"score": 1},
        headers=_bearer(owner),
    )
    not_submitted = client.post(
        f"/api/attempts/{attempt_id}/grade",
        json={"score": 5},
        headers=_bearer(owner),
    )
    assert (on_quiz.status_code, on_quiz.json()["error"]["code"]) == (409, "not_an_assignment")
    assert (not_submitted.status_code, not_submitted.json()["error"]["code"]) == (
        409,
        "attempt_not_submitted",
    )

    assert _upload_file(client, attempt_id, learner).status_code == 200
    assert (
        client.post(f"/api/attempts/{attempt_id}/submit", headers=_bearer(learner)).status_code
        == 200
    )

    # Hết hạn vẫn chấm được bài đã nộp trước hạn.
    assignment.due_at = datetime.now(UTC) - timedelta(days=1)
    db_session.flush()

    as_learner = client.post(
        f"/api/attempts/{attempt_id}/grade",
        json={"score": 9},
        headers=_bearer(learner),
    )
    as_stranger = client.post(
        f"/api/attempts/{attempt_id}/grade",
        json={"score": 9},
        headers=_bearer(other_inst),
    )
    missing = client.post(
        "/api/attempts/999999/grade",
        json={"score": 9},
        headers=_bearer(owner),
    )
    neg_score = client.post(
        f"/api/attempts/{attempt_id}/grade",
        json={"score": -1},
        headers=_bearer(owner),
    )
    over_max = client.post(
        f"/api/attempts/{attempt_id}/grade",
        json={"score": 11, "max_score": 10},
        headers=_bearer(owner),
    )
    zero_max = client.post(
        f"/api/attempts/{attempt_id}/grade",
        json={"score": 0, "max_score": 0},
        headers=_bearer(owner),
    )

    assert (as_learner.status_code, as_learner.json()["error"]["code"]) == (403, "forbidden_role")
    assert (as_stranger.status_code, as_stranger.json()["error"]["code"]) == (
        403,
        "not_course_owner",
    )
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not_found")
    assert (neg_score.status_code, neg_score.json()["error"]["code"]) == (422, "validation_error")
    assert (over_max.status_code, over_max.json()["error"]["code"]) == (422, "validation_error")
    assert (zero_max.status_code, zero_max.json()["error"]["code"]) == (422, "validation_error")

    # Admin có quyền chấm khi không gửi max_score và feedback toàn khoảng trắng -> lưu null.
    graded_by_admin = client.post(
        f"/api/attempts/{attempt_id}/grade",
        json={"score": 9, "feedback": "   "},
        headers=_bearer(admin),
    )
    assert graded_by_admin.status_code == 200, graded_by_admin.json()
    body = graded_by_admin.json()
    assert body["score"] == 9.0
    assert body["max_score"] is None
    assert body["feedback"] is None
    assert body["graded_by_id"] == admin.id

    # Chấm lại bài đã chấm phải trả 409 và không tạo thêm thông báo thứ hai.
    again = client.post(
        f"/api/attempts/{attempt_id}/grade",
        json={"score": 10},
        headers=_bearer(owner),
    )
    assert (again.status_code, again.json()["error"]["code"]) == (409, "attempt_not_submitted")
    notices = db_session.scalars(
        select(Notification).where(Notification.user_id == learner.id)
    ).all()
    assert len(notices) == 1
    assert notices[0].body == "Score: 9"
