"""Asynchronous SSE streaming for local inference."""

import json

from collections.abc import AsyncGenerator

import httpx
from backend.app.core.http_client import prepare_headers

from backend.app.core.exceptions import (
    APIConnectionError,
    InvalidProviderResponseError,
    ProviderUnavailableError,
    ProviderAuthenticationError,
)


async def stream_completion(
    url: str,
    payload: dict,
    client: httpx.AsyncClient | None = None,
    api_key: str | None = None,
) -> AsyncGenerator[str, None]:

    owns_client = client is None

    if client is None:
        client = httpx.AsyncClient(trust_env=False)

    try:

        async with client.stream(
            "POST",
            url,
            json=payload,
            headers={
                **prepare_headers(
                    url,
                    api_key,
                    allow_loopback_api_key=True
                ),
                "Accept": "text/event-stream"
            },
            timeout=30.0,
            follow_redirects=False,
        ) as response:

            response.raise_for_status()

            content_type = response.headers.get(
                "content-type", ""
            )

            if not content_type.lower().startswith(
                "text/event-stream"
            ):
                raise InvalidProviderResponseError(
                    "Expected an SSE response"
                )

            data_lines = []

            async for line in response.aiter_lines():

                if line.startswith("data:"):

                    value = line[5:]

                    if value.startswith(" "):
                        value = value[1:]

                    data_lines.append(value)
                    continue

                if line or not data_lines:
                    continue

                data = "\n".join(data_lines)
                data_lines.clear()

                if data.strip() == "[DONE]":
                    return

                try:

                    event = json.loads(data)

                    choices = event["choices"]

                    if not isinstance(choices, list):
                        raise ValueError("Invalid choices")

                    if not choices:
                        continue

                    delta = choices[0]["delta"]

                    role = delta.get("role")

                    if role not in (None, "assistant"):
                        raise ValueError("Invalid role")

                    content = delta.get("content")

                    if content is not None:

                        if not isinstance(content, str):
                            raise ValueError("Invalid content")

                        if content:
                            yield content

                except (
                    ValueError,
                    KeyError,
                    IndexError,
                    TypeError,
                    AttributeError,
                ) as error:

                    raise InvalidProviderResponseError(
                        "Invalid streaming event"
                    ) from error

            raise InvalidProviderResponseError(
                "Stream ended without completion marker"
            )

    except httpx.HTTPStatusError as error:

        if error.response.status_code in (401, 403):

            raise ProviderAuthenticationError(
                "Local API authentication failed"
            ) from error

        raise ProviderUnavailableError(
            f"Local inference HTTP error: "
            f"{error.response.status_code}"
        ) from error

    except httpx.RequestError as error:

        raise APIConnectionError(
            "Streaming connection failed"
        ) from error

    finally:

        if owns_client:
            await client.aclose()
