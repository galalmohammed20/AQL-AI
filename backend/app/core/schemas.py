"""Data models for AQL AI chat messages and conversations."""

from dataclasses import dataclass, field
from typing import Literal


type Role = Literal["user", "assistant", "system"]


@dataclass(frozen=True)
class Message:
    role: Role
    content: str

    def __post_init__(self) -> None:
        if self.role not in ("user", "assistant", "system"):
            raise ValueError("Unsupported message role")
        if not isinstance(self.content, str):
            raise TypeError("Message content must be text")
        if not self.content.strip():
            raise ValueError("Message content cannot be blank")


@dataclass
class Conversation:
    messages: list[Message] = field(default_factory=list, init=False)

    def add_message(self, role: Role, content: str) -> Message:
        message = Message(role=role, content=content)
        self.messages.append(message)
        return message

    def last_message(self) -> Message | None:
        return self.messages[-1] if self.messages else None
