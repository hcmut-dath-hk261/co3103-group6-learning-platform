"""Báo cáo nội dung vi phạm và nhật ký kiểm toán (#62), chạy trên PostgreSQL thật."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.admin import AuditLog
from app.models.courses import Chapter, Course, CourseLevel, CourseStatus, Lesson
from app.models.interaction import (
    ContentReport,
    Notification,
    NotificationKind,
    Post,
    ReportStatus,
    ReportTarget,
    Thread,
)
from app.models.users import Role, User
from tests.conftest import needs_db

pytestmark = needs_db


@pytest.fixture
def client(db_session, dev_auth) -> TestClient:
    return TestClient(app)


def _user(session, name: str, role: Role = Role.LEARNER) -> User:
    user = User(
        email=f"{name}@moderation.test", password_hash="x", full_name=name.title(), role=role
    )
    session.add(user)
    session.flush()
    return user


def _bearer(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer dev-{user.id}"}


@pytest.fixture
def world(db_session) -> dict:
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    admin = _user(db_session, "admin", Role.ADMIN)
    reporter = _user(db_session, "an")
    author = _user(db_session, "binh")
    course = Course(
        instructor_id=teacher.id,
        slug="python-moderation-test",
        title="Python",
        level=CourseLevel.BEGINNER,
        status=CourseStatus.PUBLISHED,
    )
    db_session.add(course)
    db_session.flush()
    chapter = Chapter(course_id=course.id, position=1, title="Basics")
    db_session.add(chapter)
    db_session.flush()
    lesson = Lesson(chapter_id=chapter.id, position=1, title="Loops")
    db_session.add(lesson)
    db_session.flush()
    thread = Thread(lesson_id=lesson.id, author_id=author.id, title="Help with for", body="?")
    db_session.add(thread)
    db_session.flush()
    post = Post(thread_id=thread.id, author_id=author.id, body="Spam " * 60)
    db_session.add(post)
    db_session.flush()
    return {
        "admin": admin,
        "reporter": reporter,
        "author": author,
        "course": course,
        "lesson": lesson,
        "thread": thread,
        "post": post,
    }


def _report(client, user: User, target_type: str, target_id: int, reason: str = "Spam"):
    return client.post(
        "/api/content-reports",
        json={"target_type": target_type, "target_id": target_id, "reason": reason},
        headers=_bearer(user),
    )


def _resolve(client, admin: User, report_id: int, status: str):
    return client.patch(
        f"/api/admin/content-reports/{report_id}", json={"status": status}, headers=_bearer(admin)
    )


# POST /api/content-reports


def test_signed_in_user_reports_content(client, db_session, world):
    response = _report(client, world["reporter"], "thread", world["thread"].id, "  Rude words  ")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "open"
    assert body["reason"] == "Rude words"
    assert body["reporter_id"] == world["reporter"].id
    assert body["resolved_by_id"] is None

    db_session.rollback()
    assert db_session.get(ContentReport, body["id"]) is not None


def test_report_needs_a_token_and_a_reason(client, world):
    no_token = client.post(
        "/api/content-reports", json={"target_type": "post", "target_id": 1, "reason": "x"}
    )
    blank = _report(client, world["reporter"], "post", world["post"].id, "   ")

    assert no_token.status_code == 401
    assert blank.status_code == 422


@pytest.mark.parametrize("target_type", ["thread", "post", "course", "lesson"])
def test_report_on_missing_content_is_404(client, world, target_type):
    response = _report(client, world["reporter"], target_type, 999999)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_same_user_cannot_open_two_reports_on_the_same_content(client, world):
    reporter, post = world["reporter"], world["post"]
    assert _report(client, reporter, "post", post.id).status_code == 201

    again = _report(client, reporter, "post", post.id)
    other_user = _report(client, world["author"], "post", post.id)

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "already_reported"
    assert other_user.status_code == 201


# GET /api/admin/content-reports


def test_only_admins_list_reports(client, world):
    for user in (world["reporter"], world["author"]):
        response = client.get("/api/admin/content-reports", headers=_bearer(user))
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "forbidden_role"


def test_admin_list_shows_what_was_reported_newest_first(client, world):
    reporter = world["reporter"]
    thread_report = _report(client, reporter, "thread", world["thread"].id).json()
    post_report = _report(client, reporter, "post", world["post"].id).json()
    lesson_report = _report(client, reporter, "lesson", world["lesson"].id).json()

    page = client.get("/api/admin/content-reports", headers=_bearer(world["admin"])).json()
    items = {item["id"]: item for item in page["items"]}

    assert [item["id"] for item in page["items"]][:3] == [
        lesson_report["id"],
        post_report["id"],
        thread_report["id"],
    ]
    assert items[thread_report["id"]]["target_excerpt"] == "Help with for"
    assert len(items[post_report["id"]]["target_excerpt"]) == 200
    assert items[lesson_report["id"]]["target_excerpt"] == "Loops"
    assert items[thread_report["id"]]["reporter_name"] == "An"
    assert items[thread_report["id"]]["target_hidden"] is False


def test_admin_filters_reports_by_status_and_type(client, db_session, world):
    admin, reporter = world["admin"], world["reporter"]
    first = _report(client, reporter, "thread", world["thread"].id).json()
    _report(client, reporter, "post", world["post"].id)
    _resolve(client, admin, first["id"], "dismissed")

    open_posts = client.get(
        "/api/admin/content-reports?status=open&target_type=post", headers=_bearer(admin)
    ).json()
    dismissed = client.get(
        "/api/admin/content-reports?status=dismissed", headers=_bearer(admin)
    ).json()

    assert [item["target_type"] for item in open_posts["items"]] == ["post"]
    assert [item["id"] for item in dismissed["items"]] == [first["id"]]


# PATCH /api/admin/content-reports/{report_id}


def test_actioning_a_report_hides_the_post_and_writes_one_audit_row(client, db_session, world):
    admin, reporter, post = world["admin"], world["reporter"], world["post"]
    report_id = _report(client, reporter, "post", post.id).json()["id"]

    response = _resolve(client, admin, report_id, "actioned")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "actioned"
    assert body["resolved_by_id"] == admin.id
    assert body["resolved_at"] is not None
    assert body["target_hidden"] is True

    db_session.rollback()
    assert db_session.get(Post, post.id).is_hidden is True
    [log] = db_session.scalars(select(AuditLog).where(AuditLog.actor_id == admin.id)).all()
    assert log.action == "report.resolve"
    assert (log.target_type, log.target_id) == ("content_report", report_id)
    assert log.details == {
        "status": "actioned",
        "target_type": "post",
        "target_id": post.id,
        "hidden": True,
    }
    [notice] = db_session.scalars(
        select(Notification).where(Notification.user_id == reporter.id)
    ).all()
    assert notice.kind == NotificationKind.REPORT_RESOLVED


def test_actioning_a_course_report_unpublishes_the_course(client, db_session, world):
    course = world["course"]
    report_id = _report(client, world["reporter"], "course", course.id).json()["id"]

    assert _resolve(client, world["admin"], report_id, "actioned").json()["target_hidden"] is True
    assert db_session.get(Course, course.id).status == CourseStatus.UNPUBLISHED


def test_dismissing_a_report_keeps_the_content(client, db_session, world):
    admin, thread = world["admin"], world["thread"]
    report_id = _report(client, world["reporter"], "thread", thread.id).json()["id"]

    body = _resolve(client, admin, report_id, "dismissed").json()

    assert body["status"] == "dismissed"
    assert body["target_hidden"] is False
    assert db_session.get(Thread, thread.id).is_hidden is False
    log = db_session.scalar(select(AuditLog).where(AuditLog.target_id == report_id))
    assert log.details["hidden"] is False


def test_a_report_is_resolved_only_once(client, db_session, world):
    admin = world["admin"]
    report_id = _report(client, world["reporter"], "post", world["post"].id).json()["id"]
    _resolve(client, admin, report_id, "dismissed")

    again = _resolve(client, admin, report_id, "actioned")
    missing = _resolve(client, admin, 999999, "actioned")
    back_to_open = _resolve(client, admin, report_id, "open")

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "report_already_resolved"
    assert missing.status_code == 404
    assert back_to_open.status_code == 422
    assert db_session.get(Post, world["post"].id).is_hidden is False
    logs = db_session.scalars(select(AuditLog).where(AuditLog.target_id == report_id)).all()
    assert len(logs) == 1


def test_only_admins_resolve_reports(client, world):
    report_id = _report(client, world["reporter"], "post", world["post"].id).json()["id"]

    response = _resolve(client, world["author"], report_id, "actioned")

    assert response.status_code == 403


# GET /api/admin/audit-logs


def _log(session, actor: User | None, action: str, created_at: datetime) -> AuditLog:
    log = AuditLog(
        actor_id=actor.id if actor else None,
        action=action,
        target_type="user",
        target_id=1,
        details={"from": "learner", "to": "instructor"},
        created_at=created_at,
    )
    session.add(log)
    session.flush()
    return log


@pytest.fixture
def logs(db_session, world) -> dict:
    admin = world["admin"]
    other = _user(db_session, "chi", Role.ADMIN)
    return {
        "admin": admin,
        "other": other,
        "old": _log(db_session, admin, "user.suspend", datetime(2026, 11, 1, 8, tzinfo=UTC)),
        "mid": _log(db_session, admin, "user.change_role", datetime(2026, 11, 3, 8, tzinfo=UTC)),
        "new": _log(db_session, other, "user.suspend", datetime(2026, 11, 5, 8, tzinfo=UTC)),
    }


def _audit(client, admin: User, query: str = "") -> dict:
    response = client.get(f"/api/admin/audit-logs?{query}", headers=_bearer(admin))
    assert response.status_code == 200
    return response.json()


def test_audit_log_is_newest_first_with_the_actor_name(client, logs):
    page = _audit(client, logs["admin"], f"actor_id={logs['admin'].id}")

    assert page["total"] == 2
    assert [item["id"] for item in page["items"]] == [logs["mid"].id, logs["old"].id]
    assert page["items"][0]["actor_name"] == "Admin"
    assert page["items"][0]["details"] == {"from": "learner", "to": "instructor"}


def test_audit_log_filters_by_action_and_time(client, logs):
    ids = {logs[k].id for k in ("old", "mid", "new")}

    suspends = _audit(client, logs["admin"], "action=user.suspend&page_size=100")
    window = _audit(
        client,
        logs["admin"],
        "since=2026-11-02T00:00:00Z&until=2026-11-05T08:00:00Z&page_size=100",
    )

    assert {item["id"] for item in suspends["items"]} & ids == {logs["old"].id, logs["new"].id}
    # since tính cả mốc, until không tính mốc.
    assert {item["id"] for item in window["items"]} & ids == {logs["mid"].id}


def test_audit_log_keeps_rows_whose_actor_is_gone(client, db_session, logs):
    orphan = _log(db_session, None, "user.reactivate", datetime(2026, 11, 4, tzinfo=UTC))

    page = _audit(client, logs["admin"], "action=user.reactivate&page_size=100")

    [item] = [item for item in page["items"] if item["id"] == orphan.id]
    assert item["actor_id"] is None
    assert item["actor_name"] is None


def test_only_admins_read_the_audit_log(client, world):
    for user in (world["reporter"], world["author"]):
        response = client.get("/api/admin/audit-logs", headers=_bearer(user))
        assert response.status_code == 403


def test_resolving_a_report_shows_up_in_the_audit_log(client, world):
    admin = world["admin"]
    report_id = _report(client, world["reporter"], "post", world["post"].id).json()["id"]
    _resolve(client, admin, report_id, "actioned")

    page = _audit(client, admin, f"actor_id={admin.id}&action=report.resolve")

    assert [(item["target_type"], item["target_id"]) for item in page["items"]] == [
        ("content_report", report_id)
    ]
    assert ReportTarget.POST.value == page["items"][0]["details"]["target_type"]
    assert ReportStatus.ACTIONED.value == page["items"][0]["details"]["status"]
