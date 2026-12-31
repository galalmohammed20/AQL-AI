from pydantic import StrictBool

"""Request and response schemas for the Chat API."""

from uuid import UUID
from typing import Literal

from backend.app.routing.schemas import RoutingMode

from backend.app.routing.privacy import DataClassification

from pydantic import BaseModel, ConfigDict, Field, field_validator


MAX_MESSAGE_LENGTH = 4000


class ChatRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    message: str = Field(
        strict=True,
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH
    )

    conversation_id: UUID | None = None

    use_memory: StrictBool = False
    use_rag: StrictBool = False

    mode: RoutingMode = RoutingMode.LOCAL

    allow_cloud: StrictBool = False

    data_classification: DataClassification = (
        DataClassification.UNKNOWN
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:

        if not value.strip():
            raise ValueError("Message cannot be blank")

        return value


class CitationResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    label: str
    document_id: str
    chunk_id: str
    source: str
    start: int
    end: int


class ChatResponse(BaseModel):

    model_config = ConfigDict(extra="forbid")

    conversation_id: UUID

    reply: str = Field(
        strict=True,
        min_length=1
    )

    citations: list[CitationResponse] | None = None

    rag_status: Literal[
        "cited",
        "no_references",
        "insufficient_context"
    ] | None = None

    @field_validator("reply")
    @classmethod
    def validate_reply(cls, value: str) -> str:

        if not value.strip():
            raise ValueError("Reply cannot be blank")

        return value
