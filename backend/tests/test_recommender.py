"""Danh sách mục tiêu cho màn hình đăng ký, chạy trên PostgreSQL thật."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.main import app
from app.models.recommender import Goal
from tests.conftest import needs_db

pytestmark = needs_db


@pytest.fixture
def client(db_session) -> TestClient:
    # Xoá mục tiêu có sẵn trong database, kể cả dữ liệu seed, để kết quả chỉ phụ thuộc vào test.
    db_session.execute(delete(Goal))
    return TestClient(app)


def test_goals_are_public_and_ordered_by_id(client, db_session):
    later = Goal(slug="sql-fundamentals", title="Query data with SQL")
    earlier = Goal(
        slug="python-basics",
        title="Learn Python from scratch",
        description="Variables, loops and functions.",
    )
    db_session.add(earlier)
    db_session.flush()
    db_session.add(later)
    db_session.flush()

    response = client.get("/api/goals")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": earlier.id,
            "slug": "python-basics",
            "title": "Learn Python from scratch",
            "description": "Variables, loops and functions.",
        },
        {
            "id": later.id,
            "slug": "sql-fundamentals",
            "title": "Query data with SQL",
            "description": "",
        },
    ]


def test_goals_is_an_empty_list_before_the_seed(client):
    response = client.get("/api/goals")
    assert response.status_code == 200
    assert response.json() == []
