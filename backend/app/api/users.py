"""Endpoint mẫu theo docs/api-conventions.md: đăng nhập, phân quyền, lọc, phân trang."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import CurrentUser, require_role
from app.db import get_session
from app.errors import ApiError
from app.models.admin import AuditLog
from app.models.users import AccountStatus, Role, User
from app.pagination import Page, paginate
from app.schemas.users import UserAdminUpdate, UserListParams, UserOut

router = APIRouter(tags=["users"])


@router.get("/me", response_model=UserOut)
def read_me(user: CurrentUser) -> User:
    return user


@router.get(
    "/admin/users",
    response_model=Page[UserOut],
    dependencies=[Depends(require_role(Role.ADMIN))],
)
def list_users(
    session: Annotated[Session, Depends(get_session)],
    params: Annotated[UserListParams, Query()],
) -> dict:
    stmt = select(User).order_by(User.id)
    if params.q:
        pattern = f"%{params.q}%"
        stmt = stmt.where(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))
    if params.role:
        stmt = stmt.where(User.role == params.role)
    if params.status:
        stmt = stmt.where(User.status == params.status)
    return paginate(session, stmt, params)


@router.patch("/admin/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    body: UserAdminUpdate,
    admin: Annotated[User, Depends(require_role(Role.ADMIN))],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    if user_id == admin.id:
        # Không để quản trị tự khoá hay tự hạ quyền mình rồi không ai mở lại được.
        raise ApiError(
            status.HTTP_403_FORBIDDEN, "cannot_change_self", "You cannot change your own account"
        )
    user = session.get(User, user_id)
    if user is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "User not found")

    def audit(action: str, details: dict | None = None) -> None:
        session.add(
            AuditLog(
                actor_id=admin.id,
                action=action,
                target_type="user",
                target_id=user.id,
                details=details or {},
            )
        )

    if body.role is not None and body.role != user.role:
        audit("user.change_role", {"from": user.role.value, "to": body.role.value})
        user.role = body.role
    if body.status is not None and body.status != user.status:
        suspending = body.status == AccountStatus.SUSPENDED
        audit("user.suspend" if suspending else "user.reactivate")
        user.status = body.status
        user.suspended_at = datetime.now(UTC) if suspending else None
    session.commit()
    return user
