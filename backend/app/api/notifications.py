"""Thông báo của người đang đăng nhập (#62). Owner: lead. Hợp đồng ở docs/api/assessment.md."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import CurrentUser
from app.db import get_session
from app.errors import ApiError
from app.models.interaction import Notification
from app.notifications import add_deadline_notifications
from app.pagination import Page, paginate
from app.schemas.notifications import NotificationListParams, NotificationOut

router = APIRouter(tags=["notifications"])


@router.get("/me/notifications", response_model=Page[NotificationOut])
def list_my_notifications(
    user: CurrentUser,
    session: Annotated[Session, Depends(get_session)],
    params: Annotated[NotificationListParams, Query()],
) -> dict:
    if add_deadline_notifications(session, user):
        session.commit()
    stmt = (
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )
    if params.unread is True:
        stmt = stmt.where(Notification.read_at.is_(None))
    elif params.unread is False:
        stmt = stmt.where(Notification.read_at.is_not(None))
    return paginate(session, stmt, params)


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    user: CurrentUser,
    session: Annotated[Session, Depends(get_session)],
) -> Notification:
    notification = session.get(Notification, notification_id)
    # Thông báo của người khác cũng trả 404, để không dò được id nào tồn tại.
    if notification is None or notification.user_id != user.id:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Notification not found")
    if notification.read_at is None:
        notification.read_at = datetime.now(UTC)
        session.commit()
    return notification
