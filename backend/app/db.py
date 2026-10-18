from collections.abc import Iterator

from sqlalchemy import CheckConstraint, Enum, MetaData, Table, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# Ép mọi kết nối về UTC, để API trả giờ giống nhau dù PostgreSQL chạy ở máy nào.
engine = create_engine(
    settings.database_url, pool_pre_ping=True, connect_args={"options": "-c timezone=UTC"}
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


# Đặt tên cố định cho index và ràng buộc, để migration sinh ra ở máy ai cũng giống nhau.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Lớp cha của mọi model. Alembic đọc Base.metadata để sinh migration."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


@event.listens_for(Table, "after_parent_attach")
def add_enum_checks(table: Table, metadata: MetaData) -> None:
    """Thêm CHECK cho mọi cột enum lưu dạng VARCHAR, xem str_enum trong app/models/_types.py.

    Chỉ áp cho bảng của app. Bảng Alembic dựng trong migration đã có CHECK ghi tường minh.
    """
    if metadata is not Base.metadata:
        return
    for column in table.columns:
        if isinstance(column.type, Enum) and not column.type.native_enum:
            values = ", ".join(f"'{v}'" for v in column.type.enums)
            table.append_constraint(
                CheckConstraint(f"{column.name} IN ({values})", name=column.name)
            )
