from collections.abc import Iterator

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import engine, get_session
from app.main import app


def _database_reachable() -> bool:
    try:
        with engine.connect():
            return True
    except OperationalError:
        return False


needs_db = pytest.mark.skipif(not _database_reachable(), reason="cần PostgreSQL đã chạy migration")


@pytest.fixture
def dev_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bật token tạm dev-<user_id> trong lúc chạy test."""
    monkeypatch.setattr(settings, "dev_auth", True)


@pytest.fixture
def db_session() -> Iterator[Session]:
    """Phiên làm việc với PostgreSQL thật. Mọi thứ test ghi vào đều bị huỷ khi test xong."""
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        app.dependency_overrides[get_session] = lambda: session
        try:
            yield session
        finally:
            app.dependency_overrides.pop(get_session, None)
            session.close()
            transaction.rollback()
