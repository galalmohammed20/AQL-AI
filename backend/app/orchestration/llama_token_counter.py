"""Model-specific token counting through local llama.cpp."""

from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    ProviderUnavailableError,
    ProviderAuthenticationError,
    InvalidProviderResponseError,
)


@dataclass(frozen=True, slots=True)
class LlamaCppTokenCounter:

    base_url: str

    api_key: str | None = field(
        default=None,
        repr=False
    )

    context_window: int = 2048

    transport: httpx.BaseTransport | None = field(
        default=None,
        repr=False
    )

    def __post_init__(self):

        url = urlsplit(self.base_url)

        if (
            url.scheme not in ("http", "https")
            or url.hostname not in ("127.0.0.1", "::1")
            or url.username is not None
            or url.password is not None
            or url.query
            or url.fragment
            or url.path not in ("", "/")
        ):
            raise ValueError("Tokenizer must use local server")

        if (
            type(self.context_window) is not int
            or self.context_window <= 0
        ):
            raise ValueError("Invalid context window")

    @staticmethod
    def _read_json(response: httpx.Response) -> dict:

        response.raise_for_status()

        try:
            data = response.json()

        except ValueError as error:

            raise InvalidProviderResponseError(
                "Invalid tokenizer JSON"
            ) from error

        if not isinstance(data, dict):

            raise InvalidProviderResponseError(
                "Invalid tokenizer response"
            )

        return data

    def __call__(
        self,
        messages: tuple[Message, ...]
    ) -> int:

        headers = {}

        if self.api_key:

            headers["Authorization"] = (
                f"Bearer {self.api_key}"
            )

        payload = [
            {
                "role": message.role,
                "content": message.content
            }
            for message in messages
        ]

        try:

            with httpx.Client(
                base_url=self.base_url,
                headers=headers,
                transport=self.transport,
                timeout=15.0,
                trust_env=False,
                follow_redirects=False
            ) as client:

                props = self._read_json(
                    client.get("/props")
                )

                settings = props.get(
                    "default_generation_settings"
                )

                if not isinstance(settings, dict):

                    raise InvalidProviderResponseError(
                        "Missing server context settings"
                    )

                actual_context = settings.get("n_ctx")

                if (
                    type(actual_context) is not int
                    or actual_context != self.context_window
                ):

                    raise ProviderUnavailableError(
                        "Runtime context does not match token budget"
                    )

                formatted = self._read_json(
                    client.post(
                        "/apply-template",
                        json={"messages": payload}
                    )
                )

                prompt = formatted.get("prompt")

                if not isinstance(prompt, str):

                    raise InvalidProviderResponseError(
                        "Invalid formatted prompt"
                    )

                result = self._read_json(
                    client.post(
                        "/tokenize",
                        json={
                            "content": prompt,
                            "add_special": True,
                            "parse_special": True,
                            "with_pieces": False
                        }
                    )
                )

        except httpx.HTTPStatusError as error:

            if error.response.status_code in (401, 403):

                raise ProviderAuthenticationError(
                    "Tokenizer authentication failed"
                ) from error

            raise ProviderUnavailableError(
                "Tokenizer HTTP request failed"
            ) from error

        except httpx.RequestError as error:

            raise ProviderUnavailableError(
                "Local tokenizer is unavailable"
            ) from error

        tokens = result.get("tokens")

        if (
            not isinstance(tokens, list)
            or not tokens
            or not all(
                type(token) is int and token >= 0
                for token in tokens
            )
        ):

            raise InvalidProviderResponseError(
                "Invalid token IDs"
            )

        return len(tokens)
