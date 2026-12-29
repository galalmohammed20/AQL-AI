"""Experimental asynchronous streaming CLI."""

import asyncio

from contextlib import aclosing

from backend.app.core.container import build_container
from backend.app.core.schemas import Conversation
from backend.app.core.exceptions import AQLAIError
from backend.app.core.stream_chat_service import (
    StreamChatService,
)
from backend.app.llm.llama_cpp import LlamaCppProvider


async def main():

    container = build_container(
        provider_name="llama_cpp"
    )

    provider = container.chat_service.provider

    if not isinstance(provider, LlamaCppProvider):
        raise RuntimeError("Invalid streaming provider")

    service = container.build_stream_service(provider)

    conversation = Conversation()

    print("=====================================")
    print("AQL AI - Streaming Mode")
    print("Provider: LlamaCppProvider")
    print("Type exit to quit.")
    print("=====================================")

    while True:

        try:
            prompt = input("\nYou: ").strip()

        except EOFError:
            break

        if prompt.lower() == "exit":
            break

        if not prompt:
            continue

        print("AQL AI: ", end="", flush=True)

        try:

            async with asyncio.timeout(120):

                async with aclosing(
                    service.stream(conversation, prompt)
                ) as chunks:

                    async for chunk in chunks:

                        print(
                            chunk,
                            end="",
                            flush=True
                        )

            print()

        except (AQLAIError, TimeoutError):

            print(
                "\nError: Generation interrupted. "
                "Conversation history preserved."
            )


if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nGeneration cancelled.")
