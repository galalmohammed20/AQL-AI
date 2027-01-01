import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.api.app import create_app
from backend.app.memory.runtime import build_persistent_container
from backend.app.memory.database import SQLiteDatabase
from backend.app.memory.sqlite_repository import SQLiteConversationRepository
from backend.app.memory.conversation_catalog import ConversationCatalog


class TestConversationCatalog(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = self.root / "memory.sqlite3"
        self.headers = {"Authorization": "Bearer " + "a"*64}
        app = create_app(lambda: build_persistent_container(
            database_path=self.path, provider_name="echo",
            knowledge_root=self.root / "documents",
            knowledge_database_path=self.root / "knowledge.sqlite3"),
            api_key="a"*64)
        self.client = self.enterContext(TestClient(app))

    def post(self, message):
        response = self.client.post("/api/v1/chat", headers=self.headers, json={"message": message})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["conversation_id"]

    def get_list(self, suffix=""):
        response = self.client.get("/api/v1/conversations"+suffix, headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_empty(self):
        self.assertEqual(self.get_list(), {"items": [], "has_more": False, "last_conversation_id": None})

    def test_authentication(self):
        for method, path, json in (
            ("GET", "", None), ("POST", "/search", {"query":"test"}),
            ("PATCH", "/"+str(uuid4()), {"pinned": True}),
            ("DELETE", "/"+str(uuid4()), {"confirmed": True}),
            ("POST", "/"+str(uuid4())+"/open", {}),
        ):
            self.assertEqual(self.client.request(method, "/api/v1/conversations"+path, json=json).status_code, 401)

    def test_titles_and_pin(self):
        first = self.post("شبكات DNS")
        second = self.post("TCP")
        self.assertEqual(self.get_list()["items"][0]["conversation_id"], second)
        response = self.client.patch("/api/v1/conversations/"+first, headers=self.headers, json={"title":"  عنوان جديد  ", "pinned":True})
        self.assertEqual(response.status_code, 200, response.text)
        items = self.get_list()["items"]
        self.assertEqual(items[0]["conversation_id"], first)
        self.assertEqual(items[0]["title"], "عنوان جديد")
        self.assertTrue(items[0]["pinned"])
        self.assertEqual(self.get_list()["last_conversation_id"], second)
        # New turns must preserve custom title and pin.
        self.assertEqual(self.client.post("/api/v1/chat", headers=self.headers, json={"message":"Follow up","conversation_id":first}).status_code, 200)
        self.assertEqual(self.get_list()["items"][0]["title"], "عنوان جديد")
        self.assertEqual(self.get_list()["last_conversation_id"], first)

    def test_search_literal(self):
        first = self.post("DNS شبكة")
        self.post("TCP")
        for query, expected in [("dns", [first]), ("شبكة", [first]), ("%' OR 1=1 --", [])]:
            response = self.client.post("/api/v1/conversations/search", headers=self.headers, json={"query":query})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual([row["conversation_id"] for row in response.json()["items"]], expected)
            self.assertNotIn("messages", str(response.json()))

    def test_open_and_paginate(self):
        first = self.post("One")
        second = self.post("Two")
        result = self.get_list("?limit=1")
        self.assertTrue(result["has_more"])
        self.assertEqual(result["items"][0]["conversation_id"], second)
        self.assertEqual(self.get_list("?limit=1&offset=1")["items"][0]["conversation_id"], first)
        response = self.client.post("/api/v1/conversations/"+first+"/open", headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["messages"]), 2)
        self.assertEqual(self.get_list()["last_conversation_id"], first)
        self.assertEqual(self.get_list()["items"][0]["conversation_id"], second)

    def test_validation(self):
        identifier = self.post("Hello")
        for invalid in ({}, {"pinned":"true"}, {"title":" "}, {"title":"x"*121}, {"extra":1}):
            self.assertEqual(self.client.patch("/api/v1/conversations/"+identifier, headers=self.headers, json=invalid).status_code, 422)
        self.assertEqual(self.client.get("/api/v1/conversations?limit=101", headers=self.headers).status_code, 422)
        self.assertEqual(self.client.post("/api/v1/conversations/search", headers=self.headers, json={"query":"x"*161}).status_code, 422)

    def test_delete_confirmation_and_cascade(self):
        identifier = self.post("Hello")
        db = SQLiteDatabase(self.path)
        with db.transaction(write=True) as conn:
            conn.execute("INSERT INTO memories VALUES (?, 'note', 'linked', 't', 't', ?)", (str(uuid4()),identifier))
            conn.execute("INSERT INTO summaries VALUES (?, 'summary', 2, 't')", (identifier,))
            conn.execute("INSERT INTO message_rag VALUES (?, 1, 'no_references', '[]')", (identifier,))
            conn.execute("INSERT INTO memories VALUES (?, 'note', 'standalone', 't', 't', NULL)", (str(uuid4()),))
        path = "/api/v1/conversations/"+identifier
        self.assertEqual(self.client.request("DELETE", path, headers=self.headers, json={"confirmed":False}).status_code, 403)
        self.assertEqual(self.client.request("DELETE", path, headers=self.headers, json={"confirmed":"true"}).status_code, 422)
        self.assertEqual(self.client.get(path, headers=self.headers).status_code, 200)
        self.assertEqual(self.client.request("DELETE", path, headers=self.headers, json={"confirmed":True}).json(), {"deleted":True})
        self.assertEqual(self.client.get(path, headers=self.headers).status_code, 404)
        with db.transaction() as conn:
            for table in ("conversations","messages","summaries","message_rag","conversation_ui"):
                self.assertEqual(conn.execute("SELECT count(*) FROM "+table).fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT content FROM memories").fetchone()[0], "standalone")

    def test_stale_save_after_delete_cannot_recreate_history(self):
        identifier = self.post("Hello")
        repository = SQLiteConversationRepository(SQLiteDatabase(self.path))
        stale = repository.get(identifier)
        stale.add_message("user", "Second message")
        stale.add_message("assistant", "Second reply")
        self.assertEqual(self.client.request("DELETE", "/api/v1/conversations/"+identifier,
            headers=self.headers, json={"confirmed": True}).status_code, 200)
        with self.assertRaises(KeyError):
            repository.save(identifier, stale)
        self.assertEqual(self.get_list()["items"], [])

    def test_missing(self):
        path = "/api/v1/conversations/"+str(uuid4())
        self.assertEqual(self.client.patch(path, headers=self.headers,json={"pinned": True}).status_code,404)
        self.assertEqual(self.client.post(path+"/open", headers=self.headers).status_code,404)
        self.assertEqual(self.client.request("DELETE",path,headers=self.headers,json={"confirmed":True}).status_code,404)


class TestCatalogMigration(unittest.TestCase):
    def test_v3_preserves_history_and_reopen(self):
        with TemporaryDirectory() as directory:
            db = SQLiteDatabase(Path(directory)/"old.db")
            with patch("backend.app.memory.database.SCHEMA_VERSION",3):
                repo = SQLiteConversationRepository(db)
                identifier = repo.create()
                conversation = repo.get(identifier)
                conversation.add_message("user","Legacy")
                conversation.add_message("assistant","Preserved")
                repo.save_with_rag(identifier,conversation,rag_status="no_references",citations=[])
            db.initialize()
            catalog = ConversationCatalog(db)
            self.assertEqual(catalog.list()["items"][0]["title"],"Legacy")
            catalog.update(identifier,title="Renamed",pinned=True)
            catalog.opened(identifier)
            reopened = SQLiteConversationRepository(SQLiteDatabase(db.path))
            self.assertEqual(reopened.get_with_rag(identifier)[0].messages,conversation.messages)
            self.assertEqual(reopened.get_with_rag(identifier)[1][1]["rag_status"],"no_references")
            self.assertTrue(ConversationCatalog(reopened.database).list()["items"][0]["pinned"])
            self.assertEqual(ConversationCatalog(reopened.database).list()["items"][0]["title"],"Renamed")
            with db.transaction() as conn:
                self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0],4)
                self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0],"ok")
                self.assertFalse(conn.execute("PRAGMA foreign_key_check").fetchall())
