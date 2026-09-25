"""Tài khoản và phân quyền. Owner: lead, platform và data."""

import enum
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models._types import Timestamps, str_enum


class Role(enum.StrEnum):
    LEARNER = "learner"
    INSTRUCTOR = "instructor"
    ADMIN = "admin"


class AccountStatus(enum.StrEnum):
    ACTIVE = "active"
    # API phải từ chối tài khoản bị khoá, không chỉ ẩn trên giao diện (tiêu chí nghiệm thu).
    SUSPENDED = "suspended"


class User(Timestamps, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[Role] = mapped_column(str_enum(Role), default=Role.LEARNER)
    status: Mapped[AccountStatus] = mapped_column(
        str_enum(AccountStatus), default=AccountStatus.ACTIVE
    )
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Mục tiêu học viên chọn lúc đăng ký. Cho recommender có tín hiệu trước bài kiểm tra đầu tiên.
    goal_id: Mapped[int | None] = mapped_column(ForeignKey("goals.id", ondelete="SET NULL"))
