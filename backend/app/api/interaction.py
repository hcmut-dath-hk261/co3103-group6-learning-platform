"""Hỏi đáp theo bài học (#55). Owner: backend assessment và interaction.

Hợp đồng ở docs/api/assessment.md (mục Interaction).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import CurrentUser
from app.db import get_session
from app.errors import ApiError
from app.models.courses import Chapter, Course, CourseStatus, Enrolment, EnrolmentStatus, Lesson
from app.models.interaction import NotificationKind, Post, Thread
from app.models.users import Role, User
from app.notifications import lesson_link, notify
from app.pagination import Page, PageParams, paginate
from app.schemas.interaction import PostCreate, PostOut, ThreadCreate, ThreadOut

router = APIRouter(tags=["interaction"])

DbSession = Annotated[Session, Depends(get_session)]
_READING = (EnrolmentStatus.ACTIVE, EnrolmentStatus.COMPLETED)


def _manages(user: User, course: Course) -> bool:
    return user.role == Role.ADMIN or (
        user.role == Role.INSTRUCTOR and user.id == course.instructor_id
    )


def _names(session: Session, user_ids: set[int]) -> dict[int, str]:
    if not user_ids:
        return {}
    return dict(session.execute(select(User.id, User.full_name).where(User.id.in_(user_ids))).all())


def _require_discussion_access(
    session: Session, course: Course, user: User, not_found_message: str
) -> None:
    if _manages(user, course):
        return
    if course.status != CourseStatus.PUBLISHED:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", not_found_message)
    if user.role != Role.LEARNER:
        raise ApiError(
            status.HTTP_403_FORBIDDEN, "not_course_owner", "Only the course owner can do this"
        )
    enrolled = session.scalar(
        select(Enrolment.id).where(
            Enrolment.user_id == user.id,
            Enrolment.course_id == course.id,
            Enrolment.status.in_(_READING),
        )
    )
    if enrolled is None:
        raise ApiError(status.HTTP_403_FORBIDDEN, "not_enrolled", "Not enrolled in course")


def _require_lesson_access(session: Session, lesson_id: int, user: User) -> tuple[Lesson, Course]:
    row = session.execute(
        select(Lesson, Course)
        .join(Chapter, Chapter.id == Lesson.chapter_id)
        .join(Course, Course.id == Chapter.course_id)
        .where(Lesson.id == lesson_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Lesson not found")
    lesson, course = row[0], row[1]
    _require_discussion_access(session, course, user, "Lesson not found")
    return lesson, course


def _require_thread_access(session: Session, thread_id: int, user: User) -> tuple[Thread, Course]:
    row = session.execute(
        select(Thread, Course)
        .join(Lesson, Lesson.id == Thread.lesson_id)
        .join(Chapter, Chapter.id == Lesson.chapter_id)
        .join(Course, Course.id == Chapter.course_id)
        .where(Thread.id == thread_id)
    ).first()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Thread not found")
    thread, course = row[0], row[1]
    _require_discussion_access(session, course, user, "Thread not found")
    if thread.is_hidden and not _manages(user, course):
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Thread not found")
    return thread, course


def _thread_out(thread: Thread, author_name: str) -> ThreadOut:
    return ThreadOut(
        id=thread.id,
        lesson_id=thread.lesson_id,
        author_id=thread.author_id,
        author_name=author_name,
        title=thread.title,
        body=thread.body,
        is_hidden=thread.is_hidden,
        created_at=thread.created_at,
        updated_at=thread.updated_at,
    )


def _post_out(post: Post, author_name: str) -> PostOut:
    return PostOut(
        id=post.id,
        thread_id=post.thread_id,
        author_id=post.author_id,
        author_name=author_name,
        body=post.body,
        is_hidden=post.is_hidden,
        created_at=post.created_at,
        updated_at=post.updated_at,
    )


@router.get("/lessons/{lesson_id}/threads", response_model=Page[ThreadOut])
def list_threads(
    lesson_id: int,
    user: CurrentUser,
    session: DbSession,
    params: Annotated[PageParams, Query()],
) -> dict:
    lesson, course = _require_lesson_access(session, lesson_id, user)
    stmt = select(Thread).where(Thread.lesson_id == lesson.id).order_by(Thread.id)
    if not _manages(user, course):
        stmt = stmt.where(Thread.is_hidden.is_(False))
    page = paginate(session, stmt, params)
    names = _names(session, {thread.author_id for thread in page["items"]})
    page["items"] = [
        _thread_out(thread, names.get(thread.author_id, "")) for thread in page["items"]
    ]
    return page


@router.post(
    "/lessons/{lesson_id}/threads",
    response_model=ThreadOut,
    status_code=status.HTTP_201_CREATED,
)
def create_thread(
    lesson_id: int,
    body: ThreadCreate,
    user: CurrentUser,
    session: DbSession,
) -> ThreadOut:
    lesson, _course = _require_lesson_access(session, lesson_id, user)
    thread = Thread(
        lesson_id=lesson.id,
        author_id=user.id,
        title=body.title,
        body=body.body,
    )
    session.add(thread)
    session.commit()
    return _thread_out(thread, user.full_name)


@router.get("/threads/{thread_id}/posts", response_model=Page[PostOut])
def list_posts(
    thread_id: int,
    user: CurrentUser,
    session: DbSession,
    params: Annotated[PageParams, Query()],
) -> dict:
    thread, course = _require_thread_access(session, thread_id, user)
    stmt = select(Post).where(Post.thread_id == thread.id).order_by(Post.id)
    if not _manages(user, course):
        stmt = stmt.where(Post.is_hidden.is_(False))
    page = paginate(session, stmt, params)
    names = _names(session, {post.author_id for post in page["items"]})
    page["items"] = [_post_out(post, names.get(post.author_id, "")) for post in page["items"]]
    return page


@router.post(
    "/threads/{thread_id}/posts",
    response_model=PostOut,
    status_code=status.HTTP_201_CREATED,
)
def create_post(
    thread_id: int,
    body: PostCreate,
    user: CurrentUser,
    session: DbSession,
) -> PostOut:
    thread, course = _require_thread_access(session, thread_id, user)
    if thread.is_hidden:
        raise ApiError(status.HTTP_409_CONFLICT, "thread_hidden", "Cannot reply to a hidden thread")
    post = Post(
        thread_id=thread.id,
        author_id=user.id,
        body=body.body,
    )
    session.add(post)
    if thread.author_id != user.id:
        notify(
            session,
            user_id=thread.author_id,
            kind=NotificationKind.REPLY,
            title="New reply to your question",
            body=thread.title,
            link=lesson_link(course.id, thread.lesson_id),
        )
    session.commit()
    return _post_out(post, user.full_name)
