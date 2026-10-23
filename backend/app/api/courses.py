"""Danh mục khoá học và chi tiết khoá học (#18). Owner: backend courses và enrolment.

Hợp đồng nằm ở docs/api/courses.md. File này mới có phần đọc công khai. Phần soạn khoá học và ghi
danh làm ở #37 và #38.
"""

from collections import defaultdict
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from app.auth import OptionalUser
from app.db import get_session
from app.errors import ApiError
from app.models.courses import Chapter, Course, CourseStatus, Lesson, Material
from app.models.recommender import CourseTopic, Topic, TopicRole
from app.models.users import Role, User
from app.pagination import Page, paginate
from app.schemas.courses import (
    ChapterOut,
    CourseDetailOut,
    CourseListParams,
    CourseOut,
    CourseSummaryOut,
    CourseTopicOut,
    LessonOut,
    TopicOut,
)

router = APIRouter(tags=["courses"])

# Thứ tự sắp xếp cho từng giá trị của ?sort=. Mọi thứ tự đều kết thúc bằng id để hai trang không
# bao giờ chứa cùng một khoá học.
_SORTS = {
    "-published_at": (Course.published_at.desc().nulls_last(), Course.id),
    "title": (Course.title, Course.id),
    "-created_at": (Course.created_at.desc(), Course.id),
}


