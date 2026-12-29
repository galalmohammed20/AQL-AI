"""Conversation API schemas."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class MessageResponse(BaseModel):

    role: Literal["user", "assistant", "system"]

    content: str


class ConversationResponse(BaseModel):

    conversation_id: UUID

    messages: list[MessageResponse]
