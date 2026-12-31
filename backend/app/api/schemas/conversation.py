"""Conversation API schemas."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from backend.app.api.schemas.chat import CitationResponse


class MessageResponse(BaseModel):

    role: Literal["user", "assistant", "system"]

    content: str

    citations: list[CitationResponse] | None = None

    rag_status: Literal[
        "cited",
        "no_references",
        "insufficient_context"
    ] | None = None


class ConversationResponse(BaseModel):

    conversation_id: UUID

    messages: list[MessageResponse]
