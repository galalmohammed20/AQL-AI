"""End-to-end verification of AQL AI backend."""

import json

from pathlib import Path

import httpx

from backend.app.core.local_auth import read_api_key


BASE_URL = "http://127.0.0.1:8000"


def main():

    key = read_api_key(
        Path.home() / ".config/aql-ai/backend-api.key"
    )

    with httpx.Client(
        base_url=BASE_URL,
        trust_env=False,
        timeout=120.0,
        follow_redirects=False
    ) as client:

        health = client.get("/health")
        health.raise_for_status()

        assert health.json()["status"] == "ok"

        print("Health check: PASSED")

        ready = client.get("/ready")
        ready.raise_for_status()

        assert ready.json()["status"] == "ready"

        print("Provider readiness: PASSED")

        unauthorized = client.post(
            "/api/v1/chat",
            json={"message": "Hello"}
        )

        assert unauthorized.status_code == 401

        print("Authentication protection: PASSED")

        client.headers["Authorization"] = f"Bearer {key}"

        response = client.post("/api/v1/conversations")
        response.raise_for_status()

        identifier = response.json()["conversation_id"]

        print("Conversation creation: PASSED")

        response = client.post(
            "/api/v1/chat",
            json={
                "message": "Explain DNS briefly.",
                "conversation_id": identifier
            }
        )

        response.raise_for_status()

        reply = response.json()["reply"]

        assert reply.strip()

        print("Normal chat: PASSED")

        chunks = []
        event = None
        done = False

        with client.stream(
            "POST",
            "/api/v1/chat/stream",
            json={
                "message": "Explain TCP briefly.",
                "conversation_id": identifier
            }
        ) as stream:

            stream.raise_for_status()

            for line in stream.iter_lines():

                if not line:
                    event = None
                    continue

                if line.startswith("event: "):
                    event = line[7:]

                elif line.startswith("data: "):

                    data = json.loads(line[6:])

                    if event == "delta":
                        chunks.append(data["text"])

                    elif event == "done":

                        assert data["conversation_id"] == identifier

                        done = True

                    elif event == "error":
                        raise RuntimeError("Streaming failed")

        streamed_reply = "".join(chunks)

        assert done
        assert streamed_reply.strip()

        print("Streaming chat: PASSED")
        print("Received chunks:", len(chunks))

        history = client.get(
            f"/api/v1/conversations/{identifier}"
        )

        history.raise_for_status()

        messages = history.json()["messages"]

        assert len(messages) == 4
        assert messages[1]["content"] == reply
        assert messages[3]["content"] == streamed_reply

        print("Conversation history: PASSED")

        mode = (
            "Echo development mode"
            if reply.startswith("Echo:")
            else "Non-Echo response received"
        )

        print("Response mode:", mode)

    print("\nBackend integration: PASSED")


if __name__ == "__main__":
    main()
