"""Application configuration — loaded from environment variables."""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_NAME: str = "EV Fleet Platform"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/ev_platform"
    DB_ECHO: bool = False

    # Auth
    SECRET_KEY: str = "change-this-to-a-secure-random-string"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    # File uploads
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 10

    # GPS Tracking
    GPS_UPDATE_INTERVAL_SECONDS: int = 10
    GEOFENCE_DEFAULT_RADIUS_KM: float = 5.0

    # Fleet defaults
    LOW_BATTERY_THRESHOLD: int = 20  # percent
    CRITICAL_BATTERY_THRESHOLD: int = 10  # percent

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
