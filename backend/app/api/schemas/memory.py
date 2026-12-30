"""REST API schemas for AQL AI memory."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
)


MemoryKind = Literal["fact", "preference", "note"]


class MemoryCreateRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    content: str = Field(
        min_length=1,
        max_length=2000,
        strict=True
    )

    kind: MemoryKind = "note"

    confirmed: StrictBool

    source_conversation_id: UUID | None = None

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:

        if not value.strip():
            raise ValueError("Content cannot be blank")

        return value


class MemoryUpdateRequest(MemoryCreateRequest):

    kind: MemoryKind | None = None

    source_conversation_id: None = None


class MemoryDeleteRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    confirmed: StrictBool


class MemoryResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    memory_id: UUID
    kind: MemoryKind
    content: str
    created_at: datetime
    updated_at: datetime

    source_conversation_id: UUID | None = None


class MemorySearchRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        min_length=1,
        max_length=4000,
        strict=True
    )

    kind: MemoryKind | None = None

    limit: int = Field(
        default=5,
        ge=1,
        le=10,
        strict=True
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:

        if not value.strip():
            raise ValueError("Query cannot be blank")

        return value


class MemoryMatchResponse(BaseModel):

    memory: MemoryResponse

    score: float
