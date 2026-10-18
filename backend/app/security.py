"""Băm mật khẩu và ký token đăng nhập. Owner: lead, platform và data."""

import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from app.config import settings

_ALGORITHM = "HS256"

# scrypt có sẵn trong thư viện chuẩn, nên không cần thêm gói băm mật khẩu. Tham số theo OWASP
# Password Storage Cheat Sheet (N=2^14, r=8, p=5, khoảng 16 MiB mỗi lần băm). Tham số được
# ghi luôn vào chuỗi băm, nên sau này tăng lên thì mật khẩu cũ vẫn kiểm tra được.
_N, _R, _P = 2**14, 8, 5


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, _N, _R, _P)
    return f"scrypt${_N}${_R}${_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, hashed: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = hashed.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest)
        actual = _scrypt(password, base64.b64decode(salt), int(n), int(r), int(p))
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)


def create_access_token(user_id: int) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=_ALGORITHM)


def user_id_from_access_token(token: str) -> int | None:
    """Trả về id người dùng, hoặc None nếu token sai chữ ký, hết hạn hay không đúng dạng."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        return None
    sub = claims["sub"]
    return int(sub) if sub.isdigit() else None
