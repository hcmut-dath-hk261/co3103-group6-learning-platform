"""Danh mục và chi tiết khoá học (#18), chạy trên PostgreSQL thật."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.main import app
from app.models.courses import (
    Chapter,
    Course,
    CourseLevel,
    CourseStatus,
    Enrolment,
    EnrolmentStatus,
    Lesson,
    LessonProgress,
    Material,
    MaterialKind,
)
from app.models.recommender import (
    Algorithm,
    CourseTopic,
    Recommendation,
    RecommendationContext,
    Topic,
    TopicRole,
)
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


def _chapter(session, course: Course, position: int = 1, title: str = "Chapter 1") -> Chapter:
    chapter = Chapter(course_id=course.id, position=position, title=title)
    session.add(chapter)
    session.flush()
    return chapter


def _lesson(
    session, chapter: Chapter, position: int = 1, title: str = "Lesson 1", summary: str = ""
) -> Lesson:
    lesson = Lesson(chapter_id=chapter.id, position=position, title=title, summary=summary)
    session.add(lesson)
    session.flush()
    return lesson


def _material(
    session,
    lesson: Lesson,
    position: int = 1,
    kind: MaterialKind = MaterialKind.TEXT,
    title: str = "Material 1",
    body: str | None = "# Content",
    url: str | None = None,
) -> Material:
    material = Material(
        lesson_id=lesson.id,
        position=position,
        kind=kind,
        title=title,
        body=body,
        url=url,
    )
    session.add(material)
    session.flush()
    return material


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


# ---------- Enrolment, lesson player and progress (#37) ----------


def test_enrol_in_published_course_success(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "fastapi-101")
    ch = _chapter(db_session, course, 1)
    l1 = _lesson(db_session, ch, 1, "Intro")
    _lesson(db_session, ch, 2, "Routing")
    student = _user(db_session, "student", Role.LEARNER)

    response = client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))

    assert response.status_code == 200
    data = response.json()
    assert data["course_id"] == course.id
    assert data["user_id"] == student.id
    assert data["status"] == "active"
    assert data["last_lesson_id"] == l1.id
    assert data["completed_lesson_ids"] == []
    assert data["total_lessons"] == 2
    assert data["course"]["slug"] == "fastapi-101"


def test_enrol_in_empty_course_has_null_last_lesson_id(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "empty-course")
    student = _user(db_session, "student", Role.LEARNER)

    response = client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))

    assert response.status_code == 200
    data = response.json()
    assert data["last_lesson_id"] is None
    assert data["total_lessons"] == 0


def test_enrol_twice_returns_409_already_enrolled(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "git-basics")
    student = _user(db_session, "student", Role.LEARNER)

    first = client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))
    assert first.status_code == 200

    second = client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "already_enrolled"


def test_enrol_in_draft_or_missing_course_returns_404(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    draft = _course(
        db_session, teacher, "draft-course", status=CourseStatus.DRAFT, published_at=None
    )
    student = _user(db_session, "student", Role.LEARNER)

    missing = client.post("/api/courses/999999/enrol", headers=_bearer(student))
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"

    draft_resp = client.post(f"/api/courses/{draft.id}/enrol", headers=_bearer(student))
    assert draft_resp.status_code == 404
    assert draft_resp.json()["error"]["code"] == "not_found"


def test_get_course_enrolment(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "react-fundamentals")
    student = _user(db_session, "student", Role.LEARNER)

    # Khi chưa ghi danh
    unauthorized = client.get(f"/api/courses/{course.id}/enrolment", headers=_bearer(student))
    assert unauthorized.status_code == 409
    assert unauthorized.json()["error"]["code"] == "not_enrolled"

    # Sau khi ghi danh
    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))
    enrolled = client.get(f"/api/courses/{course.id}/enrolment", headers=_bearer(student))
    assert enrolled.status_code == 200
    assert enrolled.json()["status"] == "active"


def test_leave_course_and_re_enrol_preserves_progress(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "advanced-sql")
    ch = _chapter(db_session, course, 1)
    l1 = _lesson(db_session, ch, 1, "Joins")
    l2 = _lesson(db_session, ch, 2, "Window Functions")
    student = _user(db_session, "student", Role.LEARNER)

    # 1. Ghi danh và hoàn thành bài 1
    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))
    client.post(f"/api/lessons/{l1.id}/complete", headers=_bearer(student))

    # Cập nhật vị trí học tiếp sang bài 2
    client.patch(
        f"/api/courses/{course.id}/enrolment",
        json={"last_lesson_id": l2.id},
        headers=_bearer(student),
    )

    # 2. Rời khoá học
    leave_resp = client.post(f"/api/courses/{course.id}/leave", headers=_bearer(student))
    assert leave_resp.status_code == 200
    assert leave_resp.json()["status"] == "left"

    # Lúc này kiểm tra get enrolment trả về not_enrolled
    check_left = client.get(f"/api/courses/{course.id}/enrolment", headers=_bearer(student))
    assert check_left.status_code == 409
    assert check_left.json()["error"]["code"] == "not_enrolled"

    # Rời khoá tiếp lần 2 trả về not_enrolled
    leave_again = client.post(f"/api/courses/{course.id}/leave", headers=_bearer(student))
    assert leave_again.status_code == 409
    assert leave_again.json()["error"]["code"] == "not_enrolled"

    # 3. Ghi danh lại: trạng thái trở lại active, vẫn giữ tiến độ bài 1 và resume position bài 2
    re_enrol = client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))
    assert re_enrol.status_code == 200
    data = re_enrol.json()
    assert data["status"] == "active"
    assert data["completed_lesson_ids"] == [l1.id]
    assert data["last_lesson_id"] == l2.id


def test_cannot_leave_completed_course(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "mini-course")
    ch = _chapter(db_session, course, 1)
    l1 = _lesson(db_session, ch, 1, "Only Lesson")
    student = _user(db_session, "student", Role.LEARNER)

    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))
    complete_resp = client.post(f"/api/lessons/{l1.id}/complete", headers=_bearer(student))
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "completed"

    leave_resp = client.post(f"/api/courses/{course.id}/leave", headers=_bearer(student))
    assert leave_resp.status_code == 409
    assert leave_resp.json()["error"]["code"] == "course_already_completed"


def test_update_resume_position(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "python-core")
    other_course = _course(db_session, teacher, "python-adv")
    ch1 = _chapter(db_session, course, 1)
    ch2 = _chapter(db_session, other_course, 1)
    l1 = _lesson(db_session, ch1, 1, "Vars")
    l2 = _lesson(db_session, ch1, 2, "Loops")
    foreign_lesson = _lesson(db_session, ch2, 1, "Metaclasses")
    student = _user(db_session, "student", Role.LEARNER)

    # Chưa ghi danh thì bị 409
    resp = client.patch(
        f"/api/courses/{course.id}/enrolment",
        json={"last_lesson_id": l1.id},
        headers=_bearer(student),
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "not_enrolled"

    # Đã ghi danh
    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))

    # Cập nhật bài học của khoá khác trả về 422 lesson_not_in_course
    bad_lesson = client.patch(
        f"/api/courses/{course.id}/enrolment",
        json={"last_lesson_id": foreign_lesson.id},
        headers=_bearer(student),
    )
    assert bad_lesson.status_code == 422
    assert bad_lesson.json()["error"]["code"] == "lesson_not_in_course"

    # Cập nhật hợp lệ sang bài 2
    success = client.patch(
        f"/api/courses/{course.id}/enrolment",
        json={"last_lesson_id": l2.id},
        headers=_bearer(student),
    )
    assert success.status_code == 200
    assert success.json()["last_lesson_id"] == l2.id


def test_list_my_enrolments(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    c1 = _course(db_session, teacher, "c-1")
    c2 = _course(db_session, teacher, "c-2")
    c3 = _course(db_session, teacher, "c-3")
    student = _user(db_session, "student", Role.LEARNER)

    # Ghi danh 3 khoá
    client.post(f"/api/courses/{c1.id}/enrol", headers=_bearer(student))
    client.post(f"/api/courses/{c2.id}/enrol", headers=_bearer(student))
    client.post(f"/api/courses/{c3.id}/enrol", headers=_bearer(student))

    # Rời khoá 2
    client.post(f"/api/courses/{c2.id}/leave", headers=_bearer(student))

    # Danh sách tất cả enrolments
    all_resp = client.get("/api/me/enrolments", headers=_bearer(student))
    assert all_resp.status_code == 200
    assert all_resp.json()["total"] == 3

    # Lọc theo status active
    active_resp = client.get("/api/me/enrolments?status=active", headers=_bearer(student))
    assert active_resp.status_code == 200
    assert active_resp.json()["total"] == 2
    assert {item["course_id"] for item in active_resp.json()["items"]} == {c1.id, c3.id}

    # Lọc theo status left
    left_resp = client.get("/api/me/enrolments?status=left", headers=_bearer(student))
    assert left_resp.status_code == 200
    assert left_resp.json()["total"] == 1
    assert left_resp.json()["items"][0]["course_id"] == c2.id


def test_read_lesson_enrolled_learner(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "algo-basics")
    ch = _chapter(db_session, course, 1)
    l1 = _lesson(db_session, ch, 1, "Sorting", "Bubble & Quick sort")
    l2 = _lesson(db_session, ch, 2, "Searching", "Binary search")
    m1 = _material(db_session, l1, 1, MaterialKind.TEXT, "Overview", "# Text overview")
    m2 = _material(db_session, l1, 2, MaterialKind.VIDEO, "Demo", None, "https://video.test/demo")
    student = _user(db_session, "student", Role.LEARNER)

    # Chưa ghi danh không được đọc bài học
    unauth = client.get(f"/api/lessons/{l1.id}", headers=_bearer(student))
    assert unauth.status_code == 409
    assert unauth.json()["error"]["code"] == "not_enrolled"

    # Ghi danh rồi đọc
    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))
    resp = client.get(f"/api/lessons/{l1.id}", headers=_bearer(student))
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == l1.id
    assert data["course_id"] == course.id
    assert data["prev_lesson_id"] is None
    assert data["next_lesson_id"] == l2.id
    assert len(data["materials"]) == 2
    assert data["materials"][0]["id"] == m1.id
    assert data["materials"][0]["kind"] == "text"
    assert data["materials"][1]["id"] == m2.id
    assert data["materials"][1]["kind"] == "video"

    # Đọc bài 2: prev_lesson_id là bài 1, next_lesson_id là None
    resp2 = client.get(f"/api/lessons/{l2.id}", headers=_bearer(student))
    assert resp2.status_code == 200
    assert resp2.json()["prev_lesson_id"] == l1.id
    assert resp2.json()["next_lesson_id"] is None


def test_instructor_and_admin_can_preview_lesson_without_enrolment(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    admin = _user(db_session, "admin", Role.ADMIN)
    draft = _course(db_session, teacher, "draft-sec", status=CourseStatus.DRAFT, published_at=None)
    ch = _chapter(db_session, draft, 1)
    l1 = _lesson(db_session, ch, 1, "Draft Lesson")

    # Chủ khoá xem trước được
    resp_owner = client.get(f"/api/lessons/{l1.id}", headers=_bearer(teacher))
    assert resp_owner.status_code == 200
    assert resp_owner.json()["id"] == l1.id

    # Admin xem trước được
    resp_admin = client.get(f"/api/lessons/{l1.id}", headers=_bearer(admin))
    assert resp_admin.status_code == 200
    assert resp_admin.json()["id"] == l1.id

    # Giảng viên khác không xem được
    other_teacher = _user(db_session, "other", Role.INSTRUCTOR)
    resp_other = client.get(f"/api/lessons/{l1.id}", headers=_bearer(other_teacher))
    assert resp_other.status_code == 404


def test_complete_lesson_and_finish_course(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "finishable-course")
    ch1 = _chapter(db_session, course, 1)
    l1 = _lesson(db_session, ch1, 1, "Lesson 1")
    ch2 = _chapter(db_session, course, 2)
    l2 = _lesson(db_session, ch2, 1, "Lesson 2")
    student = _user(db_session, "student", Role.LEARNER)

    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))

    # Hoàn thành bài 1: chưa hoàn thành toàn khoá
    c1 = client.post(f"/api/lessons/{l1.id}/complete", headers=_bearer(student))
    assert c1.status_code == 200
    data1 = c1.json()
    assert data1["status"] == "active"
    assert data1["completed_at"] is None
    assert data1["completed_lesson_ids"] == [l1.id]

    # Gọi lại hoàn thành bài 1 (idempotent): không bị trùng lặp
    c1_again = client.post(f"/api/lessons/{l1.id}/complete", headers=_bearer(student))
    assert c1_again.status_code == 200
    assert c1_again.json()["completed_lesson_ids"] == [l1.id]

    # Hoàn thành bài 2 (bài cuối cùng): status chuyển sang completed, có completed_at
    c2 = client.post(f"/api/lessons/{l2.id}/complete", headers=_bearer(student))
    assert c2.status_code == 200
    data2 = c2.json()
    assert data2["status"] == "completed"
    assert data2["completed_at"] is not None
    assert sorted(data2["completed_lesson_ids"]) == [l1.id, l2.id]


def test_enrol_and_progress_writes_are_committed(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "commit-check")
    ch = _chapter(db_session, course, 1)
    l1 = _lesson(db_session, ch, 1, "Lesson 1")
    l2 = _lesson(db_session, ch, 2, "Lesson 2")
    student = _user(db_session, "student", Role.LEARNER)
    db_session.commit()

    # 1. POST /enrol phải commit
    enrol_resp = client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))
    assert enrol_resp.status_code == 200
    enrolment_id = enrol_resp.json()["id"]
    db_session.rollback()

    enrolment = db_session.get(Enrolment, enrolment_id)
    assert enrolment is not None
    assert enrolment.status == EnrolmentStatus.ACTIVE

    # 2. PATCH /enrolment phải commit
    patch_resp = client.patch(
        f"/api/courses/{course.id}/enrolment",
        json={"last_lesson_id": l2.id},
        headers=_bearer(student),
    )
    assert patch_resp.status_code == 200
    db_session.rollback()

    db_session.expire_all()
    assert db_session.get(Enrolment, enrolment_id).last_lesson_id == l2.id

    # 3. POST /lessons/{id}/complete phải commit
    complete_resp = client.post(f"/api/lessons/{l1.id}/complete", headers=_bearer(student))
    assert complete_resp.status_code == 200
    db_session.rollback()

    assert db_session.get(LessonProgress, (enrolment_id, l1.id)) is not None

    # 4. POST /leave phải commit
    leave_resp = client.post(f"/api/courses/{course.id}/leave", headers=_bearer(student))
    assert leave_resp.status_code == 200
    db_session.rollback()

    db_session.expire_all()
    assert db_session.get(Enrolment, enrolment_id).status == EnrolmentStatus.LEFT


def test_enrol_marks_latest_recommendation_enrolled_at(client, db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "recommended-course")
    topic = _topic(db_session, "python.loops")
    student = _user(db_session, "student", Role.LEARNER)

    older = Recommendation(
        user_id=student.id,
        course_id=course.id,
        algorithm=Algorithm.PERSONALIZED,
        context=RecommendationContext.DASHBOARD,
        rank=1,
        score=Decimal("0.80000"),
        reason="Older recommendation",
        reason_topic_id=topic.id,
    )
    db_session.add(older)
    db_session.flush()

    newer = Recommendation(
        user_id=student.id,
        course_id=course.id,
        algorithm=Algorithm.PERSONALIZED,
        context=RecommendationContext.DASHBOARD,
        rank=1,
        score=Decimal("0.90000"),
        reason="Newer recommendation",
        reason_topic_id=topic.id,
    )
    db_session.add(newer)
    db_session.commit()

    resp = client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))
    assert resp.status_code == 200
    db_session.rollback()

    db_session.expire_all()
    assert db_session.get(Recommendation, newer.id).enrolled_at is not None
    assert db_session.get(Recommendation, older.id).enrolled_at is None
