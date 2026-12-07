"""GET /api/me/mastery (#67)."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.recommender import TopicMastery
from app.models.users import Role, User
from tests.conftest import needs_db
from tests.test_personalized_recommendations import _world

pytestmark = needs_db


@pytest.fixture
def client(db_session, dev_auth) -> TestClient:
    return TestClient(app)


def _get(client, user):
    return client.get("/api/me/mastery", headers={"Authorization": f"Bearer dev-{user.id}"})


def test_sorted_weakest_first(client, db_session):
    learner, _, topics = _world(db_session)
    for topic, mastery, answered in zip(topics[:3], (0.9, 0.2, 0.55), (10, 5, 8), strict=True):
        db_session.add(
            TopicMastery(
                user_id=learner.id,
                topic_id=topic.id,
                mastery=mastery,
                answered_count=answered,
                correct_count=int(answered * mastery),
            )
        )
    db_session.flush()

    response = _get(client, learner)

    assert response.status_code == 200
    body = response.json()
    assert [row["mastery"] for row in body] == [0.2, 0.55, 0.9]
    assert body[0]["topic"]["id"] == topics[1].id
    assert body[0]["answered_count"] == 5
    assert set(body[0]["topic"]) == {"id", "slug", "name"}


def test_only_own_rows_and_empty_for_new_learner(client, db_session):
    learner, _, topics = _world(db_session)
    other = User(email="other-mastery@rec.test", password_hash="x", full_name="O")
    db_session.add(other)
    db_session.flush()
    db_session.add(TopicMastery(user_id=other.id, topic_id=topics[0].id, mastery=0.1))
    db_session.flush()

    assert _get(client, learner).json() == []


def test_requires_learner_role(client, db_session):
    assert client.get("/api/me/mastery").status_code == 401
    teacher = User(
        email="teacher-mastery@rec.test", password_hash="x", full_name="T", role=Role.INSTRUCTOR
    )
    db_session.add(teacher)
    db_session.flush()
    assert _get(client, teacher).status_code == 403
