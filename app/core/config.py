from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "AURA"
    APP_ENV: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str

    JWT_SECRET_KEY: str = Field(min_length=1)
    JWT_ALGORITHM: Literal["HS256", "HS384", "HS512"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, ge=1)

    REDIS_URL: str = "redis://localhost:6379/0"

    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION_NAME: str = "aura_chunks"

    OLLAMA_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2:3b"

    EMBEDDING_WARMUP: bool = False
    SEMANTIC_ROUTING: bool = True
    STUDY_TIMEZONE: str = "Asia/Kolkata"

    @property
    def local_mode(self):
        return self.APP_ENV.lower() in {"dev", "development", "test", "local"}

    @model_validator(mode="after")
    def check_secret(self):
        secret = self.JWT_SECRET_KEY.strip()
        if not secret or (
            not self.local_mode
            and (
                len(secret.encode()) < int(self.JWT_ALGORITHM[2:]) // 8
                or secret.startswith("your-secret-key")
            )
        ):
            raise ValueError("Set a strong, randomly generated JWT signing key.")
        return self

    @field_validator("STUDY_TIMEZONE")
    @classmethod
    def valid_timezone(cls, name):
        try:
            ZoneInfo(name)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Choose an installed IANA study timezone.") from exc
        return name

    MEMORY_DYNAMIC_ALLOCATION: bool = True
    MEMORY_ADAPTIVE_RANKING: bool = True
    MEMORY_CONTEXT_CHARS: int = Field(default=1800, ge=64, le=20000)
    MEMORY_AUTO_CONSOLIDATE: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        hide_input_in_errors=True,
    )


settings = Settings()
