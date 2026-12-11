"""Danh mục và chi tiết khoá học (#18), chạy trên PostgreSQL thật."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.main import app
from app.models.admin import AuditLog
from app.models.assessment import Assessment, AssessmentKind, Attempt, AttemptStatus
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


# ---------- Authoring and administration (#38) ----------


def test_list_my_courses_filters_and_forbids_learner(client, db_session):
    t1 = _user(db_session, "teacher1", Role.INSTRUCTOR)
    t2 = _user(db_session, "teacher2", Role.INSTRUCTOR)
    learner = _user(db_session, "learner", Role.LEARNER)

    c_draft = _course(
        db_session,
        t1,
        "py-draft",
        title="Python Draft",
        level=CourseLevel.BEGINNER,
        status=CourseStatus.DRAFT,
        published_at=None,
    )
    c_live = _course(
        db_session,
        t1,
        "py-live",
        title="Python Advanced",
        level=CourseLevel.ADVANCED,
        status=CourseStatus.PUBLISHED,
    )
    _course(db_session, t2, "other-teacher-course")

    # Học viên không được gọi /api/me/courses
    forbidden = client.get("/api/me/courses", headers=_bearer(learner))
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "forbidden_role"

    # Học viên đang học được đếm, người đã rời khoá thì không
    now = datetime(2026, 11, 1, tzinfo=UTC)
    db_session.add_all(
        [
            Enrolment(
                user_id=learner.id,
                course_id=c_live.id,
                status=EnrolmentStatus.ACTIVE,
                enrolled_at=now,
            ),
            Enrolment(
                user_id=t2.id, course_id=c_live.id, status=EnrolmentStatus.LEFT, enrolled_at=now
            ),
        ]
    )
    db_session.commit()

    # Giảng viên chỉ thấy khoá của chính mình (cả draft lẫn published)
    all_mine = client.get("/api/me/courses", headers=_bearer(t1))
    assert all_mine.status_code == 200
    assert {item["id"] for item in all_mine.json()["items"]} == {c_draft.id, c_live.id}
    counts = {item["id"]: item["learner_count"] for item in all_mine.json()["items"]}
    assert counts == {c_draft.id: 0, c_live.id: 1}

    # Lọc theo status và level và q
    drafts = client.get("/api/me/courses?status=draft", headers=_bearer(t1))
    assert [item["id"] for item in drafts.json()["items"]] == [c_draft.id]

    adv = client.get("/api/me/courses?level=advanced&q=Advanced", headers=_bearer(t1))
    assert [item["id"] for item in adv.json()["items"]] == [c_live.id]


def test_create_and_update_course_and_owner_permissions(client, db_session):
    owner = _user(db_session, "owner", Role.INSTRUCTOR)
    other = _user(db_session, "other", Role.INSTRUCTOR)
    learner = _user(db_session, "learner", Role.LEARNER)
    t_loops = _topic(db_session, "python.loops")
    t_vars = _topic(db_session, "python.vars")
    db_session.commit()

    # 1. Tạo khoá học mới ở trạng thái draft
    created = client.post(
        "/api/courses",
        json={
            "slug": "new-python-course",
            "title": "  New Python Course  ",
            "summary": "Learn Python",
            "level": "beginner",
            "topics": [
                {"topic_id": t_loops.id, "role": "teaches", "weight": 0.8},
                {"topic_id": t_vars.id, "role": "requires", "weight": 1.0},
            ],
        },
        headers=_bearer(owner),
    )
    assert created.status_code == 201
    data = created.json()
    course_id = data["id"]
    assert data["title"] == "New Python Course"
    assert data["status"] == "draft"
    assert data["instructor_id"] == owner.id
    assert len(data["topics"]) == 2
    db_session.rollback()

    # Học viên không thấy khoá đang ở trạng thái nháp
    learner_view = client.get(f"/api/courses/{course_id}", headers=_bearer(learner))
    assert learner_view.status_code == 404
    catalogue = client.get("/api/courses")
    assert course_id not in {c["id"] for c in catalogue.json()["items"]}

    # 2. Trùng slug trả về 409 slug_taken
    dup = client.post(
        "/api/courses",
        json={"slug": "new-python-course", "title": "Another", "level": "beginner"},
        headers=_bearer(owner),
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "slug_taken"

    # 3. Topic không tồn tại trả về 422 unknown_topic
    bad_topic = client.post(
        "/api/courses",
        json={
            "slug": "another-slug",
            "title": "Another",
            "level": "beginner",
            "topics": [{"topic_id": 999999, "role": "teaches", "weight": 1.0}],
        },
        headers=_bearer(owner),
    )
    assert bad_topic.status_code == 422
    assert bad_topic.json()["error"]["code"] == "unknown_topic"

    # 4. Giảng viên khác sửa khoá này thì nhận 403 not_course_owner
    forbidden = client.patch(
        f"/api/courses/{course_id}",
        json={"title": "Hacked Title"},
        headers=_bearer(other),
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "not_course_owner"

    # 5. Chủ khoá sửa thành công và thay thế danh sách topics
    updated = client.patch(
        f"/api/courses/{course_id}",
        json={
            "title": "Updated Python Course",
            "level": "intermediate",
            "topics": [{"topic_id": t_loops.id, "role": "teaches", "weight": 1.0}],
        },
        headers=_bearer(owner),
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated Python Course"
    assert updated.json()["level"] == "intermediate"
    assert len(updated.json()["topics"]) == 1
    db_session.rollback()

    db_session.expire_all()
    assert db_session.get(Course, course_id).title == "Updated Python Course"


def test_reassign_course_instructor_and_audit_log(client, db_session):
    owner = _user(db_session, "owner", Role.INSTRUCTOR)
    new_inst = _user(db_session, "new-inst", Role.INSTRUCTOR)
    suspended_inst = _user(
        db_session, "suspended-inst", Role.INSTRUCTOR, status=AccountStatus.SUSPENDED
    )
    learner = _user(db_session, "learner", Role.LEARNER)
    admin = _user(db_session, "admin", Role.ADMIN)
    course = _course(db_session, owner, "reassign-me")
    db_session.commit()

    # Giảng viên không được đổi instructor_id (403 forbidden_role)
    inst_try = client.patch(
        f"/api/courses/{course.id}",
        json={"instructor_id": new_inst.id},
        headers=_bearer(owner),
    )
    assert inst_try.status_code == 403
    assert inst_try.json()["error"]["code"] == "forbidden_role"

    # Admin đổi sang học viên hoặc giảng viên bị khoá -> 422 not_an_instructor
    for bad_target in (learner.id, suspended_inst.id, 999999):
        bad_resp = client.patch(
            f"/api/courses/{course.id}",
            json={"instructor_id": bad_target},
            headers=_bearer(admin),
        )
        assert bad_resp.status_code == 422
        assert bad_resp.json()["error"]["code"] == "not_an_instructor"

    # Admin đổi sang giảng viên đang hoạt động -> 200 và ghi audit_logs
    ok_resp = client.patch(
        f"/api/courses/{course.id}",
        json={"instructor_id": new_inst.id},
        headers=_bearer(admin),
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["instructor_id"] == new_inst.id
    db_session.rollback()

    log = db_session.scalar(
        select(AuditLog).where(
            AuditLog.target_type == "course",
            AuditLog.target_id == course.id,
            AuditLog.action == "course.reassign",
        )
    )
    assert log is not None
    assert log.actor_id == admin.id
    assert log.details == {"from": owner.id, "to": new_inst.id}


def test_publish_and_unpublish_course_rules(client, db_session):
    owner = _user(db_session, "owner", Role.INSTRUCTOR)
    admin = _user(db_session, "admin", Role.ADMIN)
    course = _course(db_session, owner, "pub-flow", status=CourseStatus.DRAFT, published_at=None)
    db_session.commit()

    # 1. Khoá rỗng không xuất bản được -> 409 empty_course
    empty_pub = client.post(f"/api/courses/{course.id}/publish", headers=_bearer(owner))
    assert empty_pub.status_code == 409
    assert empty_pub.json()["error"]["code"] == "empty_course"

    # Khoá có chương và bài nhưng chưa có học liệu vẫn là 409 empty_course
    ch = _chapter(db_session, course, 1, "Chapter 1")
    lesson = _lesson(db_session, ch, 1, "Lesson 1")
    db_session.commit()

    still_empty = client.post(f"/api/courses/{course.id}/publish", headers=_bearer(owner))
    assert still_empty.status_code == 409
    assert still_empty.json()["error"]["code"] == "empty_course"

    # Khoá đang draft gọi unpublish -> 409 not_published
    unpub_draft = client.post(f"/api/courses/{course.id}/unpublish", headers=_bearer(owner))
    assert unpub_draft.status_code == 409
    assert unpub_draft.json()["error"]["code"] == "not_published"

    # 2. Thêm học liệu rồi xuất bản -> 200 published
    _material(db_session, lesson, 1, MaterialKind.TEXT, "Doc", "# Hello")
    db_session.commit()

    pub_ok = client.post(f"/api/courses/{course.id}/publish", headers=_bearer(owner))
    assert pub_ok.status_code == 200
    assert pub_ok.json()["status"] == "published"
    first_published_at = pub_ok.json()["published_at"]
    assert first_published_at is not None
    db_session.rollback()

    # Xuất bản lần hai -> 409 already_published
    pub_again = client.post(f"/api/courses/{course.id}/publish", headers=_bearer(owner))
    assert pub_again.status_code == 409
    assert pub_again.json()["error"]["code"] == "already_published"

    # 3. Admin unpublish -> 200 unpublished và ghi audit_logs course.unpublish
    unpub_ok = client.post(f"/api/courses/{course.id}/unpublish", headers=_bearer(admin))
    assert unpub_ok.status_code == 200
    assert unpub_ok.json()["status"] == "unpublished"
    assert unpub_ok.json()["published_at"] == first_published_at
    db_session.rollback()

    log = db_session.scalar(
        select(AuditLog).where(
            AuditLog.target_type == "course",
            AuditLog.target_id == course.id,
            AuditLog.action == "course.unpublish",
        )
    )
    assert log is not None
    assert log.actor_id == admin.id
    assert log.details == {}


def test_crud_chapters_lessons_materials_and_enrolment_deletion_guard(client, db_session):
    owner = _user(db_session, "owner", Role.INSTRUCTOR)
    other = _user(db_session, "other", Role.INSTRUCTOR)
    student = _user(db_session, "student", Role.LEARNER)
    course = _course(
        db_session, owner, "authoring-crud", status=CourseStatus.DRAFT, published_at=None
    )
    db_session.commit()

    # 1. Tạo chương
    ch1_resp = client.post(
        f"/api/courses/{course.id}/chapters",
        json={"position": 1, "title": "  Chapter 1  "},
        headers=_bearer(owner),
    )
    assert ch1_resp.status_code == 201
    ch1_id = ch1_resp.json()["id"]
    assert ch1_resp.json()["title"] == "Chapter 1"

    # Trùng position chương -> 409 position_taken
    dup_ch = client.post(
        f"/api/courses/{course.id}/chapters",
        json={"position": 1, "title": "Dup"},
        headers=_bearer(owner),
    )
    assert dup_ch.status_code == 409
    assert dup_ch.json()["error"]["code"] == "position_taken"

    # Giảng viên khác không được thêm chương -> 403 not_course_owner
    other_ch = client.post(
        f"/api/courses/{course.id}/chapters",
        json={"position": 2, "title": "Other"},
        headers=_bearer(other),
    )
    assert other_ch.status_code == 403
    assert other_ch.json()["error"]["code"] == "not_course_owner"

    # Sửa chương
    patch_ch = client.patch(
        f"/api/chapters/{ch1_id}",
        json={"position": 2, "title": "Chapter One Updated"},
        headers=_bearer(owner),
    )
    assert patch_ch.status_code == 200
    assert patch_ch.json()["position"] == 2
    assert patch_ch.json()["title"] == "Chapter One Updated"

    # 2. Tạo bài học
    l1_resp = client.post(
        f"/api/chapters/{ch1_id}/lessons",
        json={"position": 1, "title": "Lesson 1", "summary": "Intro"},
        headers=_bearer(owner),
    )
    assert l1_resp.status_code == 201
    l1_id = l1_resp.json()["id"]

    l2_resp = client.post(
        f"/api/chapters/{ch1_id}/lessons",
        json={"position": 2, "title": "Lesson 2", "summary": "Next"},
        headers=_bearer(owner),
    )
    assert l2_resp.status_code == 201
    l2_id = l2_resp.json()["id"]
    assert l2_resp.json()["prev_lesson_id"] == l1_id

    # Trùng position bài học -> 409 position_taken
    dup_lesson = client.patch(
        f"/api/lessons/{l2_id}",
        json={"position": 1},
        headers=_bearer(owner),
    )
    assert dup_lesson.status_code == 409
    assert dup_lesson.json()["error"]["code"] == "position_taken"

    # 3. Tạo học liệu chữ và video + kiểm tra 422 invalid_material_content
    bad_text = client.post(
        f"/api/lessons/{l1_id}/materials",
        json={"position": 1, "kind": "text", "title": "Bad Text", "body": "   "},
        headers=_bearer(owner),
    )
    assert bad_text.status_code == 422
    assert bad_text.json()["error"]["code"] == "invalid_material_content"

    bad_video = client.post(
        f"/api/lessons/{l1_id}/materials",
        json={
            "position": 1,
            "kind": "video",
            "title": "Bad Video",
            "body": "should not have body",
            "url": "https://video.example/1",
        },
        headers=_bearer(owner),
    )
    assert bad_video.status_code == 422
    assert bad_video.json()["error"]["code"] == "invalid_material_content"

    m1_resp = client.post(
        f"/api/lessons/{l1_id}/materials",
        json={"position": 1, "kind": "text", "title": "Reading", "body": "# Hello World"},
        headers=_bearer(owner),
    )
    assert m1_resp.status_code == 201
    m1_id = m1_resp.json()["id"]

    m2_resp = client.post(
        f"/api/lessons/{l1_id}/materials",
        json={
            "position": 2,
            "kind": "video",
            "title": "Lecture Video",
            "url": "https://video.example/lecture",
        },
        headers=_bearer(owner),
    )
    assert m2_resp.status_code == 201
    m2_id = m2_resp.json()["id"]

    # Sửa học liệu chuyển từ video sang text
    m2_updated = client.patch(
        f"/api/materials/{m2_id}",
        json={"kind": "text", "body": "Converted to notes", "url": None},
        headers=_bearer(owner),
    )
    assert m2_updated.status_code == 200
    assert m2_updated.json()["kind"] == "text"
    assert m2_updated.json()["url"] is None

    # 4. Khi chưa có người học ghi danh: xoá học liệu, bài học hoạt động bình thường (204)
    del_m2 = client.delete(f"/api/materials/{m2_id}", headers=_bearer(owner))
    assert del_m2.status_code == 204
    del_l2 = client.delete(f"/api/lessons/{l2_id}", headers=_bearer(owner))
    assert del_l2.status_code == 204
    db_session.rollback()

    # 5. Xuất bản khoá học và cho học viên ghi danh -> cấm xoá chương, bài, học liệu
    assert (
        client.post(f"/api/courses/{course.id}/publish", headers=_bearer(owner)).status_code == 200
    )
    assert (
        client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student)).status_code == 200
    )

    for url in (
        f"/api/materials/{m1_id}",
        f"/api/lessons/{l1_id}",
        f"/api/chapters/{ch1_id}",
    ):
        resp = client.delete(url, headers=_bearer(owner))
        assert resp.status_code == 409
        assert resp.json()["error"]["code"] == "course_has_enrolments"


# ---------- Enrolment and progress edge cases (#61) ----------


def test_completing_lessons_out_of_order_and_preserving_completed_at(client, db_session):
    owner = _user(db_session, "owner", Role.INSTRUCTOR)
    student = _user(db_session, "student", Role.LEARNER)
    course = _course(db_session, owner, "out-of-order")
    ch = _chapter(db_session, course, 1)
    l1 = _lesson(db_session, ch, 1, "Lesson 1")
    l2 = _lesson(db_session, ch, 2, "Lesson 2")
    db_session.commit()

    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(student))

    # Học viên hoàn thành bài 2 trước bài 1: khoá vẫn active
    step1 = client.post(f"/api/lessons/{l2.id}/complete", headers=_bearer(student))
    assert step1.status_code == 200
    assert step1.json()["status"] == "active"
    assert step1.json()["completed_lesson_ids"] == [l2.id]

    # Hoàn thành nốt bài 1: khoá chuyển sang completed
    step2 = client.post(f"/api/lessons/{l1.id}/complete", headers=_bearer(student))
    assert step2.status_code == 200
    assert step2.json()["status"] == "completed"
    first_completed_at = step2.json()["completed_at"]
    assert first_completed_at is not None

    # Gọi lại complete trên bài đã học không làm đổi completed_at
    again = client.post(f"/api/lessons/{l1.id}/complete", headers=_bearer(student))
    assert again.status_code == 200
    assert again.json()["completed_at"] == first_completed_at


def test_adding_lesson_after_enrolment_keeps_completed_and_updates_active(client, db_session):
    owner = _user(db_session, "owner", Role.INSTRUCTOR)
    finisher = _user(db_session, "finisher", Role.LEARNER)
    ongoing = _user(db_session, "ongoing", Role.LEARNER)
    course = _course(db_session, owner, "evolving-course")
    ch = _chapter(db_session, course, 1)
    l1 = _lesson(db_session, ch, 1, "Lesson 1")
    _material(db_session, l1, 1)
    db_session.commit()

    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(finisher))
    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(ongoing))

    done = client.post(f"/api/lessons/{l1.id}/complete", headers=_bearer(finisher))
    assert done.json()["status"] == "completed"
    completed_at = done.json()["completed_at"]

    # Giảng viên thêm bài 2 sau khi đã có người ghi danh và hoàn thành
    l2_resp = client.post(
        f"/api/chapters/{ch.id}/lessons",
        json={"position": 2, "title": "Lesson 2", "summary": "New"},
        headers=_bearer(owner),
    )
    assert l2_resp.status_code == 201
    l2_id = l2_resp.json()["id"]

    # Học viên đã completed vẫn giữ nguyên status completed và completed_at,
    # nhưng thấy total_lessons = 2
    finisher_enrol = client.get(
        f"/api/courses/{course.id}/enrolment", headers=_bearer(finisher)
    ).json()
    assert finisher_enrol["status"] == "completed"
    assert finisher_enrol["completed_at"] == completed_at
    assert finisher_enrol["total_lessons"] == 2
    assert finisher_enrol["completed_lesson_ids"] == [l1.id]

    # Học viên đang active phải học xong cả bài 1 lẫn bài 2 mới completed
    ongoing_l1 = client.post(f"/api/lessons/{l1.id}/complete", headers=_bearer(ongoing)).json()
    assert ongoing_l1["status"] == "active"
    assert ongoing_l1["total_lessons"] == 2

    ongoing_l2 = client.post(f"/api/lessons/{l2_id}/complete", headers=_bearer(ongoing)).json()
    assert ongoing_l2["status"] == "completed"
    assert ongoing_l2["completed_lesson_ids"] == [l1.id, l2_id]


# ---------- GET /api/admin/courses (#64) ----------


def test_admin_courses_forbids_non_admins(client, db_session):
    learner = _user(db_session, "learner", Role.LEARNER)
    instructor = _user(db_session, "instructor", Role.INSTRUCTOR)
    suspended_admin = _user(
        db_session, "suspended-admin", Role.ADMIN, status=AccountStatus.SUSPENDED
    )
    admin = _user(db_session, "admin", Role.ADMIN)

    assert client.get("/api/admin/courses").status_code == 401
    for user, expected_code in (
        (learner, "forbidden_role"),
        (instructor, "forbidden_role"),
        (suspended_admin, "account_suspended"),
    ):
        resp = client.get("/api/admin/courses", headers=_bearer(user))
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == expected_code

    ok = client.get("/api/admin/courses", headers=_bearer(admin))
    assert ok.status_code == 200


def test_admin_courses_reporting_statistics(client, db_session):
    admin = _user(db_session, "admin", Role.ADMIN)
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    u1 = _user(db_session, "u1", Role.LEARNER)
    u2 = _user(db_session, "u2", Role.LEARNER)
    u3 = _user(db_session, "u3", Role.LEARNER)

    c1 = _course(db_session, teacher, "course-one", title="Course One")
    c2 = _course(db_session, teacher, "course-two", title="Course Two")
    c3 = _course(
        db_session,
        teacher,
        "course-three",
        title="Course Three",
        status=CourseStatus.DRAFT,
        published_at=None,
    )

    now = datetime(2026, 11, 1, tzinfo=UTC)
    # c1: 1 active, 1 completed, 1 left -> enrolled = 2, completed = 1, rate = 0.5
    db_session.add_all(
        [
            Enrolment(
                user_id=u1.id, course_id=c1.id, status=EnrolmentStatus.ACTIVE, enrolled_at=now
            ),
            Enrolment(
                user_id=u2.id,
                course_id=c1.id,
                status=EnrolmentStatus.COMPLETED,
                enrolled_at=now,
                completed_at=now,
            ),
            Enrolment(user_id=u3.id, course_id=c1.id, status=EnrolmentStatus.LEFT, enrolled_at=now),
            # c2: 2 active, 1 completed -> enrolled = 3, completed = 1, rate = 0.3333
            Enrolment(
                user_id=u1.id, course_id=c2.id, status=EnrolmentStatus.ACTIVE, enrolled_at=now
            ),
            Enrolment(
                user_id=u2.id, course_id=c2.id, status=EnrolmentStatus.ACTIVE, enrolled_at=now
            ),
            Enrolment(
                user_id=u3.id,
                course_id=c2.id,
                status=EnrolmentStatus.COMPLETED,
                enrolled_at=now,
                completed_at=now,
            ),
        ]
    )

    quiz_c1 = Assessment(
        course_id=c1.id, kind=AssessmentKind.QUIZ, title="Quiz 1", is_published=True
    )
    assign_c1 = Assessment(
        course_id=c1.id, kind=AssessmentKind.ASSIGNMENT, title="Assign 1", is_published=True
    )
    quiz_c2 = Assessment(
        course_id=c2.id, kind=AssessmentKind.QUIZ, title="Quiz 2", is_published=True
    )
    assign_c3 = Assessment(
        course_id=c3.id, kind=AssessmentKind.ASSIGNMENT, title="Assign 3", is_published=True
    )
    db_session.add_all([quiz_c1, assign_c1, quiz_c2, assign_c3])
    db_session.flush()

    db_session.add_all(
        [
            # c1: quiz_c1 thang 5đ (u1 làm lại 0 -> 5, lấy 100%) và assign_c1 thang 100đ (u2 85%).
            # u2 có thêm assignment chấm thiếu max_score -> bỏ qua; u3 đã rời khoá -> bỏ qua;
            # lượt in_progress/submitted -> bỏ qua. Trung bình hợp lệ: (100 + 85) / 2 = 92.5.
            Attempt(
                assessment_id=quiz_c1.id,
                user_id=u1.id,
                status=AttemptStatus.GRADED,
                started_at=now,
                submitted_at=now,
                graded_at=now,
                score=Decimal("0.00"),
                max_score=Decimal("5.00"),
            ),
            Attempt(
                assessment_id=quiz_c1.id,
                user_id=u1.id,
                status=AttemptStatus.GRADED,
                started_at=now,
                submitted_at=now,
                graded_at=now,
                score=Decimal("5.00"),
                max_score=Decimal("5.00"),
            ),
            Attempt(
                assessment_id=assign_c1.id,
                user_id=u2.id,
                status=AttemptStatus.GRADED,
                started_at=now,
                submitted_at=now,
                graded_at=now,
                score=Decimal("85.00"),
                max_score=Decimal("100.00"),
            ),
            Attempt(
                assessment_id=assign_c1.id,
                user_id=u2.id,
                status=AttemptStatus.GRADED,
                started_at=now,
                submitted_at=now,
                graded_at=now,
                score=Decimal("9.50"),
                max_score=None,
            ),
            Attempt(
                assessment_id=quiz_c1.id,
                user_id=u3.id,
                status=AttemptStatus.GRADED,
                started_at=now,
                submitted_at=now,
                graded_at=now,
                score=Decimal("0.00"),
                max_score=Decimal("5.00"),
            ),
            Attempt(
                assessment_id=quiz_c1.id,
                user_id=u2.id,
                status=AttemptStatus.IN_PROGRESS,
                started_at=now,
            ),
            Attempt(
                assessment_id=assign_c1.id,
                user_id=u1.id,
                status=AttemptStatus.SUBMITTED,
                started_at=now,
                submitted_at=now,
            ),
            # c2: quiz_c2 thang 4đ; u1 thi 4 lần 0đ rồi lần 5 được 4đ (100%), u2 4đ (100%),
            # u3 0đ (0%) -> trung bình theo từng học viên là (100 + 100 + 0) / 3 = 66.67.
            *[
                Attempt(
                    assessment_id=quiz_c2.id,
                    user_id=u1.id,
                    status=AttemptStatus.GRADED,
                    started_at=now,
                    submitted_at=now,
                    graded_at=now,
                    score=Decimal("0.00"),
                    max_score=Decimal("4.00"),
                )
                for _ in range(4)
            ],
            Attempt(
                assessment_id=quiz_c2.id,
                user_id=u1.id,
                status=AttemptStatus.GRADED,
                started_at=now,
                submitted_at=now,
                graded_at=now,
                score=Decimal("4.00"),
                max_score=Decimal("4.00"),
            ),
            Attempt(
                assessment_id=quiz_c2.id,
                user_id=u2.id,
                status=AttemptStatus.GRADED,
                started_at=now,
                submitted_at=now,
                graded_at=now,
                score=Decimal("4.00"),
                max_score=Decimal("4.00"),
            ),
            Attempt(
                assessment_id=quiz_c2.id,
                user_id=u3.id,
                status=AttemptStatus.GRADED,
                started_at=now,
                submitted_at=now,
                graded_at=now,
                score=Decimal("0.00"),
                max_score=Decimal("4.00"),
            ),
            # c3: lượt submitted hoặc graded thiếu max_score -> average_score là None
            Attempt(
                assessment_id=assign_c3.id,
                user_id=u1.id,
                status=AttemptStatus.SUBMITTED,
                started_at=now,
                submitted_at=now,
            ),
            Attempt(
                assessment_id=assign_c3.id,
                user_id=u2.id,
                status=AttemptStatus.GRADED,
                started_at=now,
                submitted_at=now,
                graded_at=now,
                score=Decimal("9.00"),
                max_score=None,
            ),
        ]
    )
    db_session.flush()

    resp = client.get("/api/admin/courses", headers=_bearer(admin))
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [item["id"] for item in items] == [c1.id, c2.id, c3.id]

    assert items[0]["instructor_name"] == teacher.full_name
    assert items[0]["enrolled_count"] == 2
    assert items[0]["completed_count"] == 1
    assert items[0]["completion_rate"] == 0.5
    assert items[0]["average_score"] == 92.5

    assert items[1]["enrolled_count"] == 3
    assert items[1]["completed_count"] == 1
    assert items[1]["completion_rate"] == 0.3333
    assert items[1]["average_score"] == 66.67

    assert items[2]["status"] == "draft"
    assert items[2]["enrolled_count"] == 0
    assert items[2]["completed_count"] == 0
    assert items[2]["completion_rate"] == 0.0
    assert items[2]["average_score"] is None


def test_admin_courses_filters_and_pagination(client, db_session):
    admin = _user(db_session, "admin", Role.ADMIN)
    t1 = _user(db_session, "t1", Role.INSTRUCTOR)
    t2 = _user(db_session, "t2", Role.INSTRUCTOR)

    c1 = _course(
        db_session,
        t1,
        "python-100",
        title="Python 100% Basics",
        summary="Intro to Python",
        level=CourseLevel.BEGINNER,
        status=CourseStatus.PUBLISHED,
    )
    c2 = _course(
        db_session,
        t1,
        "sql-queries",
        title="SQL Queries",
        summary="Joins and 100_rows",
        level=CourseLevel.INTERMEDIATE,
        status=CourseStatus.DRAFT,
        published_at=None,
    )
    c3 = _course(
        db_session,
        t2,
        "web-adv",
        title="Advanced Web",
        summary="FastAPI and React",
        level=CourseLevel.ADVANCED,
        status=CourseStatus.UNPUBLISHED,
    )

    # Lọc theo q (kể cả ký tự % và _)
    by_pct = client.get("/api/admin/courses?q=100%25", headers=_bearer(admin)).json()
    assert [i["id"] for i in by_pct["items"]] == [c1.id]

    by_under = client.get("/api/admin/courses?q=100_rows", headers=_bearer(admin)).json()
    assert [i["id"] for i in by_under["items"]] == [c2.id]

    # Lọc theo status, level, instructor_id
    by_status = client.get("/api/admin/courses?status=unpublished", headers=_bearer(admin)).json()
    assert [i["id"] for i in by_status["items"]] == [c3.id]

    by_level = client.get("/api/admin/courses?level=intermediate", headers=_bearer(admin)).json()
    assert [i["id"] for i in by_level["items"]] == [c2.id]

    by_inst = client.get(f"/api/admin/courses?instructor_id={t1.id}", headers=_bearer(admin)).json()
    assert [i["id"] for i in by_inst["items"]] == [c1.id, c2.id]

    # Phân trang theo thứ tự id tăng dần
    p1 = client.get("/api/admin/courses?page=1&page_size=2", headers=_bearer(admin)).json()
    p2 = client.get("/api/admin/courses?page=2&page_size=2", headers=_bearer(admin)).json()
    assert p1["total"] == 3
    assert [i["id"] for i in p1["items"]] == [c1.id, c2.id]
    assert [i["id"] for i in p2["items"]] == [c3.id]
