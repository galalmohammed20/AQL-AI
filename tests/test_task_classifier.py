"""Tests for task complexity classification."""

import unittest

from backend.app.routing.task_classifier import (
    TaskClassifier,
    TaskCategory,
    TaskComplexity,
)


class TestTaskClassifier(unittest.TestCase):

    def setUp(self):

        self.classifier = TaskClassifier()

    def test_general_question(self):

        result = self.classifier.classify(
            "What is the capital of Yemen?"
        )

        self.assertEqual(
            result.category,
            TaskCategory.GENERAL
        )

        self.assertEqual(
            result.complexity,
            TaskComplexity.SIMPLE
        )

    def test_networking_question(self):

        result = self.classifier.classify(
            "What is DNS?"
        )

        self.assertEqual(
            result.category,
            TaskCategory.NETWORKING
        )

    def test_arabic_question(self):

        result = self.classifier.classify(
            "ما وظيفة الشبكات؟"
        )

        self.assertEqual(
            result.category,
            TaskCategory.NETWORKING
        )

    def test_coding_question(self):

        result = self.classifier.classify(
            "Explain Python functions"
        )

        self.assertEqual(
            result.category,
            TaskCategory.CODING
        )

    def test_moderate_task(self):

        result = self.classifier.classify(
            "Compare TCP and UDP"
        )

        self.assertEqual(
            result.complexity,
            TaskComplexity.MODERATE
        )

    def test_complex_task(self):

        result = self.classifier.classify(
            "Design and audit a Python network architecture"
        )

        self.assertEqual(
            result.category,
            TaskCategory.MIXED
        )

        self.assertEqual(
            result.complexity,
            TaskComplexity.COMPLEX
        )

    def test_arabic_complex_task(self):

        result = self.classifier.classify(
            "صمم معمارية بايثون لمراقبة الشبكات"
        )

        self.assertEqual(
            result.complexity,
            TaskComplexity.COMPLEX
        )

    def test_long_request(self):

        result = self.classifier.classify(
            "hello " * 160
        )

        self.assertIn(
            "very_long_request",
            result.signals
        )

    def test_invalid_input(self):

        for content in (
            "",
            "   ",
            None,
            123,
            "x" * 4001
        ):

            with self.subTest(content=content):

                with self.assertRaises(
                    (TypeError, ValueError)
                ):

                    self.classifier.classify(
                        content
                    )

    def test_private_content_not_returned(self):

        secret = "private-test-value"

        result = self.classifier.classify(
            f"Explain Python {secret}"
        )

        self.assertNotIn(
            secret,
            repr(result)
        )
