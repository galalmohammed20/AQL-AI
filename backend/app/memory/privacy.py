"""Explicit conversation privacy controls."""

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository,
)


class ConversationLifecycle:

    def __init__(
        self,
        repository: SQLiteConversationRepository
    ):

        self.repository = repository

    def delete_conversation(
        self,
        conversation_id: str,
        *,
        confirmed: bool = False
    ) -> None:

        if confirmed is not True:

            raise PermissionError(
                "Conversation deletion requires confirmation"
            )

        self.repository.delete(conversation_id)
