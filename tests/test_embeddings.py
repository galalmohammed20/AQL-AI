import math
import unittest

from backend.app.rag.embeddings import (
    HashEmbeddingProvider,
    cosine_similarity,
)


class TestEmbeddings(unittest.TestCase):

    def setUp(self):

        self.provider = HashEmbeddingProvider()

    def test_default_dimensions(self):

        self.assertEqual(self.provider.dimensions, 256)

        self.assertEqual(
            self.provider.model_id,
            "hash-word-v1-256"
        )

    def test_invalid_dimensions(self):

        for dimensions in (0, 7, 4097, True):

            with self.subTest(dimensions=dimensions):

                with self.assertRaises(ValueError):

                    HashEmbeddingProvider(dimensions)

    def test_unit_length(self):

        vector = self.provider.embed(
            "DNS TCP UDP networking"
        )

        norm = math.sqrt(
            sum(value * value for value in vector)
        )

        self.assertEqual(len(vector), 256)

        self.assertAlmostEqual(norm, 1.0)

    def test_deterministic_embedding(self):

        first = self.provider.embed("DNS protocol")

        second = self.provider.embed("DNS protocol")

        self.assertEqual(first, second)

    def test_empty_embedding(self):

        vector = self.provider.embed("")

        self.assertTrue(
            all(value == 0 for value in vector)
        )

    def test_arabic_normalization(self):

        first = self.provider.embed(
            "أَمْن الشبكات"
        )

        second = self.provider.embed(
            "امن الشبكات"
        )

        self.assertEqual(first, second)

    def test_english_normalization(self):

        first = self.provider.embed("NETWORK SECURITY")

        second = self.provider.embed("network security")

        self.assertEqual(first, second)

    def test_identical_similarity(self):

        vector = self.provider.embed("DNS")

        self.assertAlmostEqual(
            cosine_similarity(vector, vector),
            1.0
        )

    def test_orthogonal_vectors(self):

        self.assertAlmostEqual(
            cosine_similarity(
                (1.0, 0.0),
                (0.0, 1.0)
            ),
            0.0
        )

    def test_dimension_mismatch(self):

        with self.assertRaises(ValueError):

            cosine_similarity(
                (1.0,),
                (1.0, 2.0)
            )

    def test_nonfinite_vector(self):

        with self.assertRaises(ValueError):

            cosine_similarity(
                (float("nan"),),
                (1.0,)
            )

    def test_zero_vector_similarity(self):

        self.assertEqual(
            cosine_similarity(
                (0.0, 0.0),
                (1.0, 0.0)
            ),
            0.0
        )
