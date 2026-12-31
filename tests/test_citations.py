import unittest

from dataclasses import replace

from backend.app.core.schemas import Message

from backend.app.rag.context_builder import (
    RAGContextBuilder,
)

from backend.app.rag.retrieval_models import RetrievalHit

from backend.app.rag.citations import (
    CitationValidator,
    CitationValidationError,
)


def hit(identifier, source, text):

    return RetrievalHit(
        document_id=f"document-{identifier}",
        chunk_id=identifier,
        source=source,
        index=0,
        start=0,
        end=len(text),
        score=1.0,
        method="reranked",
        text=text,
    )


class TestCitations(unittest.TestCase):

    def setUp(self):

        self.messages = (
            Message("system", "You are AQL AI."),
            Message("user", "Explain networking.")
        )

        self.builder = RAGContextBuilder(
            count_tokens=lambda messages: sum(
                len(message.content)
                for message in messages
            ),
            input_budget=3000
        )

        self.context = self.builder.build(
            self.messages,
            (
                hit("A", "dns.txt", "DNS resolves domains."),
                hit("B", "tcp.txt", "TCP is reliable."),
            )
        )

        self.validator = CitationValidator()

    def test_valid_citations(self):

        report = self.validator.validate(
            "DNS resolves domains [S1]. "
            "TCP is reliable [S2].",
            self.context
        )

        self.assertTrue(report.is_valid)

        self.assertEqual(len(report.citations), 2)

    def test_duplicate_citations(self):

        report = self.validator.validate(
            "DNS [S1] resolves domains [S1].",
            self.context
        )

        self.assertEqual(len(report.citations), 1)

    def test_unknown_source(self):

        report = self.validator.validate(
            "DNS resolves domains [S99].",
            self.context
        )

        self.assertFalse(report.is_valid)

        self.assertEqual(
            report.unknown_labels,
            ("S99",)
        )

    def test_malformed_source(self):

        report = self.validator.validate(
            "DNS [S01].",
            self.context
        )

        self.assertFalse(report.is_valid)

        self.assertEqual(
            report.malformed_markers,
            ("[S01]",)
        )

    def test_lowercase_source(self):

        report = self.validator.validate(
            "DNS [s1].",
            self.context
        )

        self.assertFalse(report.is_valid)

    def test_missing_required_citations(self):

        report = self.validator.validate(
            "DNS resolves domains.",
            self.context
        )

        self.assertTrue(report.missing_required)

        self.assertFalse(report.is_valid)

    def test_no_available_sources(self):

        context = self.builder.build(
            self.messages, ()
        )

        report = self.validator.validate(
            "No sources were found.",
            context
        )

        self.assertTrue(report.is_valid)

        self.assertFalse(
            report.has_available_references
        )

    def test_invented_source_without_context(self):

        context = self.builder.build(
            self.messages, ()
        )

        report = self.validator.validate(
            "DNS resolves domains [S1].",
            context
        )

        self.assertFalse(report.is_valid)

    def test_optional_citations(self):

        report = self.validator.validate(
            "No answer provided by available documents.",
            self.context,
            require_citations=False
        )

        self.assertTrue(report.is_valid)

    def test_mixed_valid_and_invalid_sources(self):

        report = self.validator.validate(
            "DNS [S1] and unknown source [S55].",
            self.context
        )

        self.assertEqual(len(report.citations), 1)

        self.assertFalse(report.is_valid)

    def test_source_metadata_preserved(self):

        report = self.validator.validate(
            "TCP [S2].",
            self.context
        )

        citation = report.citations[0]

        self.assertEqual(citation.source, "tcp.txt")

        self.assertEqual(citation.chunk_id, "B")

        self.assertEqual(
            citation.document_id,
            "document-B"
        )

    def test_invalid_answer_rejected(self):

        with self.assertRaises(CitationValidationError):

            self.validator.validate_or_raise(
                "DNS [S999].",
                self.context
            )

    def test_duplicate_context_labels(self):

        first = self.context.references[0]

        context = replace(
            self.context,
            references=(first, first)
        )

        with self.assertRaises(CitationValidationError):

            self.validator.validate(
                "DNS [S1].",
                context
            )
