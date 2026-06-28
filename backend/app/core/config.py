"""
Application settings loaded from environment variables.
Uses pydantic-settings for validation and type coercion.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Database ──
    database_url: str = "postgresql+asyncpg://proximity_user:your_password@localhost:5432/proximity_db"

    # ── Redis ──
    redis_url: str = "redis://localhost:6379/0"

    # ── JWT ──
    jwt_secret: str = "change-me-to-a-random-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440  # 24 hours

    # ── Proximity ──
    proximity_radius_meters: int = 100
    location_ttl_seconds: int = 300  # 5 min heartbeat
    cooldown_seconds: int = 1800  # 30 min between notifications for same pair

    # ── Firebase ──
    firebase_credentials_path: str = "./firebase-service-account.json"


settings = Settings()
