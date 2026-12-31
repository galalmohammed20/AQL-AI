import hashlib
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.rag.ingestion import (
    DocumentIngestionService,
    DocumentIngestionError,
)


class TestDocumentIngestion(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name) / "documents"

        self.root.mkdir()

        self.service = DocumentIngestionService(
            root=self.root,
            max_file_size=1024
        )

    def create_file(self, name, content):

        path = self.root / name

        path.write_bytes(content)

        return path

    def test_text_document(self):

        self.create_file("network.txt", b"DNS protocol")

        result = self.service.ingest("network.txt")

        self.assertEqual(result.source, "network.txt")
        self.assertEqual(result.content, b"DNS protocol")
        self.assertEqual(result.media_type, "text/plain")

    def test_markdown_document(self):

        self.create_file("notes.md", b"# Networking")

        result = self.service.ingest("notes.md")

        self.assertEqual(
            result.media_type,
            "text/markdown"
        )

    def test_document_hash(self):

        content = b"AQL AI Knowledge Base"

        self.create_file("test.txt", content)

        result = self.service.ingest("test.txt")

        self.assertEqual(
            result.sha256,
            hashlib.sha256(content).hexdigest()
        )

    def test_arabic_document(self):

        content = "الذكاء الاصطناعي والشبكات".encode("utf-8")

        self.create_file("arabic.txt", content)

        result = self.service.ingest("arabic.txt")

        self.assertEqual(result.content, content)
        self.assertEqual(result.size_bytes, len(content))

    def test_unsupported_type(self):

        self.create_file("program.exe", b"example")

        with self.assertRaises(DocumentIngestionError):

            self.service.ingest("program.exe")

    def test_empty_document(self):

        self.create_file("empty.txt", b"")

        with self.assertRaises(DocumentIngestionError):

            self.service.ingest("empty.txt")

    def test_large_document(self):

        self.create_file("large.txt", b"A" * 1025)

        with self.assertRaises(DocumentIngestionError):

            self.service.ingest("large.txt")

    def test_missing_document(self):

        with self.assertRaises(DocumentIngestionError):

            self.service.ingest("missing.txt")

    def test_path_traversal(self):

        with self.assertRaises(DocumentIngestionError):

            self.service.ingest("../secret.txt")

    def test_absolute_path(self):

        with self.assertRaises(DocumentIngestionError):

            self.service.ingest("/etc/example.txt")

    def test_external_symlink(self):

        outside = self.root.parent / "private.txt"

        outside.write_bytes(b"synthetic private data")

        link = self.root / "linked.txt"

        link.symlink_to(outside)

        with self.assertRaises(DocumentIngestionError):

            self.service.ingest("linked.txt")

    def test_directory_rejected(self):

        (self.root / "folder.txt").mkdir()

        with self.assertRaises(DocumentIngestionError):

            self.service.ingest("folder.txt")


if __name__ == "__main__":

    unittest.main()
