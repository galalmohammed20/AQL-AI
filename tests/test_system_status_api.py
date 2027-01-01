"""Read-only, authenticated system status contract."""
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.app.api.app import create_app
from backend.app.core.container import build_container
from backend.app.routing.usage import TokenUsage


class TestSystemStatus(unittest.TestCase):
    def setUp(self):
        self.key = "synthetic-status-key"
        self.container = build_container(provider_name="echo")
        self.client = self.enterContext(TestClient(create_app(
            container_factory=lambda: self.container, api_key=self.key
        )))
        self.headers = {"Authorization": "Bearer " + self.key}

    def get(self):
        return self.client.get("/api/v1/system/status", headers=self.headers)

    def test_requires_authentication(self):
        self.assertEqual(self.client.get("/api/v1/system/status").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/system/status", headers={"Authorization":"Bearer wrong"}).status_code, 401)

    def test_metadata_only_and_no_store(self):
        response = self.get()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        data = response.json()
        self.assertEqual(set(data), {"models","connectivity","memory_available","knowledge_available","agent_isolation","cloud_streaming"})
        self.assertFalse(data["cloud_streaming"])
        self.assertFalse(data["memory_available"])
        self.assertFalse(data["knowledge_available"])
        model = data["models"][0]
        self.assertEqual(model["model_id"], "echo-dev")
        self.assertEqual(model["location"], "local")
        self.assertNotIn(self.key, response.text)
        self.assertNotIn("api_key", response.text)
        self.assertNotIn("base_url", response.text)
        self.assertEqual(model["health"], "unknown")

    def test_tracks_known_and_unknown_usage(self):
        runtime = self.container.hybrid_runtime
        runtime.usage_tracker.record("echo-dev", TokenUsage(10, 5))
        runtime.usage_tracker.record("echo-dev", None)
        runtime.health_monitor.record_success("echo-dev", 10)
        model = self.get().json()["models"][0]
        self.assertEqual(model["requests"], 2)
        self.assertEqual(model["known_input_tokens"], 10)
        self.assertEqual(model["known_output_tokens"], 5)
        self.assertEqual(model["unknown_usage_requests"], 1)
        self.assertEqual(model["health"], "healthy")

    def test_isolation_configuration_never_echoes_arbitrary_value(self):
        for value, expected in [("bubblewrap","bubblewrap"),("process","process"),("secret-invalid-value","unsupported")]:
            with patch.dict(os.environ, {"AQL_AGENT_ISOLATION":value}):
                self.assertEqual(self.get().json()["agent_isolation"], expected)

    def test_status_is_read_only(self):
        self.assertEqual(self.client.post("/api/v1/system/status",headers=self.headers,json={}).status_code,405)
