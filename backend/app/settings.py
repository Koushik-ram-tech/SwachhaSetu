from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE if _ENV_FILE.exists() else None,
        extra="ignore",
    )

    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    jwt_audience: str = "authenticated"
    cors_origins: str
    database_url: str = ""
    complaint_daily_limit: int = 20
    detection_enabled: bool = False
    detection_checkpoint: str = ""
    detection_device: str = "cpu"
    detection_timeout_seconds: int = 90
    detection_max_attempts: int = 3
    detection_poll_seconds: float = 0.4
    detection_worker_id: str = "local-fastapi"
    detection_allowed_emails: str = ""
    duplicate_distance_m: float = 75.0
    duplicate_time_hours: float = 48.0
    duplicate_hamming_max: int = 8
    # Setu AI (D45). Free models only; leave the key empty to use the standard reports alone.
    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemma-4-31b-it:free"
    openrouter_timeout_seconds: float = 40.0
    agent_max_tokens: int = 1600
    # Local demonstrations only: a fixed time of day such as "09:30". Ignored unless Supabase is on localhost.
    demo_clock: str = ""

    @property
    def issuer(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def detection_email_allowlist(self) -> list[str]:
        return [item.strip().lower() for item in self.detection_allowed_emails.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
