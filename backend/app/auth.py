"""Xác định ai đang gọi API và họ được làm gì.

Bản tạm cho tuần 41: token có dạng "dev-<user_id>" và chỉ được nhận khi DEV_AUTH=true. Khi đăng
nhập thật (#14) xong, chỉ phần đọc token trong get_current_user đổi; route nào đang dùng
CurrentUser hay require_role giữ nguyên.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session
from app.errors import ApiError
from app.models.users import AccountStatus, Role, User

DEV_TOKEN_PREFIX = "dev-"

# auto_error=False để thiếu token cũng ra lỗi đúng định dạng chung, không phải lỗi mặc định.
_bearer = HTTPBearer(auto_error=False, description="Tạm thời dùng token dev-<user_id>")


def _unauthorized(code: str, message: str) -> ApiError:
    return ApiError(
        status.HTTP_401_UNAUTHORIZED, code, message, headers={"WWW-Authenticate": "Bearer"}
    )


def _user_id_from_token(token: str) -> int:
    if not settings.dev_auth:
        raise _unauthorized("invalid_token", "Dev tokens are disabled, set DEV_AUTH=true")
    raw_id = token.removeprefix(DEV_TOKEN_PREFIX)
    if raw_id == token or not raw_id.isdigit():
        raise _unauthorized("invalid_token", "Expected a token of the form dev-<user_id>")
    return int(raw_id)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    if credentials is None:
        raise _unauthorized("not_authenticated", "Missing bearer token")
    user = session.get(User, _user_id_from_token(credentials.credentials))
    if user is None:
        raise _unauthorized("invalid_token", "Token does not match any account")
    # Tiêu chí nghiệm thu: API phải từ chối tài khoản bị khoá, không chỉ giao diện ẩn đi.
    if user.status == AccountStatus.SUSPENDED:
        raise ApiError(status.HTTP_403_FORBIDDEN, "account_suspended", "Account is suspended")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: Role) -> Callable[[User], User]:
    """Dependency chỉ cho các vai trò liệt kê đi qua, trả về người đang gọi."""

    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise ApiError(
                status.HTTP_403_FORBIDDEN, "forbidden_role", "Your role cannot call this endpoint"
            )
        return user

    return check
