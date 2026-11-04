"""Báo cáo nội dung vi phạm và nhật ký kiểm toán (#62). Owner: lead.

Hợp đồng ở docs/api/assessment.md (gửi báo cáo) và docs/api/users.md (phần quản trị).
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import CurrentUser, require_role
from app.db import get_session
from app.errors import ApiError
from app.models.admin import AuditLog
from app.models.courses import Course, CourseStatus, Lesson
from app.models.interaction import (
    ContentReport,
    NotificationKind,
    Post,
    ReportStatus,
    ReportTarget,
    Thread,
)
from app.models.users import Role, User
from app.notifications import notify
from app.pagination import Page, paginate
from app.schemas.moderation import (
    AuditLogListParams,
    AuditLogOut,
    ContentReportAdminOut,
    ContentReportCreate,
    ContentReportListParams,
    ContentReportOut,
    ContentReportResolve,
)

router = APIRouter(tags=["moderation"])

Admin = Annotated[User, Depends(require_role(Role.ADMIN))]
Target = Thread | Post | Course | Lesson

_MODELS: dict[ReportTarget, type[Target]] = {
    ReportTarget.THREAD: Thread,
    ReportTarget.POST: Post,
    ReportTarget.COURSE: Course,
    ReportTarget.LESSON: Lesson,
}


def _excerpt(target: Target | None) -> str:
    if target is None:
        return ""
    if isinstance(target, Post):
        return target.body[:200]
    return target.title


def _is_hidden(target: Target | None) -> bool:
    if isinstance(target, Thread | Post):
        return target.is_hidden
    if isinstance(target, Course):
        return target.status != CourseStatus.PUBLISHED
    return False


def _targets(
    session: Session, reports: Sequence[ContentReport]
) -> dict[tuple[ReportTarget, int], Target]:
    """Đọc mọi nội dung bị báo cáo của một trang, mỗi loại một câu truy vấn."""
    ids = defaultdict(set)
    for report in reports:
        ids[report.target_type].add(report.target_id)
    found = {}
    for target_type, target_ids in ids.items():
        model = _MODELS[target_type]
        for target in session.scalars(select(model).where(model.id.in_(target_ids))):
            found[(target_type, target.id)] = target
    return found


def _names(session: Session, user_ids: set[int]) -> dict[int, str]:
    if not user_ids:
        return {}
    return dict(session.execute(select(User.id, User.full_name).where(User.id.in_(user_ids))).all())


def _admin_out(session: Session, reports: Sequence[ContentReport]) -> list[ContentReportAdminOut]:
    targets = _targets(session, reports)
    names = _names(session, {report.reporter_id for report in reports})
    out = []
    for report in reports:
        target = targets.get((report.target_type, report.target_id))
        out.append(
            ContentReportAdminOut(
                **ContentReportOut.model_validate(report).model_dump(),
                reporter_name=names.get(report.reporter_id, ""),
                target_excerpt=_excerpt(target),
                target_hidden=_is_hidden(target),
            )
        )
    return out


@router.post(
    "/content-reports", response_model=ContentReportOut, status_code=status.HTTP_201_CREATED
)
def create_content_report(
    body: ContentReportCreate,
    user: CurrentUser,
    session: Annotated[Session, Depends(get_session)],
) -> ContentReport:
    if session.get(_MODELS[body.target_type], body.target_id) is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Reported content not found")
    duplicate = session.scalar(
        select(ContentReport.id).where(
            ContentReport.reporter_id == user.id,
            ContentReport.target_type == body.target_type,
            ContentReport.target_id == body.target_id,
            ContentReport.status == ReportStatus.OPEN,
        )
    )
    if duplicate is not None:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "already_reported",
            "You already have an open report on this content",
        )
    report = ContentReport(
        reporter_id=user.id,
        target_type=body.target_type,
        target_id=body.target_id,
        reason=body.reason,
    )
    session.add(report)
    session.commit()
    return report


@router.get("/admin/content-reports", response_model=Page[ContentReportAdminOut])
def list_content_reports(
    admin: Admin,
    session: Annotated[Session, Depends(get_session)],
    params: Annotated[ContentReportListParams, Query()],
) -> dict:
    stmt = select(ContentReport).order_by(ContentReport.created_at.desc(), ContentReport.id.desc())
    if params.status:
        stmt = stmt.where(ContentReport.status == params.status)
    if params.target_type:
        stmt = stmt.where(ContentReport.target_type == params.target_type)
    page = paginate(session, stmt, params)
    page["items"] = _admin_out(session, page["items"])
    return page


@router.patch("/admin/content-reports/{report_id}", response_model=ContentReportAdminOut)
def resolve_content_report(
    report_id: int,
    body: ContentReportResolve,
    admin: Admin,
    session: Annotated[Session, Depends(get_session)],
) -> ContentReportAdminOut:
    # Khoá dòng để hai quản trị bấm cùng lúc thì người sau nhận 409, không ghi hai dòng audit.
    report = session.get(ContentReport, report_id, with_for_update=True)
    if report is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Content report not found")
    if report.status != ReportStatus.OPEN:
        raise ApiError(
            status.HTTP_409_CONFLICT, "report_already_resolved", "Report is already resolved"
        )

    now = datetime.now(UTC)
    hidden = False
    if body.status == ReportStatus.ACTIONED:
        target = session.get(_MODELS[report.target_type], report.target_id)
        if isinstance(target, Thread | Post):
            target.is_hidden = True
            hidden = True
        elif isinstance(target, Course) and target.status == CourseStatus.PUBLISHED:
            target.status = CourseStatus.UNPUBLISHED
            target.updated_at = now
            hidden = True

    report.status = body.status
    report.resolved_by_id = admin.id
    report.resolved_at = now
    session.add(
        AuditLog(
            actor_id=admin.id,
            action="report.resolve",
            target_type="content_report",
            target_id=report.id,
            details={
                "status": body.status.value,
                "target_type": report.target_type.value,
                "target_id": report.target_id,
                "hidden": hidden,
            },
        )
    )
    notify(
        session,
        user_id=report.reporter_id,
        kind=NotificationKind.REPORT_RESOLVED,
        title="Your report has been reviewed",
        body=(
            "The content you reported has been hidden."
            if hidden
            else "An administrator reviewed the content you reported."
        ),
    )
    session.commit()
    return _admin_out(session, [report])[0]


@router.get("/admin/audit-logs", response_model=Page[AuditLogOut])
def list_audit_logs(
    admin: Admin,
    session: Annotated[Session, Depends(get_session)],
    params: Annotated[AuditLogListParams, Query()],
) -> dict:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    if params.actor_id is not None:
        stmt = stmt.where(AuditLog.actor_id == params.actor_id)
    if params.action:
        stmt = stmt.where(AuditLog.action == params.action)
    if params.target_type:
        stmt = stmt.where(AuditLog.target_type == params.target_type)
    if params.since is not None:
        stmt = stmt.where(AuditLog.created_at >= params.since)
    if params.until is not None:
        stmt = stmt.where(AuditLog.created_at < params.until)
    page = paginate(session, stmt, params)
    names = _names(session, {log.actor_id for log in page["items"] if log.actor_id is not None})
    page["items"] = [
        AuditLogOut(
            id=log.id,
            actor_id=log.actor_id,
            actor_name=names.get(log.actor_id) if log.actor_id is not None else None,
            action=log.action,
            target_type=log.target_type,
            target_id=log.target_id,
            details=log.details,
            created_at=log.created_at,
        )
        for log in page["items"]
    ]
    return page
