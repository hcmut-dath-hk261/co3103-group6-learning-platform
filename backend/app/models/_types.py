import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, func
from sqlalchemy.orm import Mapped, mapped_column


def str_enum(enum_cls: type[enum.Enum]) -> Enum:
    """Lưu enum dạng VARCHAR thay vì kiểu ENUM của PostgreSQL.

    Thêm giá trị mới chỉ cần sửa CHECK trong migration, không phải ALTER TYPE. CHECK do
    add_enum_checks trong app/db.py thêm vào bảng, không để Enum tự tạo, vì Alembic
    autogenerate sẽ sinh trùng ràng buộc.
    """
    return Enum(
        enum_cls,
        native_enum=False,
        create_constraint=False,
        length=32,
        values_callable=lambda e: [m.value for m in e],
        name=enum_cls.__name__.lower(),
    )


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Timestamps(CreatedAt):
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
