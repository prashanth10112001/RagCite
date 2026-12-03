from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.core.config import settings
from app.models.enums import MessageRole, MessageStatus


class ChatRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=settings.max_query_length,
    )

    conversation_id: UUID | None = None

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Question cannot be empty")

        return value


class Citation(BaseModel):
    index: int

    chunk_id: UUID
    document_id: UUID

    filename: str
    content: str
    source_metadata: dict

    score: float
    vector_score: float | None = None


class ConversationResponse(BaseModel):
    id: UUID
    workspace_id: UUID

    title: str

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    id: UUID
    conversation_id: UUID

    role: MessageRole
    content: str
    status: MessageStatus

    sources: list[Citation] = Field(default_factory=list)

    provider: str | None = None
    model: str | None = None
    fallback_used: bool = False

    metrics: dict = Field(default_factory=dict)

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationDetail(ConversationResponse):
    messages: list[MessageResponse]
