"""Cloud adapter for compatible chat completion APIs."""

from collections.abc import Sequence
from typing import Literal

import httpx

from pydantic import SecretStr

from backend.app.routing.usage import (
    CompletionResult,
    parse_reported_usage,
)

from backend.app.core.schemas import Message

from backend.app.llm.cloud import CloudProvider

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)

from backend.app.llm.cloud_errors import (
    CloudAuthenticationError,
    CloudRequestError,
    CloudTransportError,
    CloudRateLimitError,
    CloudUnavailableError,
    CloudResponseError,
)


class ChatCompletionsProvider(CloudProvider):

    def __init__(
        self,
        config: CloudProviderConfig,
        *,
        api_key: str,
        token_limit_field: Literal[
            "max_tokens",
            "max_completion_tokens"
        ] = "max_completion_tokens",
        transport: httpx.BaseTransport | None = None,
    ) -> None:

        super().__init__(config)

        if (
            not isinstance(api_key, str)
            or not api_key
            or any(
                char.isspace()
                or not 33 <= ord(char) <= 126
                for char in api_key
            )
        ):

            raise ValueError("Invalid cloud API key")

        if token_limit_field not in (
            "max_tokens",
            "max_completion_tokens"
        ):

            raise ValueError("Invalid token limit field")

        self._api_key = SecretStr(api_key)

        self.token_limit_field = token_limit_field

        self._transport = transport

    def _build_payload(
        self,
        messages: Sequence[Message]
    ) -> dict:

        messages = tuple(messages)

        if not all(
            isinstance(message, Message)
            for message in messages
        ):

            raise CloudRequestError(
                "Invalid cloud messages"
            )

        roles = tuple(
            message.role
            for message in messages
        )

        # Initial cloud policy: one new user request,
        # optionally preceded by a system message.
        if roles not in (
            ("user",),
            ("system", "user")
        ):

            raise CloudRequestError(
                "Cloud conversation history is disabled"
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
            self.token_limit_field: (
                self.config.max_output_tokens
            ),
            "stream": False,
        }

    @staticmethod
    def _validate_status(status: int) -> None:

        if 200 <= status < 300:

            return

        if status in (401, 403):

            raise CloudAuthenticationError(
                "Cloud authentication failed"
            )

        if status == 429:

            raise CloudRateLimitError(
                "Cloud rate limit exceeded"
            )

        if status in (408, 500, 502, 503, 504):

            raise CloudUnavailableError(
                "Cloud provider is unavailable"
            )

        raise CloudRequestError(
            f"Cloud request rejected: HTTP {status}"
        )

    @staticmethod
    def _parse_response(
        response: httpx.Response
    ) -> Message:

        try:

            data = response.json()

            choice = data["choices"][0]

            message = choice["message"]

            if message["role"] != "assistant":

                raise ValueError("Invalid assistant role")

            if choice.get("finish_reason") not in (
                None,
                "stop",
                "length"
            ):

                raise ValueError(
                    "Unsupported completion type"
                )

            if message.get("tool_calls"):

                raise ValueError(
                    "Tool calling is not implemented"
                )

            return Message(
                role="assistant",
                content=message["content"]
            )

        except (
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError
        ):

            raise CloudResponseError(
                "Invalid cloud completion response"
            ) from None

    def generate_with_usage(
        self,
        messages: Sequence[Message]
    ) -> CompletionResult:

        payload = self._build_payload(messages)

        url = (
            self.config.base_url.rstrip("/")
            + "/chat/completions"
        )

        headers = {
            "Authorization": (
                "Bearer "
                + self._api_key.get_secret_value()
            ),
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        try:

            with httpx.Client(
                timeout=self.config.timeout_seconds,
                transport=self._transport,
                trust_env=False,
                follow_redirects=False
            ) as client:

                response = client.post(
                    url,
                    headers=headers,
                    json=payload
                )

        except httpx.RequestError:

            raise CloudTransportError(
                "Cloud connection failed"
            ) from None

        self._validate_status(
            response.status_code
        )

        message = self._parse_response(response)

        return CompletionResult(
            message=message,
            usage=parse_reported_usage(
                response.json()
            )
        )

    def generate(
        self,
        messages: Sequence[Message]
    ) -> Message:

        return self.generate_with_usage(
            messages
        ).message
