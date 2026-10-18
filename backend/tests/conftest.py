import pytest
from sqlalchemy.exc import OperationalError

from app.db import engine


def _database_reachable() -> bool:
    try:
        with engine.connect():
            return True
    except OperationalError:
        return False


needs_db = pytest.mark.skipif(not _database_reachable(), reason="cần PostgreSQL đã chạy migration")
