"""Multi-head causal self-attention from scratch."""

import math
from random import Random

from transformer import linear, softmax


class MultiHeadAttention:

    def __init__(self, d_model=8, num_heads=2):

        if d_model % num_heads != 0:
            raise ValueError(
                "d_model must be divisible by num_heads"
            )

        self.d_model = d_model
        self.num_heads = num_heads
        self.head_dim = d_model // num_heads

        rng = Random(42)

        def matrix(rows, columns):
            return [
                [
                    rng.uniform(-0.2, 0.2)
                    for _ in range(columns)
                ]
                for _ in range(rows)
            ]

        self.wq = matrix(d_model, d_model)
        self.wk = matrix(d_model, d_model)
        self.wv = matrix(d_model, d_model)
        self.wo = matrix(d_model, d_model)

    def split_head(self, vector, head):

        start = head * self.head_dim
        end = start + self.head_dim

        return vector[start:end]

    def forward(self, sequence):

        queries = [
            linear(x, self.wq) for x in sequence
        ]

        keys = [
            linear(x, self.wk) for x in sequence
        ]

        values = [
            linear(x, self.wv) for x in sequence
        ]

        outputs = []
        all_attention = [
            [] for _ in range(self.num_heads)
        ]

        for i in range(len(sequence)):

            combined = []

            for head in range(self.num_heads):

                query = self.split_head(
                    queries[i], head
                )

                head_keys = [
                    self.split_head(k, head)
                    for k in keys[:i + 1]
                ]

                head_values = [
                    self.split_head(v, head)
                    for v in values[:i + 1]
                ]

                scores = [
                    sum(
                        q * k
                        for q, k in zip(query, key)
                    ) / math.sqrt(self.head_dim)
                    for key in head_keys
                ]

                weights = softmax(scores)

                context = [
                    sum(
                        weights[j] * head_values[j][d]
                        for j in range(len(weights))
                    )
                    for d in range(self.head_dim)
                ]

                combined.extend(context)

                masked_weights = weights + [
                    0.0
                ] * (len(sequence) - i - 1)

                all_attention[head].append(
                    masked_weights
                )

            outputs.append(
                linear(combined, self.wo)
            )

        return outputs, all_attention


def main():

    tokens = ["AQL", "AI", "understands", "networks"]

    rng = Random(123)

    sequence = [
        [rng.uniform(-1, 1) for _ in range(8)]
        for _ in tokens
    ]

    attention = MultiHeadAttention(
        d_model=8,
        num_heads=2
    )

    outputs, weights = attention.forward(sequence)

    print("AQL AI - Multi-Head Attention")
    print("=" * 45)

    print("Tokens:", tokens)
    print("Model dimension:", attention.d_model)
    print("Attention heads:", attention.num_heads)
    print("Head dimension:", attention.head_dim)

    for head, matrix in enumerate(weights, start=1):

        print(f"\nAttention Head {head}")

        for token, row in zip(tokens, matrix):

            print(
                f"{token:12}",
                [round(v, 4) for v in row]
            )

    # Validate output dimensions
    assert len(outputs) == len(tokens)

    assert all(
        len(vector) == 8 for vector in outputs
    )

    # Validate attention heads
    assert len(weights) == 2

    # Validate softmax and causal masking
    for matrix in weights:

        for i, row in enumerate(matrix):

            assert abs(sum(row) - 1.0) < 1e-9

            assert all(
                value == 0.0
                for value in row[i + 1:]
            )

    # Validate causal independence
    prefix_outputs, _ = attention.forward(
        sequence[:-1]
    )

    assert prefix_outputs == outputs[:-1]

    print("\nOutput dimensions: PASSED")
    print("Attention normalization: PASSED")
    print("Causal masking: PASSED")
    print("Causal independence: PASSED")

    print("\nMulti-Head Attention validation: PASSED")


if __name__ == "__main__":
    main()
