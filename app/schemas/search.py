from pydantic import BaseModel, Field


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


class SemanticSearchResult(BaseModel):
    document_id: int
    chunk_id: int
    chunk_index: int
    score: float
    filename: str
    content: str


class SemanticSearchResponse(BaseModel):
    results: list[SemanticSearchResult]