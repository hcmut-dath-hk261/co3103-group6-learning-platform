from fastapi.testclient import TestClient

from app.main import app
from app.models.users import AccountStatus, Role, User
from tests.conftest import needs_db

DOMAIN = "@pagination.test"


def _add_users(session) -> User:
    admin = User(email=f"admin{DOMAIN}", password_hash="x", full_name="Admin", role=Role.ADMIN)
    session.add_all(
        [
            admin,
            User(email=f"an{DOMAIN}", password_hash="x", full_name="Nguyễn Văn An"),
            User(
                email=f"binh{DOMAIN}",
                password_hash="x",
                full_name="Trần Thị Bình",
                status=AccountStatus.SUSPENDED,
            ),
        ]
    )
    session.flush()
    return admin


@needs_db
def test_admin_lists_users_page_by_page(db_session, dev_auth):
    admin = _add_users(db_session)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer dev-{admin.id}"}

    first = client.get(f"/api/admin/users?q={DOMAIN}&page_size=2", headers=headers).json()
    assert first["total"] == 3
    assert first["page"] == 1
    assert len(first["items"]) == 2
    # Giờ luôn ở UTC, bất kể múi giờ của máy chạy PostgreSQL.
    assert first["items"][0]["created_at"].endswith("Z")

    second = client.get(f"/api/admin/users?q={DOMAIN}&page_size=2&page=2", headers=headers).json()
    assert len(second["items"]) == 1
    assert {u["id"] for u in first["items"]}.isdisjoint(u["id"] for u in second["items"])


@needs_db
def test_admin_filters_users(db_session, dev_auth):
    admin = _add_users(db_session)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer dev-{admin.id}"}

    suspended = client.get(f"/api/admin/users?q={DOMAIN}&status=suspended", headers=headers)
    assert [u["full_name"] for u in suspended.json()["items"]] == ["Trần Thị Bình"]

    learners = client.get(f"/api/admin/users?q={DOMAIN}&role=learner", headers=headers).json()
    assert learners["total"] == 2
