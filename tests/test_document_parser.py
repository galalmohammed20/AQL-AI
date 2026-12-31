import unittest

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.rag.ingestion import (
    DocumentIngestionService,
)

from backend.app.rag.parser import (
    DocumentParser,
    DocumentParsingError,
)


class TestDocumentParser(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.ingestion = DocumentIngestionService(
            self.root
        )

        self.parser = DocumentParser()

    def ingest(self, content, name="document.txt"):

        (self.root / name).write_bytes(content)

        return self.ingestion.ingest(name)

    def test_english_text(self):

        document = self.ingest(b"DNS resolves domains.")

        parsed = self.parser.parse(document)

        self.assertEqual(
            parsed.text,
            "DNS resolves domains."
        )

    def test_arabic_text(self):

        text = "مرحبا بك في نظام AQL AI"

        document = self.ingest(text.encode("utf-8"))

        parsed = self.parser.parse(document)

        self.assertEqual(parsed.text, text)

    def test_markdown_preserved(self):

        text = "# Networks\n\n- DNS\n- TCP\n"

        document = self.ingest(
            text.encode("utf-8"),
            "network.md"
        )

        parsed = self.parser.parse(document)

        self.assertEqual(parsed.text, text)

    def test_metadata_preserved(self):

        document = self.ingest(b"Networking")

        parsed = self.parser.parse(document)

        self.assertEqual(parsed.source, document.source)
        self.assertEqual(parsed.sha256, document.sha256)
        self.assertEqual(
            parsed.size_bytes,
            document.size_bytes
        )

    def test_character_count(self):

        document = self.ingest(
            "مرحبا".encode("utf-8")
        )

        parsed = self.parser.parse(document)

        self.assertEqual(parsed.character_count, 5)

    def test_utf8_bom(self):

        document = self.ingest(
            b"\xef\xbb\xbfHello AQL AI"
        )

        parsed = self.parser.parse(document)

        self.assertEqual(parsed.text, "Hello AQL AI")

    def test_invalid_encoding(self):

        document = self.ingest(b"\xff\xfe\xff")

        with self.assertRaises(DocumentParsingError):

            self.parser.parse(document)

    def test_whitespace_only(self):

        document = self.ingest(b"  \n\t  ")

        with self.assertRaises(DocumentParsingError):

            self.parser.parse(document)

    def test_invalid_control_character(self):

        document = self.ingest(b"Hello\x00World")

        with self.assertRaises(DocumentParsingError):

            self.parser.parse(document)

    def test_unsupported_format(self):

        document = self.ingest(b"Example")

        document = replace(
            document,
            media_type="application/pdf"
        )

        with self.assertRaises(DocumentParsingError):

            self.parser.parse(document)


if __name__ == "__main__":

    unittest.main()
