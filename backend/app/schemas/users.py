from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.users import AccountStatus, Role
from app.pagination import PageParams

# Chỉ kiểm tra hình dạng chung, không cần thêm gói email-validator. Email được hạ chữ thường để
# An@Example.com và an@example.com là một tài khoản.
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]


class UserOut(BaseModel):
    """Thông tin tài khoản trả cho frontend. Không bao giờ có password_hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: Role
    status: AccountStatus
    goal_id: int | None
    created_at: datetime


class UserListParams(PageParams):
    q: str | None = None
    role: Role | None = None
    status: AccountStatus | None = None


class RegisterIn(BaseModel):
    """Không có trường role: tài khoản tự đăng ký luôn là học viên."""

    email: Email
    password: Annotated[str, StringConstraints(min_length=8, max_length=128)]
    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ]
    goal_id: int | None = None


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class UserAdminUpdate(BaseModel):
    role: Role | None = None
    status: AccountStatus | None = None
