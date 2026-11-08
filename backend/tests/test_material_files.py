"""Học liệu dạng file (#64): upload, thay file, tải về và xoá, chạy trên PostgreSQL thật."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app import storage
from app.config import settings
from app.main import app
from app.models.courses import Course, CourseStatus, Material, MaterialKind
from app.models.users import Role
from tests.conftest import needs_db
from tests.test_courses import _bearer, _chapter, _course, _lesson, _material, _user

pytestmark = needs_db


@pytest.fixture
def storage_dir(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))
    return tmp_path


@pytest.fixture
def client(db_session, dev_auth, storage_dir) -> TestClient:
    db_session.execute(delete(Course))
    return TestClient(app)


@pytest.fixture
def lesson(db_session):
    teacher = _user(db_session, "teacher", Role.INSTRUCTOR)
    course = _course(db_session, teacher, "files-course")
    lesson = _lesson(db_session, _chapter(db_session, course))
    return teacher, course, lesson


def _upload(
    client, lesson_id, user, name="slides.pdf", data=b"%PDF-1.7", position=1, title="Slides"
):
    return client.post(
        f"/api/lessons/{lesson_id}/materials/file",
        data={"position": str(position), "title": title},
        files={"file": (name, data, "application/octet-stream")},
        headers=_bearer(user),
    )


def test_owner_uploads_a_file_material(client, db_session, lesson, storage_dir):
    teacher, _course_row, lesson_row = lesson

    response = _upload(client, lesson_row.id, teacher, title="  Slides  ")

    assert response.status_code == 201
    body = response.json()
    assert body["kind"] == "file"
    assert body["title"] == "Slides"
    assert body["file_name"] == "slides.pdf"
    assert body["body"] is None and body["url"] is None
    assert "file_key" not in body
    stored = db_session.get(Material, body["id"])
    assert storage.path_of(stored.file_key).read_bytes() == b"%PDF-1.7"
    assert storage.path_of(stored.file_key).is_relative_to(storage_dir)


def test_the_lesson_lists_the_file_material_with_its_name(client, db_session, lesson):
    teacher, _course_row, lesson_row = lesson
    _upload(client, lesson_row.id, teacher)

    materials = client.get(f"/api/lessons/{lesson_row.id}", headers=_bearer(teacher)).json()[
        "materials"
    ]

    assert [(m["kind"], m["file_name"]) for m in materials] == [("file", "slides.pdf")]


def test_text_and_video_materials_have_no_file_name(client, db_session, lesson):
    teacher, _course_row, lesson_row = lesson
    _material(db_session, lesson_row)

    materials = client.get(f"/api/lessons/{lesson_row.id}", headers=_bearer(teacher)).json()[
        "materials"
    ]

    assert materials[0]["file_name"] is None


def test_upload_is_for_the_course_owner_and_admins_only(client, db_session, lesson):
    _teacher, _course_row, lesson_row = lesson
    other = _user(db_session, "other", Role.INSTRUCTOR)
    learner = _user(db_session, "learner")
    admin = _user(db_session, "admin", Role.ADMIN)

    assert _upload(client, lesson_row.id, other).json()["error"]["code"] == "not_course_owner"
    assert _upload(client, lesson_row.id, learner).json()["error"]["code"] == "forbidden_role"
    assert _upload(client, lesson_row.id, admin).status_code == 201


def test_upload_errors(client, db_session, lesson, monkeypatch):
    teacher, _course_row, lesson_row = lesson
    _material(db_session, lesson_row, position=1)
    monkeypatch.setattr(settings, "max_upload_bytes", 4)

    responses = [
        _upload(client, 999_999, teacher, position=2),
        _upload(client, lesson_row.id, teacher, position=1, data=b"ok"),
        _upload(client, lesson_row.id, teacher, position=2, name="a.exe"),
        _upload(client, lesson_row.id, teacher, position=2, data=b"12345"),
        _upload(client, lesson_row.id, teacher, position=2, data=b""),
        _upload(client, lesson_row.id, teacher, position=0, data=b"ok"),
        _upload(client, lesson_row.id, teacher, position=2, title="   "),
    ]

    assert [(r.status_code, r.json()["error"]["code"]) for r in responses] == [
        (404, "not_found"),
        (409, "position_taken"),
        (422, "unsupported_file_type"),
        (413, "file_too_large"),
        (422, "empty_file"),
        (422, "validation_error"),
        (422, "validation_error"),
    ]


def test_a_missing_file_part_is_a_validation_error(client, lesson):
    teacher, _course_row, lesson_row = lesson

    response = client.post(
        f"/api/lessons/{lesson_row.id}/materials/file",
        data={"position": "1", "title": "No file"},
        headers=_bearer(teacher),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_enrolled_learners_owner_and_admin_can_download(client, db_session, lesson):
    teacher, course, lesson_row = lesson
    material_id = _upload(client, lesson_row.id, teacher, name="Bài 1.pdf").json()["id"]
    learner = _user(db_session, "learner")
    admin = _user(db_session, "admin", Role.ADMIN)
    url = f"/api/materials/{material_id}/file"

    before = client.get(url, headers=_bearer(learner))
    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(learner))
    after = client.get(url, headers=_bearer(learner))

    assert (before.status_code, before.json()["error"]["code"]) == (409, "not_enrolled")
    assert after.status_code == 200
    assert after.content == b"%PDF-1.7"
    assert after.headers["content-disposition"].startswith("attachment;")
    assert "B%C3%A0i%201.pdf" in after.headers["content-disposition"]
    assert client.get(url, headers=_bearer(teacher)).status_code == 200
    assert client.get(url, headers=_bearer(admin)).status_code == 200
    assert client.get(url).status_code == 401


def test_a_learner_who_left_cannot_download(client, db_session, lesson):
    teacher, course, lesson_row = lesson
    material_id = _upload(client, lesson_row.id, teacher).json()["id"]
    learner = _user(db_session, "learner")
    client.post(f"/api/courses/{course.id}/enrol", headers=_bearer(learner))
    client.post(f"/api/courses/{course.id}/leave", headers=_bearer(learner))

    response = client.get(f"/api/materials/{material_id}/file", headers=_bearer(learner))

    assert response.json()["error"]["code"] == "not_enrolled"


def test_files_of_an_unpublished_course_stay_hidden(client, db_session, lesson):
    teacher, course, lesson_row = lesson
    material_id = _upload(client, lesson_row.id, teacher).json()["id"]
    course.status = CourseStatus.UNPUBLISHED
    db_session.flush()
    other = _user(db_session, "other", Role.INSTRUCTOR)

    hidden = client.get(f"/api/materials/{material_id}/file", headers=_bearer(other))
    missing = client.get("/api/materials/999999/file", headers=_bearer(other))

    assert (hidden.status_code, hidden.json()["error"]["code"]) == (404, "not_found")
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not_found")
    assert (
        client.get(f"/api/materials/{material_id}/file", headers=_bearer(teacher)).status_code
        == 200
    )


def test_a_text_material_has_no_file_to_download(client, db_session, lesson):
    teacher, _course_row, lesson_row = lesson
    text = _material(db_session, lesson_row)

    response = client.get(f"/api/materials/{text.id}/file", headers=_bearer(teacher))

    assert (response.status_code, response.json()["error"]["code"]) == (404, "not_found")


def test_owner_replaces_the_file_and_the_old_bytes_are_removed(client, db_session, lesson):
    teacher, _course_row, lesson_row = lesson
    material_id = _upload(client, lesson_row.id, teacher).json()["id"]
    old_key = db_session.get(Material, material_id).file_key

    response = client.put(
        f"/api/materials/{material_id}/file",
        files={"file": ("slides-v2.pdf", b"%PDF-2.0", "application/pdf")},
        headers=_bearer(teacher),
    )

    assert response.status_code == 200
    assert response.json()["file_name"] == "slides-v2.pdf"
    assert not storage.path_of(old_key).exists()
    download = client.get(f"/api/materials/{material_id}/file", headers=_bearer(teacher))
    assert download.content == b"%PDF-2.0"


def test_only_a_file_material_can_have_its_file_replaced(client, db_session, lesson):
    teacher, _course_row, lesson_row = lesson
    text = _material(db_session, lesson_row)
    other = _user(db_session, "other", Role.INSTRUCTOR)

    def put(material_id, user):
        return client.put(
            f"/api/materials/{material_id}/file",
            files={"file": ("a.pdf", b"x", "application/pdf")},
            headers=_bearer(user),
        )

    assert put(text.id, teacher).json()["error"]["code"] == "not_a_file_material"
    assert put(999_999, teacher).json()["error"]["code"] == "not_found"
    assert put(text.id, other).json()["error"]["code"] == "not_course_owner"


def test_deleting_a_file_material_removes_its_bytes(client, db_session, lesson):
    teacher, _course_row, lesson_row = lesson
    material_id = _upload(client, lesson_row.id, teacher).json()["id"]
    key = db_session.get(Material, material_id).file_key

    response = client.delete(f"/api/materials/{material_id}", headers=_bearer(teacher))

    assert response.status_code == 204
    assert not storage.path_of(key).exists()


def test_the_json_routes_cannot_create_or_convert_file_materials(client, db_session, lesson):
    teacher, _course_row, lesson_row = lesson
    text = _material(db_session, lesson_row, position=1)
    file_id = _upload(client, lesson_row.id, teacher, position=2).json()["id"]

    create = client.post(
        f"/api/lessons/{lesson_row.id}/materials",
        json={"position": 3, "kind": "file", "title": "x"},
        headers=_bearer(teacher),
    )
    to_file = client.patch(
        f"/api/materials/{text.id}", json={"kind": "file", "body": None}, headers=_bearer(teacher)
    )
    from_file = client.patch(
        f"/api/materials/{file_id}",
        json={"kind": "text", "body": "# now text"},
        headers=_bearer(teacher),
    )
    rename = client.patch(
        f"/api/materials/{file_id}", json={"title": "Renamed"}, headers=_bearer(teacher)
    )

    assert create.json()["error"]["code"] == "invalid_material_content"
    assert to_file.json()["error"]["code"] == "invalid_material_content"
    assert from_file.json()["error"]["code"] == "invalid_material_content"
    assert rename.status_code == 200
    assert rename.json()["file_name"] == "slides.pdf"
    assert db_session.get(Material, file_id).kind == MaterialKind.FILE
