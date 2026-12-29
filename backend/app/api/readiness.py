"""Provider readiness checks."""

import asyncio
import httpx

from backend.app.llm.base import LLMProvider
from backend.app.llm.echo import EchoProvider
from backend.app.llm.llama_cpp import LlamaCppProvider
from backend.app.core.http_client import prepare_headers


async def llama_ready(
    provider: LlamaCppProvider,
    client: httpx.AsyncClient
) -> bool:

    url = f"{provider.base_url}/v1/models"

    headers = prepare_headers(
        url,
        provider.api_key,
        allow_loopback_api_key=True
    )

    try:
        async with asyncio.timeout(3):

            response = await client.get(
                url,
                headers=headers,
                follow_redirects=False
            )

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, dict):
                return False

            models = data.get("data", [])

            if not isinstance(models, list):
                return False

            return any(
                isinstance(model, dict)
                and model.get("id") == provider.model
                for model in models
            )

    except (httpx.HTTPError, TimeoutError, ValueError):
        return False


async def provider_is_ready(provider: LLMProvider) -> bool:

    if isinstance(provider, EchoProvider):
        return True

    if isinstance(provider, LlamaCppProvider):

        async with httpx.AsyncClient(
            trust_env=False,
            timeout=2.0
        ) as client:

            return await llama_ready(provider, client)

    return False
