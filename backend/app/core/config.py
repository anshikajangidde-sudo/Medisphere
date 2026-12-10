import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_ENV = BASE_DIR.parent / ".env"


def _default_database_url() -> str:
    # Vercel serverless functions have a read-only filesystem outside /tmp.
    if os.getenv("VERCEL"):
        return "sqlite:////tmp/medisphere.db"
    return f"sqlite:///{(BASE_DIR / 'medisphere.db').as_posix()}"


class Settings(BaseSettings):
    app_name: str = "Medisphere"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"

    secret_key: str = "dev-only-change-me-medisphere-secret-key-32-chars"
    access_token_expire_minutes: int = 480
    algorithm: str = "HS256"

    database_url: str = _default_database_url()
    auto_init_demo_db: bool = bool(os.getenv("VERCEL"))
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Operational baselines
    queue_avg_consultation_minutes: int = 15
    queue_stale_minutes: int = 60
    inventory_expiry_warning_days: int = 30
    alert_escalation_minutes: int = 15

    # Auth rate limiting (requests per window per client key)
    auth_rate_limit_attempts: int = 20
    auth_rate_limit_window_seconds: int = 60

    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV) if ROOT_ENV.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = os.getenv(env_key)
            if host:
                origin = host if host.startswith("http") else f"https://{host}"
                if origin not in origins:
                    origins.append(origin)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
