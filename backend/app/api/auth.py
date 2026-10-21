"""Đăng ký và đăng nhập. Không có endpoint đăng xuất: token không lưu ở server, frontend xoá token
là xong, còn tài khoản bị khoá thì bị chặn ngay ở request kế tiếp vì get_current_user đọc lại
trạng thái mỗi lần."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.exceptions import RequestValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.errors import ApiError
from app.models.recommender import Goal
from app.models.users import AccountStatus, User
from app.schemas.users import LoginIn, RegisterIn, TokenOut, UserOut
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

# Email không tồn tại vẫn tốn một lần băm, để thời gian trả lời không để lộ email nào đã đăng ký.
_DUMMY_HASH = hash_password("not a real password")


def _signed_in(user: User) -> TokenOut:
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


def _email_taken() -> ApiError:
    return ApiError(status.HTTP_409_CONFLICT, "email_taken", "An account with this email exists")


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, session: Annotated[Session, Depends(get_session)]) -> TokenOut:
    if body.goal_id is not None and session.get(Goal, body.goal_id) is None:
        raise RequestValidationError(
            [{"loc": ("body", "goal_id"), "msg": "Unknown goal", "type": "value_error"}]
        )
    if session.scalar(select(User.id).where(func.lower(User.email) == body.email)) is not None:
        raise _email_taken()
    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        full_name=body.full_name,
        goal_id=body.goal_id,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        # Hai người đăng ký cùng một email trong cùng lúc.
        session.rollback()
        raise _email_taken() from None
    return _signed_in(user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, session: Annotated[Session, Depends(get_session)]) -> TokenOut:
    email = body.email.strip().lower()
    user = session.scalar(select(User).where(func.lower(User.email) == email))
    password_ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not password_ok:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "wrong_credentials", "Wrong email or password")
    if user.status == AccountStatus.SUSPENDED:
        raise ApiError(status.HTTP_403_FORBIDDEN, "account_suspended", "Account is suspended")
    return _signed_in(user)
