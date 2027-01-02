import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from prepare_android import overlay, attr

class TestAndroidOverlay(unittest.TestCase):
    def test_overlay_idempotent_and_security(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            main=root/"android/app/src/main"
            main.mkdir(parents=True)
            (main/"AndroidManifest.xml").write_text(
                '<manifest xmlns:android="http://schemas.android.com/apk/res/android">'
                '<application android:label="ai"><activity android:name=".MainActivity"/></application>'
                '</manifest>', encoding="utf-8")
            overlay(root)
            overlay(root)
            xml=ET.parse(main/"AndroidManifest.xml").getroot()
            self.assertEqual(len(xml.findall("uses-permission")),1)
            app=xml.find("application")
            self.assertEqual(app.get(attr("allowBackup")),"false")
            self.assertEqual(app.get(attr("usesCleartextTraffic")),"false")
            self.assertIsNotNone(app.find("activity"))
            config=ET.parse(main/"res/xml/aql_network_security.xml").getroot()
            self.assertEqual(config.find("base-config").get("cleartextTrafficPermitted"),"false")
            self.assertEqual(config.find("domain-config/domain").text,"127.0.0.1")
            self.assertTrue((root/"test/api_test.dart").is_file())
    def test_backend_contract(self):
        repo=Path(__file__).resolve().parents[1]
        paths=json.loads((repo/"docs/openapi.json").read_text())["paths"]
        for method,path in [
            ("get","/ready"),("get","/api/v1/knowledge/stats"),
            ("post","/api/v1/conversations"),("get","/api/v1/conversations"),
            ("get","/api/v1/conversations/{conversation_id}"),("post","/api/v1/chat/stream"),
            ("get","/api/v1/memories"),("get","/api/v1/knowledge/documents"),
            ("get","/api/v1/system/status"),("post","/api/v1/agents/run")
        ]:
            with self.subTest(path=path,method=method):
                self.assertIn(method,paths[path])
