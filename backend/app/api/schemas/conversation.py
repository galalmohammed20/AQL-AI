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


from datetime import datetime
from pydantic import ConfigDict, Field, StrictBool, field_validator, model_validator


class ConversationSummary(BaseModel):
    conversation_id: UUID
    title: str
    pinned: bool
    created_at: datetime
    updated_at: datetime


class ConversationList(BaseModel):
    items: list[ConversationSummary]
    has_more: bool
    last_conversation_id: UUID | None


class ConversationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, strict=True, min_length=1, max_length=120)
    pinned: StrictBool | None = None

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value):
        if value is not None:
            value = " ".join(value.split())
            if not value or any(ord(c) < 32 for c in value):
                raise ValueError("Invalid title")
        return value

    @model_validator(mode="after")
    def require_change(self):
        if self.title is None and self.pinned is None:
            raise ValueError("No changes requested")
        return self


class ConversationDelete(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: StrictBool

class ConversationSearch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=160, strict=True)
    limit: int = Field(default=50, ge=1, le=100, strict=True)
    offset: int = Field(default=0, ge=0, le=100000, strict=True)
