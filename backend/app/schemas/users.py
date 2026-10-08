from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.users import AccountStatus, Role
from app.pagination import PageParams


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
