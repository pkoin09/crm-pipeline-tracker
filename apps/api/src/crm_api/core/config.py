"""API configuration using Pydantic Settings."""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # API Settings
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    API_RELOAD: bool = True
    API_LOG_LEVEL: str = "info"
    API_PREFIX: str = "/api/v1"

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Storage uses crm_core.config; export CRM_STATE_DIR for both CLI and API.

    # Sender Identity (for invoices)
    CRM_SENDER_NAME: str = "PK Technology LLC"
    CRM_SENDER_ADDRESS: str = "123 Main St"
    CRM_SENDER_CITY: str = "Anytown"
    CRM_SENDER_STATE: str = "CA"
    CRM_SENDER_COUNTRY: str = "USA"

    # JWT (for future auth)
    JWT_SECRET_KEY: str = "your-secret-key-here"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60


settings = Settings()