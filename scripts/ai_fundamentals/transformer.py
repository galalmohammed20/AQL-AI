"""Tiny educational decoder-style Transformer."""

import math
from random import Random

from tokenizer import BPETokenizer


def linear(vector, weights):

    return [
        sum(x * w for x, w in zip(vector, row))
        for row in weights
    ]


def add(a, b):

    return [x + y for x, y in zip(a, b)]


def softmax(values):

    largest = max(values)

    exponentials = [
        math.exp(value - largest)
        for value in values
    ]

    total = sum(exponentials)

    return [
        value / total
        for value in exponentials
    ]


def layer_norm(vector):

    mean = sum(vector) / len(vector)

    variance = sum(
        (x - mean) ** 2
        for x in vector
    ) / len(vector)

    return [
        (x - mean) / math.sqrt(variance + 1e-5)
        for x in vector
    ]


def positional_encoding(position, dimension):

    result = []

    for i in range(dimension):

        angle = position / (
            10000 ** (2 * (i // 2) / dimension)
        )

        if i % 2 == 0:
            result.append(math.sin(angle))
        else:
            result.append(math.cos(angle))

    return result


class TinyTransformer:

    def __init__(self, vocab_size, d_model=8, d_ff=16):

        rng = Random(42)

        self.d_model = d_model

        def matrix(rows, columns):
            return [
                [
                    rng.uniform(-0.2, 0.2)
                    for _ in range(columns)
                ]
                for _ in range(rows)
            ]

        self.embeddings = matrix(vocab_size, d_model)

        self.wq = matrix(d_model, d_model)
        self.wk = matrix(d_model, d_model)
        self.wv = matrix(d_model, d_model)
        self.wo = matrix(d_model, d_model)

        self.w1 = matrix(d_ff, d_model)
        self.w2 = matrix(d_model, d_ff)

    def attention(self, sequence):

        queries = [linear(x, self.wq) for x in sequence]
        keys = [linear(x, self.wk) for x in sequence]
        values = [linear(x, self.wv) for x in sequence]

        outputs = []
        attention_weights = []

        for i, query in enumerate(queries):

            scores = [
                sum(q * k for q, k in zip(query, key))
                / math.sqrt(self.d_model)
                for key in keys[:i + 1]
            ]

            weights = softmax(scores)

            context = [
                sum(
                    weights[j] * values[j][d]
                    for j in range(i + 1)
                )
                for d in range(self.d_model)
            ]

            outputs.append(linear(context, self.wo))

            attention_weights.append(
                weights + [0.0] * (len(sequence) - i - 1)
            )

        return outputs, attention_weights

    def feed_forward(self, vector):

        hidden = linear(vector, self.w1)

        activated = [
            max(0.0, x)
            for x in hidden
        ]

        return linear(activated, self.w2)

    def forward(self, token_ids):

        sequence = [
            add(
                self.embeddings[token_id],
                positional_encoding(position, self.d_model)
            )
            for position, token_id in enumerate(token_ids)
        ]

        normalized = [
            layer_norm(x)
            for x in sequence
        ]

        attended, weights = self.attention(normalized)

        residual = [
            add(x, a)
            for x, a in zip(sequence, attended)
        ]

        hidden_states = [
            add(x, self.feed_forward(layer_norm(x)))
            for x in residual
        ]

        return hidden_states, weights


if __name__ == "__main__":

    tokenizer = BPETokenizer()

    tokenizer.train([
        "Hello AQL AI",
        "Hello AQL AI",
        "مرحبا بك",
        "مرحبا بك",
    ])

    token_ids = tokenizer.encode(
        "Hello AQL AI - مرحبا بك"
    )

    model = TinyTransformer(
        vocab_size=len(tokenizer.vocab)
    )

    hidden_states, attention = model.forward(token_ids)

    print("Token IDs:", token_ids)
    print("Vocabulary size:", len(tokenizer.vocab))
    print("Sequence length:", len(token_ids))
    print("Model dimension:", model.d_model)

    print("\nFirst hidden state:")

    print([round(x, 4) for x in hidden_states[0]])

    print("\nAttention matrix:")

    for row in attention:
        print([round(x, 4) for x in row])

    assert len(hidden_states) == len(token_ids)

    assert all(
        len(state) == model.d_model
        for state in hidden_states
    )

    for i, row in enumerate(attention):

        assert abs(sum(row) - 1) < 1e-9

        assert all(
            value == 0
            for value in row[i + 1:]
        )

    prefix_states, _ = model.forward(token_ids[:-1])

    assert prefix_states == hidden_states[:-1]

    print("\nTransformer validation: PASSED")
