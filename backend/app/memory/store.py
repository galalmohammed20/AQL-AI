"""Persistent JSON conversation repository."""

import json
import os

from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID, uuid4

from backend.app.core.schemas import Conversation
from backend.app.memory.repository import ConversationRepository


class JsonConversationRepository(ConversationRepository):

    def __init__(self, directory: str | Path) -> None:

        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, conversation_id: str) -> Path:

        try:
            if not isinstance(conversation_id, str):
                raise ValueError

            normalized = str(UUID(conversation_id))

            if normalized != conversation_id:
                raise ValueError

        except ValueError:
            raise KeyError("Invalid conversation ID") from None

        return self.directory / f"{normalized}.json"

    def create(self) -> str:

        conversation_id = str(uuid4())

        self._write(
            self._path(conversation_id),
            Conversation()
        )

        return conversation_id

    def get(self, conversation_id: str) -> Conversation:

        path = self._path(conversation_id)

        try:
            data = json.loads(
                path.read_text(encoding="utf-8")
            )

        except FileNotFoundError:
            raise KeyError("Conversation not found") from None

        except ValueError as error:
            raise ValueError(
                "Invalid conversation data"
            ) from error

        conversation = Conversation()

        try:
            if data["version"] != 1:
                raise ValueError("Unsupported data version")

            if not isinstance(data["messages"], list):
                raise ValueError("Invalid message history")

            for item in data["messages"]:
                conversation.add_message(
                    item["role"],
                    item["content"]
                )

        except (TypeError, KeyError, ValueError) as error:
            raise ValueError(
                "Invalid conversation data"
            ) from error

        return conversation

    def save(
        self,
        conversation_id: str,
        conversation: Conversation
    ) -> None:

        path = self._path(conversation_id)

        if not path.is_file():
            raise KeyError("Conversation not found")

        self._write(path, conversation)

    def _write(
        self,
        path: Path,
        conversation: Conversation
    ) -> None:

        data = {
            "version": 1,
            "messages": [
                {
                    "role": message.role,
                    "content": message.content
                }
                for message in conversation.messages
            ]
        }

        temporary = None

        try:
            with NamedTemporaryFile(
                mode="w",
                dir=self.directory,
                encoding="utf-8",
                delete=False
            ) as file:

                temporary = Path(file.name)

                json.dump(
                    data,
                    file,
                    ensure_ascii=False,
                    indent=2
                )

            os.replace(temporary, path)

        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
