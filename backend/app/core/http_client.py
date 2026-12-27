"""Reusable HTTP JSON client for AQL AI."""

import httpx

from backend.app.core.exceptions import (
    APIConnectionError,
    APIResponseError,
    APIStatusError,
)


class JsonHttpClient:

    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def request(
        self,
        method: str,
        url: str,
        payload: dict | None = None,
        api_key: str | None = None,
    ) -> dict:

        target = httpx.URL(url)

        if target.scheme not in ("http", "https") or not target.host:
            raise ValueError("Invalid HTTP URL")

        headers = {
            "Accept": "application/json"
        }

        if api_key:
            if target.scheme != "https":
                raise ValueError("API keys require HTTPS")

            headers["Authorization"] = f"Bearer {api_key}"

        try:
            response = self.client.request(
                method,
                url,
                json=payload,
                headers=headers,
                timeout=30.0,
                follow_redirects=False,
            )

            response.raise_for_status()

        except httpx.HTTPStatusError as error:
            raise APIStatusError(
                error.response.status_code
            ) from error

        except httpx.RequestError as error:
            raise APIConnectionError(
                "HTTP connection failed"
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
