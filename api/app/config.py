from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "development"
    debug: bool = True
    database_url: str = "sqlite:///./scoreboard.db"
    jwt_secret: str = "local-only-insecure-secret-change-before-deploy"
    jwt_expire_minutes: int = Field(default=60, gt=0, le=1440)
    api_allowed_origins: str = "http://localhost:8000"
    bootstrap_admin_username: str = ""
    bootstrap_admin_password: str = ""

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env.lower() == "production":
            if self.debug:
                raise ValueError("DEBUG must be false in production")
            if len(self.jwt_secret) < 32 or self.jwt_secret.startswith("local-only-"):
                raise ValueError("JWT_SECRET must be a unique secret of at least 32 characters")
        return self

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.api_allowed_origins.split(",") if origin.strip()]

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.database_url.startswith("postgres://"):
            return self.database_url.replace("postgres://", "postgresql+psycopg://", 1)
        if self.database_url.startswith("postgresql://"):
            return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
