"""POST /api/me/recommendations trên PostgreSQL thật."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.courses import Course, CourseLevel, CourseStatus, Enrolment, EnrolmentStatus
from app.models.recommender import (
    Algorithm,
    CourseTopic,
    Goal,
    GoalTopic,
    Recommendation,
    RecommendationContext,
    Topic,
    TopicMastery,
    TopicRole,
)
from app.models.users import Role, User
from tests.conftest import needs_db

pytestmark = needs_db

NOW = "2026-10-23T00:00:00+00:00"


@pytest.fixture
def client(db_session, dev_auth) -> TestClient:
    return TestClient(app)


def _uid() -> str:
    return uuid.uuid4().hex[:8]


def _world(session):
    """Một học viên có mục tiêu cần 3 chủ đề, và 5 khoá đã xuất bản dạy các chủ đề đó."""
    tag = _uid()
    topics = [Topic(slug=f"t{i}-{tag}", name=f"Topic {i} {tag}") for i in range(4)]
    goal = Goal(slug=f"g-{tag}", title="Goal")
    teacher = User(
        email=f"t-{tag}@rec.test", password_hash="x", full_name="T", role=Role.INSTRUCTOR
    )
    session.add_all([*topics, goal, teacher])
    session.flush()
    learner = User(email=f"l-{tag}@rec.test", password_hash="x", full_name="L", goal_id=goal.id)
    session.add(learner)
    for t in topics[:3]:
        session.add(GoalTopic(goal_id=goal.id, topic_id=t.id, target_mastery=0.8))
    courses = []
    for i in range(5):
        course = Course(
            instructor_id=teacher.id,
            slug=f"c{i}-{tag}",
            title=f"Course {i}",
            level=CourseLevel.BEGINNER,
            status=CourseStatus.PUBLISHED,
        )
        session.add(course)
        session.flush()
        session.add(
            CourseTopic(course_id=course.id, topic_id=topics[i % 3].id, role=TopicRole.TEACHES)
        )
        courses.append(course)
    session.flush()
    return learner, courses, topics


def _call(client, user):
    return client.post(
        "/api/me/recommendations", headers={"Authorization": f"Bearer dev-{user.id}"}
    )


def test_never_recommends_an_enrolled_course(client, db_session):
    learner, courses, _ = _world(db_session)
    for course, status in zip(courses[:3], EnrolmentStatus, strict=False):
        db_session.add(
            Enrolment(user_id=learner.id, course_id=course.id, status=status, enrolled_at=NOW)
        )
    db_session.flush()

    response = _call(client, learner)

    assert response.status_code == 201
    got = {item["course_id"] for item in response.json()["items"]}
    assert got == {courses[3].id, courses[4].id}


def test_each_recommendation_names_a_topic_and_has_one_row(client, db_session):
    learner, courses, topics = _world(db_session)

    response = _call(client, learner)

    body = response.json()
    assert response.status_code == 201
    assert len(body["items"]) == 3
    rows = db_session.scalars(
        select(Recommendation).where(
            Recommendation.user_id == learner.id,
            Recommendation.algorithm == Algorithm.PERSONALIZED,
        )
    ).all()
    assert len(rows) == 3
    for item in body["items"]:
        assert item["reason"]
        assert item["reason_topic"]["name"] in item["reason"]
        matching = [r for r in rows if r.course_id == item["course_id"]]
        assert len(matching) == 1
        row = matching[0]
        assert str(row.batch_id) == body["batch_id"]
        assert row.algorithm == Algorithm.PERSONALIZED
        assert row.context == RecommendationContext.DASHBOARD
        assert row.rank == item["rank"]
        assert row.reason == item["reason"]
        assert row.reason_topic_id == item["reason_topic"]["id"]


def test_course_with_unmet_prerequisite_is_ranked_lower_not_dropped(client, db_session):
    learner, courses, topics = _world(db_session)
    # Khoá 0 và khoá 4 dạy hai topic khác nhau, cùng điểm khi chưa có tiên quyết.
    # Ghi danh khoá 1, 2, 3 để chỉ còn hai khoá ứng viên.
    for course in courses[1:4]:
        db_session.add(
            Enrolment(
                user_id=learner.id,
                course_id=course.id,
                status=EnrolmentStatus.ACTIVE,
                enrolled_at=NOW,
            )
        )
    db_session.add(
        CourseTopic(course_id=courses[0].id, topic_id=topics[3].id, role=TopicRole.REQUIRES)
    )
    db_session.flush()

    ids = [i["course_id"] for i in _call(client, learner).json()["items"]]
    assert ids == [courses[4].id, courses[0].id]

    db_session.add(TopicMastery(user_id=learner.id, topic_id=topics[3].id, mastery=0.7))
    db_session.flush()
    ids = [i["course_id"] for i in _call(client, learner).json()["items"]]
    assert ids == [courses[0].id, courses[4].id]


def test_learner_without_goal_gets_empty_batch_and_no_rows(client, db_session):
    learner, _, _ = _world(db_session)
    learner.goal_id = None
    db_session.flush()

    response = _call(client, learner)

    assert response.status_code == 201
    assert response.json()["items"] == []
    rows = db_session.scalars(select(Recommendation).where(Recommendation.user_id == learner.id))
    assert rows.all() == []


def test_requires_a_learner_token(client, db_session):
    _, courses, _ = _world(db_session)
    instructor = db_session.get(User, courses[0].instructor_id)

    assert client.post("/api/me/recommendations").status_code == 401
    assert _call(client, instructor).status_code == 403
