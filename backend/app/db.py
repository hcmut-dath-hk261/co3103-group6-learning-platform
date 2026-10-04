from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    """Lớp cha của mọi model. Alembic đọc Base.metadata để sinh migration."""


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
