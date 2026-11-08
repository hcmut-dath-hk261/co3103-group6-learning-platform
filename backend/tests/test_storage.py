"""Module lưu file (#64). Không cần database."""

import io
from pathlib import Path

import pytest
from fastapi import UploadFile

from app import storage
from app.config import settings
from app.errors import ApiError


@pytest.fixture(autouse=True)
def storage_dir(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))
    return tmp_path


def _upload(data: bytes, filename: str | None) -> UploadFile:
    return UploadFile(file=io.BytesIO(data), filename=filename)


def test_save_returns_a_key_that_reads_back_the_same_bytes(storage_dir):
    key = storage.save_upload(_upload(b"print('hi')\n", "bai-1.py"))

    assert storage.file_name(key) == "bai-1.py"
    assert storage.path_of(key).read_bytes() == b"print('hi')\n"
    assert storage.path_of(key).is_relative_to(storage_dir)


def test_two_uploads_with_the_same_name_get_different_keys():
    first = storage.save_upload(_upload(b"a", "notes.txt"))
    second = storage.save_upload(_upload(b"b", "notes.txt"))

    assert first != second
    assert storage.path_of(first).read_bytes() == b"a"
    assert storage.path_of(second).read_bytes() == b"b"


@pytest.mark.parametrize(
    ("sent", "kept"),
    [
        ("../../etc/passwd.txt", "passwd.txt"),
        ("C:\\Users\\me\\Bài tập 1.pdf", "Bài tập 1.pdf"),
        ("  report.PDF  ", "report.PDF"),
        ("a\x00b\nc.md", "abc.md"),
    ],
)
def test_the_stored_name_drops_folders_and_control_characters(sent, kept, storage_dir):
    key = storage.save_upload(_upload(b"x", sent))

    assert storage.file_name(key) == kept
    assert storage.path_of(key).parent.parent == storage_dir


@pytest.mark.parametrize("stem", ["a" * 400, "ữ" * 150])
def test_a_very_long_name_is_cut_by_bytes_but_keeps_its_extension(stem):
    key = storage.save_upload(_upload(b"x", stem + ".pdf"))

    name = storage.file_name(key)
    assert len(name.encode()) <= storage.MAX_NAME_BYTES
    assert name.endswith(".pdf")
    assert name.startswith(stem[:10])
    assert storage.path_of(key).read_bytes() == b"x"


@pytest.mark.parametrize("filename", ["virus.exe", "page.html", "noextension", "", None, ".pdf"])
def test_unsupported_or_missing_names_are_refused(filename):
    with pytest.raises(ApiError) as error:
        storage.save_upload(_upload(b"x", filename))

    assert error.value.status_code == 422
    assert error.value.code == "unsupported_file_type"


def test_an_empty_file_is_refused():
    with pytest.raises(ApiError) as error:
        storage.save_upload(_upload(b"", "empty.txt"))

    assert error.value.status_code == 422
    assert error.value.code == "empty_file"


def test_a_file_over_the_limit_is_refused_and_nothing_is_kept(monkeypatch, storage_dir):
    monkeypatch.setattr(settings, "max_upload_bytes", 10)

    assert storage.save_upload(_upload(b"x" * 10, "ok.txt"))
    with pytest.raises(ApiError) as error:
        storage.save_upload(_upload(b"x" * 11, "big.txt"))

    assert error.value.status_code == 413
    assert error.value.code == "file_too_large"
    assert not any(p.name == "big.txt" for p in storage_dir.rglob("*"))


@pytest.mark.parametrize(
    "key", ["", "abc", "../secret.txt", "0" * 32 + "/../x.txt", "0" * 32 + "/a/b.txt", "/etc/x.txt"]
)
def test_a_malformed_key_never_reaches_the_disk(key):
    with pytest.raises(ValueError):
        storage.path_of(key)


def test_download_answers_with_the_bytes_and_the_original_name():
    key = storage.save_upload(_upload(b"%PDF-1.7", "Bài giảng 1.pdf"))

    response = storage.download(key)

    assert Path(response.path).read_bytes() == b"%PDF-1.7"
    assert response.headers["content-disposition"].startswith("attachment;")
    assert (
        "filename*=utf-8''B%C3%A0i%20gi%E1%BA%A3ng%201.pdf"
        in (response.headers["content-disposition"])
    )


def test_download_of_a_missing_file_is_404():
    with pytest.raises(ApiError) as error:
        storage.download("0" * 32 + "/gone.txt")

    assert error.value.status_code == 404
    assert error.value.code == "not_found"


def test_delete_removes_the_file_and_tolerates_a_missing_one(storage_dir):
    key = storage.save_upload(_upload(b"x", "a.txt"))

    storage.delete(key)
    storage.delete(key)

    assert list(storage_dir.iterdir()) == []
