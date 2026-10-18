"""Nhật ký kiểm toán. Owner: lead, platform và data."""

from typing import Any

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models._types import CreatedAt


class AuditLog(CreatedAt, Base):
    """Chỉ thêm, không sửa, không xoá. Ghi mọi hành động quản trị quan trọng."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Giữ log khi tài khoản người thực hiện bị xoá.
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Dạng <đối tượng>.<động từ>, ví dụ user.suspend, course.unpublish, report.resolve.
    action: Mapped[str] = mapped_column(String(64), index=True)
    target_type: Mapped[str] = mapped_column(String(32))
    target_id: Mapped[int | None] = mapped_column(Integer)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
