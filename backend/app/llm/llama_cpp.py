"""Local llama.cpp language model provider."""

from collections.abc import Sequence, AsyncGenerator
from contextlib import aclosing
from urllib.parse import urlsplit

import httpx

from backend.app.core.schemas import Message
from backend.app.core.generation_config import GenerationOptions
from backend.app.core.http_client import JsonHttpClient
from backend.app.core.exceptions import (
    InvalidMessageError,
    InvalidProviderResponseError,
    ProviderUnavailableError,
    APIResponseError,
    APIStatusError,
    ProviderAuthenticationError,
)
from backend.app.llm.base import LLMProvider
from backend.app.llm.streaming import stream_completion


class LlamaCppProvider(LLMProvider):

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8081",
        model: str = "qwen2.5-0.5b-instruct",
        http_client: JsonHttpClient | None = None,
        options: GenerationOptions | None = None,
        api_key: str | None = None,
    ) -> None:

        address = urlsplit(base_url)

        if (
            address.scheme not in ("http", "https")
            or address.hostname not in ("127.0.0.1", "::1")
            or address.username is not None
            or address.password is not None
            or address.path not in ("", "/")
            or address.query
            or address.fragment
            or address.port == 0
        ):
            raise ValueError(
                "Local provider requires a loopback URL"
            )

        if not isinstance(model, str) or not model.strip():
            raise ValueError("Model name cannot be empty")

        self.base_url = (
            f"{address.scheme}://{address.netloc}"
        )

        self.model = model.strip()
        self.http_client = http_client
        self.api_key = api_key
        self.options = options or GenerationOptions()

    def generate(
        self,
        messages: Sequence[Message]
    ) -> Message:

        payload = self._build_payload(messages)

        try:
            if self.http_client is not None:

                response = self._request(
                    self.http_client,
                    payload
                )

            else:

                with httpx.Client(trust_env=False) as client:

                    response = self._request(
                        JsonHttpClient(client),
                        payload
                    )

        except APIStatusError as error:

            if error.status_code in (401, 403):

                raise ProviderAuthenticationError(
                    "Local API authentication failed"
                ) from error

            raise ProviderUnavailableError(
                f"Local inference HTTP error: "
                f"{error.status_code}"
            ) from error

        except APIResponseError as error:

            raise InvalidProviderResponseError(
                "Invalid inference API response"
            ) from error

        return self._parse_message(response)

    def _build_payload(
        self,
        messages: Sequence[Message],
        streaming: bool = False,
    ) -> dict:

        if not messages:
            raise InvalidMessageError(
                "Conversation cannot be empty"
            )

        if messages[-1].role != "user":
            raise InvalidMessageError(
                "Last message must be from the user"
            )

        return {
            "model": self.model,
            "messages": [
                {
                    "role": message.role,
                    "content": message.content
                }
                for message in messages
            ],
            **self.options.as_payload(),
            "stream": streaming,
        }

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        client: httpx.AsyncClient | None = None,
    ) -> AsyncGenerator[str, None]:

        payload = self._build_payload(
            messages, streaming=True
        )

        async with aclosing(
            stream_completion(
                f"{self.base_url}/v1/chat/completions",
                payload,
                client,
                api_key=self.api_key,
            )
        ) as chunks:

            async for chunk in chunks:
                yield chunk

    def _request(
        self,
        client: JsonHttpClient,
        payload: dict
    ) -> dict:

        return client.request(
            method="POST",
            url=f"{self.base_url}/v1/chat/completions",
            payload=payload,
            api_key=self.api_key,
            allow_loopback_api_key=True,
        )

    @staticmethod
    def _parse_message(response: dict) -> Message:

        try:

            choices = response["choices"]

            if not isinstance(choices, list) or not choices:
                raise ValueError("Invalid choices")

            message = choices[0]["message"]

            if message["role"] != "assistant":
                raise ValueError("Invalid message role")

            return Message(
                role="assistant",
                content=message["content"]
            )

        except (KeyError, IndexError, TypeError, ValueError) as error:

            raise InvalidProviderResponseError(
                "Malformed assistant response"
            ) from error
