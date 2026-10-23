"""Danh mục và chi tiết khoá học (#18), chạy trên PostgreSQL thật."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.main import app
from app.models.courses import (
    Chapter,
    Course,
    CourseLevel,
    CourseStatus,
    Lesson,
    Material,
    MaterialKind,
)
from app.models.recommender import CourseTopic, Topic, TopicRole
from app.models.users import AccountStatus, Role, User
from tests.conftest import needs_db

pytestmark = needs_db


@pytest.fixture
def client(db_session, dev_auth) -> TestClient:
    # Xoá khoá học và chủ đề có sẵn trong database, kể cả dữ liệu seed, để kết quả chỉ phụ thuộc
    # vào test. Mọi thứ nằm trong giao dịch của test nên được hoàn lại khi test xong.
    db_session.execute(delete(Course))
    db_session.execute(delete(Topic))
    return TestClient(app)


def _user(session, name: str, role: Role = Role.LEARNER, **extra) -> User:
    user = User(
        email=f"{name}@courses.test", password_hash="x", full_name=name.title(), role=role, **extra
    )
    session.add(user)
    session.flush()
    return user


def _course(session, instructor: User, slug: str, **extra) -> Course:
    fields = {
        "title": slug.replace("-", " ").title(),
        "summary": "",
        "level": CourseLevel.BEGINNER,
        "status": CourseStatus.PUBLISHED,
        "published_at": datetime(2026, 10, 1, tzinfo=UTC),
        **extra,
    }
    course = Course(instructor_id=instructor.id, slug=slug, **fields)
    session.add(course)
    session.flush()
    return course


def _topic(session, slug: str) -> Topic:
    topic = Topic(slug=slug, name=slug.split(".")[-1].title())
    session.add(topic)
    session.flush()
    return topic


def _tag(session, course: Course, topic: Topic, role=TopicRole.TEACHES, weight: float = 1.0):
    session.add(CourseTopic(course_id=course.id, topic_id=topic.id, role=role, weight=weight))
    session.flush()


def _bearer(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer dev-{user.id}"}


# ---------- GET /api/topics ----------


def test_topics_are_public_and_ordered_by_id(client, db_session):
    first = _topic(db_session, "python.loops")
    second = _topic(db_session, "python.functions")

    response = client.get("/api/topics")

    assert response.status_code == 200
    assert response.json() == [
        {"id": first.id, "slug": "python.loops", "name": "Loops", "description": ""},
        {"id": second.id, "slug": "python.functions", "name": "Functions", "description": ""},
    ]


# ---------- GET /api/courses: ai được thấy khoá nào ----------


def test_catalogue_only_shows_published_courses(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    _course(db_session, teacher, "live-course")
    _course(db_session, teacher, "draft-course", status=CourseStatus.DRAFT, published_at=None)
    _course(db_session, teacher, "hidden-course", status=CourseStatus.UNPUBLISHED)

    # Cả khách lẫn chính giảng viên chủ khoá đều chỉ thấy khoá đã xuất bản ở danh mục.
    for headers in ({}, _bearer(teacher)):
        body = client.get("/api/courses", headers=headers).json()
        assert [c["slug"] for c in body["items"]] == ["live-course"]
        assert body["total"] == 1


def test_course_card_carries_instructor_name_and_weighted_topics(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "python-basics", summary="Start here")
    loops = _topic(db_session, "python.loops")
    syntax = _topic(db_session, "python.syntax")
    _tag(db_session, course, loops, TopicRole.TEACHES, 0.7)
    _tag(db_session, course, syntax, TopicRole.REQUIRES, 1.0)

    card = client.get("/api/courses").json()["items"][0]

    assert card["id"] == course.id
    assert card["instructor_id"] == teacher.id
    assert card["instructor_name"] == "Teacher"
    assert card["status"] == "published"
    assert card["published_at"].endswith("Z")
    # Xếp theo vai trò rồi theo topic_id: `requires` đứng trước `teaches`.
    assert card["topics"] == [
        {
            "topic_id": syntax.id,
            "slug": "python.syntax",
            "name": "Syntax",
            "role": "requires",
            "weight": 1.0,
        },
        {
            "topic_id": loops.id,
            "slug": "python.loops",
            "name": "Loops",
            "role": "teaches",
            "weight": 0.7,
        },
    ]


def test_course_without_topics_has_an_empty_list(client, db_session):
    _course(db_session, _user(db_session, "teacher", Role.INSTRUCTOR), "bare-course")

    assert client.get("/api/courses").json()["items"][0]["topics"] == []


# ---------- tìm kiếm, lọc ----------


def test_search_matches_title_or_summary_ignoring_case(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    _course(db_session, teacher, "py", title="Learn PYTHON fast")
    _course(db_session, teacher, "sql", title="Databases", summary="Includes a python taster")
    _course(db_session, teacher, "css", title="Style the web")

    found = client.get("/api/courses?q=python").json()

    assert sorted(c["slug"] for c in found["items"]) == ["py", "sql"]
    assert found["total"] == 2


def test_search_treats_percent_and_underscore_as_plain_text(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    _course(db_session, teacher, "plain", title="Plain course")
    _course(db_session, teacher, "pct", title="100% Python")

    assert [c["slug"] for c in client.get("/api/courses?q=%25").json()["items"]] == ["pct"]
    assert client.get("/api/courses?q=_").json()["items"] == []


def test_topic_filter_uses_taught_topics_only(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    loops = _topic(db_session, "python.loops")
    teaches = _course(db_session, teacher, "teaches-loops")
    requires = _course(db_session, teacher, "needs-loops")
    _course(db_session, teacher, "unrelated")
    _tag(db_session, teaches, loops, TopicRole.TEACHES)
    _tag(db_session, requires, loops, TopicRole.REQUIRES)

    body = client.get("/api/courses?topic=python.loops").json()

    assert [c["slug"] for c in body["items"]] == ["teaches-loops"]
    assert client.get("/api/courses?topic=no.such.topic").json()["total"] == 0


def test_level_filter_and_invalid_level(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    _course(db_session, teacher, "easy", level=CourseLevel.BEGINNER)
    _course(db_session, teacher, "hard", level=CourseLevel.ADVANCED)

    body = client.get("/api/courses?level=advanced").json()
    assert [c["slug"] for c in body["items"]] == ["hard"]

    bad = client.get("/api/courses?level=expert")
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "validation_error"


def test_filters_combine(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    loops = _topic(db_session, "python.loops")
    match = _course(db_session, teacher, "py-easy", title="Python easy")
    other_level = _course(
        db_session, teacher, "py-hard", title="Python hard", level=CourseLevel.ADVANCED
    )
    no_topic = _course(db_session, teacher, "js-easy", title="JavaScript easy")
    for course in (match, other_level):
        _tag(db_session, course, loops)
    assert no_topic.id

    body = client.get("/api/courses?q=python&topic=python.loops&level=beginner").json()

    assert [c["slug"] for c in body["items"]] == ["py-easy"]


# ---------- phân trang và sắp xếp ----------


def test_pagination_covers_every_course_exactly_once(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    for n in range(5):
        # Cùng published_at, nên thứ tự giữa các trang chỉ giữ được nhờ id ở cuối.
        _course(db_session, teacher, f"course-{n}")

    first = client.get("/api/courses?page_size=2").json()
    second = client.get("/api/courses?page_size=2&page=2").json()
    third = client.get("/api/courses?page_size=2&page=3").json()

    assert (first["total"], first["page"], first["page_size"]) == (5, 1, 2)
    assert [len(p["items"]) for p in (first, second, third)] == [2, 2, 1]
    ids = [c["id"] for page in (first, second, third) for c in page["items"]]
    assert len(set(ids)) == 5
    assert client.get("/api/courses?page_size=2&page=4").json()["items"] == []


def test_page_size_above_100_is_rejected(client):
    assert client.get("/api/courses?page_size=101").status_code == 422


def test_default_order_is_newest_published_first(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    _course(db_session, teacher, "old", published_at=datetime(2026, 9, 1, tzinfo=UTC))
    _course(db_session, teacher, "new", published_at=datetime(2026, 10, 20, tzinfo=UTC))
    _course(db_session, teacher, "middle", published_at=datetime(2026, 10, 1, tzinfo=UTC))

    default = client.get("/api/courses").json()["items"]
    by_title = client.get("/api/courses?sort=title").json()["items"]

    assert [c["slug"] for c in default] == ["new", "middle", "old"]
    assert [c["slug"] for c in by_title] == ["middle", "new", "old"]
    assert client.get("/api/courses?sort=slug").status_code == 422


# ---------- GET /api/courses/{course_id} ----------


def test_detail_has_ordered_syllabus_and_material_kinds(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "python-basics")
    # Chèn chương 2 trước chương 1 để chắc rằng thứ tự lấy theo position, không theo id.
    chapter2 = Chapter(course_id=course.id, position=2, title="Functions")
    chapter1 = Chapter(course_id=course.id, position=1, title="Basics")
    db_session.add_all([chapter2, chapter1])
    db_session.flush()
    lesson_b = Lesson(chapter_id=chapter1.id, position=2, title="Loops")
    lesson_a = Lesson(chapter_id=chapter1.id, position=1, title="Variables", summary="Names")
    lesson_c = Lesson(chapter_id=chapter2.id, position=1, title="def")
    db_session.add_all([lesson_b, lesson_a, lesson_c])
    db_session.flush()
    db_session.add_all(
        [
            Material(
                lesson_id=lesson_a.id,
                position=1,
                kind=MaterialKind.VIDEO,
                title="v",
                url="https://x/v",
            ),
            Material(
                lesson_id=lesson_a.id, position=2, kind=MaterialKind.TEXT, title="t", body="# hi"
            ),
            Material(
                lesson_id=lesson_a.id, position=3, kind=MaterialKind.TEXT, title="t2", body="more"
            ),
        ]
    )
    db_session.flush()

    body = client.get(f"/api/courses/{course.id}").json()

    assert body["slug"] == "python-basics"
    assert [c["title"] for c in body["chapters"]] == ["Basics", "Functions"]
    basics = body["chapters"][0]
    assert basics["course_id"] == course.id
    assert [lesson["title"] for lesson in basics["lessons"]] == ["Variables", "Loops"]
    variables = basics["lessons"][0]
    assert variables["summary"] == "Names"
    assert variables["chapter_id"] == chapter1.id
    # Mỗi loại học liệu chỉ kể một lần, và đề cương không mang theo nội dung học liệu.
    assert variables["material_kinds"] == ["text", "video"]
    assert basics["lessons"][1]["material_kinds"] == []
    assert "materials" not in variables


def test_detail_of_course_without_content_has_empty_lists(client, db_session):
    course = _course(db_session, _user(db_session, "teacher", Role.INSTRUCTOR), "empty")

    body = client.get(f"/api/courses/{course.id}").json()

    assert body["chapters"] == []
    assert body["prerequisite_courses"] == []
    assert body["topics"] == []


def test_detail_lists_published_courses_that_teach_a_required_topic(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    loops = _topic(db_session, "python.loops")
    syntax = _topic(db_session, "python.syntax")
    unrelated = _topic(db_session, "sql.joins")
    advanced = _course(db_session, teacher, "advanced", level=CourseLevel.ADVANCED)
    basics = _course(db_session, teacher, "basics")
    draft = _course(
        db_session, teacher, "draft-basics", status=CourseStatus.DRAFT, published_at=None
    )
    other = _course(db_session, teacher, "sql")
    _tag(db_session, advanced, loops, TopicRole.REQUIRES)
    _tag(db_session, advanced, syntax, TopicRole.REQUIRES)
    _tag(db_session, advanced, unrelated, TopicRole.TEACHES)
    _tag(db_session, basics, loops, TopicRole.TEACHES)
    _tag(db_session, basics, syntax, TopicRole.TEACHES)
    _tag(db_session, draft, loops, TopicRole.TEACHES)
    _tag(db_session, other, unrelated, TopicRole.TEACHES)

    body = client.get(f"/api/courses/{advanced.id}").json()

    # Khoá nháp không được gợi ý, khoá chỉ dạy chủ đề không liên quan cũng không, và mỗi khoá
    # chỉ xuất hiện một lần dù dạy cả hai chủ đề tiên quyết.
    assert body["prerequisite_courses"] == [
        {
            "id": basics.id,
            "slug": "basics",
            "title": "Basics",
            "level": "beginner",
            "topic_slugs": ["python.loops", "python.syntax"],
        }
    ]


def test_course_is_never_its_own_prerequisite(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    loops = _topic(db_session, "python.loops")
    course = _course(db_session, teacher, "self-loop")
    _tag(db_session, course, loops, TopicRole.REQUIRES)
    _tag(db_session, course, loops, TopicRole.TEACHES)

    assert client.get(f"/api/courses/{course.id}").json()["prerequisite_courses"] == []


@pytest.mark.parametrize("state", [CourseStatus.DRAFT, CourseStatus.UNPUBLISHED])
def test_unpublished_course_is_visible_only_to_its_owner_and_admins(client, db_session, state):
    owner = _user(db_session, "owner", Role.INSTRUCTOR)
    rival = _user(db_session, "rival", Role.INSTRUCTOR)
    admin = _user(db_session, "admin", Role.ADMIN)
    learner = _user(db_session, "learner")
    course = _course(db_session, owner, "secret", status=state, published_at=None)
    url = f"/api/courses/{course.id}"

    for outsider in ({}, _bearer(learner), _bearer(rival)):
        response = client.get(url, headers=outsider)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"
    for insider in (owner, admin):
        response = client.get(url, headers=_bearer(insider))
        assert response.status_code == 200
        assert response.json()["status"] == state.value


def test_missing_course_has_the_same_answer_as_a_hidden_one(client, db_session):
    hidden = _course(
        db_session,
        _user(db_session, "owner", Role.INSTRUCTOR),
        "secret",
        status=CourseStatus.DRAFT,
        published_at=None,
    )

    missing = client.get("/api/courses/999999999")
    secret = client.get(f"/api/courses/{hidden.id}")

    assert missing.status_code == secret.status_code == 404
    assert missing.json() == secret.json()


def test_a_published_course_is_open_to_everyone_without_a_token(client, db_session):
    course = _course(db_session, _user(db_session, "teacher", Role.INSTRUCTOR), "open")

    assert client.get(f"/api/courses/{course.id}").status_code == 200


def test_a_bad_token_on_a_public_route_is_refused_not_ignored(client, db_session):
    course = _course(db_session, _user(db_session, "teacher", Role.INSTRUCTOR), "open")

    response = client.get(f"/api/courses/{course.id}", headers={"Authorization": "Bearer nonsense"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_a_suspended_account_is_refused_even_on_a_public_route(client, db_session):
    course = _course(db_session, _user(db_session, "teacher", Role.INSTRUCTOR), "open")
    banned = _user(db_session, "banned", status=AccountStatus.SUSPENDED)

    response = client.get(f"/api/courses/{course.id}", headers=_bearer(banned))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "account_suspended"


def test_course_id_must_be_an_integer(client):
    response = client.get("/api/courses/abc")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
