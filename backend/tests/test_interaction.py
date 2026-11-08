"""Hỏi đáp theo bài học (#55), chạy trên PostgreSQL thật."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.courses import (
    Chapter,
    Course,
    CourseLevel,
    CourseStatus,
    Enrolment,
    EnrolmentStatus,
    Lesson,
)
from app.models.interaction import Notification, NotificationKind, Post, Thread
from app.models.users import AccountStatus, Role, User
from tests.conftest import needs_db

pytestmark = needs_db


@pytest.fixture
def client(db_session, dev_auth) -> TestClient:
    return TestClient(app)


def _user(session, name: str, role: Role = Role.LEARNER, full_name: str | None = None) -> User:
    user = User(
        email=f"{name}@interaction.test",
        password_hash="x",
        full_name=full_name or name.title(),
        role=role,
    )
    session.add(user)
    session.flush()
    return user


def _bearer(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer dev-{user.id}"}


def _enrol(session, learner: User, course: Course, status=EnrolmentStatus.ACTIVE) -> None:
    session.add(
        Enrolment(
            user_id=learner.id,
            course_id=course.id,
            status=status,
            enrolled_at=datetime.now(UTC),
        )
    )
    session.flush()


@pytest.fixture
def world(db_session):
    owner = _user(session=db_session, name="owner", role=Role.INSTRUCTOR, full_name="Prof. Khoa")
    other_instructor = _user(db_session, "stranger", Role.INSTRUCTOR, full_name="Other Prof")
    admin = _user(db_session, "admin", Role.ADMIN, full_name="Site Admin")
    an = _user(db_session, "an", full_name="Nguyen Van An")
    binh = _user(db_session, "binh", full_name="Tran Thi Binh")
    completed = _user(db_session, "chi", full_name="Le Chi")
    left = _user(db_session, "dung", full_name="Pham Dung")
    outsider = _user(db_session, "outsider", full_name="Outsider")

    course = Course(
        instructor_id=owner.id,
        slug="python-interaction-test",
        title="Python Basics",
        level=CourseLevel.BEGINNER,
        status=CourseStatus.PUBLISHED,
        published_at=datetime(2026, 10, 1, tzinfo=UTC),
    )
    db_session.add(course)
    db_session.flush()
    chapter = Chapter(course_id=course.id, position=1, title="Control Flow")
    db_session.add(chapter)
    db_session.flush()
    lesson = Lesson(chapter_id=chapter.id, position=1, title="Loops")
    db_session.add(lesson)
    db_session.flush()

    _enrol(db_session, an, course, EnrolmentStatus.ACTIVE)
    _enrol(db_session, binh, course, EnrolmentStatus.ACTIVE)
    _enrol(db_session, completed, course, EnrolmentStatus.COMPLETED)
    _enrol(db_session, left, course, EnrolmentStatus.LEFT)

    return {
        "owner": owner,
        "other_instructor": other_instructor,
        "admin": admin,
        "an": an,
        "binh": binh,
        "completed": completed,
        "left": left,
        "outsider": outsider,
        "course": course,
        "lesson": lesson,
    }


def test_enrolled_learner_and_owner_create_and_list_threads_with_posts(client, db_session, world):
    lesson = world["lesson"]
    course = world["course"]
    an = world["an"]
    binh = world["binh"]
    owner = world["owner"]
    completed = world["completed"]

    created = client.post(
        f"/api/lessons/{lesson.id}/threads",
        json={
            "title": "  How does range() work?  ",
            "body": "    for i in range(3):\n        print(i)",
        },
        headers=_bearer(an),
    )
    assert created.status_code == 201, created.json()
    thread_body = created.json()
    assert thread_body["lesson_id"] == lesson.id
    assert thread_body["author_id"] == an.id
    assert thread_body["author_name"] == "Nguyen Van An"
    assert thread_body["title"] == "How does range() work?"
    # Thụt lề code trong body được giữ nguyên vẹn.
    assert thread_body["body"] == "    for i in range(3):\n        print(i)"
    assert thread_body["is_hidden"] is False

    # Học viên đã hoàn thành khoá học cũng tham gia hỏi đáp được.
    second = client.post(
        f"/api/lessons/{lesson.id}/threads",
        json={"title": "While loop", "body": "When to stop?"},
        headers=_bearer(completed),
    )
    assert second.status_code == 201

    page = client.get(f"/api/lessons/{lesson.id}/threads?page=1&page_size=1", headers=_bearer(binh))
    assert page.status_code == 200
    assert page.json()["total"] == 2
    assert [t["id"] for t in page.json()["items"]] == [thread_body["id"]]
    assert page.json()["items"][0]["author_name"] == "Nguyen Van An"

    # Giảng viên chủ khoá trả lời -> sinh thông báo reply cho tác giả thread.
    reply = client.post(
        f"/api/threads/{thread_body['id']}/posts",
        json={"body": "    range(3) yields 0, 1, 2."},
        headers=_bearer(owner),
    )
    assert reply.status_code == 201, reply.json()
    reply_body = reply.json()
    assert reply_body["thread_id"] == thread_body["id"]
    assert reply_body["author_id"] == owner.id
    assert reply_body["author_name"] == "Prof. Khoa"
    assert reply_body["body"] == "    range(3) yields 0, 1, 2."
    assert reply_body["is_hidden"] is False

    # Tác giả tự trả lời thêm trong thread của mình -> không gửi thêm thông báo cho chính mình.
    self_reply = client.post(
        f"/api/threads/{thread_body['id']}/posts",
        json={"body": "Got it, thank you!"},
        headers=_bearer(an),
    )
    assert self_reply.status_code == 201

    posts = client.get(f"/api/threads/{thread_body['id']}/posts", headers=_bearer(binh))
    assert posts.status_code == 200
    assert posts.json()["total"] == 2
    assert [(p["id"], p["author_name"]) for p in posts.json()["items"]] == [
        (reply_body["id"], "Prof. Khoa"),
        (self_reply.json()["id"], "Nguyen Van An"),
    ]

    # Xác nhận đã commit vào DB và chỉ có đúng 1 thông báo reply cho tác giả.
    db_session.rollback()
    assert db_session.get(Thread, thread_body["id"]) is not None
    assert db_session.get(Post, reply_body["id"]) is not None
    notices = db_session.scalars(
        select(Notification).where(Notification.user_id == an.id).order_by(Notification.id)
    ).all()
    assert len(notices) == 1
    assert notices[0].kind == NotificationKind.REPLY
    assert notices[0].title == "New reply to your question"
    assert notices[0].body == "How does range() work?"
    assert notices[0].link == f"/courses/{course.id}/lessons/{lesson.id}"


def test_hidden_threads_and_posts_are_excluded_for_learners_only(client, db_session, world):
    lesson = world["lesson"]
    an = world["an"]
    binh = world["binh"]
    owner = world["owner"]
    admin = world["admin"]

    visible_thread = Thread(lesson_id=lesson.id, author_id=an.id, title="Visible", body="Question")
    hidden_thread = Thread(
        lesson_id=lesson.id, author_id=binh.id, title="Spam thread", body="Buy now", is_hidden=True
    )
    db_session.add_all([visible_thread, hidden_thread])
    db_session.flush()

    visible_post = Post(thread_id=visible_thread.id, author_id=owner.id, body="Helpful reply")
    hidden_post = Post(
        thread_id=visible_thread.id, author_id=binh.id, body="Offensive post", is_hidden=True
    )
    reply_in_hidden_thread = Post(
        thread_id=hidden_thread.id, author_id=owner.id, body="Moderator note"
    )
    db_session.add_all([visible_post, hidden_post, reply_in_hidden_thread])
    db_session.flush()

    # Học viên chỉ thấy thread/post chưa bị ẩn; đọc hay trả lời thread ẩn là 404.
    learner_threads = client.get(f"/api/lessons/{lesson.id}/threads", headers=_bearer(an)).json()
    assert [t["id"] for t in learner_threads["items"]] == [visible_thread.id]
    assert learner_threads["total"] == 1

    learner_posts = client.get(
        f"/api/threads/{visible_thread.id}/posts", headers=_bearer(an)
    ).json()
    assert [p["id"] for p in learner_posts["items"]] == [visible_post.id]
    assert learner_posts["total"] == 1

    hidden_read = client.get(f"/api/threads/{hidden_thread.id}/posts", headers=_bearer(an))
    hidden_reply = client.post(
        f"/api/threads/{hidden_thread.id}/posts", json={"body": "hi"}, headers=_bearer(an)
    )
    assert (hidden_read.status_code, hidden_read.json()["error"]["code"]) == (404, "not_found")
    assert (hidden_reply.status_code, hidden_reply.json()["error"]["code"]) == (404, "not_found")

    # Giảng viên chủ khoá và quản trị viên vẫn xem được cả thread/post bị ẩn, nhưng không trả lời
    # thêm vào thread bị ẩn (409 thread_hidden).
    for manager in (owner, admin):
        mgr_threads = client.get(
            f"/api/lessons/{lesson.id}/threads", headers=_bearer(manager)
        ).json()
        mgr_visible_posts = client.get(
            f"/api/threads/{visible_thread.id}/posts", headers=_bearer(manager)
        ).json()
        mgr_hidden_posts = client.get(
            f"/api/threads/{hidden_thread.id}/posts", headers=_bearer(manager)
        ).json()
        mgr_reply_hidden = client.post(
            f"/api/threads/{hidden_thread.id}/posts",
            json={"body": "reply"},
            headers=_bearer(manager),
        )

        assert [t["id"] for t in mgr_threads["items"]] == [visible_thread.id, hidden_thread.id]
        assert [p["id"] for p in mgr_visible_posts["items"]] == [visible_post.id, hidden_post.id]
        assert [p["id"] for p in mgr_hidden_posts["items"]] == [reply_in_hidden_thread.id]
        assert (mgr_reply_hidden.status_code, mgr_reply_hidden.json()["error"]["code"]) == (
            409,
            "thread_hidden",
        )


def test_discussion_access_control_and_unpublished_courses(client, db_session, world):
    lesson = world["lesson"]
    thread = Thread(lesson_id=lesson.id, author_id=world["an"].id, title="Q", body="Body")
    db_session.add(thread)
    db_session.flush()

    # Chưa đăng nhập -> 401.
    assert client.get(f"/api/lessons/{lesson.id}/threads").status_code == 401
    assert client.post(f"/api/threads/{thread.id}/posts", json={"body": "x"}).status_code == 401

    # Tài khoản bị khoá -> 403 account_suspended.
    banned = _user(db_session, "banned")
    banned.status = AccountStatus.SUSPENDED
    db_session.flush()
    suspended = client.get(f"/api/lessons/{lesson.id}/threads", headers=_bearer(banned))
    assert (suspended.status_code, suspended.json()["error"]["code"]) == (403, "account_suspended")

    # Học viên chưa ghi danh hoặc đã rời khoá -> 403 not_enrolled trên cả 4 route.
    for denied in (world["outsider"], world["left"]):
        calls = [
            client.get(f"/api/lessons/{lesson.id}/threads", headers=_bearer(denied)),
            client.post(
                f"/api/lessons/{lesson.id}/threads",
                json={"title": "Q", "body": "B"},
                headers=_bearer(denied),
            ),
            client.get(f"/api/threads/{thread.id}/posts", headers=_bearer(denied)),
            client.post(
                f"/api/threads/{thread.id}/posts", json={"body": "R"}, headers=_bearer(denied)
            ),
        ]
        for res in calls:
            assert (res.status_code, res.json()["error"]["code"]) == (403, "not_enrolled")

    # Giảng viên không sở hữu khoá -> 403 not_course_owner trên cả 4 route.
    stranger = world["other_instructor"]
    for res in [
        client.get(f"/api/lessons/{lesson.id}/threads", headers=_bearer(stranger)),
        client.post(
            f"/api/lessons/{lesson.id}/threads",
            json={"title": "Q", "body": "B"},
            headers=_bearer(stranger),
        ),
        client.get(f"/api/threads/{thread.id}/posts", headers=_bearer(stranger)),
        client.post(
            f"/api/threads/{thread.id}/posts", json={"body": "R"}, headers=_bearer(stranger)
        ),
    ]:
        assert (res.status_code, res.json()["error"]["code"]) == (403, "not_course_owner")

    # Khoá chưa xuất bản -> 404 cho cả học viên đã ghi danh lẫn giảng viên ngoài.
    world["course"].status = CourseStatus.UNPUBLISHED
    db_session.flush()
    for user in (world["an"], world["other_instructor"]):
        assert (
            client.get(f"/api/lessons/{lesson.id}/threads", headers=_bearer(user)).status_code
            == 404
        )
        assert (
            client.get(f"/api/threads/{thread.id}/posts", headers=_bearer(user)).status_code == 404
        )
    # Chủ khoá và admin vẫn truy cập bình thường.
    assert (
        client.get(f"/api/lessons/{lesson.id}/threads", headers=_bearer(world["owner"])).status_code
        == 200
    )
    assert (
        client.get(f"/api/threads/{thread.id}/posts", headers=_bearer(world["admin"])).status_code
        == 200
    )


def test_discussion_missing_resources_and_validation(client, world):
    lesson = world["lesson"]
    an = world["an"]
    created = client.post(
        f"/api/lessons/{lesson.id}/threads",
        json={"title": "Topic", "body": "Question"},
        headers=_bearer(an),
    ).json()

    assert (
        client.get("/api/lessons/999999/threads", headers=_bearer(an)).json()["error"]["code"]
        == "not_found"
    )
    assert (
        client.post(
            "/api/lessons/999999/threads",
            json={"title": "Q", "body": "B"},
            headers=_bearer(an),
        ).json()["error"]["code"]
        == "not_found"
    )
    assert (
        client.get("/api/threads/999999/posts", headers=_bearer(an)).json()["error"]["code"]
        == "not_found"
    )
    assert (
        client.post("/api/threads/999999/posts", json={"body": "R"}, headers=_bearer(an)).json()[
            "error"
        ]["code"]
        == "not_found"
    )

    bad_payloads = [
        client.post(
            f"/api/lessons/{lesson.id}/threads",
            json={"title": "   ", "body": "ok"},
            headers=_bearer(an),
        ),
        client.post(
            f"/api/lessons/{lesson.id}/threads",
            json={"title": "ok", "body": "  \n\t "},
            headers=_bearer(an),
        ),
        client.post(
            f"/api/threads/{created['id']}/posts",
            json={"body": "   "},
            headers=_bearer(an),
        ),
    ]
    for res in bad_payloads:
        assert (res.status_code, res.json()["error"]["code"]) == (422, "validation_error")
