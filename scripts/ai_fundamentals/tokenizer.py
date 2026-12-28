"""Educational byte-level BPE tokenizer for AQL AI."""

from collections import Counter


class BPETokenizer:

    def __init__(self):

        self.vocab = {
            i: bytes([i])
            for i in range(256)
        }

        self.merges = []

    @staticmethod
    def merge_pair(tokens, pair, new_id):

        result = []
        i = 0

        while i < len(tokens):

            if (
                i + 1 < len(tokens)
                and (tokens[i], tokens[i + 1]) == pair
            ):
                result.append(new_id)
                i += 2

            else:
                result.append(tokens[i])
                i += 1

        return result

    def train(self, corpus, max_merges=32):

        self.vocab = {
            i: bytes([i])
            for i in range(256)
        }

        self.merges = []

        sequences = [
            list(text.encode("utf-8"))
            for text in corpus
        ]

        for _ in range(max_merges):

            counts = Counter()

            for tokens in sequences:
                counts.update(zip(tokens, tokens[1:]))

            if not counts:
                break

            pair, frequency = counts.most_common(1)[0]

            if frequency < 2:
                break

            new_id = len(self.vocab)

            self.vocab[new_id] = (
                self.vocab[pair[0]]
                + self.vocab[pair[1]]
            )

            self.merges.append((pair, new_id))

            sequences = [
                self.merge_pair(tokens, pair, new_id)
                for tokens in sequences
            ]

    def encode(self, text):

        tokens = list(text.encode("utf-8"))

        for pair, new_id in self.merges:

            tokens = self.merge_pair(
                tokens,
                pair,
                new_id
            )

        return tokens

    def decode(self, tokens):

        data = b"".join(
            self.vocab[token]
            for token in tokens
        )

        return data.decode("utf-8")


if __name__ == "__main__":

    corpus = [
        "Hello AQL AI",
        "Hello AQL AI",
        "AQL AI is an assistant",
        "مرحبا بك",
        "مرحبا بك",
        "الذكاء الاصطناعي",
    ]

    tokenizer = BPETokenizer()
    tokenizer.train(corpus)

    print("Vocabulary size:", len(tokenizer.vocab))
    print("Learned merges:", len(tokenizer.merges))

    samples = [
        "Hello AQL AI",
        "مرحبا بك",
        "Hello AQL AI - مرحبا بك",
        "New text 123",
        "AQL AI يحب العربية",
        "Test 🚀"
    ]

    for text in samples:

        tokens = tokenizer.encode(text)
        decoded = tokenizer.decode(tokens)

        print("\nOriginal:", text)
        print("Token IDs:", tokens)
        print("Token count:", len(tokens))
        print("Original bytes:", len(text.encode("utf-8")))
        print("Decoded:", decoded)

        assert decoded == text

    print("\nTokenizer validation: PASSED")
