import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.app.api.app import create_app
from backend.app.core.container import build_container

from backend.app.memory.runtime import (
    build_persistent_container,
)


class TestKnowledgeAPI(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.documents = self.root / "documents"

        self.key = "test-knowledge-api-key"

        def factory():

            return build_persistent_container(
                database_path=self.root / "memory.sqlite3",
                provider_name="echo",
                knowledge_root=self.documents,
                knowledge_database_path=(
                    self.root / "knowledge.sqlite3"
                )
            )

        app = create_app(
            container_factory=factory,
            api_key=self.key
        )

        self.client = TestClient(app)

        self.client.__enter__()

        self.addCleanup(
            self.client.__exit__,
            None, None, None
        )

        self.client.headers["Authorization"] = (
            f"Bearer {self.key}"
        )

        self.url = "/api/v1/knowledge"

        self.write_document("DNS protocol")

    def write_document(self, text, filename="dns.txt"):

        (self.documents / filename).write_text(
            text,
            encoding="utf-8"
        )

    def index(self, **options):

        payload = {
            "filename": "dns.txt",
            "confirmed": True,
            **options
        }

        return self.client.post(
            self.url + "/documents",
            json=payload
        )

    def test_authentication(self):

        self.client.headers.pop("Authorization")

        response = self.client.get(
            self.url + "/stats"
        )

        self.assertEqual(response.status_code, 401)

    def test_unavailable_knowledge_service(self):

        app = create_app(
            container_factory=lambda: build_container(
                provider_name="echo"
            ),
            api_key=self.key
        )

        with TestClient(app) as client:

            response = client.get(
                self.url + "/stats",
                headers={
                    "Authorization": f"Bearer {self.key}"
                }
            )

            self.assertEqual(response.status_code, 503)

    def test_index_requires_confirmation(self):

        response = self.index(confirmed=False)

        self.assertEqual(response.status_code, 403)

    def test_index_document(self):

        response = self.index()

        self.assertEqual(response.status_code, 201)

        self.assertEqual(
            response.json()["source"],
            "dns.txt"
        )

        self.assertEqual(
            response.headers["cache-control"],
            "no-store"
        )

    def test_list_documents(self):

        self.index()

        response = self.client.get(
            self.url + "/documents"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(len(response.json()), 1)

    def test_get_document(self):

        identifier = self.index().json()["document_id"]

        response = self.client.get(
            self.url + f"/documents/{identifier}"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["document_id"],
            identifier
        )

    def test_missing_document(self):

        response = self.client.get(
            self.url + "/documents/" + "a" * 64
        )

        self.assertEqual(response.status_code, 404)

    def test_path_traversal(self):

        response = self.index(
            filename="../private.txt"
        )

        self.assertEqual(response.status_code, 422)

    def test_all_search_modes(self):

        self.index()

        for mode in [
            "keyword",
            "vector",
            "hybrid",
            "reranked"
        ]:

            with self.subTest(mode=mode):

                response = self.client.post(
                    self.url + "/search",
                    json={
                        "query": "DNS",
                        "method": mode
                    }
                )

                self.assertEqual(response.status_code, 200)

                self.assertTrue(response.json())

                self.assertEqual(
                    response.json()[0]["source"],
                    "dns.txt"
                )

    def test_replace_document(self):

        first = self.index().json()["document_id"]

        self.write_document("TCP protocol")

        second = self.index(
            replace_existing=True
        ).json()["document_id"]

        self.assertNotEqual(first, second)

        response = self.client.get(
            self.url + "/documents"
        )

        self.assertEqual(len(response.json()), 1)

    def test_delete_requires_confirmation(self):

        identifier = self.index().json()["document_id"]

        response = self.client.request(
            "DELETE",
            self.url + f"/documents/{identifier}",
            json={"confirmed": False}
        )

        self.assertEqual(response.status_code, 403)

    def test_deletion_preserves_file(self):

        identifier = self.index().json()["document_id"]

        response = self.client.request(
            "DELETE",
            self.url + f"/documents/{identifier}",
            json={"confirmed": True}
        )

        self.assertEqual(response.status_code, 204)

        self.assertTrue(
            (self.documents / "dns.txt").exists()
        )

        response = self.client.get(
            self.url + f"/documents/{identifier}"
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_search_method(self):

        response = self.client.post(
            self.url + "/search",
            json={
                "query": "DNS",
                "method": "unknown"
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_strict_confirmation(self):

        response = self.index(confirmed="true")

        self.assertEqual(response.status_code, 422)

    def test_invalid_pagination(self):

        response = self.client.get(
            self.url + "/documents?limit=0"
        )

        self.assertEqual(response.status_code, 422)

    def test_knowledge_stats(self):

        self.index()

        response = self.client.get(
            self.url + "/stats"
        )

        self.assertEqual(
            response.json(),
            {
                "documents": 1,
                "chunks": 1,
                "embeddings": 1
            }
        )
