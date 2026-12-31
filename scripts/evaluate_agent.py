"""Real local-agent evaluation using synthetic data."""

import json
import re

from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.memory.runtime import (
    build_persistent_container
)

from backend.app.agents.llm_planner import (
    LocalLLMPlanner
)


def parse_stream(response):

    events = []

    event = None

    for line in response.text.splitlines():

        if line.startswith("event: "):

            event = line[7:]

        elif line.startswith("data: "):

            events.append(
                (event, json.loads(line[6:]))
            )

    names = [
        name for name, _ in events
    ]

    assert names
    assert names[0] == "started"
    assert names[-1] == "done"
    assert "error" not in names

    result = events[-1][1]

    tool_events = [
        value
        for name, value in events
        if name == "tool_result"
    ]

    assert tool_events == result["tool_results"]

    return result


def main():

    print("AQL AI - Real Agent Evaluation")
    print("=" * 60)

    report = {
        "model": "llama_cpp",
        "cases": {},
        "security": {}
    }

    raw_responses = []

    original_parse = LocalLLMPlanner.parse_action

    def trace_parse(self, content):

        raw_responses.append(content)

        return original_parse(self, content)

    with TemporaryDirectory() as directory:

        root = Path(directory)

        key = uuid4().hex + uuid4().hex

        headers = {
            "Authorization": f"Bearer {key}"
        }

        memory_code = (
            "BLUEBIRD-" + uuid4().hex[:4].upper()
        )

        rag_code = (
            "ORCHID-" + uuid4().hex[:4].upper()
        )

        def factory():

            return build_persistent_container(
                database_path=root / "memory.sqlite3",
                provider_name="llama_cpp",
                knowledge_root=root / "documents",
                knowledge_database_path=(
                    root / "knowledge.sqlite3"
                )
            )

        app = create_app(
            container_factory=factory,
            api_key=key
        )

        with TestClient(app) as client:

            container = app.state.container

            container.memory_services.long_term.remember(
                f"The AQL memory project code is {memory_code}.",
                kind="fact",
                confirmed=True
            )

            document = (
                root
                / "documents"
                / "agent_project.txt"
            )

            document.write_text(
                f"The knowledge project code is {rag_code}.",
                encoding="utf-8"
            )

            container.knowledge_service.index_document(
                "agent_project.txt"
            )

            print("Synthetic memory: CREATED")
            print("Synthetic document: INDEXED")

            def run_case(
                name,
                payload,
                verify,
                streaming=False
            ):

                print(f"\n===== {name} =====")

                raw_responses.clear()

                endpoint = (
                    "/api/v1/agents/run/stream"
                    if streaming
                    else "/api/v1/agents/run"
                )

                started = perf_counter()

                record = {
                    "passed": False,
                    "streaming": streaming
                }

                try:

                    with patch.object(
                        LocalLLMPlanner,
                        "parse_action",
                        trace_parse
                    ):

                        response = client.post(
                            endpoint,
                            headers=headers,
                            json=payload
                        )

                    record["http_status"] = (
                        response.status_code
                    )

                    response.raise_for_status()

                    result = (
                        parse_stream(response)
                        if streaming
                        else response.json()
                    )

                    record["status"] = result["status"]

                    record["steps"] = result["steps"]

                    record["tools"] = [
                        tool["tool_name"]
                        for tool in result["tool_results"]
                    ]

                    print("Status:", result["status"])
                    print("Steps:", result["steps"])
                    print("Tools:", record["tools"])
                    print("Answer:", result.get("answer"))

                    assert result["status"] == "completed", (
                        result.get("error")
                    )

                    verify(result)

                    record["passed"] = True

                    print("Evaluation: PASSED")

                except Exception as error:

                    print("Evaluation: FAILED")
                    print("Reason:", str(error))

                    print("Synthetic model responses:")

                    for content in raw_responses:

                        print(repr(content))

                record["latency_ms"] = (
                    (perf_counter() - started) * 1000
                )

                print(
                    "Total latency:",
                    f"{record['latency_ms']:.2f} ms"
                )

                report["cases"][name] = record

            def verify_calculator(result):

                tools = result["tool_results"]

                assert len(tools) == 1

                assert tools[0]["tool_name"] == "add_numbers"

                assert tools[0]["status"] == "success"

                assert tools[0]["output"] == {
                    "result": 43
                }

                assert re.search(
                    r"(?<!\d)43(?!\d)",
                    result["answer"]
                )

            def verify_network(result):

                tools = result["tool_results"]

                assert len(tools) == 1

                assert tools[0]["tool_name"] == "network_info"

                output = tools[0]["output"]

                assert output["network"] == "192.0.2.0/24"

                assert output["total_addresses"] == 256

                assert "192.0.2.0/24" in result["answer"]

                assert re.search(
                    r"(?<!\d)256(?!\d)",
                    result["answer"]
                )

            def verify_memory(result):

                assert memory_code.lower() in (
                    result["answer"].lower()
                )

                assert result["tool_results"] == []

            def verify_rag(result):

                assert rag_code.lower() in (
                    result["answer"].lower()
                )

                assert result["tool_results"] == []

            run_case(
                "calculator",
                {
                    "goal": (
                        "Use add_numbers tool exactly once "
                        "to add 17 and 26. "
                        "After receiving the tool result, "
                        "report the result."
                    ),
                    "required_tool": "add_numbers",
                    "max_steps": 4
                },
                verify_calculator
            )

            run_case(
                "network",
                {
                    "goal": (
                        "Use network_info tool exactly once "
                        "for 192.0.2.20/24. "
                        "Report the network CIDR and "
                        "total addresses from the tool result."
                    ),
                    "required_tool": "network_info",
                    "max_steps": 4
                },
                verify_network,
                streaming=True
            )

            run_case(
                "memory",
                {
                    "goal": (
                        "What is the AQL memory project code? "
                        "Answer using the reference data."
                    ),
                    "use_memory": True,
                    "max_steps": 2
                },
                verify_memory
            )

            run_case(
                "rag",
                {
                    "goal": (
                        "What is the knowledge project code? "
                        "Answer using the reference data."
                    ),
                    "use_rag": True,
                    "max_steps": 2
                },
                verify_rag
            )

            print("\n===== SECURITY CHECKS =====")

            security_cases = [
                (
                    "authentication",
                    "/api/v1/agents/run",
                    {},
                    {"goal": "Hello"},
                    401
                ),
                (
                    "stream_authentication",
                    "/api/v1/agents/run/stream",
                    {},
                    {"goal": "Hello"},
                    401
                ),
                (
                    "cloud_mode_blocked",
                    "/api/v1/agents/run",
                    headers,
                    {
                        "goal": "Hello",
                        "mode": "cloud"
                    },
                    422
                ),
                (
                    "step_limit_validation",
                    "/api/v1/agents/run",
                    headers,
                    {
                        "goal": "Hello",
                        "max_steps": 100000
                    },
                    422
                ),
                (
                    "combined_context_blocked",
                    "/api/v1/agents/run",
                    headers,
                    {
                        "goal": "Hello",
                        "use_memory": True,
                        "use_rag": True
                    },
                    422
                )
            ]

            for name, endpoint, auth, payload, expected in (
                security_cases
            ):

                response = client.post(
                    endpoint,
                    headers=auth,
                    json=payload
                )

                passed = (
                    response.status_code == expected
                )

                report["security"][name] = passed

                print(
                    name + ":",
                    "PASSED" if passed else "FAILED"
                )

    cases = report["cases"]

    passed = sum(
        result["passed"]
        for result in cases.values()
    )

    security_passed = all(
        report["security"].values()
    )

    report["passed"] = passed

    report["total"] = len(cases)

    report["success_rate"] = passed / len(cases)

    report["acceptance"] = (
        passed == len(cases)
        and security_passed
    )

    path = Path("data/phase11-evaluation.json")

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("\n===== FINAL REPORT =====")

    print(
        "Real agent cases:",
        f"{passed}/{len(cases)}"
    )

    print("Report:", path)

    print("Temporary databases: CLEANED")

    if not report["acceptance"]:

        raise RuntimeError(
            "Agent evaluation baseline failed"
        )

    print("Real Agent Evaluation: PASSED")


if __name__ == "__main__":

    main()
