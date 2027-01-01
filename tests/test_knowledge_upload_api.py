import base64
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.app.api.app import create_app
from backend.app.core.schemas import Message
from backend.app.llm.echo import EchoProvider
from backend.app.memory.runtime import build_persistent_container
from backend.app.rag.knowledge_base import MAX_UPLOAD_BYTES


class TestKnowledgeUpload(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.container = build_persistent_container(
            database_path=self.root/"memory.sqlite3", provider_name="echo",
            knowledge_root=self.root/"documents",
            knowledge_database_path=self.root/"knowledge.sqlite3")
        self.client = self.enterContext(TestClient(create_app(
            lambda: self.container,api_key="upload-test-key")))
        self.client.headers["Authorization"] = "Bearer upload-test-key"
        self.url = "/api/v1/knowledge"

    def upload(self, name="network.md", content=b"DNS resolves domain names.", **extra):
        return self.client.post(self.url+"/documents/upload",json={
            "filename":name,"content_base64":base64.b64encode(content).decode(),
            "confirmed":True,**extra})

    def test_upload_and_search_arabic(self):
        text = "شبكات DNS تحول أسماء النطاقات إلى عناوين IP."
        result = self.upload("شبكات.md",text.encode())
        self.assertEqual(result.status_code,201,result.text)
        data = result.json()
        self.assertEqual(data["source"],"uploads/شبكات.md")
        self.assertEqual(data["size_bytes"],len(text.encode()))
        self.assertEqual(result.headers["cache-control"],"no-store")
        self.assertFalse(list((self.root/"documents").iterdir()))
        search = self.client.post(self.url+"/search",json={"query":"أسماء النطاقات","method":"reranked","limit":5})
        self.assertEqual(search.status_code,200,search.text)
        hit = search.json()[0]
        self.assertEqual(hit["document_id"],data["document_id"])
        chunk = self.client.get(self.url+"/documents/"+hit["document_id"]+"/chunks/"+hit["chunk_id"])
        self.assertEqual(chunk.status_code,200)
        self.assertEqual(chunk.json()["text"],text)
        self.assertEqual(chunk.headers["cache-control"],"no-store")

    def test_auth_and_confirmation(self):
        self.client.headers.pop("Authorization")
        self.assertEqual(self.upload().status_code,401)
        self.assertEqual(self.client.get(self.url+"/documents/"+"a"*64+"/chunks/"+"b"*64).status_code,401)
        self.client.headers["Authorization"]="Bearer upload-test-key"
        self.assertEqual(self.upload(confirmed=False).status_code,403)
        self.assertEqual(self.upload(confirmed="true").status_code,422)
        self.assertEqual(self.container.knowledge_service.stats()["documents"],0)

    def test_unsafe_names_and_formats(self):
        for name in ("../test.txt","/tmp/test.txt","a/b.md","x\\y.txt","x:y.md",".hidden.txt","test.pdf","a\u202eb.txt","x.txt "):
            with self.subTest(name=name):
                self.assertEqual(self.upload(name).status_code,422)
        self.assertEqual(self.container.knowledge_service.stats()["documents"],0)

    def test_bad_bytes_and_bounds(self):
        for content in (b"",b" ",b"\xff",b"hello\x00world",b"x"*(MAX_UPLOAD_BYTES+1)):
            self.assertEqual(self.upload(content=content).status_code,422)
        self.assertEqual(self.upload(content_base64="!!!!").status_code,422)
        self.assertEqual(self.container.knowledge_service.stats()["documents"],0)

    def test_versioning_and_existing_files(self):
        first = self.upload().json()
        same = self.upload().json()
        self.assertEqual(first["document_id"],same["document_id"])
        second = self.upload(content=b"TCP is connection oriented.").json()
        self.assertNotEqual(first["document_id"],second["document_id"])
        self.assertEqual(self.container.knowledge_service.stats()["documents"],2)
        self.assertEqual(len(self.client.get(self.url+"/documents").json()),2)

    def test_chunk_belongs_to_document(self):
        doc = self.upload().json()
        other = self.upload("other.txt",b"TCP reliable stream").json()
        hit = self.client.post(self.url+"/search",json={"query":"DNS","method":"keyword"}).json()[0]
        self.assertEqual(self.client.get(self.url+"/documents/"+other["document_id"]+"/chunks/"+hit["chunk_id"]).status_code,404)
        self.assertEqual(self.client.get(self.url+"/documents/"+doc["document_id"]+"/chunks/not-an-id").status_code,422)

    def test_delete_removes_index_and_preserves_other_versions(self):
        first = self.upload().json()
        other = self.upload(content=b"UDP datagrams.").json()
        hit = self.client.post(self.url+"/search",json={"query":"DNS","method":"keyword"}).json()[0]
        path=self.url+"/documents/"+first["document_id"]
        self.assertEqual(self.client.request("DELETE",path,json={"confirmed":False}).status_code,403)
        self.assertEqual(self.client.request("DELETE",path,json={"confirmed":True}).status_code,204)
        self.assertEqual(self.client.get(path+"/chunks/"+hit["chunk_id"]).status_code,404)
        self.assertEqual(self.client.get(self.url+"/documents/"+other["document_id"]).status_code,200)

    def test_upload_rag_stream_persistence_and_local_policy(self):
        doc = self.upload().json()
        with patch.object(EchoProvider,"generate",return_value=Message("assistant","DNS resolves domain names [S1].")) as generate:
            response = self.client.post("/api/v1/chat/stream",json={
                "message":"DNS", "use_rag":True,"mode":"local","allow_cloud":False})
            self.assertEqual(response.status_code,200,response.text)
            events = {block.splitlines()[0][7:]:json.loads(block.splitlines()[1][6:])
                      for block in response.text.strip().split("\n\n")}
            self.assertTrue(events["delta"]["provisional"])
            self.assertEqual(events["citations"]["rag_status"],"cited")
            citation = events["citations"]["citations"][0]
            self.assertEqual(citation["document_id"],doc["document_id"])
            self.assertIn("DNS resolves domain names.",generate.call_args.args[0][-1].content)
        identifier = events["done"]["conversation_id"]
        history=self.client.get("/api/v1/conversations/"+identifier).json()
        self.assertEqual(history["messages"][0]["content"],"DNS")
        self.assertEqual(history["messages"][1]["citations"],[citation])
        cloud=self.client.post("/api/v1/chat",json={"message":"DNS","use_rag":True,"mode":"cloud","allow_cloud":True,"data_classification":"public"})
        self.assertEqual(cloud.status_code,403)
