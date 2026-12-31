"""Verify real local RAG inference with source citations."""

import secrets

from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.memory.runtime import (
    build_persistent_container,
)


def main():

    print("AQL AI - Real RAG Inference")
    print("=" * 50)

    key = secrets.token_urlsafe(32)

    project = "aqlprobe" + secrets.token_hex(3)

    expected = "ORCHID-" + secrets.token_hex(2).upper()

    question = (
        f"What is the code for {project}? "
        "Answer briefly and cite the reference as [S1]."
    )

    with TemporaryDirectory(
        prefix="aql-rag-verification-"
    ) as directory:

        root = Path(directory)

        documents = root / "documents"

        def factory():

            return build_persistent_container(
                database_path=root / "memory.sqlite3",
                provider_name="llama_cpp",
                knowledge_root=documents,
                knowledge_database_path=(
                    root / "knowledge.sqlite3"
                )
            )

        app = create_app(
            container_factory=factory,
            api_key=key
        )

        with TestClient(app) as client:

            client.headers["Authorization"] = (
                f"Bearer {key}"
            )

            response = client.post(
                "/api/v1/chat",
                json={
                    "message": question,
                    "use_rag": True,
                    "mode": "local"
                }
            )

            response.raise_for_status()

            assert (
                response.json()["rag_status"]
                == "no_references"
            )

            print("Empty knowledge protection: PASSED")

            path = documents / "project.txt"

            path.write_text(
                f"The code for {project} is {expected}.",
                encoding="utf-8"
            )

            response = client.post(
                "/api/v1/knowledge/documents",
                json={
                    "filename": "project.txt",
                    "confirmed": True
                }
            )

            response.raise_for_status()

            document = response.json()

            print("Document ingestion: PASSED")

            response = client.post(
                "/api/v1/knowledge/search",
                json={
                    "query": project,
                    "method": "reranked"
                }
            )

            response.raise_for_status()

            results = response.json()

            assert results

            assert expected in results[0]["text"]

            print("Knowledge retrieval: PASSED")

            print("\n===== REAL LOCAL INFERENCE =====")

            print("Question:", question)

            print("Expected:", expected)

            response = client.post(
                "/api/v1/chat",
                json={
                    "message": question,
                    "use_rag": True,
                    "mode": "auto",
                    "allow_cloud": True,
                    "data_classification": "public"
                }
            )

            print("HTTP status:", response.status_code)

            if not response.is_success:

                print("Error:", response.json())

                response.raise_for_status()

            result = response.json()

            print("AQL AI:", result["reply"])

            assert expected.lower() in result["reply"].lower()

            assert result["rag_status"] == "cited"

            assert (
                response.headers["x-aql-location"]
                == "local"
            )

            print("Real local inference: PASSED")

            print("Cloud privacy policy: PASSED")

            citations = result["citations"]

            assert citations

            for citation in citations:

                assert (
                    citation["document_id"]
                    == document["document_id"]
                )

                assert citation["source"] == "project.txt"

                print(
                    f'Source: [{citation["label"]}]',
                    citation["source"]
                )

            print("Source citation: PASSED")

            identifier = result["conversation_id"]

            history = client.get(
                f"/api/v1/conversations/{identifier}"
            )

            history.raise_for_status()

            messages = history.json()["messages"]

            assert len(messages) == 2

            assert messages[0]["content"] == question

            assert messages[1]["content"] == result["reply"]

            print("Original conversation integrity: PASSED")

    print("\nTemporary database: CLEANED")
    print("Real RAG inference: PASSED")


if __name__ == "__main__":

    main()
