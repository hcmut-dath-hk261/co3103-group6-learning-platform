"""Tạo thông báo cho mọi vùng (#62). Owner: lead.

Hàm ở đây chỉ session.add, không commit: route gọi nó trước session.commit() của chính mình, để
thông báo và thao tác gốc cùng vào hoặc cùng huỷ trong một transaction.
"""

from collections.abc import Iterable
from datetime import UTC, datetime, timedelta

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models.assessment import Assessment, AssessmentKind, Attempt, AttemptStatus
from app.models.courses import Course, CourseStatus, Enrolment, EnrolmentStatus, Lesson
from app.models.interaction import Notification, NotificationKind
from app.models.users import User

# Assignment hoặc quiz hết hạn trong khoảng này thì học viên chưa nộp nhận thông báo deadline.
DEADLINE_WINDOW = timedelta(hours=48)

# Học viên còn vào được bài học, cũng là người nhận thông báo của khoá.
_READING = (EnrolmentStatus.ACTIVE, EnrolmentStatus.COMPLETED)


def notify(
    session: Session,
    *,
    user_id: int,
    kind: NotificationKind,
    title: str,
    body: str = "",
    link: str | None = None,
) -> Notification:
    """Thêm một thông báo cho một người. link là đường dẫn trong ứng dụng, ví dụ /courses/3."""
    notification = Notification(user_id=user_id, kind=kind, title=title[:200], body=body, link=link)
    session.add(notification)
    return notification


def notify_many(
    session: Session,
    user_ids: Iterable[int],
    *,
    kind: NotificationKind,
    title: str,
    body: str = "",
    link: str | None = None,
) -> list[Notification]:
    """Cùng một thông báo cho nhiều người, mỗi người một dòng."""
    return [
        notify(session, user_id=user_id, kind=kind, title=title, body=body, link=link)
        for user_id in dict.fromkeys(user_ids)
    ]


def lesson_link(course_id: int, lesson_id: int) -> str:
    return f"/courses/{course_id}/lessons/{lesson_id}"


def assessment_link(assessment: Assessment) -> str:
    segment = "quiz" if assessment.kind == AssessmentKind.QUIZ else "assignments"
    return f"/courses/{assessment.course_id}/{segment}/{assessment.id}"


def notify_new_lesson(session: Session, course: Course, lesson: Lesson) -> list[Notification]:
    """Báo bài mới cho người đang học khoá. Khoá chưa xuất bản thì chưa ai học, không báo ai."""
    if course.status != CourseStatus.PUBLISHED:
        return []
    learner_ids = session.scalars(
        select(Enrolment.user_id).where(
            Enrolment.course_id == course.id, Enrolment.status.in_(_READING)
        )
    ).all()
    return notify_many(
        session,
        learner_ids,
        kind=NotificationKind.NEW_CONTENT,
        title=f"New lesson in {course.title}",
        body=lesson.title,
        link=lesson_link(course.id, lesson.id),
    )


def add_deadline_notifications(session: Session, user: User) -> list[Notification]:
    """Tạo thông báo deadline còn thiếu cho một người, gọi khi người đó mở danh sách thông báo.

    Không có tiến trình chạy nền: thông báo được sinh lúc đọc. Mỗi bài chỉ báo một lần cho mỗi
    người, nhận ra nhờ link trỏ tới bài đó. Bài đã nộp hoặc đã chấm thì không báo.
    """
    now = datetime.now(UTC)
    has_finished = exists().where(
        Attempt.assessment_id == Assessment.id,
        Attempt.user_id == user.id,
        Attempt.status.in_((AttemptStatus.SUBMITTED, AttemptStatus.GRADED)),
    )
    rows = session.execute(
        select(Assessment, Course)
        .join(Course, Course.id == Assessment.course_id)
        .join(Enrolment, Enrolment.course_id == Course.id)
        .where(
            Enrolment.user_id == user.id,
            Enrolment.status.in_(_READING),
            Course.status == CourseStatus.PUBLISHED,
            Assessment.is_published.is_(True),
            Assessment.due_at > now,
            Assessment.due_at <= now + DEADLINE_WINDOW,
            ~has_finished,
        )
        .order_by(Assessment.due_at, Assessment.id)
    ).all()
    if not rows:
        return []

    already = set(
        session.scalars(
            select(Notification.link).where(
                Notification.user_id == user.id, Notification.kind == NotificationKind.DEADLINE
            )
        )
    )
    created = []
    for assessment, course in rows:
        link = assessment_link(assessment)
        if link in already:
            continue
        due = assessment.due_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
        created.append(
            notify(
                session,
                user_id=user.id,
                kind=NotificationKind.DEADLINE,
                title=f"Due soon: {assessment.title}",
                body=f"{course.title}, due {due}",
                link=link,
            )
        )
    return created
