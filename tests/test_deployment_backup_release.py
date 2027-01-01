import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from contextlib import closing
from scripts.aqlctl import ControlError
from scripts.deployment_backup import DATABASES, snapshot, verify, recover, valid_name, checksum
from scripts.deployment_release import unsafe_path

class TestDeploymentBackup(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.data=self.root/"data"
        (self.data/"documents"/"uploads").mkdir(parents=True)
        (self.data/"documents"/"uploads"/"test.txt").write_text("معلومات محلية")
        for name,version in DATABASES.items():
            with closing(sqlite3.connect(self.data/name)) as db:
                db.execute(f"PRAGMA user_version={version}")
                db.execute("CREATE TABLE sample(message TEXT)")
                db.execute("INSERT INTO sample VALUES ('private test')")
                db.commit()
        self.backups=self.root/"backups"
    def create(self):
        return snapshot(self.data,self.backups,quiet=lambda:None)
    def test_roundtrip_and_live_unchanged(self):
        before={name:checksum(self.data/name) for name in DATABASES}
        snap=self.create()
        manifest=verify(snap)
        self.assertEqual(len(manifest["files"]),3)
        target=self.root/"recovered"
        recover(snap,target,self.data)
        self.assertEqual((target/"documents/uploads/test.txt").read_text(),"معلومات محلية")
        for name in DATABASES:
            with closing(sqlite3.connect(target/name)) as db:
                self.assertEqual(db.execute("SELECT message FROM sample").fetchone()[0],"private test")
            self.assertEqual(checksum(self.data/name),before[name])
    def test_snapshot_wal_includes_committed_data(self):
        with closing(sqlite3.connect(self.data/"aql-ai.sqlite3")) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("INSERT INTO sample VALUES ('wal')")
            db.commit()
            snap=self.create()
            with closing(sqlite3.connect(snap/"aql-ai.sqlite3")) as copy:
                self.assertEqual(copy.execute("SELECT COUNT(*) FROM sample").fetchone()[0],2)
    def test_tamper_rejected(self):
        snap=self.create()
        (snap/"documents/uploads/test.txt").write_text("changed")
        with self.assertRaisesRegex(ControlError,"checksum"):
            verify(snap)
    def test_manifest_traversal_rejected(self):
        snap=self.create()
        path=snap/"manifest.json"
        data=json.loads(path.read_text())
        data["files"]["../private.key"]={"size":10,"sha256":"x"}
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ControlError,"manifest"):
            verify(snap)
    def test_unknown_file_rejected(self):
        snap=self.create()
        (snap/"extra").touch()
        with self.assertRaises(ControlError):
            verify(snap)
    def test_restore_existing_folder_rejected(self):
        snap=self.create()
        target=self.root/"existing";target.mkdir()
        (target/"keep").write_text("untouched")
        with self.assertRaises(FileExistsError):
            recover(snap,target,self.data)
        self.assertEqual((target/"keep").read_text(),"untouched")
    def test_restore_live_rejected(self):
        with self.assertRaises(ControlError):
            recover(self.create(),self.data/"sub",self.data)
    def test_snapshot_inside_live_data_rejected(self):
        with self.assertRaises(ControlError):
            snapshot(self.data,self.data/"backups",quiet=lambda:None)
    def test_document_symlink_rejected(self):
        (self.data/"documents"/"link").symlink_to(self.data/"aql-ai.sqlite3")
        with self.assertRaises(ControlError):
            self.create()
        self.assertEqual(list(self.backups.iterdir()),[])
    def test_incompatible_schema_rejected(self):
        with closing(sqlite3.connect(self.data/"knowledge.sqlite3")) as db:
            db.execute("PRAGMA user_version=99")
        with self.assertRaises(ControlError):
            self.create()
        self.assertEqual(list(self.backups.iterdir()),[])
    def test_running_service_guard(self):
        def busy():
            raise ControlError("running")
        with self.assertRaises(ControlError):
            snapshot(self.data,self.backups,quiet=busy)
        self.assertFalse(self.backups.exists())
    def test_manifest_names(self):
        self.assertTrue(valid_name("documents/uploads/test.txt"))
        for name in ("../a","/etc/passwd","documents/../private","documents//foo","documents\\foo","private.key"):
            self.assertFalse(valid_name(name))

class TestDeploymentRelease(unittest.TestCase):
    def test_sensitive_paths(self):
        for name in (".env","frontend/.env.local","data/x","some/node_modules/a.js","models/a.gguf","credentials.pem","file.sqlite3-wal","foo.pfx","../escape"):
            self.assertTrue(unsafe_path(name),name)
    def test_expected_source_paths(self):
        for name in (".env.example","frontend/package-lock.json","docs/phase-14.md","backend/app/main.py","deployment/compose.yaml"):
            self.assertFalse(unsafe_path(name),name)

class TestDeploymentReport(unittest.TestCase):
    def test_no_credentials_or_raw_model_metadata_exposed(self):
        from unittest.mock import patch
        import io
        from scripts.deployment_report import report
        with TemporaryDirectory() as directory:
            home=Path(directory)
            key=home/".config/aql-ai/backend-api.key"
            key.parent.mkdir(parents=True)
            key.write_text("a"*64); key.chmod(0o600)
            raw={"models":[{"requests":3,"known_input_tokens":7,"known_output_tokens":9,
                            "unknown_usage_requests":1,"model_id":"must-not-appear",
                            "extra":"synthetic-private-value"}]}
            with patch("scripts.deployment_report.Path.home",return_value=home), patch("scripts.deployment_report.healthy",return_value=True), patch("scripts.deployment_report.HTTP.open",return_value=io.BytesIO(json.dumps(raw).encode())):
                result=report()
            self.assertEqual(result["runtime_usage"]["requests"],3)
            text=json.dumps(result)
            self.assertNotIn("must-not-appear",text)
            self.assertNotIn("synthetic-private-value",text)
            self.assertNotIn("a"*64,text)
    def test_metadata_failure_is_not_reported_as_authenticated(self):
        from unittest.mock import patch
        from scripts.deployment_report import report
        with TemporaryDirectory() as directory:
            with patch("scripts.deployment_report.Path.home",return_value=Path(directory)), patch("scripts.deployment_report.healthy",return_value=False):
                result=report()
        self.assertIsNone(result["runtime_usage"])
        self.assertFalse(result["authenticated_metadata"])


if __name__=="__main__":
    unittest.main()
