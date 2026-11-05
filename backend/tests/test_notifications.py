"""Thông báo và hàm tạo thông báo dùng chung (#62), chạy trên PostgreSQL thật."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.assessment import Assessment, AssessmentKind, Attempt, AttemptStatus
from app.models.courses import (
    Chapter,
    Course,
    CourseLevel,
    CourseStatus,
    Enrolment,
    EnrolmentStatus,
)
from app.models.interaction import Notification, NotificationKind
from app.models.users import Role, User
from app.notifications import notify, notify_many
from tests.conftest import needs_db

pytestmark = needs_db


@pytest.fixture
def client(db_session, dev_auth) -> TestClient:
    return TestClient(app)


def _user(session, name: str, role: Role = Role.LEARNER) -> User:
    user = User(
        email=f"{name}@notifications.test", password_hash="x", full_name=name.title(), role=role
    )
    session.add(user)
    session.flush()
    return user


def _bearer(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer dev-{user.id}"}


def _course(session, instructor: User, slug: str, status=CourseStatus.PUBLISHED) -> Course:
    course = Course(
        instructor_id=instructor.id,
        slug=f"{slug}-notifications-test",
        title=slug.title(),
        level=CourseLevel.BEGINNER,
        status=status,
    )
    session.add(course)
    session.flush()
    return course


def _enrol(session, learner: User, course: Course, status=EnrolmentStatus.ACTIVE) -> None:
    session.add(
        Enrolment(
            user_id=learner.id, course_id=course.id, status=status, enrolled_at=datetime.now(UTC)
        )
    )
    session.flush()


def _mine(session, user: User) -> list[Notification]:
    return list(
        session.scalars(
            select(Notification).where(Notification.user_id == user.id).order_by(Notification.id)
        )
    )


# Hàm dùng chung


def test_notify_leaves_the_commit_to_the_caller(db_session):
    learner = _user(db_session, "an")
    db_session.commit()

    notify(db_session, user_id=learner.id, kind=NotificationKind.REPLY, title="New reply")
    db_session.flush()
    assert len(_mine(db_session, learner)) == 1

    # Thao tác gốc hỏng và route rollback thì thông báo cũng mất theo.
    db_session.rollback()
    assert _mine(db_session, learner) == []


def test_notify_many_writes_one_row_per_distinct_user(db_session):
    an, binh = _user(db_session, "an"), _user(db_session, "binh")

    rows = notify_many(
        db_session,
        [an.id, binh.id, an.id],
        kind=NotificationKind.RESULT,
        title="Graded",
        link="/courses/1",
    )
    db_session.flush()

    assert [row.user_id for row in rows] == [an.id, binh.id]
    assert all(row.link == "/courses/1" and row.read_at is None for row in rows)


# GET /api/me/notifications


def test_list_needs_a_token(client):
    assert client.get("/api/me/notifications").status_code == 401


def test_list_shows_only_my_notifications_newest_first(client, db_session):
    an, binh = _user(db_session, "an"), _user(db_session, "binh")
    for title in ("first", "second", "third"):
        notify(db_session, user_id=an.id, kind=NotificationKind.REPLY, title=title)
    notify(db_session, user_id=binh.id, kind=NotificationKind.REPLY, title="not yours")
    db_session.flush()

    first = client.get("/api/me/notifications?page_size=2", headers=_bearer(an)).json()
    second = client.get("/api/me/notifications?page_size=2&page=2", headers=_bearer(an)).json()

    assert first["total"] == 3
    assert [n["title"] for n in first["items"] + second["items"]] == ["third", "second", "first"]
    assert first["items"][0]["kind"] == "reply"
    assert first["items"][0]["read_at"] is None


def test_unread_filter_counts_the_badge(client, db_session):
    an = _user(db_session, "an")
    read = notify(db_session, user_id=an.id, kind=NotificationKind.REPLY, title="a")
    notify(db_session, user_id=an.id, kind=NotificationKind.REPLY, title="b")
    read.read_at = datetime.now(UTC)
    db_session.flush()

    unread = client.get("/api/me/notifications?unread=true", headers=_bearer(an)).json()
    seen = client.get("/api/me/notifications?unread=false", headers=_bearer(an)).json()

    assert unread["total"] == 1 and unread["items"][0]["title"] == "b"
    assert seen["total"] == 1 and seen["items"][0]["title"] == "a"


# POST /api/notifications/{notification_id}/read


def test_mark_read_is_committed_and_idempotent(client, db_session):
    an = _user(db_session, "an")
    notification = notify(db_session, user_id=an.id, kind=NotificationKind.REPLY, title="x")
    db_session.flush()

    first = client.post(f"/api/notifications/{notification.id}/read", headers=_bearer(an))
    assert first.status_code == 200
    assert first.json()["read_at"] is not None

    db_session.rollback()
    assert db_session.get(Notification, notification.id).read_at is not None

    again = client.post(f"/api/notifications/{notification.id}/read", headers=_bearer(an))
    assert again.json()["read_at"] == first.json()["read_at"]


def test_cannot_read_someone_elses_notification(client, db_session):
    an, binh = _user(db_session, "an"), _user(db_session, "binh")
    notification = notify(db_session, user_id=binh.id, kind=NotificationKind.REPLY, title="x")
    db_session.flush()

    theirs = client.post(f"/api/notifications/{notification.id}/read", headers=_bearer(an))
    missing = client.post("/api/notifications/999999/read", headers=_bearer(an))

    assert theirs.status_code == missing.status_code == 404
    assert theirs.json()["error"]["code"] == "not_found"
    assert db_session.get(Notification, notification.id).read_at is None


# new_content khi giảng viên thêm bài vào khoá đang có người học


def _add_lesson(client, instructor: User, chapter: Chapter, position: int = 1):
    return client.post(
        f"/api/chapters/{chapter.id}/lessons",
        json={"position": position, "title": "Loops"},
        headers=_bearer(instructor),
    )


def test_new_lesson_notifies_learners_who_can_read_the_course(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "python")
    chapter = Chapter(course_id=course.id, position=1, title="Basics")
    db_session.add(chapter)
    active, done, left, outsider = (_user(db_session, n) for n in ("an", "binh", "chi", "dung"))
    _enrol(db_session, active, course)
    _enrol(db_session, done, course, EnrolmentStatus.COMPLETED)
    _enrol(db_session, left, course, EnrolmentStatus.LEFT)

    response = _add_lesson(client, teacher, chapter)
    assert response.status_code == 201
    lesson_id = response.json()["id"]

    db_session.rollback()
    for learner in (active, done):
        [notification] = _mine(db_session, learner)
        assert notification.kind == NotificationKind.NEW_CONTENT
        assert notification.title == "New lesson in Python"
        assert notification.body == "Loops"
        assert notification.link == f"/courses/{course.id}/lessons/{lesson_id}"
    assert _mine(db_session, left) == []
    assert _mine(db_session, outsider) == []
    assert _mine(db_session, teacher) == []


def test_new_lesson_in_an_unpublished_course_notifies_nobody(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "python", status=CourseStatus.UNPUBLISHED)
    chapter = Chapter(course_id=course.id, position=1, title="Basics")
    db_session.add(chapter)
    learner = _user(db_session, "an")
    _enrol(db_session, learner, course)

    assert _add_lesson(client, teacher, chapter).status_code == 201
    assert _mine(db_session, learner) == []


# deadline, sinh khi học viên mở danh sách


@pytest.fixture
def deadlines(db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "sql")
    learner = _user(db_session, "an")
    _enrol(db_session, learner, course)
    now = datetime.now(UTC)

    def assessment(title: str, due_in: timedelta | None, **extra) -> Assessment:
        fields = {"kind": AssessmentKind.ASSIGNMENT, "is_published": True, **extra}
        row = Assessment(
            course_id=course.id,
            title=title,
            due_at=None if due_in is None else now + due_in,
            **fields,
        )
        db_session.add(row)
        db_session.flush()
        return row

    return {"course": course, "learner": learner, "assessment": assessment}


def _deadline_titles(client, learner: User) -> list[str]:
    page = client.get("/api/me/notifications", headers=_bearer(learner)).json()
    return [n["title"] for n in page["items"] if n["kind"] == "deadline"]


def test_assessment_due_soon_creates_one_deadline_notification(client, db_session, deadlines):
    due = deadlines["assessment"]("Project", timedelta(hours=20))
    quiz = deadlines["assessment"]("Quiz 1", timedelta(hours=30), kind=AssessmentKind.QUIZ)
    learner = deadlines["learner"]

    assert sorted(_deadline_titles(client, learner)) == ["Due soon: Project", "Due soon: Quiz 1"]
    # Mở lại danh sách không sinh thêm dòng nào.
    assert len(_deadline_titles(client, learner)) == 2

    db_session.rollback()
    links = {n.link for n in _mine(db_session, learner)}
    course_id = deadlines["course"].id
    assert links == {
        f"/courses/{course_id}/assignments/{due.id}",
        f"/courses/{course_id}/quiz/{quiz.id}",
    }


def test_no_deadline_notification_when_not_due_soon_or_already_handed_in(
    client, db_session, deadlines
):
    make = deadlines["assessment"]
    learner = deadlines["learner"]
    make("Far away", timedelta(days=5))
    make("Already late", timedelta(hours=-1))
    make("No deadline", None)
    make("Draft", timedelta(hours=10), is_published=False)
    handed_in = make("Handed in", timedelta(hours=10))
    db_session.add(
        Attempt(
            assessment_id=handed_in.id,
            user_id=learner.id,
            status=AttemptStatus.SUBMITTED,
            started_at=datetime.now(UTC),
        )
    )
    db_session.flush()

    assert _deadline_titles(client, learner) == []


def test_learner_who_left_the_course_gets_no_deadline(client, db_session, deadlines):
    deadlines["assessment"]("Project", timedelta(hours=10))
    outsider = _user(db_session, "binh")
    course = deadlines["course"]
    _enrol(db_session, outsider, course, EnrolmentStatus.LEFT)

    assert _deadline_titles(client, outsider) == []
