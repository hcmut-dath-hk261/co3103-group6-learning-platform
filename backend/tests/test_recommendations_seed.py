"""POST /api/me/recommendations trên dữ liệu seed thật: học viên có mục tiêu luôn nhận đủ 3 khoá."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import settings
from app.main import app
from app.models.courses import Course, Enrolment, EnrolmentStatus
from app.models.recommender import Algorithm, Goal, Recommendation, Topic
from app.models.users import User
from app.seed import SEED_DIR, _read_csv, seed
from tests.conftest import needs_db

pytestmark = needs_db

NOW = "2026-10-28T00:00:00+00:00"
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


def test_sql_design_goal_fills_up_with_foundation_courses_and_names_the_topic(client, seeded):
    learner = _new_learner(seeded, "sql-design")

    items = _call(client, learner)["items"]

    # Bậc 1 chỉ có một khoá. Hai chỗ còn lại là khoá nền của nó, course_id nhỏ trước.
    assert [_slug(seeded, i["course_id"]) for i in items] == [
        "sql-database-design",
        "python-loops-functions",
        "sql-querying",
    ]
    assert _topic_slug(items[1]) == "python.functions"
    assert _topic_slug(items[2]) == "sql.dml"
    assert "Database Design and Performance" in items[1]["reason"]
    assert "Database Design and Performance" in items[2]["reason"]


def test_sql_fundamentals_needs_the_last_tier_after_an_enrolment(client, seeded):
    learner = _new_learner(seeded, "sql-fundamentals")
    first = _call(client, learner)
    assert [_slug(seeded, i["course_id"]) for i in first["items"]] == [
        "sql-querying",
        "sql-joins-subqueries",
        "sql-database-design",
    ]
    assert _topic_slug(first["items"][2]) in {"sql.joins", "sql.dml"}
    seeded.add(
        Enrolment(
            user_id=learner.id,
            course_id=first["items"][0]["course_id"],
            status=EnrolmentStatus.ACTIVE,
            enrolled_at=NOW,
        )
    )
    seeded.flush()

    items = _call(client, learner)["items"]

    assert len(items) == 3
    slugs = [_slug(seeded, i["course_id"]) for i in items]
    assert slugs[:2] == ["sql-joins-subqueries", "sql-database-design"]
    # Khoá thứ ba thuộc bậc cuối, lý do là chủ đề đầu tiên khoá dạy.
    assert slugs[2] not in {"sql-querying", *slugs[:2]}
