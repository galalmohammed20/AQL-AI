"""Synchronous and asynchronous HTTP clients for AQL AI."""

import asyncio
import httpx

from backend.app.core.exceptions import (
    APIConnectionError,
    APIResponseError,
    APIStatusError,
)


def prepare_headers(
    url: str,
    api_key: str | None = None,
    *,
    allow_loopback_api_key: bool = False,
) -> dict[str, str]:

    target = httpx.URL(url)

    if target.scheme not in ("http", "https") or not target.host:
        raise ValueError("Invalid HTTP URL")

    headers = {"Accept": "application/json"}

    if api_key:
        local_allowed = (
            allow_loopback_api_key
            and target.host in ("127.0.0.1", "::1")
        )

        if target.scheme != "https" and not local_allowed:
            raise ValueError("API keys require HTTPS")

        headers["Authorization"] = f"Bearer {api_key}"

    return headers


def parse_response(response: httpx.Response) -> dict:

    try:
        response.raise_for_status()

    except httpx.HTTPStatusError as error:
        raise APIStatusError(
            error.response.status_code
        ) from error

    try:
        data = response.json()

    except ValueError as error:
        raise APIResponseError(
            "Response is not valid JSON"
        ) from error

    if not isinstance(data, dict):
        raise APIResponseError(
            "Expected a JSON object"
        )

    return data


class JsonHttpClient:

    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def request(
        self,
        method: str,
        url: str,
        payload: dict | None = None,
        api_key: str | None = None,
        *,
        allow_loopback_api_key: bool = False,
    ) -> dict:

        headers = prepare_headers(
            url,
            api_key,
            allow_loopback_api_key=allow_loopback_api_key
        )

        try:
            response = self.client.request(
                method,
                url,
                json=payload,
                headers=headers,
                timeout=30.0,
                follow_redirects=False,
            )

        except httpx.RequestError as error:
            raise APIConnectionError(
                "HTTP connection failed"
            ) from error

        return parse_response(response)


class AsyncJsonHttpClient:

    def __init__(
        self,
        client: httpx.AsyncClient,
        total_timeout: float = 30.0
    ) -> None:

        self.client = client
        self.total_timeout = total_timeout

    async def request(
        self,
        method: str,
        url: str,
        payload: dict | None = None,
        api_key: str | None = None,
    ) -> dict:

        headers = prepare_headers(url, api_key)

        try:
            async with asyncio.timeout(self.total_timeout):

                response = await self.client.request(
                    method,
                    url,
                    json=payload,
                    headers=headers,
                    timeout=30.0,
                    follow_redirects=False,
                )

        except (httpx.RequestError, TimeoutError) as error:
            raise APIConnectionError(
                "Async HTTP connection failed"
            ) from error

        return parse_response(response)
