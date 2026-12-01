from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = Field(default="TravelFlow AI", alias="TRAVELFLOW_APP_NAME")
    env: str = Field(default="development", alias="TRAVELFLOW_ENV")
    database_url: str = Field(
        default="sqlite:///./travelflow.db",
        alias="TRAVELFLOW_DATABASE_URL",
    )
    cors_origins_raw: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="TRAVELFLOW_CORS_ORIGINS",
    )
    model_provider: str = Field(
        default="deterministic_local",
        alias="TRAVELFLOW_MODEL_PROVIDER",
    )
    api_v1_prefix: str = "/api/v1"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def cors_origins(self) -> List[str]:
        return [
            origin.strip()
            for origin in self.cors_origins_raw.split(",")
            if origin.strip()
        ]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
