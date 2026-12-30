from pydantic import StrictBool

"""Request and response schemas for the Chat API."""

from uuid import UUID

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

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:

        if not value.strip():
            raise ValueError("Message cannot be blank")

        return value


class ChatResponse(BaseModel):

    model_config = ConfigDict(extra="forbid")

    conversation_id: UUID

    reply: str = Field(
        strict=True,
        min_length=1
    )

    @field_validator("reply")
    @classmethod
    def validate_reply(cls, value: str) -> str:

        if not value.strip():
            raise ValueError("Reply cannot be blank")

        return value
