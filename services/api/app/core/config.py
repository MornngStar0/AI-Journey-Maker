from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "AI Journey Maker"
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = True

    # Database (defaults to PostgreSQL in prod/docker; SQLite dev fallback only when explicitly configured)
    DATABASE_URL: str = "postgresql+psycopg://ajm_user:ajm_dev_password_change_me@localhost:5432/ai_journey_maker"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # Security
    JWT_SECRET_KEY: str = "dev-insecure-secret-key-change-me-at-least-32-bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 15

    # Storage
    STORAGE_BACKEND: str = "local"  # local | s3
    LOCAL_STORAGE_PATH: str = "./local_storage"
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    S3_BUCKET_NAME: str = "ai-journey-maker"
    S3_REGION: str = "us-east-1"
    SIGNED_URL_EXPIRE_SECONDS: int = 300
    MAX_UPLOAD_SIZE_BYTES: int = 536_870_912

    # AI Provider Abstraction (server-side only)
    AI_PROVIDER: str = "local_dev"  # local_dev | openai | gemini | anthropic
    AI_TIMEOUT_SECONDS: int = 60
    AI_MAX_RETRIES: int = 2
    OPENAI_API_KEY: str = Field(default="", repr=False)
    OPENAI_MODEL: str = "gpt-4o-mini"
    GEMINI_API_KEY: str = Field(default="", repr=False)
    GEMINI_MODEL: str = "gemini-2.0-flash"
    ANTHROPIC_API_KEY: str = Field(default="", repr=False)
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-latest"
    WHISPER_MODE: str = "local_dev"
    WHISPER_MODEL: str = "base"

    # Meeting integrations
    ZOOM_CLIENT_ID: str = ""
    ZOOM_CLIENT_SECRET: str = Field(default="", repr=False)
    TEAMS_CLIENT_ID: str = ""
    TEAMS_CLIENT_SECRET: str = Field(default="", repr=False)

    # Telemetry
    OTEL_ENABLED: bool = False
    OTEL_SERVICE_NAME: str = "ai-journey-maker-api"
    OTEL_EXPORTER_OTLP_ENDPOINT: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
