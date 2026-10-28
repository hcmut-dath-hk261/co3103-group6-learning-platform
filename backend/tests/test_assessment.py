"""Quiz, lượt làm bài và chấm tự động (#19), chạy trên PostgreSQL thật."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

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
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "topic_not_found"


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


def test_my_attempts_returns_only_caller_attempts_including_left_courses(
    client, world, db_session
):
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


def test_my_attempts_orders_newest_first_and_filters_by_course_and_status(
    client, world, db_session
):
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

    by_course = client.get(
        f"/api/me/attempts?course_id={world['course'].id}", headers=_bearer(learner)
    ).json()["items"]
    assert [item["id"] for item in by_course] == [a2.id, a1.id]

    by_status = client.get(
        "/api/me/attempts?status=in_progress", headers=_bearer(learner)
    ).json()["items"]
    assert [item["id"] for item in by_status] == [a2.id]

    combined = client.get(
        f"/api/me/attempts?course_id={world['course'].id}&status=graded",
        headers=_bearer(learner),
    ).json()["items"]
    assert [item["id"] for item in combined] == [a1.id]


def test_my_attempts_requires_active_signed_in_user(client, world, db_session):
    unauth = client.get("/api/me/attempts")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "not_authenticated"

    world["learner"].status = AccountStatus.SUSPENDED
    db_session.flush()
    suspended = client.get("/api/me/attempts", headers=_bearer(world["learner"]))
    assert suspended.status_code == 403
    assert suspended.json()["error"]["code"] == "account_suspended"