"""POST /api/me/recommendations trên dữ liệu seed thật: học viên có mục tiêu luôn nhận đủ 3 khoá."""

import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import settings
from app.main import app
from app.models.courses import Course, Enrolment, EnrolmentStatus
from app.models.recommender import Algorithm, Goal, GoalTopic, Recommendation, Topic, TopicMastery
from app.models.users import User
from app.seed import SEED_DIR, _read_csv, seed
from tests.conftest import needs_db

pytestmark = needs_db

NOW = datetime(2026, 10, 28, tzinfo=UTC)
GOAL_SLUGS = sorted({row["goal_slug"] for row in _read_csv(SEED_DIR / "goals.csv")})


@pytest.fixture
def seeded(db_session, monkeypatch):
    for field in ("seed_learner_password", "seed_instructor_password", "seed_admin_password"):
        monkeypatch.setattr(settings, field, "seed password")
    monkeypatch.setattr(settings, "dev_auth", True)
    seed(db_session)
    db_session.flush()
    return db_session


@pytest.fixture
def client(seeded) -> TestClient:
    return TestClient(app)


def _new_learner(session, goal_slug: str) -> User:
    goal = session.scalars(select(Goal).where(Goal.slug == goal_slug)).one()
    learner = User(
        email=f"l-{uuid.uuid4().hex[:8]}@rec.test",
        password_hash="x",
        full_name="L",
        goal_id=goal.id,
    )
    session.add(learner)
    session.flush()
    return learner


def _call(client, user):
    response = client.post(
        "/api/me/recommendations", headers={"Authorization": f"Bearer dev-{user.id}"}
    )
    assert response.status_code == 201
    return response.json()


def _slug(session, course_id: int) -> str:
    return session.get(Course, course_id).slug


def _topic_slug(item: dict) -> str:
    return item["reason_topic"]["slug"]


@pytest.mark.parametrize("goal_slug", GOAL_SLUGS)
def test_new_learner_gets_three_courses_and_three_rows(client, seeded, goal_slug):
    learner = _new_learner(seeded, goal_slug)

    body = _call(client, learner)

    assert len(body["items"]) == 3
    assert len({i["course_id"] for i in body["items"]}) == 3
    rows = seeded.scalars(
        select(Recommendation).where(
            Recommendation.user_id == learner.id,
            Recommendation.algorithm == Algorithm.PERSONALIZED,
        )
    ).all()
    assert len(rows) == 3
    assert {str(r.batch_id) for r in rows} == {body["batch_id"]}
    assert {r.algorithm for r in rows} == {Algorithm.PERSONALIZED}


@pytest.mark.parametrize("goal_slug", GOAL_SLUGS)
def test_learner_with_one_enrolment_still_gets_three_unenrolled_courses(client, seeded, goal_slug):
    learner = _new_learner(seeded, goal_slug)
    enrolled_id = _call(client, learner)["items"][0]["course_id"]
    seeded.add(
        Enrolment(
            user_id=learner.id,
            course_id=enrolled_id,
            status=EnrolmentStatus.ACTIVE,
            enrolled_at=NOW,
        )
    )
    seeded.flush()

    body = _call(client, learner)

    assert len(body["items"]) == 3
    assert enrolled_id not in {i["course_id"] for i in body["items"]}
    rows = seeded.scalars(
        select(Recommendation).where(
            Recommendation.batch_id == uuid.UUID(body["batch_id"]),
            Recommendation.algorithm == Algorithm.PERSONALIZED,
        )
    ).all()
    assert len(rows) == 3


@pytest.mark.parametrize("goal_slug", GOAL_SLUGS)
def test_every_reason_names_its_reason_topic(client, seeded, goal_slug):
    learner = _new_learner(seeded, goal_slug)

    body = _call(client, learner)

    rows = {
        r.course_id: r
        for r in seeded.scalars(
            select(Recommendation).where(
                Recommendation.user_id == learner.id,
                Recommendation.algorithm == Algorithm.PERSONALIZED,
            )
        )
    }
    for item in body["items"]:
        topic = seeded.get(Topic, item["reason_topic"]["id"])
        assert topic.name == item["reason_topic"]["name"]
        assert topic.name in item["reason"]
        assert rows[item["course_id"]].reason_topic_id == topic.id
        assert rows[item["course_id"]].reason == item["reason"]


def _slugs(session, items: list[dict]) -> list[str]:
    return [_slug(session, i["course_id"]) for i in items]


def test_beginner_gets_the_track_course_then_a_survey_course(client, seeded):
    # Khoá tổng quan dạy sáu topic của mục tiêu với trọng số 0.4, nên với người chưa biết gì nó
    # vẫn đứng trên khoá lộ trình thứ hai, khoá này còn bị phạt vì thiếu nền python.conditionals.
    learner = _new_learner(seeded, "python-basics")

    items = _call(client, learner)["items"]

    assert _slugs(seeded, items) == [
        "python-foundations",
        "python-crash-course",
        "python-loops-functions",
    ]


def test_learner_missing_one_topic_gets_focused_courses_before_the_survey(client, seeded):
    # Đã vững mọi topic của mục tiêu trừ python.strings: hai khoá trọng số 1.0 dạy topic đó đứng
    # trước khoá tổng quan, dù khoá tổng quan cũng dạy nó.
    learner = _new_learner(seeded, "python-basics")
    topic_ids = dict(seeded.execute(select(Topic.slug, Topic.id)).all())
    for topic_id in seeded.scalars(
        select(GoalTopic.topic_id).where(GoalTopic.goal_id == learner.goal_id)
    ):
        mastery = 0.0 if topic_id == topic_ids["python.strings"] else 0.9
        seeded.add(TopicMastery(user_id=learner.id, topic_id=topic_id, mastery=mastery))
    seeded.flush()

    items = _call(client, learner)["items"]

    # python-loops-functions và python-text-files hoà điểm; bộ gợi ý phân định bằng course_id,
    # tức là thứ tự dòng trong courses.csv. Đổi thứ tự file thì hai dòng này đổi chỗ.
    assert _slugs(seeded, items) == [
        "python-loops-functions",
        "python-text-files",
        "python-building-blocks",
    ]
    assert {_topic_slug(item) for item in items} == {"python.strings"}


def test_sql_design_goal_ranks_focused_courses_above_the_survey(client, seeded):
    # Khoá tổng quan database-essentials dạy đủ năm topic nhưng nhân 0.4 và thiếu ba topic nền,
    # nên hai khoá chuyên sâu (mỗi khoá thiếu một topic nền) đứng trên nó.
    learner = _new_learner(seeded, "sql-design")

    items = _call(client, learner)["items"]

    # sql-query-tuning và sql-transactions-concurrency hoà điểm; bộ gợi ý phân định bằng course_id,
    # tức là thứ tự dòng trong courses.csv. Đổi thứ tự file thì hai dòng này đổi chỗ.
    assert _slugs(seeded, items) == [
        "sql-database-design",
        "sql-query-tuning",
        "sql-transactions-concurrency",
    ]
    assert [_topic_slug(item) for item in items] == ["sql.ddl", "sql.indexes", "sql.transactions"]
