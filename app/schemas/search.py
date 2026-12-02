from pydantic import BaseModel, Field, model_validator


class SemanticSearchRequest(BaseModel):
    query: str = Field(
        min_length=1,
        description="Natural language search query.",
    )

    document_id: int | None = Field(
        default=None,
        description="Optional document ID to search within.",
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of relevant chunks to retrieve.",
    )

    @model_validator(mode="before")
    @classmethod
    def accept_chat_question_payload(cls, values):
        if isinstance(values, dict) and "query" not in values:
            question = values.get("question")
            if question is not None:
                values = {**values, "query": question}

        return values


class SemanticSearchResult(BaseModel):
    document_id: int
    chunk_id: int
    chunk_index: int
    score: float
    filename: str
    content: str


class SemanticSearchResponse(BaseModel):
    results: list[SemanticSearchResult]