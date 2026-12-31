"""Verify Bubblewrap isolation using synthetic local probes."""

import os
import json
import subprocess

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.agents.isolation import run_worker

from backend.app.agents.sandbox import (
    build_worker_command
)


def main():

    os.environ["AQL_AGENT_ISOLATION"] = "bubblewrap"

    print("AQL AI - Sandbox Verification")
    print("=" * 50)

    result = run_worker(
        "add_numbers",
        {"a": 17, "b": 26}
    )

    assert result == {"result": 43}

    print("Calculator:", result)
    print("Calculator execution: PASSED")

    result = run_worker(
        "network_info",
        {"network": "192.0.2.20/24"}
    )

    assert result["network"] == "192.0.2.0/24"
    assert result["total_addresses"] == 256

    print("Network tool execution: PASSED")

    with TemporaryDirectory() as directory:

        root = Path(directory)

        canary = root / "host-test.txt"

        canary.write_text("SYNTHETIC_TEST_ONLY")

        probe = root / "probe.py"

        probe.write_text(
            "import os, json, socket\n"
            "print(json.dumps({"
            "'host_file_visible': "
            f"os.path.exists({str(canary)!r}),"
            "'network_namespace': "
            "os.readlink('/proc/self/ns/net'),"
            "'interfaces': "
            "[name for _, name in socket.if_nameindex()],"
            "'usr_read_only': "
            "bool(os.statvfs('/usr').f_flag & os.ST_RDONLY)"
            "}))\n"
        )

        command = build_worker_command(
            probe,
            "bubblewrap"
        )

        response = subprocess.run(
            command,
            capture_output=True,
            text=True,
            env={"LANG": "C.UTF-8"},
            timeout=10,
            check=True
        )

        report = json.loads(response.stdout)

        assert report["host_file_visible"] is False

        print("Host test file isolation: PASSED")

        assert report["network_namespace"] != (
            os.readlink("/proc/self/ns/net")
        )

        print("Network namespace separation: PASSED")

        assert set(report["interfaces"]) <= {"lo"}

        print("External network interfaces: ISOLATED")

        assert report["usr_read_only"] is True

        print("Runtime filesystem: READ ONLY")

    print("\nBubblewrap verification: PASSED")


if __name__ == "__main__":
    main()
