"""Verify real RAG citation persistence."""

import json

from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.memory.runtime import (
    build_persistent_container
)


def main():

    print("AQL AI - Real Citation Persistence")
    print("=" * 50)

    with TemporaryDirectory() as directory:

        root = Path(directory)

        api_key = uuid4().hex + uuid4().hex

        headers = {
            "Authorization": f"Bearer {api_key}"
        }

        project = "aqlprobe" + uuid4().hex[:6]

        expected = "ORCHID-" + uuid4().hex[:4].upper()

        question = (
            f"What is the code for {project}? "
            "Answer briefly and cite the reference as [S1]."
        )

        def container_factory():

            return build_persistent_container(
                database_path=root / "memory.sqlite3",
                provider_name="llama_cpp",
                knowledge_root=root / "documents",
                knowledge_database_path=(
                    root / "knowledge.sqlite3"
                )
            )

        def make_app():

            return create_app(
                container_factory=container_factory,
                api_key=api_key
            )

        print("\n===== FIRST BACKEND SESSION =====")

        records = {}

        with TestClient(make_app()) as client:

            container = client.app.state.container

            document = root / "documents" / "project.txt"

            document.write_text(
                f"The code for {project} is {expected}.",
                encoding="utf-8"
            )

            container.knowledge_service.index_document(
                "project.txt"
            )

            print("Document ingestion: PASSED")

            print("\n===== NORMAL RAG =====")

            response = client.post(
                "/api/v1/chat",
                headers=headers,
                json={
                    "message": question,
                    "use_rag": True,
                    "mode": "local"
                }
            )

            if response.status_code != 200:

                print("Error:", response.text)

            response.raise_for_status()

            result = response.json()

            print("Expected:", expected)
            print("AQL AI:", result["reply"])

            assert expected in result["reply"]
            assert result["rag_status"] == "cited"
            assert result["citations"]

            records[result["conversation_id"]] = {
                "reply": result["reply"],
                "citations": result["citations"]
            }

            print("Normal inference: PASSED")

            print("\n===== STREAMING RAG =====")

            chunks = []
            citations = None
            identifier = None
            event = None

            with client.stream(
                "POST",
                "/api/v1/chat/stream",
                headers=headers,
                json={
                    "message": question,
                    "use_rag": True,
                    "mode": "local"
                }
            ) as response:

                response.raise_for_status()

                for line in response.iter_lines():

                    if line.startswith("event: "):

                        event = line[7:]

                    elif line.startswith("data: "):

                        data = json.loads(line[6:])

                        if event == "delta":

                            chunks.append(data["text"])

                        elif event == "citations":

                            citations = data["citations"]

                            assert data["rag_status"] == "cited"

                        elif event == "done":

                            identifier = data["conversation_id"]

                        elif event == "error":

                            raise RuntimeError(
                                f"Streaming failed: {data}"
                            )

            reply = "".join(chunks)

            print("AQL AI:", reply)

            assert expected in reply
            assert citations
            assert identifier

            records[identifier] = {
                "reply": reply,
                "citations": citations
            }

            print("Streaming inference: PASSED")

        print("\nFirst backend session: CLOSED")

        assert (root / "memory.sqlite3").is_file()

        print("Database persistence: PASSED")

        print("\n===== SECOND BACKEND SESSION =====")

        with TestClient(make_app()) as client:

            for identifier, saved in records.items():

                response = client.get(
                    f"/api/v1/conversations/{identifier}",
                    headers=headers
                )

                response.raise_for_status()

                messages = response.json()["messages"]

                assert len(messages) == 2

                assert messages[0]["content"] == question

                assistant = messages[1]

                assert assistant["role"] == "assistant"

                assert assistant["content"] == saved["reply"]

                assert assistant["rag_status"] == "cited"

                assert assistant["citations"] == (
                    saved["citations"]
                )

                print("\nConversation:", identifier)

                print("Original message: PRESERVED")
                print("Assistant response: RECOVERED")

                for citation in assistant["citations"]:

                    print(
                        "Source:",
                        citation["label"],
                        citation["source"]
                    )

                print("Persistent citations: PASSED")

        print("\nRecovered conversations:", len(records))

        assert len(records) == 2

    print("Temporary databases: CLEANED")
    print("\nReal citation persistence: PASSED")


if __name__ == "__main__":

    main()
