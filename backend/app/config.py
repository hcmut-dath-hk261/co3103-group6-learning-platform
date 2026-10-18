from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Cấu hình đọc từ biến môi trường, xem .env.example ở gốc repo."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://app:app@localhost:5432/app"
    # Cho phép token tạm "dev-<user_id>" khi đăng nhập thật (#14) chưa xong. Không bật trên staging.
    dev_auth: bool = False


settings = Settings()
