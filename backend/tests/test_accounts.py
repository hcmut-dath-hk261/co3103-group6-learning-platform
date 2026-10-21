"""Đăng ký, đăng nhập và khoá tài khoản (#14), chạy trên PostgreSQL thật."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import settings
from app.main import app
from app.models.admin import AuditLog
from app.models.recommender import Goal
from app.models.users import AccountStatus, Role, User
from app.security import hash_password
from tests.conftest import needs_db

pytestmark = needs_db

PASSWORD = "correct horse battery"


@pytest.fixture
def client(db_session) -> TestClient:
    return TestClient(app)


def _register(client: TestClient, email: str = "an@accounts.test", **extra) -> dict:
    body = {"email": email, "password": PASSWORD, "full_name": "Nguyễn Văn An", **extra}
    return client.post("/api/auth/register", json=body)


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _admin_token(client: TestClient, db_session) -> tuple[User, str]:
    admin = User(
        email="admin@accounts.test",
        password_hash=hash_password(PASSWORD),
        full_name="Admin",
        role=Role.ADMIN,
    )
    db_session.add(admin)
    db_session.flush()
    login = client.post("/api/auth/login", json={"email": admin.email, "password": PASSWORD})
    return admin, login.json()["access_token"]


def test_register_creates_a_learner_and_signs_them_in(client):
    response = _register(client, email="  An@Accounts.TEST ", role="admin")
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    # Đăng ký luôn ra học viên, kể cả khi body cố gửi role khác.
    assert body["user"]["role"] == "learner"
    assert body["user"]["email"] == "an@accounts.test"

    me = client.get("/api/me", headers=_bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["id"] == body["user"]["id"]


def test_password_is_never_stored_in_plain_text(client, db_session):
    user_id = _register(client).json()["user"]["id"]
    stored = db_session.get(User, user_id).password_hash
    assert PASSWORD not in stored


def test_register_refuses_an_email_taken_in_another_case(client):
    assert _register(client, email="an@accounts.test").status_code == 201
    response = _register(client, email="AN@accounts.test")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


def test_register_keeps_the_chosen_goal(client, db_session):
    goal = Goal(slug="accounts-test-goal", title="Build a small web service")
    db_session.add(goal)
    db_session.flush()
    response = _register(client, goal_id=goal.id)
    assert response.status_code == 201
    assert response.json()["user"]["goal_id"] == goal.id


def test_register_refuses_an_unknown_goal(client):
    response = _register(client, goal_id=987654)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["fields"][0]["field"] == "body.goal_id"


@pytest.mark.parametrize(
    "override",
    [{"password": "short"}, {"email": "not-an-email"}, {"full_name": "   "}],
)
def test_register_validates_its_body(client, override):
    response = client.post(
        "/api/auth/register",
        json={"email": "an@accounts.test", "password": PASSWORD, "full_name": "An", **override},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_login_with_the_right_password_returns_a_working_token(client):
    user_id = _register(client).json()["user"]["id"]
    response = client.post(
        "/api/auth/login", json={"email": "AN@accounts.test", "password": PASSWORD}
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert client.get("/api/me", headers=_bearer(token)).json()["id"] == user_id


def test_wrong_password_is_refused(client):
    _register(client)
    response = client.post(
        "/api/auth/login", json={"email": "an@accounts.test", "password": "wrong password"}
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "wrong_credentials"


def test_unknown_email_gets_the_same_answer_as_a_wrong_password(client):
    _register(client)
    wrong_password = client.post(
        "/api/auth/login", json={"email": "an@accounts.test", "password": "wrong password"}
    )
    unknown_email = client.post(
        "/api/auth/login", json={"email": "nobody@accounts.test", "password": PASSWORD}
    )
    assert unknown_email.status_code == 401
    # Không để lộ email nào đã có tài khoản.
    assert unknown_email.json() == wrong_password.json()


def test_suspended_account_cannot_log_in(client, db_session):
    user_id = _register(client).json()["user"]["id"]
    db_session.get(User, user_id).status = AccountStatus.SUSPENDED
    db_session.flush()
    response = client.post(
        "/api/auth/login", json={"email": "an@accounts.test", "password": PASSWORD}
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "account_suspended"


def test_token_issued_before_suspension_stops_working(client, db_session):
    body = _register(client).json()
    db_session.get(User, body["user"]["id"]).status = AccountStatus.SUSPENDED
    db_session.flush()
    response = client.get("/api/me", headers=_bearer(body["access_token"]))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "account_suspended"


def test_expired_token_is_refused(client, monkeypatch):
    monkeypatch.setattr(settings, "access_token_minutes", -1)
    token = _register(client).json()["access_token"]
    response = client.get("/api/me", headers=_bearer(token))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_token_signed_with_another_key_is_refused(client, monkeypatch):
    token = _register(client).json()["access_token"]
    monkeypatch.setattr(
        settings, "jwt_secret", "a key the server never used, long enough for HS256"
    )
    response = client.get("/api/me", headers=_bearer(token))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_learner_calling_admin_api_is_forbidden(client):
    body = _register(client).json()
    headers = _bearer(body["access_token"])
    listing = client.get("/api/admin/users", headers=headers)
    update = client.patch(
        f"/api/admin/users/{body['user']['id']}", json={"role": "admin"}, headers=headers
    )
    assert listing.status_code == update.status_code == 403
    assert update.json()["error"]["code"] == "forbidden_role"


def _audit_rows(db_session, target_id: int) -> list[AuditLog]:
    stmt = select(AuditLog).where(AuditLog.target_type == "user", AuditLog.target_id == target_id)
    return list(db_session.scalars(stmt.order_by(AuditLog.id)))


def test_admin_suspends_a_user_and_it_is_audited(client, db_session):
    admin, admin_token = _admin_token(client, db_session)
    learner = _register(client).json()

    response = client.patch(
        f"/api/admin/users/{learner['user']['id']}",
        json={"status": "suspended"},
        headers=_bearer(admin_token),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "suspended"
    assert db_session.get(User, learner["user"]["id"]).suspended_at is not None

    [row] = _audit_rows(db_session, learner["user"]["id"])
    assert (row.actor_id, row.action) == (admin.id, "user.suspend")
    # Từ lúc bị khoá, token cũ của học viên hết dùng được.
    me = client.get("/api/me", headers=_bearer(learner["access_token"]))
    assert me.status_code == 403


def test_admin_reactivates_a_user_and_it_is_audited(client, db_session):
    _, admin_token = _admin_token(client, db_session)
    user_id = _register(client).json()["user"]["id"]
    url = f"/api/admin/users/{user_id}"
    client.patch(url, json={"status": "suspended"}, headers=_bearer(admin_token))

    response = client.patch(url, json={"status": "active"}, headers=_bearer(admin_token))
    assert response.json()["status"] == "active"
    assert db_session.get(User, user_id).suspended_at is None
    assert [r.action for r in _audit_rows(db_session, user_id)] == [
        "user.suspend",
        "user.reactivate",
    ]


def test_admin_changes_a_role_and_it_is_audited(client, db_session):
    _, admin_token = _admin_token(client, db_session)
    user_id = _register(client).json()["user"]["id"]
    response = client.patch(
        f"/api/admin/users/{user_id}", json={"role": "instructor"}, headers=_bearer(admin_token)
    )
    assert response.json()["role"] == "instructor"
    [row] = _audit_rows(db_session, user_id)
    assert row.action == "user.change_role"
    assert row.details == {"from": "learner", "to": "instructor"}


def test_unchanged_fields_write_no_audit_row(client, db_session):
    _, admin_token = _admin_token(client, db_session)
    user_id = _register(client).json()["user"]["id"]
    response = client.patch(
        f"/api/admin/users/{user_id}",
        json={"role": "learner", "status": "active"},
        headers=_bearer(admin_token),
    )
    assert response.status_code == 200
    assert _audit_rows(db_session, user_id) == []


def test_admin_cannot_change_their_own_account(client, db_session):
    admin, admin_token = _admin_token(client, db_session)
    response = client.patch(
        f"/api/admin/users/{admin.id}", json={"status": "suspended"}, headers=_bearer(admin_token)
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "cannot_change_self"


def test_updating_an_unknown_user_is_404(client, db_session):
    _, admin_token = _admin_token(client, db_session)
    response = client.patch(
        "/api/admin/users/987654", json={"status": "suspended"}, headers=_bearer(admin_token)
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