def _like_pattern(text: str) -> str:
    """Biến chữ người dùng gõ thành mẫu ILIKE mà `%` và `_` chỉ là ký tự thường."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _topics_of(session: Session, course_ids: Sequence[int]) -> dict[int, list[CourseTopicOut]]:
    """Chủ đề của nhiều khoá học trong một truy vấn, tránh gọi lại cho từng khoá."""
    rows = session.execute(
        select(CourseTopic, Topic)
        .join(Topic, Topic.id == CourseTopic.topic_id)
        .where(CourseTopic.course_id.in_(course_ids))
        .order_by(CourseTopic.course_id, CourseTopic.role, CourseTopic.topic_id)
    ).all()
    result: dict[int, list[CourseTopicOut]] = defaultdict(list)
    for link, topic in rows:
        result[link.course_id].append(
            CourseTopicOut(
                topic_id=topic.id,
                slug=topic.slug,
                name=topic.name,
                role=link.role,
                weight=link.weight,
            )
        )
    return result


def _instructor_names(session: Session, instructor_ids: set[int]) -> dict[int, str]:
    rows = session.execute(select(User.id, User.full_name).where(User.id.in_(instructor_ids)))
    return dict(rows.tuples().all())


def _course_cards(session: Session, courses: Sequence[Course]) -> list[CourseOut]:
    topics = _topics_of(session, [c.id for c in courses])
    names = _instructor_names(session, {c.instructor_id for c in courses})
    return [
        CourseOut(
            id=c.id,
            slug=c.slug,
            title=c.title,
            summary=c.summary,
            level=c.level,
            status=c.status,
            instructor_id=c.instructor_id,
            instructor_name=names[c.instructor_id],
            published_at=c.published_at,
            created_at=c.created_at,
            updated_at=c.updated_at,
            topics=topics.get(c.id, []),
        )
        for c in courses
    ]


@router.get("/topics", response_model=list[TopicOut])
def list_topics(session: Annotated[Session, Depends(get_session)]) -> Sequence[Topic]:
    # Public và không phân trang: bộ chủ đề do nhóm seed sẵn, chỉ vài chục mục.
    return session.scalars(select(Topic).order_by(Topic.id)).all()


@router.get("/courses", response_model=Page[CourseOut])
def list_courses(
    session: Annotated[Session, Depends(get_session)],
    params: Annotated[CourseListParams, Query()],
) -> dict:
    # Chỉ khoá đã xuất bản. Nháp và khoá đã ẩn không bao giờ hiện ở danh mục, kể cả với chủ khoá.
    stmt = select(Course).where(Course.status == CourseStatus.PUBLISHED)
    if params.q:
        pattern = _like_pattern(params.q)
        stmt = stmt.where(
            or_(
                Course.title.ilike(pattern, escape="\\"), Course.summary.ilike(pattern, escape="\\")
            )
        )
    if params.topic:
        # Lọc theo chủ đề khoá học *dạy*. Chủ đề tiên quyết (`requires`) không tính.
        taught = (
            select(CourseTopic.course_id)
            .join(Topic, Topic.id == CourseTopic.topic_id)
            .where(
                CourseTopic.course_id == Course.id,
                CourseTopic.role == TopicRole.TEACHES,
                Topic.slug == params.topic,
            )
        )
        stmt = stmt.where(exists(taught))
    if params.level:
        stmt = stmt.where(Course.level == params.level)
    page = paginate(session, stmt.order_by(*_SORTS[params.sort]), params)
    page["items"] = _course_cards(session, page["items"])
    return page


def _can_see_unpublished(user: User | None, course: Course) -> bool:
    """Nháp và khoá đã ẩn chỉ chủ khoá và quản trị thấy, người khác phải nhận 404."""
    if user is None:
        return False
    return user.role == Role.ADMIN or (
        user.role == Role.INSTRUCTOR and user.id == course.instructor_id
    )


def _prerequisite_courses(
    session: Session, course: Course, topics: list[CourseTopicOut]
) -> list[CourseSummaryOut]:
    """Khoá đã xuất bản dạy ít nhất một chủ đề tiên quyết của khoá này."""
    required = {t.topic_id for t in topics if t.role == TopicRole.REQUIRES}
    if not required:
        return []
    rows = session.execute(
        select(Course, Topic.slug)
        .join(CourseTopic, CourseTopic.course_id == Course.id)
        .join(Topic, Topic.id == CourseTopic.topic_id)
        .where(
            Course.status == CourseStatus.PUBLISHED,
            Course.id != course.id,
            CourseTopic.role == TopicRole.TEACHES,
            CourseTopic.topic_id.in_(required),
        )
        .order_by(Course.id, Topic.slug)
    ).all()
    taught: dict[int, list[str]] = defaultdict(list)
    found: dict[int, Course] = {}
    for other, slug in rows:
        found[other.id] = other
        taught[other.id].append(slug)
    return [
        CourseSummaryOut(
            id=c.id, slug=c.slug, title=c.title, level=c.level, topic_slugs=taught[c.id]
        )
        for c in found.values()
    ]


def _syllabus(session: Session, course_id: int) -> list[ChapterOut]:
    chapters = session.scalars(
        select(Chapter).where(Chapter.course_id == course_id).order_by(Chapter.position)
    ).all()
    lessons = session.scalars(
        select(Lesson)
        .where(Lesson.chapter_id.in_([c.id for c in chapters]))
        .order_by(Lesson.chapter_id, Lesson.position)
    ).all()
    kinds_rows = session.execute(
        select(Material.lesson_id, Material.kind)
        .where(Material.lesson_id.in_([lesson.id for lesson in lessons]))
        .distinct()
        .order_by(Material.lesson_id, Material.kind)
    ).all()
    kinds: dict[int, list] = defaultdict(list)
    for lesson_id, kind in kinds_rows:
        kinds[lesson_id].append(kind)
    by_chapter: dict[int, list[LessonOut]] = defaultdict(list)
    for lesson in lessons:
        by_chapter[lesson.chapter_id].append(
            LessonOut(
                id=lesson.id,
                chapter_id=lesson.chapter_id,
                position=lesson.position,
                title=lesson.title,
                summary=lesson.summary,
                material_kinds=kinds.get(lesson.id, []),
            )
        )
    return [
        ChapterOut(
            id=c.id,
            course_id=c.course_id,
            position=c.position,
            title=c.title,
            lessons=by_chapter.get(c.id, []),
        )
        for c in chapters
    ]


@router.get("/courses/{course_id}", response_model=CourseDetailOut)
def read_course(
    course_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: OptionalUser,
) -> CourseDetailOut:
    course = session.get(Course, course_id)
    visible = course is not None and (
        course.status == CourseStatus.PUBLISHED or _can_see_unpublished(user, course)
    )
    if not visible:
        # Cùng một câu trả lời cho "không có" và "có nhưng bạn không được thấy", để người ngoài
        # không dò được khoá nháp nào tồn tại.
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Course not found")
    card = _course_cards(session, [course])[0]
    return CourseDetailOut(
        **card.model_dump(),
        prerequisite_courses=_prerequisite_courses(session, course, card.topics),
        chapters=_syllabus(session, course.id),
    )
