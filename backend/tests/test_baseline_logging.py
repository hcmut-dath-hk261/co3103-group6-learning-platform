"""Hai baseline được ghi vào recommendations cùng batch với gợi ý cá nhân hoá (#67)."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.courses import Enrolment, EnrolmentStatus
from app.models.recommender import Algorithm, Recommendation
from app.recommender.types import ALGORITHM_MOST_ENROLLED, ALGORITHM_TRACK_ORDER
from tests.conftest import needs_db
from tests.test_personalized_recommendations import NOW, _call, _world

pytestmark = needs_db


@pytest.fixture
def client(db_session, dev_auth) -> TestClient:
    return TestClient(app)


def test_baseline_constants_match_the_algorithm_enum():
    assert Algorithm(ALGORITHM_MOST_ENROLLED) is Algorithm.MOST_ENROLLED
    assert Algorithm(ALGORITHM_TRACK_ORDER) is Algorithm.TRACK_ORDER


def test_every_call_logs_both_baselines_in_the_same_batch(client, db_session):
    learner, _, _ = _world(db_session)

    response = _call(client, learner)

    assert response.status_code == 201
    batch_id = uuid.UUID(response.json()["batch_id"])
    rows = db_session.scalars(
        select(Recommendation).where(Recommendation.user_id == learner.id)
    ).all()
    assert {r.batch_id for r in rows} == {batch_id}
    by_algo = {a: [r for r in rows if r.algorithm == a] for a in Algorithm}
    assert all(len(v) == 3 for v in by_algo.values())
    for algo in (Algorithm.MOST_ENROLLED, Algorithm.TRACK_ORDER):
        assert sorted(r.rank for r in by_algo[algo]) == [1, 2, 3]
        assert all(r.reason_topic_id is None and r.reason for r in by_algo[algo])
    assert all(r.score is None for r in by_algo[Algorithm.TRACK_ORDER])
    assert all(r.score is not None for r in by_algo[Algorithm.MOST_ENROLLED])


def test_baselines_are_not_shown_to_the_learner(client, db_session):
    learner, _, _ = _world(db_session)

    body = _call(client, learner).json()

    assert len(body["items"]) == 3
    assert all("reason_topic" in item for item in body["items"])


def test_baselines_skip_enrolled_courses(client, db_session):
    learner, courses, _ = _world(db_session)
    for course in courses[:2]:
        db_session.add(
            Enrolment(
                user_id=learner.id,
                course_id=course.id,
                status=EnrolmentStatus.ACTIVE,
                enrolled_at=NOW,
            )
        )
    db_session.flush()

    _call(client, learner)

    rows = db_session.scalars(
        select(Recommendation).where(Recommendation.user_id == learner.id)
    ).all()
    taken = {c.id for c in courses[:2]}
    assert rows and not ({r.course_id for r in rows} & taken)


def test_no_goal_writes_nothing(client, db_session):
    learner, _, _ = _world(db_session)
    learner.goal_id = None
    db_session.flush()

    assert _call(client, learner).json()["items"] == []
    assert not db_session.scalars(
        select(Recommendation).where(Recommendation.user_id == learner.id)
    ).all()


def test_enrol_marks_personalized_and_baseline_rows_of_the_latest_batch(client, db_session):
    learner, _, _ = _world(db_session)
    first = _call(client, learner).json()
    second = _call(client, learner).json()
    course_id = second["items"][0]["course_id"]
    assert course_id in {i["course_id"] for i in first["items"]}

    resp = client.post(
        f"/api/courses/{course_id}/enrol", headers={"Authorization": f"Bearer dev-{learner.id}"}
    )
    assert resp.status_code == 200

    db_session.expire_all()
    rows = db_session.scalars(
        select(Recommendation).where(
            Recommendation.user_id == learner.id, Recommendation.course_id == course_id
        )
    ).all()
    latest = uuid.UUID(second["batch_id"])
    assert any(r.algorithm == Algorithm.PERSONALIZED for r in rows if r.batch_id == latest)
    for r in rows:
        assert (r.enrolled_at is not None) == (r.batch_id == latest)
