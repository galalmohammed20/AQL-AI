"""End-to-end verification of the AQL AI local engine."""

import asyncio

from contextlib import aclosing

import httpx

from backend.app.core.container import build_container
from backend.app.core.schemas import Conversation
from backend.app.core.stream_chat_service import (
    StreamChatService,
)


async def verify_streaming(provider):

    service = StreamChatService(provider)

    conversation = Conversation()

    parts = []

    async with asyncio.timeout(120):

        async with aclosing(
            service.stream(
                conversation,
                "What is DNS? Answer briefly."
            )
        ) as chunks:

            async for chunk in chunks:
                parts.append(chunk)

    assert "".join(parts).strip()

    assert len(conversation.messages) == 2

    print("Authenticated streaming: PASSED")
    print("Streaming history: PASSED")


def main():

    container = build_container(
        provider_name="llama_cpp"
    )

    provider = container.chat_service.provider

    print("=" * 50)
    print("AQL AI - Local Engine Verification")
    print("=" * 50)

    with httpx.Client(
        trust_env=False,
        timeout=30.0
    ) as client:

        health = client.get(
            f"{provider.base_url}/health"
        )

        health.raise_for_status()

        assert health.json()["status"] == "ok"

        print("Server health: PASSED")

        response = client.post(
            f"{provider.base_url}/v1/chat/completions",
            json={
                "model": provider.model,
                "messages": [
                    {"role": "user", "content": "Hello"}
                ],
                "max_tokens": 1,
                "stream": False,
            }
        )

        assert response.status_code == 401

        print("Unauthorized request rejected: PASSED")

    conversation = Conversation()

    message = container.chat_service.send(
        conversation,
        "Introduce yourself briefly."
    )

    assert message.role == "assistant"
    assert message.content.strip()
    assert len(conversation.messages) == 2

    print("Authenticated synchronous inference: PASSED")
    print("Conversation history: PASSED")

    asyncio.run(verify_streaming(provider))

    print("\nLocal AI Engine verification: PASSED")


if __name__ == "__main__":
    main()
