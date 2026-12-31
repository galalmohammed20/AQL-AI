"""ASGI request protection for AQL AI."""

import asyncio

from uuid import uuid4

from backend.app.security.audit import (
    SecurityAuditLogger
)

from starlette.responses import JSONResponse

from backend.app.security.request_budget import (
    RequestBudget
)


class APISecurityMiddleware:

    def __init__(
        self,
        app,
        *,
        max_body_bytes: int = 1048576,
        max_requests: int = 120,
        window_seconds: int = 60,
        max_concurrent: int = 8,
        body_timeout: int = 10
    ):

        for value in (max_body_bytes, body_timeout):

            if type(value) is not int or value <= 0:

                raise ValueError("Invalid security limit")

        self.app = app
        self.audit = SecurityAuditLogger()
        self.max_body_bytes = max_body_bytes
        self.body_timeout = body_timeout

        self.budget = RequestBudget(
            max_requests=max_requests,
            window_seconds=window_seconds,
            max_concurrent=max_concurrent
        )

    async def __call__(
        self,
        scope,
        receive,
        send
    ):

        path = scope.get("path", "")

        if (
            scope["type"] != "http"
            or not (
                path == "/api/v1"
                or path.startswith("/api/v1/")
            )
        ):

            await self.app(scope, receive, send)

            return

        request_id = uuid4()

        async def secure_send(message):

            if message["type"] == "http.response.start":

                headers = [
                    (name, value)
                    for name, value in message.get(
                        "headers", []
                    )
                    if name.lower() not in (
                        b"cache-control",
                        b"x-content-type-options",
                        b"x-aql-request-id"
                    )
                ]

                headers.extend([
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (
                        b"x-aql-request-id",
                        str(request_id).encode("ascii")
                    )
                ])

                message = {
                    **message,
                    "headers": headers
                }

            await send(message)

            if message["type"] == "http.response.start":

                self.audit.record_response(
                    request_id,
                    message["status"]
                )

        async def reject(
            status_code,
            detail,
            headers=None
        ):

            response = JSONResponse(
                {"detail": detail},
                status_code=status_code,
                headers=headers
            )

            await response(
                scope,
                receive,
                secure_send
            )

        admission = self.budget.acquire()

        if admission == "rate_limited":

            await reject(
                429,
                "Request rate limit exceeded",
                {
                    "Retry-After": str(
                        self.budget.window_seconds
                    )
                }
            )

            return

        if admission == "capacity_exceeded":

            await reject(
                503,
                "Server capacity exceeded",
                {"Retry-After": "1"}
            )

            return

        try:

            lengths = [
                value
                for name, value in scope.get(
                    "headers", []
                )
                if name.lower() == b"content-length"
            ]

            if len(lengths) > 1:

                await reject(400, "Invalid Content-Length")

                return

            expected_length = None

            if lengths:

                value = lengths[0]

                if not value.isdigit() or len(value) > 20:

                    await reject(
                        400,
                        "Invalid Content-Length"
                    )

                    return

                expected_length = int(value)

                if expected_length > self.max_body_bytes:

                    await reject(413, "Request body too large")

                    return

            body = bytearray()

            try:

                async with asyncio.timeout(
                    self.body_timeout
                ):

                    while True:

                        event = await receive()

                        if event["type"] == "http.disconnect":

                            return

                        if event["type"] != "http.request":

                            await reject(
                                400,
                                "Invalid request event"
                            )

                            return

                        chunk = event.get("body", b"")

                        if (
                            len(body) + len(chunk)
                            > self.max_body_bytes
                        ):

                            await reject(
                                413,
                                "Request body too large"
                            )

                            return

                        body.extend(chunk)

                        if not event.get("more_body", False):

                            break

            except TimeoutError:

                await reject(408, "Request body timeout")

                return

            if (
                expected_length is not None
                and expected_length != len(body)
            ):

                await reject(
                    400,
                    "Request length mismatch"
                )

                return

            buffered_body = bytes(body)

            delivered = False

            async def replay_receive():

                nonlocal delivered

                if not delivered:

                    delivered = True

                    return {
                        "type": "http.request",
                        "body": buffered_body,
                        "more_body": False
                    }

                return await receive()

            await self.app(
                scope,
                replay_receive,
                secure_send
            )

        finally:

            self.budget.release()
