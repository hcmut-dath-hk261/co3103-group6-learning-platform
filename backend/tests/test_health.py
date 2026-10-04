import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db import engine, get_session
from app.main import app


class _BrokenSession:
    def execute(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def _database_reachable() -> bool:
    try:
        with engine.connect():
            return True
    except OperationalError:
        return False


def test_health_reports_unreachable_database():
    app.dependency_overrides[get_session] = lambda: _BrokenSession()
    try:
        response = TestClient(app).get("/api/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503
    assert response.json()["database"] == "unreachable"


@pytest.mark.skipif(not _database_reachable(), reason="cần PostgreSQL đang chạy")
def test_health_with_real_database():
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
