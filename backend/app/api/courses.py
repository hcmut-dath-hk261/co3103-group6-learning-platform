"""Danh mục khoá học và chi tiết khoá học (#18). Owner: backend courses và enrolment.

Hợp đồng nằm ở docs/api/courses.md. File này mới có phần đọc công khai. Phần soạn khoá học và ghi
danh làm ở #37 và #38.
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import AfterValidator
from sqlalchemy import delete, exists, func, or_, select
from sqlalchemy.orm import Session

from app import storage
from app.auth import CurrentUser, OptionalUser, require_role
from app.db import get_session
from app.errors import ApiError
from app.models.admin import AuditLog
from app.models.assessment import Assessment, Attempt, AttemptStatus
from app.models.courses import (
    Chapter,
    Course,
    CourseStatus,
    Enrolment,
    EnrolmentStatus,
    Lesson,
    LessonProgress,
    Material,
    MaterialKind,
)
from app.models.recommender import CourseTopic, Recommendation, Topic, TopicRole
from app.models.users import AccountStatus, Role, User
from app.notifications import notify_new_lesson
from app.pagination import Page, paginate
from app.schemas.courses import (
    AdminCourseListParams,
    ChapterCreate,
    ChapterOut,
    ChapterUpdate,
    CourseAdminOut,
    CourseCreate,
    CourseDetailOut,
    CourseListParams,
    CourseOut,
    CourseSummaryOut,
    CourseTopicIn,
    CourseTopicOut,
    CourseUpdate,
    EnrolmentListParams,
    EnrolmentOut,
    EnrolmentUpdate,
    LessonCreate,
    LessonDetailOut,
    LessonOut,
    LessonUpdate,
    MaterialCreate,
    MaterialOut,
    MaterialUpdate,
    MyCourseListParams,
    MyCourseOut,
    TopicOut,
    _trimmed_title,
)

router = APIRouter(tags=["courses"])

Authors = Annotated[User, Depends(require_role(Role.INSTRUCTOR, Role.ADMIN))]

# Thứ tự sắp xếp cho từng giá trị của ?sort=. Mọi thứ tự đều kết thúc bằng id để hai trang không
# bao giờ chứa cùng một khoá học.
_SORTS = {
    "-published_at": (Course.published_at.desc().nulls_last(), Course.id),
    "title": (Course.title, Course.id),
    "-created_at": (Course.created_at.desc(), Course.id),
}

_MY_COURSE_SORTS = {
    "-updated_at": (Course.updated_at.desc(), Course.id),
    "-created_at": (Course.created_at.desc(), Course.id),
    "title": (Course.title, Course.id),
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
    return dict(rows.all())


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
    kinds: dict[int, list[MaterialKind]] = defaultdict(list)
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


def _course_lessons(session: Session, course_id: int) -> Sequence[Lesson]:
    """Các bài học của khoá học theo thứ tự hiển thị: chapter.position, lesson.position."""
    return session.scalars(
        select(Lesson)
        .join(Chapter, Chapter.id == Lesson.chapter_id)
        .where(Chapter.course_id == course_id)
        .order_by(Chapter.position, Lesson.position, Lesson.id)
    ).all()


def _build_enrolment_out(
    session: Session,
    enrolment: Enrolment,
    course_cards: dict[int, CourseOut] | None = None,
) -> EnrolmentOut:
    """Tạo schema EnrolmentOut đầy đủ gồm thẻ khoá học, danh sách bài đã học và tổng số bài."""
    if course_cards is None or enrolment.course_id not in course_cards:
        course = session.get(Course, enrolment.course_id)
        if course is None:
            raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Course not found")
        card = _course_cards(session, [course])[0]
    else:
        card = course_cards[enrolment.course_id]

    completed_ids = list(
        session.scalars(
            select(LessonProgress.lesson_id)
            .where(LessonProgress.enrolment_id == enrolment.id)
            .order_by(LessonProgress.lesson_id)
        ).all()
    )

    total_lessons = (
        session.scalar(
            select(func.count(Lesson.id))
            .join(Chapter, Chapter.id == Lesson.chapter_id)
            .where(Chapter.course_id == enrolment.course_id)
        )
        or 0
    )

    return EnrolmentOut(
        id=enrolment.id,
        user_id=enrolment.user_id,
        course_id=enrolment.course_id,
        course=card,
        status=enrolment.status,
        enrolled_at=enrolment.enrolled_at,
        completed_at=enrolment.completed_at,
        last_lesson_id=enrolment.last_lesson_id,
        completed_lesson_ids=completed_ids,
        total_lessons=total_lessons,
    )


def _batch_enrolments_out(session: Session, enrolments: Sequence[Enrolment]) -> list[EnrolmentOut]:
    """Chuyển một danh sách Enrolment thành EnrolmentOut không bị N+1 truy vấn."""
    if not enrolments:
        return []

    course_ids = list({e.course_id for e in enrolments})
    courses = session.scalars(select(Course).where(Course.id.in_(course_ids))).all()
    course_cards = {c.id: c for c in _course_cards(session, courses)}

    enrolment_ids = [e.id for e in enrolments]
    progress_rows = session.execute(
        select(LessonProgress.enrolment_id, LessonProgress.lesson_id)
        .where(LessonProgress.enrolment_id.in_(enrolment_ids))
        .order_by(LessonProgress.enrolment_id, LessonProgress.lesson_id)
    ).all()
    completed_map: dict[int, list[int]] = defaultdict(list)
    for eid, lid in progress_rows:
        completed_map[eid].append(lid)

    count_rows = session.execute(
        select(Chapter.course_id, func.count(Lesson.id))
        .join(Lesson, Lesson.chapter_id == Chapter.id)
        .where(Chapter.course_id.in_(course_ids))
        .group_by(Chapter.course_id)
    ).all()
    total_map: dict[int, int] = dict(count_rows)

    return [
        EnrolmentOut(
            id=e.id,
            user_id=e.user_id,
            course_id=e.course_id,
            course=course_cards[e.course_id],
            status=e.status,
            enrolled_at=e.enrolled_at,
            completed_at=e.completed_at,
            last_lesson_id=e.last_lesson_id,
            completed_lesson_ids=completed_map.get(e.id, []),
            total_lessons=total_map.get(e.course_id, 0),
        )
        for e in enrolments
    ]


# ---------- Enrolment, lesson player and progress (#37) ----------


@router.get("/me/enrolments", response_model=Page[EnrolmentOut])
def list_my_enrolments(
    session: Annotated[Session, Depends(get_session)],
    user: CurrentUser,
    params: Annotated[EnrolmentListParams, Query()],
) -> dict:
    stmt = select(Enrolment).where(Enrolment.user_id == user.id)
    if params.status is not None:
        stmt = stmt.where(Enrolment.status == params.status)
    page = paginate(session, stmt.order_by(Enrolment.enrolled_at.desc(), Enrolment.id), params)
    page["items"] = _batch_enrolments_out(session, page["items"])
    return page


@router.get("/courses/{course_id}/enrolment", response_model=EnrolmentOut)
def read_course_enrolment(
    course_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: CurrentUser,
) -> EnrolmentOut:
    course = session.get(Course, course_id)
    if course is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Course not found")

    enrolment = session.scalar(
        select(Enrolment).where(Enrolment.user_id == user.id, Enrolment.course_id == course_id)
    )
    if enrolment is None or enrolment.status == EnrolmentStatus.LEFT:
        raise ApiError(status.HTTP_409_CONFLICT, "not_enrolled", "Not enrolled in this course")

    return _build_enrolment_out(session, enrolment)


def _mark_recommendation_enrolled(
    session: Session, user_id: int, course_id: int, now: datetime
) -> None:
    """Điền enrolled_at cho mọi dòng của khoá này trong lần gợi ý gần nhất khi học viên ghi danh.

    Cả dòng cá nhân hoá lẫn dòng baseline cùng batch_id đều được đánh dấu, để tỉ lệ làm theo
    của từng thuật toán đo trên cùng một lần gợi ý.
    """
    latest = session.scalar(
        select(Recommendation)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.course_id == course_id,
            Recommendation.enrolled_at.is_(None),
        )
        .order_by(Recommendation.created_at.desc(), Recommendation.id.desc())
    )
    if latest is None:
        return
    for row in session.scalars(
        select(Recommendation).where(
            Recommendation.user_id == user_id,
            Recommendation.course_id == course_id,
            Recommendation.batch_id == latest.batch_id,
            Recommendation.enrolled_at.is_(None),
        )
    ):
        row.enrolled_at = now


@router.post("/courses/{course_id}/enrol", response_model=EnrolmentOut)
def enrol_course(
    course_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: CurrentUser,
) -> EnrolmentOut:
    course = session.get(Course, course_id)
    if course is None or course.status != CourseStatus.PUBLISHED:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Course not found")

    enrolment = session.scalar(
        select(Enrolment).where(Enrolment.user_id == user.id, Enrolment.course_id == course_id)
    )
    now = datetime.now(UTC)

    if enrolment is not None:
        if enrolment.status in (EnrolmentStatus.ACTIVE, EnrolmentStatus.COMPLETED):
            raise ApiError(
                status.HTTP_409_CONFLICT, "already_enrolled", "Already enrolled in this course"
            )

        # Rời khoá rồi ghi danh lại: giữ nguyên tiến độ cũ, phục hồi status
        lessons = _course_lessons(session, course_id)
        completed_ids = set(
            session.scalars(
                select(LessonProgress.lesson_id).where(LessonProgress.enrolment_id == enrolment.id)
            ).all()
        )
        if lessons and len(lessons) == len(completed_ids):
            enrolment.status = EnrolmentStatus.COMPLETED
        else:
            enrolment.status = EnrolmentStatus.ACTIVE
        _mark_recommendation_enrolled(session, user.id, course_id, now)
        session.commit()
        return _build_enrolment_out(session, enrolment)

    # Ghi danh lần đầu: trỏ vị trí học tiếp vào bài học đầu tiên (nếu có)
    lessons = _course_lessons(session, course_id)
    first_lesson_id = lessons[0].id if lessons else None
    enrolment = Enrolment(
        user_id=user.id,
        course_id=course_id,
        status=EnrolmentStatus.ACTIVE,
        enrolled_at=now,
        last_lesson_id=first_lesson_id,
    )
    session.add(enrolment)
    _mark_recommendation_enrolled(session, user.id, course_id, now)
    session.commit()
    return _build_enrolment_out(session, enrolment)


@router.post("/courses/{course_id}/leave", response_model=EnrolmentOut)
def leave_course(
    course_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: CurrentUser,
) -> EnrolmentOut:
    course = session.get(Course, course_id)
    if course is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Course not found")

    enrolment = session.scalar(
        select(Enrolment).where(Enrolment.user_id == user.id, Enrolment.course_id == course_id)
    )
    if enrolment is None or enrolment.status == EnrolmentStatus.LEFT:
        raise ApiError(status.HTTP_409_CONFLICT, "not_enrolled", "Not enrolled in this course")

    if enrolment.status == EnrolmentStatus.COMPLETED:
        raise ApiError(
            status.HTTP_409_CONFLICT, "course_already_completed", "Cannot leave a completed course"
        )

    enrolment.status = EnrolmentStatus.LEFT
    session.commit()
    return _build_enrolment_out(session, enrolment)


@router.patch("/courses/{course_id}/enrolment", response_model=EnrolmentOut)
def update_enrolment_resume_position(
    course_id: int,
    body: EnrolmentUpdate,
    session: Annotated[Session, Depends(get_session)],
    user: CurrentUser,
) -> EnrolmentOut:
    course = session.get(Course, course_id)
    if course is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Course not found")

    enrolment = session.scalar(
        select(Enrolment).where(Enrolment.user_id == user.id, Enrolment.course_id == course_id)
    )
    if enrolment is None or enrolment.status == EnrolmentStatus.LEFT:
        raise ApiError(status.HTTP_409_CONFLICT, "not_enrolled", "Not enrolled in this course")

    belongs = session.scalar(
        select(
            exists().where(
                Lesson.id == body.last_lesson_id,
                Lesson.chapter_id == Chapter.id,
                Chapter.course_id == course_id,
            )
        )
    )
    if not belongs:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "lesson_not_in_course",
            "Lesson does not belong to this course",
        )

    enrolment.last_lesson_id = body.last_lesson_id
    session.commit()
    return _build_enrolment_out(session, enrolment)


def _require_content_access(session: Session, user: User, course: Course, not_found: str) -> None:
    """Quyền đọc nội dung bài học: học viên đang học hoặc đã học xong, chủ khoá và quản trị."""
    # Giảng viên chủ khoá và quản trị được xem trước kể cả khi chưa xuất bản và chưa ghi danh.
    if _can_see_unpublished(user, course):
        return
    if course.status != CourseStatus.PUBLISHED:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", not_found)
    enrolment = session.scalar(
        select(Enrolment).where(
            Enrolment.user_id == user.id,
            Enrolment.course_id == course.id,
            Enrolment.status.in_((EnrolmentStatus.ACTIVE, EnrolmentStatus.COMPLETED)),
        )
    )
    if enrolment is None:
        raise ApiError(status.HTTP_409_CONFLICT, "not_enrolled", "Not enrolled in this course")


@router.get("/lessons/{lesson_id}", response_model=LessonDetailOut)
def read_lesson(
    lesson_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: CurrentUser,
) -> LessonDetailOut:
    row = session.execute(
        select(Lesson, Chapter, Course)
        .join(Chapter, Chapter.id == Lesson.chapter_id)
        .join(Course, Course.id == Chapter.course_id)
        .where(Lesson.id == lesson_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Lesson not found")

    lesson, chapter, course = row
    _require_content_access(session, user, course, "Lesson not found")

    materials = session.scalars(
        select(Material).where(Material.lesson_id == lesson.id).order_by(Material.position)
    ).all()

    course_lessons = _course_lessons(session, course.id)
    lesson_ids = [item.id for item in course_lessons]
    idx = lesson_ids.index(lesson.id) if lesson.id in lesson_ids else -1
    prev_id = lesson_ids[idx - 1] if idx > 0 else None
    next_id = lesson_ids[idx + 1] if 0 <= idx < len(lesson_ids) - 1 else None

    return LessonDetailOut(
        id=lesson.id,
        chapter_id=lesson.chapter_id,
        course_id=course.id,
        position=lesson.position,
        title=lesson.title,
        summary=lesson.summary,
        materials=[MaterialOut.model_validate(m) for m in materials],
        prev_lesson_id=prev_id,
        next_lesson_id=next_id,
    )


@router.post("/lessons/{lesson_id}/complete", response_model=EnrolmentOut)
def complete_lesson(
    lesson_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: CurrentUser,
) -> EnrolmentOut:
    row = session.execute(
        select(Lesson, Chapter, Course)
        .join(Chapter, Chapter.id == Lesson.chapter_id)
        .join(Course, Course.id == Chapter.course_id)
        .where(Lesson.id == lesson_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Lesson not found")

    lesson, chapter, course = row

    if course.status != CourseStatus.PUBLISHED and not _can_see_unpublished(user, course):
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Lesson not found")

    enrolment = session.scalar(
        select(Enrolment).where(
            Enrolment.user_id == user.id,
            Enrolment.course_id == course.id,
            Enrolment.status.in_((EnrolmentStatus.ACTIVE, EnrolmentStatus.COMPLETED)),
        )
    )
    if enrolment is None:
        raise ApiError(status.HTTP_409_CONFLICT, "not_enrolled", "Not enrolled in this course")

    progress = session.get(LessonProgress, (enrolment.id, lesson.id))
    if progress is None:
        progress = LessonProgress(enrolment_id=enrolment.id, lesson_id=lesson.id)
        session.add(progress)
        session.flush()

    total_lessons = (
        session.scalar(
            select(func.count(Lesson.id))
            .join(Chapter, Chapter.id == Lesson.chapter_id)
            .where(Chapter.course_id == course.id)
        )
        or 0
    )
    completed_count = (
        session.scalar(
            select(func.count(LessonProgress.lesson_id))
            .join(Lesson, Lesson.id == LessonProgress.lesson_id)
            .join(Chapter, Chapter.id == Lesson.chapter_id)
            .where(LessonProgress.enrolment_id == enrolment.id, Chapter.course_id == course.id)
        )
        or 0
    )

    if total_lessons > 0 and completed_count == total_lessons:
        if enrolment.status != EnrolmentStatus.COMPLETED:
            enrolment.status = EnrolmentStatus.COMPLETED
            enrolment.completed_at = datetime.now(UTC)

    session.commit()
    return _build_enrolment_out(session, enrolment)


# ---------- Authoring and administration (#38) ----------


def _require_course_owner(user: User, course: Course) -> None:
    if not _can_see_unpublished(user, course):
        raise ApiError(
            status.HTTP_403_FORBIDDEN,
            "not_course_owner",
            "Only the course owner or an administrator can modify this course",
        )


def _get_owned_course(session: Session, course_id: int, user: User) -> Course:
    course = session.get(Course, course_id)
    if course is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Course not found")
    _require_course_owner(user, course)
    return course


def _build_course_detail(session: Session, course: Course) -> CourseDetailOut:
    card = _course_cards(session, [course])[0]
    return CourseDetailOut(
        **card.model_dump(),
        prerequisite_courses=_prerequisite_courses(session, course, card.topics),
        chapters=_syllabus(session, course.id),
    )


def _ensure_slug_available(
    session: Session, slug: str, exclude_course_id: int | None = None
) -> None:
    stmt = select(Course.id).where(Course.slug == slug)
    if exclude_course_id is not None:
        stmt = stmt.where(Course.id != exclude_course_id)
    if session.scalar(stmt) is not None:
        raise ApiError(status.HTTP_409_CONFLICT, "slug_taken", "Course slug is already taken")


def _replace_course_topics(
    session: Session, course_id: int, topics: Sequence[CourseTopicIn]
) -> None:
    if topics:
        topic_ids = {t.topic_id for t in topics}
        existing = set(session.scalars(select(Topic.id).where(Topic.id.in_(topic_ids))).all())
        if existing != topic_ids:
            raise ApiError(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "unknown_topic",
                "One or more topic_id values do not exist",
            )
    session.execute(delete(CourseTopic).where(CourseTopic.course_id == course_id))
    for item in topics:
        session.add(
            CourseTopic(
                course_id=course_id,
                topic_id=item.topic_id,
                role=item.role,
                weight=item.weight,
            )
        )


def _filter_courses(stmt, params: MyCourseListParams | AdminCourseListParams):
    if params.q:
        pattern = _like_pattern(params.q)
        stmt = stmt.where(
            or_(
                Course.title.ilike(pattern, escape="\\"),
                Course.summary.ilike(pattern, escape="\\"),
            )
        )
    if params.status is not None:
        stmt = stmt.where(Course.status == params.status)
    if params.level is not None:
        stmt = stmt.where(Course.level == params.level)
    return stmt


@router.get("/me/courses", response_model=Page[MyCourseOut])
def list_my_courses(
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
    params: Annotated[MyCourseListParams, Query()],
) -> dict:
    stmt = _filter_courses(select(Course).where(Course.instructor_id == user.id), params)
    page = paginate(session, stmt.order_by(*_MY_COURSE_SORTS[params.sort]), params)
    cards = _course_cards(session, page["items"])
    counts = dict(
        session.execute(
            select(Enrolment.course_id, func.count(Enrolment.id))
            .where(
                Enrolment.course_id.in_([c.id for c in cards]),
                Enrolment.status.in_((EnrolmentStatus.ACTIVE, EnrolmentStatus.COMPLETED)),
            )
            .group_by(Enrolment.course_id)
        ).all()
    )
    page["items"] = [
        MyCourseOut(**card.model_dump(), learner_count=counts.get(card.id, 0)) for card in cards
    ]
    return page


def _admin_course_rows(session: Session, courses: Sequence[Course]) -> list[CourseAdminOut]:
    """Gộp thống kê ghi danh, hoàn thành và điểm trung bình (%) cho một trang khoá học."""
    if not courses:
        return []

    course_ids = [c.id for c in courses]
    names = _instructor_names(session, {c.instructor_id for c in courses})

    enrolment_rows = session.execute(
        select(Enrolment.course_id, Enrolment.status, func.count(Enrolment.id))
        .where(
            Enrolment.course_id.in_(course_ids),
            Enrolment.status.in_((EnrolmentStatus.ACTIVE, EnrolmentStatus.COMPLETED)),
        )
        .group_by(Enrolment.course_id, Enrolment.status)
    ).all()
    counts: dict[tuple[int, EnrolmentStatus], int] = {
        (cid, status_val): count for cid, status_val, count in enrolment_rows
    }

    # Mỗi học viên đang học hoặc đã hoàn thành đóng góp một giá trị phần trăm cao nhất
    # trên mỗi bài đánh giá (loại lượt chấm tay không có max_score > 0 và học viên đã rời).
    per_learner_assessment = (
        select(
            Assessment.course_id.label("course_id"),
            func.max(Attempt.score * 100.0 / Attempt.max_score).label("best_pct"),
        )
        .join(Attempt, Attempt.assessment_id == Assessment.id)
        .join(
            Enrolment,
            (Enrolment.course_id == Assessment.course_id) & (Enrolment.user_id == Attempt.user_id),
        )
        .where(
            Assessment.course_id.in_(course_ids),
            Enrolment.status.in_((EnrolmentStatus.ACTIVE, EnrolmentStatus.COMPLETED)),
            Attempt.status == AttemptStatus.GRADED,
            Attempt.score.is_not(None),
            Attempt.max_score.is_not(None),
            Attempt.max_score > 0,
        )
        .group_by(Assessment.course_id, Attempt.assessment_id, Attempt.user_id)
        .subquery()
    )
    score_rows = session.execute(
        select(
            per_learner_assessment.c.course_id, func.avg(per_learner_assessment.c.best_pct)
        ).group_by(per_learner_assessment.c.course_id)
    ).all()
    avg_scores: dict[int, float] = {
        cid: round(float(avg_val), 2) for cid, avg_val in score_rows if avg_val is not None
    }

    result: list[CourseAdminOut] = []
    for c in courses:
        active_count = counts.get((c.id, EnrolmentStatus.ACTIVE), 0)
        completed_count = counts.get((c.id, EnrolmentStatus.COMPLETED), 0)
        enrolled_count = active_count + completed_count
        completion_rate = round(completed_count / enrolled_count, 4) if enrolled_count > 0 else 0.0
        result.append(
            CourseAdminOut(
                id=c.id,
                slug=c.slug,
                title=c.title,
                level=c.level,
                status=c.status,
                instructor_id=c.instructor_id,
                instructor_name=names[c.instructor_id],
                enrolled_count=enrolled_count,
                completed_count=completed_count,
                completion_rate=completion_rate,
                average_score=avg_scores.get(c.id),
                published_at=c.published_at,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
        )
    return result


@router.get(
    "/admin/courses",
    response_model=Page[CourseAdminOut],
    dependencies=[Depends(require_role(Role.ADMIN))],
)
def list_admin_courses(
    session: Annotated[Session, Depends(get_session)],
    params: Annotated[AdminCourseListParams, Query()],
) -> dict:
    stmt = _filter_courses(select(Course).order_by(Course.id), params)
    if params.instructor_id is not None:
        stmt = stmt.where(Course.instructor_id == params.instructor_id)
    page = paginate(session, stmt, params)
    page["items"] = _admin_course_rows(session, page["items"])
    return page


@router.post("/courses", response_model=CourseDetailOut, status_code=status.HTTP_201_CREATED)
def create_course(
    body: CourseCreate,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> CourseDetailOut:
    _ensure_slug_available(session, body.slug)
    course = Course(
        instructor_id=user.id,
        slug=body.slug,
        title=body.title,
        summary=body.summary,
        level=body.level,
        status=CourseStatus.DRAFT,
    )
    session.add(course)
    session.flush()
    _replace_course_topics(session, course.id, body.topics)
    session.commit()
    return _build_course_detail(session, course)


@router.patch("/courses/{course_id}", response_model=CourseDetailOut)
def update_course(
    course_id: int,
    body: CourseUpdate,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> CourseDetailOut:
    course = _get_owned_course(session, course_id, user)

    if body.instructor_id is not None:
        if user.role != Role.ADMIN:
            raise ApiError(
                status.HTTP_403_FORBIDDEN,
                "forbidden_role",
                "Only administrators can change instructor_id",
            )
        new_owner = session.get(User, body.instructor_id)
        if (
            new_owner is None
            or new_owner.role != Role.INSTRUCTOR
            or new_owner.status != AccountStatus.ACTIVE
        ):
            raise ApiError(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "not_an_instructor",
                "New owner must be an active instructor",
            )
        if body.instructor_id != course.instructor_id:
            session.add(
                AuditLog(
                    actor_id=user.id,
                    action="course.reassign",
                    target_type="course",
                    target_id=course.id,
                    details={"from": course.instructor_id, "to": body.instructor_id},
                )
            )
            course.instructor_id = body.instructor_id

    if body.slug is not None and body.slug != course.slug:
        _ensure_slug_available(session, body.slug, exclude_course_id=course.id)
        course.slug = body.slug
    if body.title is not None:
        course.title = body.title
    if body.summary is not None:
        course.summary = body.summary
    if body.level is not None:
        course.level = body.level
    if body.topics is not None:
        _replace_course_topics(session, course.id, body.topics)

    course.updated_at = datetime.now(UTC)
    session.commit()
    return _build_course_detail(session, course)


@router.post("/courses/{course_id}/publish", response_model=CourseDetailOut)
def publish_course(
    course_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> CourseDetailOut:
    course = _get_owned_course(session, course_id, user)
    if course.status == CourseStatus.PUBLISHED:
        raise ApiError(status.HTTP_409_CONFLICT, "already_published", "Course is already published")

    has_content = session.scalar(
        select(
            exists().where(
                Chapter.course_id == course.id,
                Lesson.chapter_id == Chapter.id,
                Material.lesson_id == Lesson.id,
            )
        )
    )
    if not has_content:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "empty_course",
            "Course must have at least one chapter, lesson, and material to publish",
        )

    now = datetime.now(UTC)
    course.status = CourseStatus.PUBLISHED
    if course.published_at is None:
        course.published_at = now
    course.updated_at = now
    session.commit()
    return _build_course_detail(session, course)


@router.post("/courses/{course_id}/unpublish", response_model=CourseDetailOut)
def unpublish_course(
    course_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> CourseDetailOut:
    course = _get_owned_course(session, course_id, user)
    if course.status != CourseStatus.PUBLISHED:
        raise ApiError(status.HTTP_409_CONFLICT, "not_published", "Course is not published")

    course.status = CourseStatus.UNPUBLISHED
    course.updated_at = datetime.now(UTC)
    if user.role == Role.ADMIN:
        session.add(
            AuditLog(
                actor_id=user.id,
                action="course.unpublish",
                target_type="course",
                target_id=course.id,
                details={},
            )
        )
    session.commit()
    return _build_course_detail(session, course)


def _ensure_no_enrolments(session: Session, course_id: int) -> None:
    has_enrolments = session.scalar(select(exists().where(Enrolment.course_id == course_id)))
    if has_enrolments:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "course_has_enrolments",
            "Cannot delete content from a course that has enrolments",
        )


def _get_owned_chapter(session: Session, chapter_id: int, user: User) -> tuple[Chapter, Course]:
    row = session.execute(
        select(Chapter, Course)
        .join(Course, Course.id == Chapter.course_id)
        .where(Chapter.id == chapter_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Chapter not found")
    chapter, course = row
    _require_course_owner(user, course)
    return chapter, course


def _get_owned_lesson(
    session: Session, lesson_id: int, user: User
) -> tuple[Lesson, Chapter, Course]:
    row = session.execute(
        select(Lesson, Chapter, Course)
        .join(Chapter, Chapter.id == Lesson.chapter_id)
        .join(Course, Course.id == Chapter.course_id)
        .where(Lesson.id == lesson_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Lesson not found")
    lesson, chapter, course = row
    _require_course_owner(user, course)
    return lesson, chapter, course


def _get_owned_material(
    session: Session, material_id: int, user: User
) -> tuple[Material, Lesson, Chapter, Course]:
    row = session.execute(
        select(Material, Lesson, Chapter, Course)
        .join(Lesson, Lesson.id == Material.lesson_id)
        .join(Chapter, Chapter.id == Lesson.chapter_id)
        .join(Course, Course.id == Chapter.course_id)
        .where(Material.id == material_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Material not found")
    material, lesson, chapter, course = row
    _require_course_owner(user, course)
    return material, lesson, chapter, course


def _build_chapter_out(session: Session, chapter: Chapter) -> ChapterOut:
    for item in _syllabus(session, chapter.course_id):
        if item.id == chapter.id:
            return item
    return ChapterOut(
        id=chapter.id,
        course_id=chapter.course_id,
        position=chapter.position,
        title=chapter.title,
        lessons=[],
    )


def _build_lesson_detail(session: Session, lesson: Lesson, course_id: int) -> LessonDetailOut:
    materials = session.scalars(
        select(Material).where(Material.lesson_id == lesson.id).order_by(Material.position)
    ).all()
    course_lessons = _course_lessons(session, course_id)
    lesson_ids = [item.id for item in course_lessons]
    idx = lesson_ids.index(lesson.id) if lesson.id in lesson_ids else -1
    prev_id = lesson_ids[idx - 1] if idx > 0 else None
    next_id = lesson_ids[idx + 1] if 0 <= idx < len(lesson_ids) - 1 else None
    return LessonDetailOut(
        id=lesson.id,
        chapter_id=lesson.chapter_id,
        course_id=course_id,
        position=lesson.position,
        title=lesson.title,
        summary=lesson.summary,
        materials=[MaterialOut.model_validate(m) for m in materials],
        prev_lesson_id=prev_id,
        next_lesson_id=next_id,
    )


def _validate_material_content(
    kind: MaterialKind,
    body: str | None,
    url: str | None,
    current_kind: MaterialKind | None = None,
) -> None:
    # Học liệu dạng file chỉ tạo qua route upload, và không đổi sang loại khác hay ngược lại.
    if MaterialKind.FILE in (kind, current_kind):
        if kind != current_kind:
            raise ApiError(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "invalid_material_content",
                "File materials are uploaded through POST /api/lessons/{lesson_id}/materials/file"
                " and cannot change kind",
            )
        if body is not None or url is not None:
            raise ApiError(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "invalid_material_content",
                "File material requires a null body and a null url",
            )
    elif kind == MaterialKind.TEXT:
        if body is None or not body.strip() or url is not None:
            raise ApiError(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "invalid_material_content",
                "Text material requires a non-empty body and a null url",
            )
    elif kind == MaterialKind.VIDEO:
        if url is None or not url.strip() or body is not None:
            raise ApiError(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "invalid_material_content",
                "Video material requires a non-empty url and a null body",
            )


@router.post(
    "/courses/{course_id}/chapters", response_model=ChapterOut, status_code=status.HTTP_201_CREATED
)
def create_chapter(
    course_id: int,
    body: ChapterCreate,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> ChapterOut:
    course = _get_owned_course(session, course_id, user)
    taken = session.scalar(
        select(exists().where(Chapter.course_id == course.id, Chapter.position == body.position))
    )
    if taken:
        raise ApiError(
            status.HTTP_409_CONFLICT, "position_taken", "Chapter position is already taken"
        )

    chapter = Chapter(course_id=course.id, position=body.position, title=body.title)
    session.add(chapter)
    course.updated_at = datetime.now(UTC)
    session.commit()
    return _build_chapter_out(session, chapter)


@router.patch("/chapters/{chapter_id}", response_model=ChapterOut)
def update_chapter(
    chapter_id: int,
    body: ChapterUpdate,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> ChapterOut:
    chapter, course = _get_owned_chapter(session, chapter_id, user)
    if body.position is not None and body.position != chapter.position:
        taken = session.scalar(
            select(
                exists().where(
                    Chapter.course_id == course.id,
                    Chapter.position == body.position,
                    Chapter.id != chapter.id,
                )
            )
        )
        if taken:
            raise ApiError(
                status.HTTP_409_CONFLICT, "position_taken", "Chapter position is already taken"
            )
        chapter.position = body.position
    if body.title is not None:
        chapter.title = body.title

    course.updated_at = datetime.now(UTC)
    session.commit()
    return _build_chapter_out(session, chapter)


@router.delete("/chapters/{chapter_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chapter(
    chapter_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> Response:
    chapter, course = _get_owned_chapter(session, chapter_id, user)
    _ensure_no_enrolments(session, course.id)
    keys = _file_keys(session, Lesson.chapter_id == chapter.id)
    session.delete(chapter)
    course.updated_at = datetime.now(UTC)
    session.commit()
    _delete_files(keys)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/chapters/{chapter_id}/lessons",
    response_model=LessonDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def create_lesson(
    chapter_id: int,
    body: LessonCreate,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> LessonDetailOut:
    chapter, course = _get_owned_chapter(session, chapter_id, user)
    taken = session.scalar(
        select(exists().where(Lesson.chapter_id == chapter.id, Lesson.position == body.position))
    )
    if taken:
        raise ApiError(
            status.HTTP_409_CONFLICT, "position_taken", "Lesson position is already taken"
        )

    lesson = Lesson(
        chapter_id=chapter.id,
        position=body.position,
        title=body.title,
        summary=body.summary,
    )
    session.add(lesson)
    course.updated_at = datetime.now(UTC)
    session.flush()
    notify_new_lesson(session, course, lesson)
    session.commit()
    return _build_lesson_detail(session, lesson, course.id)


@router.patch("/lessons/{lesson_id}", response_model=LessonDetailOut)
def update_lesson(
    lesson_id: int,
    body: LessonUpdate,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> LessonDetailOut:
    lesson, chapter, course = _get_owned_lesson(session, lesson_id, user)
    if body.position is not None and body.position != lesson.position:
        taken = session.scalar(
            select(
                exists().where(
                    Lesson.chapter_id == chapter.id,
                    Lesson.position == body.position,
                    Lesson.id != lesson.id,
                )
            )
        )
        if taken:
            raise ApiError(
                status.HTTP_409_CONFLICT, "position_taken", "Lesson position is already taken"
            )
        lesson.position = body.position
    if body.title is not None:
        lesson.title = body.title
    if body.summary is not None:
        lesson.summary = body.summary

    course.updated_at = datetime.now(UTC)
    session.commit()
    return _build_lesson_detail(session, lesson, course.id)


@router.delete("/lessons/{lesson_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lesson(
    lesson_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> Response:
    lesson, _chapter, course = _get_owned_lesson(session, lesson_id, user)
    _ensure_no_enrolments(session, course.id)
    keys = _file_keys(session, Lesson.id == lesson.id)
    session.delete(lesson)
    course.updated_at = datetime.now(UTC)
    session.commit()
    _delete_files(keys)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/lessons/{lesson_id}/materials",
    response_model=MaterialOut,
    status_code=status.HTTP_201_CREATED,
)
def create_material(
    lesson_id: int,
    body: MaterialCreate,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> MaterialOut:
    lesson, _chapter, course = _get_owned_lesson(session, lesson_id, user)
    _validate_material_content(body.kind, body.body, body.url)
    taken = session.scalar(
        select(exists().where(Material.lesson_id == lesson.id, Material.position == body.position))
    )
    if taken:
        raise ApiError(
            status.HTTP_409_CONFLICT, "position_taken", "Material position is already taken"
        )

    material = Material(
        lesson_id=lesson.id,
        position=body.position,
        kind=body.kind,
        title=body.title,
        body=body.body,
        url=body.url,
    )
    session.add(material)
    course.updated_at = datetime.now(UTC)
    session.commit()
    return MaterialOut.model_validate(material)


@router.patch("/materials/{material_id}", response_model=MaterialOut)
def update_material(
    material_id: int,
    body: MaterialUpdate,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> MaterialOut:
    material, lesson, _chapter, course = _get_owned_material(session, material_id, user)
    resulting_kind = body.kind if body.kind is not None else material.kind
    resulting_body = body.body if "body" in body.model_fields_set else material.body
    resulting_url = body.url if "url" in body.model_fields_set else material.url
    _validate_material_content(resulting_kind, resulting_body, resulting_url, material.kind)

    if body.position is not None and body.position != material.position:
        taken = session.scalar(
            select(
                exists().where(
                    Material.lesson_id == lesson.id,
                    Material.position == body.position,
                    Material.id != material.id,
                )
            )
        )
        if taken:
            raise ApiError(
                status.HTTP_409_CONFLICT, "position_taken", "Material position is already taken"
            )
        material.position = body.position
    if body.title is not None:
        material.title = body.title
    material.kind = resulting_kind
    material.body = resulting_body
    material.url = resulting_url

    course.updated_at = datetime.now(UTC)
    session.commit()
    return MaterialOut.model_validate(material)


@router.delete("/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_material(
    material_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> Response:
    material, _lesson, _chapter, course = _get_owned_material(session, material_id, user)
    _ensure_no_enrolments(session, course.id)
    keys = [material.file_key] if material.file_key else []
    session.delete(material)
    course.updated_at = datetime.now(UTC)
    session.commit()
    _delete_files(keys)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- File materials (#64) ----------


def _file_keys(session: Session, condition) -> list[str]:
    return list(
        session.scalars(
            select(Material.file_key)
            .join(Lesson, Lesson.id == Material.lesson_id)
            .where(condition, Material.file_key.is_not(None))
        )
    )


def _delete_files(keys: list[str]) -> None:
    # Chỉ xoá file sau khi database đã commit, để lỗi giữa chừng không để lại dòng trỏ vào một
    # file đã mất.
    for key in keys:
        storage.delete(key)


def _commit_or_drop_file(session: Session, key: str) -> None:
    try:
        session.commit()
    except BaseException:
        storage.delete(key)
        raise


@router.post(
    "/lessons/{lesson_id}/materials/file",
    response_model=MaterialOut,
    status_code=status.HTTP_201_CREATED,
)
def upload_file_material(
    lesson_id: int,
    position: Annotated[int, Form(ge=1)],
    title: Annotated[str, Form(min_length=1, max_length=200), AfterValidator(_trimmed_title)],
    file: UploadFile,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> MaterialOut:
    lesson, _chapter, course = _get_owned_lesson(session, lesson_id, user)
    taken = session.scalar(
        select(exists().where(Material.lesson_id == lesson.id, Material.position == position))
    )
    if taken:
        raise ApiError(
            status.HTTP_409_CONFLICT, "position_taken", "Material position is already taken"
        )

    key = storage.save_upload(file)
    material = Material(
        lesson_id=lesson.id,
        position=position,
        kind=MaterialKind.FILE,
        title=title,
        file_key=key,
    )
    session.add(material)
    course.updated_at = datetime.now(UTC)
    _commit_or_drop_file(session, key)
    return MaterialOut.model_validate(material)


@router.put("/materials/{material_id}/file", response_model=MaterialOut)
def replace_material_file(
    material_id: int,
    file: UploadFile,
    session: Annotated[Session, Depends(get_session)],
    user: Authors,
) -> MaterialOut:
    material, _lesson, _chapter, course = _get_owned_material(session, material_id, user)
    if material.kind != MaterialKind.FILE:
        raise ApiError(
            status.HTTP_409_CONFLICT, "not_a_file_material", "Only a file material has a file"
        )

    old_key = material.file_key
    material.file_key = storage.save_upload(file)
    course.updated_at = datetime.now(UTC)
    _commit_or_drop_file(session, material.file_key)
    _delete_files([old_key] if old_key else [])
    return MaterialOut.model_validate(material)


@router.get("/materials/{material_id}/file", response_class=FileResponse)
def download_material_file(
    material_id: int,
    session: Annotated[Session, Depends(get_session)],
    user: CurrentUser,
) -> FileResponse:
    row = session.execute(
        select(Material, Course)
        .join(Lesson, Lesson.id == Material.lesson_id)
        .join(Chapter, Chapter.id == Lesson.chapter_id)
        .join(Course, Course.id == Chapter.course_id)
        .where(Material.id == material_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Material not found")
    material, course = row
    _require_content_access(session, user, course, "Material not found")
    if material.file_key is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Material has no file")
    return storage.download(material.file_key)
