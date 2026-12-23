from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.services.adaptive_memory import archive_suggested


class MemoryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    content: str = Field(
        ...,
        min_length=1,
        max_length=5000,
    )

    memory_type: str = Field(
        default="FACT",
        min_length=1,
        max_length=50,
    )

    importance_score: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
    )


class MemoryUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    content: str | None = Field(
        default=None,
        min_length=1,
        max_length=5000,
    )

    memory_type: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
    )

    importance_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )


class MemoryResponse(BaseModel):
    id: int
    user_id: int
    content: str
    memory_type: str
    importance_score: float
    access_count: int
    created_at: datetime
    updated_at: datetime
    last_accessed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    status: str
    confirmation_count: int
    last_confirmed_at: datetime | None
    superseded_by_id: int | None
    superseded_at: datetime | None = None
    review_ids: list[int] = Field(default_factory=list)
    review_days: int = 180

    @computed_field
    @property
    def suggested_for_archive(self) -> bool:
        return archive_suggested(self, datetime.now(timezone.utc), self.review_days)


class MemorySearchRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=1,
        max_length=5000,
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
    )


class MemorySearchResponse(BaseModel):
    id: int
    content: str
    memory_type: str
    importance_score: float
    access_count: int
    score: float
    priority: float | None
    status: str
    confirmation_count: int
