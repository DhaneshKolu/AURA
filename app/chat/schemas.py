from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

ChatMode = Literal["auto", "general", "study"]


class ChatRequest(BaseModel):
    mode: ChatMode = "auto"
    request_id: UUID | None = None
    question: str = Field(
        min_length=1,
        description="Ask a general question or use the study tools, files and memories.",
    )

    conversation_id: int | None = Field(
        default=None,
        description="Existing conversation ID. If omitted, a new conversation is created.",
    )

    document_id: int | None = Field(
        default=None,
        description="Optional document ID to restrict the question to.",
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum semantic matches or original memories for this request.",
    )


class ChatSource(BaseModel):
    document_id: int
    chunk_id: int
    chunk_index: int
    score: float | None
    filename: str
    content: str


class ExecutionStep(BaseModel):
    tool: str
    method: str | None = None
    source_count: int | None = None
    duration_ms: float
    load_ms: float | None = None
    prompt_ms: float | None = None
    generation_ms: float | None = None
    selected: int | None = None
    chars: int | None = None
    budget: int | None = None


class RoutingTrace(BaseModel):
    intent: str
    via: Literal["encoder", "ollama", "retrieval", "fallback"]
    candidate: str
    # Older saved turns contain the former cosine score.
    similarity: float | None = None
    classifier_score: float | None = None
    margin: float
    duration_ms: float


class ChatResponse(BaseModel):
    routing: RoutingTrace | None = None
    processing_ms: float | None = None
    mode: ChatMode = "auto"
    starter_topic: str | None = None
    message_id: int | None = None
    goal_id: int | None = None
    attempt: dict | None = None
    flashcards: list[dict] | None = None
    quiz: list[dict] | None = None
    steps: list[ExecutionStep] = Field(default_factory=list)
    conversation_id: int
    answer: str
    sources: list[ChatSource]
