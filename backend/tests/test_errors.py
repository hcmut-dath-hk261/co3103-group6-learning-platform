from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.testclient import TestClient

from app.errors import ApiError, install_error_handlers
from app.main import app
from app.schemas.users import UserListParams


def test_unknown_route_uses_error_envelope():
    response = TestClient(app).get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not Found"}}


def _demo_client() -> TestClient:
    demo = FastAPI()
    install_error_handlers(demo)

    @demo.get("/items")
    def items(params: Annotated[UserListParams, Query()]):
        return []

    @demo.get("/conflict")
    def conflict():
        raise ApiError(409, "already_enrolled", "Already enrolled in this course")

    @demo.get("/crash")
    def crash():
        raise RuntimeError("boom")

    return TestClient(demo, raise_server_exceptions=False)


def test_validation_error_lists_fields():
    response = _demo_client().get("/items?page=0&page_size=500&role=teacher")
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert {f["field"] for f in error["fields"]} == {"query.page", "query.page_size", "query.role"}


def test_api_error_keeps_its_code():
    client = _demo_client()
    assert client.get("/conflict").status_code == 409
    assert client.get("/conflict").json() == {
        "error": {"code": "already_enrolled", "message": "Already enrolled in this course"}
    }


def test_unhandled_error_hides_details():
    crash_response = _demo_client().get("/crash")
    assert crash_response.status_code == 500
    assert crash_response.json()["error"]["code"] == "internal_error"
    assert "boom" not in crash_response.text
