from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app
from app.models.users import AccountStatus, Role, User


def _user(user_id: int, role: Role, status: AccountStatus = AccountStatus.ACTIVE) -> User:
    return User(
        id=user_id,
        email=f"user{user_id}@example.com",
        password_hash="not-a-real-hash",
        full_name=f"User {user_id}",
        role=role,
        status=status,
        created_at=datetime(2026, 10, 8, tzinfo=UTC),
    )


class _FakeSession:
    """Đủ cho get_current_user, để test quyền chạy được cả khi máy không có PostgreSQL."""

    def __init__(self, *users: User) -> None:
        self._users = {user.id: user for user in users}

    def get(self, model: type, ident: int) -> User | None:
        return self._users.get(ident)


@pytest.fixture
def client():
    session = _FakeSession(
        _user(1, Role.LEARNER),
        _user(2, Role.ADMIN),
        _user(3, Role.LEARNER, AccountStatus.SUSPENDED),
    )
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def _token(user_id: int) -> dict[str, str]:
    return {"Authorization": f"Bearer dev-{user_id}"}


def test_missing_token_is_401(client):
    response = client.get("/api/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["error"]["code"] == "not_authenticated"


def test_dev_token_is_refused_unless_dev_auth_is_on(client):
    response = client.get("/api/me", headers=_token(1))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


@pytest.mark.parametrize("token", ["1", "dev-", "dev-abc", "dev--1"])
def test_malformed_token_is_401(client, dev_auth, token):
    response = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_unknown_user_is_401(client, dev_auth):
    response = client.get("/api/me", headers=_token(99))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_suspended_account_is_refused(client, dev_auth):
    response = client.get("/api/me", headers=_token(3))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "account_suspended"


def test_me_returns_current_user_without_password_hash(client, dev_auth):
    response = client.get("/api/me", headers=_token(1))
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 1
    assert body["role"] == "learner"
    assert "password_hash" not in body


def test_require_role_refuses_other_roles(client, dev_auth):
    response = client.get("/api/admin/users", headers=_token(1))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden_role"


def test_require_role_refuses_suspended_admin_before_role_check(client, dev_auth):
    client.app.dependency_overrides[get_session] = lambda: _FakeSession(
        _user(4, Role.ADMIN, AccountStatus.SUSPENDED)
    )
    response = client.get("/api/admin/users", headers=_token(4))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "account_suspended"
