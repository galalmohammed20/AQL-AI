"""Streaming orchestration for AQL AI."""

import asyncio
import math

from collections.abc import AsyncGenerator
from contextlib import aclosing
from dataclasses import dataclass, field
from typing import Protocol

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    InvalidProviderResponseError,
)

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)

from backend.app.orchestration.pipeline import (
    RequestPipeline,
)

from backend.app.orchestration.retry_policy import (
    await_with_timeout,
)


class StreamingProvider(Protocol):

    def stream(
        self,
        messages: tuple[Message, ...]
    ) -> AsyncGenerator[str, None]:
        ...


@dataclass(frozen=True, slots=True)
class StreamingOrchestrator:

    provider: StreamingProvider

    pipeline: RequestPipeline = field(
        default_factory=RequestPipeline
    )

    timeout_seconds: float = 120.0

    def __post_init__(self) -> None:

        if (
            not math.isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
        ):
            raise ValueError("Invalid streaming timeout")

    async def stream(
        self,
        request: OrchestrationRequest
    ) -> AsyncGenerator[str, None]:

        prepared = await asyncio.to_thread(
            self.pipeline.prepare,
            request
        )

        loop = asyncio.get_running_loop()

        deadline = loop.time() + self.timeout_seconds

        has_text = False

        async with aclosing(
            self.provider.stream(prepared.messages)
        ) as chunks:

            while True:

                remaining = deadline - loop.time()

                if remaining <= 0:

                    raise TimeoutError(
                        "Streaming deadline exceeded"
                    )

                try:

                    chunk = await await_with_timeout(
                        lambda: anext(chunks),
                        timeout_seconds=remaining
                    )

                except StopAsyncIteration:

                    break

                if not isinstance(chunk, str):

                    raise InvalidProviderResponseError(
                        "Streaming chunk must be text"
                    )

                if not chunk:
                    continue

                if chunk.strip():
                    has_text = True

                yield chunk

        if not has_text:

            raise InvalidProviderResponseError(
                "Empty streaming response"
            )
