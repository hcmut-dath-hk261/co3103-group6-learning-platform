"""Xác định ai đang gọi API và họ được làm gì.

Token là JWT mà /api/auth/login và /api/auth/register trả về. Token tạm "dev-<user_id>" vẫn được
nhận khi DEV_AUTH=true, để thử route bằng vai trò giảng viên hay quản trị khi chưa có seed (#15).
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
from app.security import user_id_from_access_token

DEV_TOKEN_PREFIX = "dev-"

# auto_error=False để thiếu token cũng ra lỗi đúng định dạng chung, không phải lỗi mặc định.
_bearer = HTTPBearer(auto_error=False, description="access_token từ /api/auth/login")


def _unauthorized(code: str, message: str) -> ApiError:
    return ApiError(
        status.HTTP_401_UNAUTHORIZED, code, message, headers={"WWW-Authenticate": "Bearer"}
    )


def _user_id_from_token(token: str) -> int:
    if not token.startswith(DEV_TOKEN_PREFIX):
        user_id = user_id_from_access_token(token)
        if user_id is None:
            raise _unauthorized("invalid_token", "Token is invalid or expired, sign in again")
        return user_id
    if not settings.dev_auth:
        raise _unauthorized("invalid_token", "Dev tokens are disabled, set DEV_AUTH=true")
    raw_id = token.removeprefix(DEV_TOKEN_PREFIX)
    if not raw_id.isdigit():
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


def get_optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: Annotated[Session, Depends(get_session)],
) -> User | None:
    """Cho route public mà người đăng nhập thấy nhiều hơn khách, ví dụ giảng viên xem khoá nháp.

    Không gửi token thì là khách (None). Đã gửi token thì token phải hợp lệ, sai thì 401 như mọi
    route khác, để lỗi không bị nuốt rồi biến thành "không thấy gì".
    """
    if credentials is None:
        return None
    return get_current_user(credentials, session)


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_role(*roles: Role) -> Callable[[User], User]:
    """Dependency chỉ cho các vai trò liệt kê đi qua, trả về người đang gọi."""

    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise ApiError(
                status.HTTP_403_FORBIDDEN, "forbidden_role", "Your role cannot call this endpoint"
            )
        return user

    return check
