from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    max_page_size: int = Field(default=100, ge=1)
    max_request_body_bytes: int = Field(default=1_048_576, ge=1)

    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "smarthire"
    db_password: str = "smarthire"
    db_name: str = "smarthire"

    jwt_secret_key: str = Field(min_length=32)
    access_token_expire_minutes: int = Field(default=60, ge=1)

    max_active_applications_per_candidate: int = Field(default=10, ge=1)

    temporal_address: str = "localhost:7233"
    temporal_namespace: str = "default"
    temporal_connect_timeout_seconds: float = Field(default=5.0, gt=0)
    job_publication_task_queue: str = "job-publication"


@lru_cache
def get_settings() -> Settings:
    return Settings.model_validate({})
