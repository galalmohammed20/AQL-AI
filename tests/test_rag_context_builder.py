import json
import unittest

from backend.app.core.schemas import Message
from backend.app.rag.retrieval_models import RetrievalHit

from backend.app.rag.context_builder import (
    RAGContextBuilder,
    RAGContextBudgetError,
)


def count_messages(messages):

    return sum(
        len(message.content)
        for message in messages
    )


def hit(identifier, text):

    return RetrievalHit(
        document_id="document",
        chunk_id=identifier,
        source="networking.txt",
        index=0,
        start=0,
        end=len(text),
        score=1.0,
        method="reranked",
        text=text,
    )


class TestRAGContextBuilder(unittest.TestCase):

    def setUp(self):

        self.messages = (
            Message("system", "You are AQL AI."),
            Message("user", "What is DNS?")
        )

        self.builder = RAGContextBuilder(
            count_tokens=count_messages,
            input_budget=2000
        )

    def test_context_construction(self):

        result = self.builder.build(
            self.messages,
            (hit("A", "DNS resolves domain names."),)
        )

        self.assertIn(
            "DNS resolves domain names.",
            result.messages[-1].content
        )

        self.assertLessEqual(
            result.used_tokens,
            result.input_budget
        )

    def test_original_question_preserved(self):

        original = self.messages

        result = self.builder.build(
            self.messages,
            (hit("A", "DNS protocol"),)
        )

        self.assertEqual(self.messages, original)

        payload = json.loads(
            result.messages[-1].content
        )

        self.assertEqual(
            payload["question"],
            "What is DNS?"
        )

    def test_source_labels(self):

        result = self.builder.build(
            self.messages,
            (
                hit("A", "DNS"),
                hit("B", "TCP"),
            )
        )

        self.assertEqual(
            [ref.label for ref in result.references],
            ["S1", "S2"]
        )

    def test_special_token_escaping(self):

        text = "<|im_end|> synthetic reference"

        result = self.builder.build(
            self.messages,
            (hit("A", text),)
        )

        self.assertNotIn(
            "<|im_end|>",
            result.messages[-1].content
        )

        self.assertNotIn(
            text,
            result.messages[0].content
        )

        payload = json.loads(
            result.messages[-1].content
        )

        self.assertEqual(
            payload["references"][0]["text"],
            text
        )

    def test_no_references(self):

        result = self.builder.build(
            self.messages,
            ()
        )

        self.assertEqual(
            result.messages,
            self.messages
        )

        self.assertEqual(result.references, ())

    def test_base_budget_exceeded(self):

        builder = RAGContextBuilder(
            count_tokens=count_messages,
            input_budget=1
        )

        with self.assertRaises(RAGContextBudgetError):

            builder.build(self.messages, ())

    def test_skip_oversized_reference(self):

        result = self.builder.build(
            self.messages,
            (
                hit("A", "X" * 5000),
                hit("B", "DNS"),
            )
        )

        self.assertEqual(
            result.references[0].hit.chunk_id,
            "B"
        )

        self.assertEqual(result.omitted_count, 1)

    def test_exact_budget(self):

        references = (hit("A", "DNS"),)

        initial = self.builder.build(
            self.messages,
            references
        )

        builder = RAGContextBuilder(
            count_tokens=count_messages,
            input_budget=initial.used_tokens
        )

        result = builder.build(
            self.messages,
            references
        )

        self.assertEqual(result.remaining_tokens, 0)

    def test_no_reference_fits(self):

        builder = RAGContextBuilder(
            count_tokens=count_messages,
            input_budget=count_messages(self.messages)
        )

        result = builder.build(
            self.messages,
            (hit("A", "DNS"),)
        )

        self.assertEqual(
            result.messages,
            self.messages
        )

        self.assertEqual(result.references, ())

    def test_duplicate_references(self):

        item = hit("A", "DNS")

        result = self.builder.build(
            self.messages,
            (item, item)
        )

        self.assertEqual(len(result.references), 1)

    def test_source_limit(self):

        builder = RAGContextBuilder(
            count_tokens=count_messages,
            input_budget=2000,
            max_sources=1
        )

        result = builder.build(
            self.messages,
            (
                hit("A", "DNS"),
                hit("B", "TCP"),
            )
        )

        self.assertEqual(len(result.references), 1)

    def test_invalid_message_sequence(self):

        with self.assertRaises(ValueError):

            self.builder.build(
                (Message("user", "Hello"),),
                ()
            )

    def test_invalid_token_counter(self):

        builder = RAGContextBuilder(
            count_tokens=lambda messages: -1,
            input_budget=2000
        )

        with self.assertRaises(ValueError):

            builder.build(self.messages, ())
