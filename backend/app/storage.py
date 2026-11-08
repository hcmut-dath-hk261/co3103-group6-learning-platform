"""Module lưu file upload (#64), như đã quyết trong docs/data-model.md.

Route chỉ làm việc với file_key: save_upload nhận file từ request và trả về khoá, download trả file
về cho người gọi, delete xoá file. Bytes nằm trong settings.storage_dir, trên staging là một Docker
volume. Khoá có dạng "<32 ký tự hex>/<tên file gốc đã làm sạch>", nên tên gốc đi theo khoá mà
không cần thêm cột, và hai file trùng tên không đè nhau.
"""

import re
import secrets
import shutil
import unicodedata
from pathlib import Path

from fastapi import UploadFile, status
from fastapi.responses import FileResponse

from app.config import settings
from app.errors import ApiError

# Loại file nhận được, theo đuôi file: tài liệu, ảnh, file nén và mã nguồn của các khoá lập trình.
# Không nhận .html và .svg, vì trình duyệt mở được chúng như một trang có script; bài web thì
# nén zip.
ALLOWED_EXTENSIONS = frozenset(
    {
        ".pdf", ".txt", ".md", ".csv", ".json", ".docx", ".pptx", ".xlsx",
        ".png", ".jpg", ".jpeg", ".gif",
        ".zip",
        ".py", ".ipynb", ".java", ".c", ".cpp", ".h", ".js", ".ts", ".sql", ".css",
    }
)  # fmt: skip
# Tính theo byte UTF-8: ext4 giới hạn 255 byte mỗi tên, mà một chữ tiếng Việt có dấu chiếm 2
# đến 3 byte.
MAX_NAME_BYTES = 200
_KEY = re.compile(r"[0-9a-f]{32}/[^/\\\x00]+")
_CHUNK = 1024 * 1024


def _root() -> Path:
    return Path(settings.storage_dir).resolve()


def _clean_name(filename: str | None) -> str:
    # Trình duyệt trên Windows có thể gửi cả đường dẫn; chỉ giữ phần tên.
    name = re.split(r"[/\\]", filename or "")[-1]
    name = "".join(ch for ch in name if unicodedata.category(ch)[0] != "C").strip()
    stem, dot, ext = name.rpartition(".")
    if not dot or not stem or f".{ext.lower()}" not in ALLOWED_EXTENSIONS:
        raise ApiError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "unsupported_file_type",
            f"Allowed file types: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    stem = stem.encode()[: MAX_NAME_BYTES - len(ext) - 1].decode(errors="ignore")
    return f"{stem}.{ext}"


def path_of(key: str) -> Path:
    """Đường dẫn trên đĩa của một khoá. Khoá sai dạng thì ValueError, không bao giờ ra ngoài kho."""
    if not _KEY.fullmatch(key) or key.endswith((".", " ")) or "/.." in key:
        raise ValueError(f"malformed file key: {key!r}")
    return _root() / key


def file_name(key: str) -> str:
    return key.split("/", 1)[1]


def save_upload(upload: UploadFile) -> str:
    """Lưu file upload, trả về file_key. File sai loại, rỗng hoặc quá cỡ thì ApiError."""
    name = _clean_name(upload.filename)
    key = f"{secrets.token_hex(16)}/{name}"
    path = path_of(key)
    path.parent.mkdir(parents=True)
    size = 0
    try:
        with path.open("wb") as out:
            while chunk := upload.file.read(_CHUNK):
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise ApiError(
                        status.HTTP_413_CONTENT_TOO_LARGE,
                        "file_too_large",
                        f"File is larger than {settings.max_upload_bytes} bytes",
                    )
                out.write(chunk)
        if size == 0:
            raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, "empty_file", "File is empty")
    except BaseException:
        shutil.rmtree(path.parent, ignore_errors=True)
        raise
    return key


def download(key: str) -> FileResponse:
    """Trả file về với tên gốc trong Content-Disposition. Route tự kiểm tra quyền trước."""
    path = path_of(key)
    if not path.is_file():
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "File not found")
    return FileResponse(path, filename=file_name(key))


def delete(key: str) -> None:
    """Xoá file của một khoá. File không còn thì thôi, không báo lỗi."""
    shutil.rmtree(path_of(key).parent, ignore_errors=True)
