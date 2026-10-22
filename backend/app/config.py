import secrets

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Cấu hình đọc từ biến môi trường, xem .env.example ở gốc repo."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://app:app@localhost:5432/app"
    # Cho phép token tạm "dev-<user_id>" bên cạnh token đăng nhập thật. Giữ lại cho tới khi seed
    # (#15) có sẵn tài khoản giảng viên và quản trị. Không bật trên staging.
    dev_auth: bool = False
    # Khoá ký token đăng nhập. Staging phải đặt trong .env, nếu không mỗi lần khởi động lại
    # backend là mọi người bị đăng xuất.
    jwt_secret: str = Field(default="", validate_default=True)
    access_token_minutes: int = 60 * 24
    # Mật khẩu ba tài khoản thử mà python -m app.seed tạo (#15). Không ghi cứng trong repo.
    seed_learner_password: str = ""
    seed_instructor_password: str = ""
    seed_admin_password: str = ""

    @field_validator("jwt_secret")
    @classmethod
    def _random_secret_if_unset(cls, value: str) -> str:
        # Để trống thì dùng khoá ngẫu nhiên cho tiến trình này, không bao giờ ký bằng chuỗi rỗng.
        return value or secrets.token_urlsafe(32)


settings = Settings()
