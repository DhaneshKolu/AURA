from datetime import datetime

from pydantic import BaseModel, Field


class MemoryCreate(BaseModel):
    content: str = Field(
        ...,
        min_length=1,
        max_length=5000,
    )

    memory_type: str = Field(
        default="FACT",
        max_length=50,
    )

    importance_score: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
    )


class MemoryUpdate(BaseModel):
    content: str | None = Field(
        default=None,
        min_length=1,
        max_length=5000,
    )

    memory_type: str | None = Field(
        default=None,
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

    class Config:
        from_attributes = True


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