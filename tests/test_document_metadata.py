import hashlib
import unittest

from dataclasses import replace

from backend.app.rag.parser import ParsedDocument

from backend.app.rag.normalizer import TextNormalizer

from backend.app.rag.chunker import (
    TextChunker,
    ChunkingConfig,
)

from backend.app.rag.metadata import (
    DocumentMetadataBuilder,
    MetadataError,
)


class TestDocumentMetadata(unittest.TestCase):

    def setUp(self):

        self.builder = DocumentMetadataBuilder()

        self.chunker = TextChunker(
            ChunkingConfig(
                chunk_size=40,
                overlap=5
            )
        )

    def document(
        self,
        text,
        source="networking.txt"
    ):

        content = text.encode("utf-8")

        return TextNormalizer().normalize(
            ParsedDocument(
                source=source,
                media_type="text/plain",
                size_bytes=len(content),
                sha256=hashlib.sha256(content).hexdigest(),
                text=text,
            )
        )

    def prepare(
        self,
        text,
        source="networking.txt"
    ):

        document = self.document(text, source)

        return self.builder.prepare(
            document,
            self.chunker.chunk(document)
        )

    def test_document_identity(self):

        first = self.prepare("DNS protocol")

        second = self.prepare("DNS protocol")

        self.assertEqual(
            first.metadata.document_id,
            second.metadata.document_id
        )

    def test_changed_content(self):

        first = self.prepare("DNS")

        second = self.prepare("TCP")

        self.assertNotEqual(
            first.metadata.document_id,
            second.metadata.document_id
        )

    def test_different_sources(self):

        first = self.prepare("DNS", "first.txt")

        second = self.prepare("DNS", "second.txt")

        self.assertNotEqual(
            first.metadata.document_id,
            second.metadata.document_id
        )

    def test_chunk_identity(self):

        first = self.prepare("TCP " * 100)

        second = self.prepare("TCP " * 100)

        self.assertEqual(
            [c.metadata.chunk_id for c in first.chunks],
            [c.metadata.chunk_id for c in second.chunks]
        )

    def test_unique_chunk_ids(self):

        result = self.prepare("DNS " * 100)

        identifiers = [
            chunk.metadata.chunk_id
            for chunk in result.chunks
        ]

        self.assertEqual(
            len(identifiers),
            len(set(identifiers))
        )

    def test_document_metadata(self):

        result = self.prepare("DNS")

        self.assertEqual(
            result.metadata.title,
            "networking"
        )

        self.assertEqual(
            result.metadata.chunk_count,
            len(result.chunks)
        )

    def test_chunk_relationship(self):

        result = self.prepare("UDP " * 100)

        for chunk in result.chunks:

            self.assertEqual(
                chunk.metadata.document_id,
                result.metadata.document_id
            )

    def test_empty_chunks(self):

        document = self.document("DNS")

        with self.assertRaises(MetadataError):

            self.builder.prepare(document, ())

    def test_invalid_source(self):

        document = self.document("DNS")

        chunk = self.chunker.chunk(document)[0]

        chunk = replace(chunk, source="invalid.txt")

        with self.assertRaises(MetadataError):

            self.builder.prepare(document, (chunk,))

    def test_invalid_hash(self):

        document = self.document("DNS")

        chunk = self.chunker.chunk(document)[0]

        chunk = replace(
            chunk,
            document_sha256="invalid"
        )

        with self.assertRaises(MetadataError):

            self.builder.prepare(document, (chunk,))

    def test_invalid_offsets(self):

        document = self.document("DNS")

        chunk = self.chunker.chunk(document)[0]

        chunk = replace(chunk, end=1000)

        with self.assertRaises(MetadataError):

            self.builder.prepare(document, (chunk,))

    def test_modified_chunk_text(self):

        document = self.document("DNS")

        chunk = self.chunker.chunk(document)[0]

        chunk = replace(chunk, text="TCP")

        with self.assertRaises(MetadataError):

            self.builder.prepare(document, (chunk,))
