"""Endpoint mẫu theo docs/api-conventions.md: đăng nhập, phân quyền, lọc, phân trang."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import CurrentUser, require_role
from app.db import get_session
from app.models.users import Role, User
from app.pagination import Page, paginate
from app.schemas.users import UserListParams, UserOut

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
