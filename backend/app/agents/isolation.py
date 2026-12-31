"""Process isolation for trusted, predefined tools."""

import json
import os

from backend.app.agents.sandbox import (
    SandboxError,
    build_worker_command
)
import subprocess
import sys

from pathlib import Path
from tempfile import TemporaryDirectory


ALLOWED_OPERATIONS = frozenset({
    "add_numbers",
    "network_info"
})


class IsolatedToolError(RuntimeError):

    pass


def run_worker(
    operation: str,
    arguments: dict
) -> dict:

    if operation not in ALLOWED_OPERATIONS:

        raise IsolatedToolError(
            "Worker operation is not allowed"
        )

    payload = json.dumps(
        {
            "operation": operation,
            "arguments": arguments
        },
        allow_nan=False
    )

    if len(payload.encode("utf-8")) > 8192:

        raise IsolatedToolError(
            "Worker input exceeds limit"
        )

    worker = Path(__file__).with_name(
        "worker.py"
    ).resolve()

    mode = os.environ.get(
        "AQL_AGENT_ISOLATION",
        "process"
    )

    try:

        command = build_worker_command(
            worker,
            mode
        )

    except SandboxError as error:

        raise IsolatedToolError(
            "Worker isolation unavailable"
        ) from error

    with TemporaryDirectory() as directory:

        try:

            result = subprocess.run(
                command,
                input=payload,
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=3,
                cwd=directory,
                env={"LANG": "C.UTF-8"},
                shell=False
            )

        except (
            subprocess.TimeoutExpired,
            OSError
        ) as error:

            raise IsolatedToolError(
                "Worker execution failed"
            ) from error

    if result.returncode != 0:

        raise IsolatedToolError(
            "Worker rejected operation"
        )

    if len(result.stdout.encode("utf-8")) > 65536:

        raise IsolatedToolError(
            "Worker output exceeds limit"
        )

    try:

        output = json.loads(result.stdout)

    except ValueError as error:

        raise IsolatedToolError(
            "Invalid worker response"
        ) from error

    if not isinstance(output, dict):

        raise IsolatedToolError(
            "Invalid worker response type"
        )

    return output
