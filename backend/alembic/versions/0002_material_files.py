"""material files

Học liệu dạng file (#64): thêm giá trị 'file' cho materials.kind và cột materials.file_key.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-07 21:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("materials", sa.Column("file_key", sa.String(length=500), nullable=True))
    op.drop_constraint(op.f("ck_materials_kind"), "materials", type_="check")
    op.create_check_constraint(
        op.f("ck_materials_kind"), "materials", "kind IN ('text', 'video', 'file')"
    )


def downgrade() -> None:
    # Bản cũ không có loại 'file'. Bytes trong kho file không bị xoá, chỉ mất dòng trỏ tới chúng.
    op.execute("DELETE FROM materials WHERE kind = 'file'")
    op.drop_constraint(op.f("ck_materials_kind"), "materials", type_="check")
    op.create_check_constraint(op.f("ck_materials_kind"), "materials", "kind IN ('text', 'video')")
    op.drop_column("materials", "file_key")
