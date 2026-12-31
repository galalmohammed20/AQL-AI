import hashlib
import unittest

from backend.app.rag.parser import ParsedDocument

from backend.app.rag.normalizer import TextNormalizer

from backend.app.rag.chunker import (
    ChunkingConfig,
    ChunkingError,
    TextChunker,
)


class TestTextChunker(unittest.TestCase):

    def document(self, text):

        content = text.encode("utf-8")

        parsed = ParsedDocument(
            source="networking.txt",
            media_type="text/plain",
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            text=text
        )

        return TextNormalizer().normalize(parsed)

    def test_default_configuration(self):

        config = ChunkingConfig()

        self.assertEqual(config.chunk_size, 600)
        self.assertEqual(config.overlap, 80)

    def test_invalid_configuration(self):

        for options in [
            {"chunk_size": 0},
            {"overlap": -1},
            {"chunk_size": 10, "overlap": 6},
            {"max_chunks": 0},
        ]:

            with self.subTest(options=options):

                with self.assertRaises(ValueError):

                    ChunkingConfig(**options)

    def test_short_document(self):

        chunks = TextChunker().chunk(
            self.document("DNS resolves domains.")
        )

        self.assertEqual(len(chunks), 1)
        self.assertEqual(
            chunks[0].text,
            "DNS resolves domains."
        )

    def test_maximum_chunk_size(self):

        chunker = TextChunker(
            ChunkingConfig(chunk_size=100, overlap=20)
        )

        chunks = chunker.chunk(
            self.document("Networking " * 100)
        )

        self.assertTrue(len(chunks) > 1)

        self.assertTrue(
            all(
                chunk.character_count <= 100
                for chunk in chunks
            )
        )

    def test_overlap_preserved(self):

        chunker = TextChunker(
            ChunkingConfig(chunk_size=10, overlap=3)
        )

        chunks = chunker.chunk(
            self.document("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        )

        self.assertEqual(
            chunks[0].text[-3:],
            chunks[1].text[:3]
        )

    def test_word_boundary(self):

        chunker = TextChunker(
            ChunkingConfig(chunk_size=20, overlap=0)
        )

        chunks = chunker.chunk(
            self.document(
                "DNS TCP UDP HTTP HTTPS protocol"
            )
        )

        self.assertTrue(
            chunks[0].text.endswith(" ")
        )

    def test_source_offsets(self):

        document = self.document("DNS TCP UDP " * 100)

        chunker = TextChunker(
            ChunkingConfig(chunk_size=80, overlap=10)
        )

        for chunk in chunker.chunk(document):

            self.assertEqual(
                chunk.text,
                document.text[chunk.start:chunk.end]
            )

    def test_metadata_preserved(self):

        document = self.document("DNS")

        chunk = TextChunker().chunk(document)[0]

        self.assertEqual(chunk.source, document.source)

        self.assertEqual(
            chunk.document_sha256,
            document.sha256
        )

        self.assertEqual(chunk.index, 0)

    def test_arabic_document(self):

        document = self.document(
            "أَمْن الشبكات والذكاء الاصطناعي"
        )

        chunk = TextChunker().chunk(document)[0]

        self.assertEqual(chunk.text, document.text)

        self.assertIn(
            "امن الشبكات",
            chunk.search_text
        )

    def test_deterministic_chunking(self):

        document = self.document("TCP " * 300)

        chunker = TextChunker()

        self.assertEqual(
            chunker.chunk(document),
            chunker.chunk(document)
        )

    def test_blank_document(self):

        with self.assertRaises(ChunkingError):

            TextChunker().chunk(
                self.document(" \n\t ")
            )

    def test_chunk_limit(self):

        chunker = TextChunker(
            ChunkingConfig(
                chunk_size=10,
                overlap=0,
                max_chunks=1
            )
        )

        with self.assertRaises(ChunkingError):

            chunker.chunk(
                self.document("A" * 30)
            )


if __name__ == "__main__":

    unittest.main()
