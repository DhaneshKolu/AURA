from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "AURA"
    APP_ENV: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str

    JWT_SECRET_KEY: str = Field(min_length=1)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    REDIS_URL: str = "redis://localhost:6379/0"

    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION_NAME: str = "aura_chunks"
    
    OLLAMA_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2:3b"

    EMBEDDING_WARMUP: bool = False
    STUDY_TIMEZONE: str = "Asia/Kolkata"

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
    )


settings = Settings()