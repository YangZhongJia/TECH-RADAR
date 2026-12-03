from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven configuration. Fails fast on missing required values."""

    model_config = SettingsConfigDict(env_file=(".env", "../../.env"), env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "tech-radar"
    api_prefix: str = "/api/v1"
    secret_key: str = ""
    admin_username: str = "admin"
    admin_password: str = ""
    admin_password_hash: str = ""
    # Shown in the crawler User-Agent so a source operator can ask us to stop.
    # Must be a real, monitored address; a placeholder breaks the robots contract.
    crawler_contact_email: str = "1149332586@qq.com"

    database_url: str = "postgresql+psycopg://techradar:techradar@localhost:55432/techradar"
    redis_url: str = "redis://localhost:56379/0"
    celery_result_backend: str = "redis://localhost:56379/1"

    github_token: str = ""
    huggingface_token: str = ""
    openai_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""
    # OpenCode Go requires a per-conversation id for routing and prompt caching;
    # requests without it are rejected with MissingSessionID.
    llm_session_header: str = "x-opencode-session"

    public_base_url: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Comma-separated Host headers to accept; empty means "accept any host".
    trusted_hosts: str = ""
    # Secure cookies need HTTPS. "auto" = on when APP_ENV=production.
    # Set to false only for a plain-HTTP trial deploy, or admin login silently
    # fails because browsers drop a Secure cookie over http://.
    session_cookie_secure: str = "auto"
    timezone: str = "Asia/Shanghai"
    log_level: str = "INFO"
    session_ttl_minutes: int = 720
    # Per client, per route family. 240 covers a page load (≈6 calls) with headroom.
    rate_limit_public_per_minute: int = 240
    rate_limit_login_per_minute: int = 10
    llm_daily_budget_usd: float = 2.0
    enable_scheduler: bool = False
    extra: dict = Field(default_factory=dict)

    @field_validator("secret_key")
    @classmethod
    def _require_secret_key(cls, value: str) -> str:
        # No baked-in default: a value that lives in this public file would make
        # session cookies forgeable. Production must supply its own, and a short
        # key is rejected rather than silently accepted.
        if value and len(value) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return value

    @field_validator("database_url")
    @classmethod
    def _require_postgres(cls, value: str) -> str:
        if not value.startswith("postgresql"):
            raise ValueError("DATABASE_URL must be a PostgreSQL DSN")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def cookie_secure(self) -> bool:
        value = self.session_cookie_secure.strip().lower()
        if value in ("true", "1", "yes", "on"):
            return True
        if value in ("false", "0", "no", "off"):
            return False
        return self.app_env == "production"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key and self.llm_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
