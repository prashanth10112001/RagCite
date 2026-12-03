from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.core.config import settings


SearchMode = Literal["semantic", "keyword", "hybrid"]


class SearchRequest(BaseModel):
    query: str = Field(
        min_length=1,
        max_length=settings.max_query_length,
    )

    mode: SearchMode = "hybrid"

    top_k: int = Field(
        default=settings.retrieval_top_k,
        ge=1,
        le=20,
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Query cannot be empty")

        return value


class SearchResult(BaseModel):
    chunk_id: UUID
    document_id: UUID
    filename: str
    chunk_index: int

    content: str
    source_metadata: dict

    score: float

    vector_score: float | None = None
    keyword_score: float | None = None

    vector_rank: int | None = None
    keyword_rank: int | None = None


class SearchResponse(BaseModel):
    query: str
    mode: SearchMode

    result_count: int
    duration_ms: float

    top_vector_similarity: float | None = None

    results: list[SearchResult]
