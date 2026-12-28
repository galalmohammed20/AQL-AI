"""Tiny autoregressive language model from scratch."""

from random import Random

from transformer import TinyTransformer, linear, softmax


class TinyLanguageModel:

    def __init__(self, vocab_size, d_model=8):

        self.vocab_size = vocab_size

        self.transformer = TinyTransformer(
            vocab_size=vocab_size,
            d_model=d_model
        )

        rng = Random(42)

        self.lm_head = [
            [
                rng.uniform(-0.2, 0.2)
                for _ in range(d_model)
            ]
            for _ in range(vocab_size)
        ]

    def forward(self, token_ids):

        if not token_ids:
            raise ValueError("Input cannot be empty")

        hidden_states, _ = self.transformer.forward(
            token_ids
        )

        return [
            linear(state, self.lm_head)
            for state in hidden_states
        ]

    def next_token_logits(self, token_ids):

        logits = self.forward(token_ids)

        return logits[-1]

    def predict_next(self, token_ids):

        logits = self.next_token_logits(token_ids)

        probabilities = softmax(logits)

        next_token = max(
            range(self.vocab_size),
            key=lambda i: probabilities[i]
        )

        return next_token, probabilities

    def generate(
        self,
        token_ids,
        max_new_tokens=5,
        eos_id=None
    ):

        generated = list(token_ids)

        for _ in range(max_new_tokens):

            next_token, _ = self.predict_next(
                generated
            )

            generated.append(next_token)

            if next_token == eos_id:
                break

        return generated


def main():

    vocabulary = [
        "<EOS>",
        "AQL",
        "AI",
        "can",
        "learn",
        "answer",
        "help",
        "users",
        "understand",
        "networks",
        "security",
        "Python"
    ]

    word_to_id = {
        word: i
        for i, word in enumerate(vocabulary)
    }

    prompt = ["AQL", "AI", "can"]

    token_ids = [
        word_to_id[word] for word in prompt
    ]

    model = TinyLanguageModel(
        vocab_size=len(vocabulary)
    )

    next_token, probabilities = model.predict_next(
        token_ids
    )

    print("AQL AI - Tiny Language Model")
    print("=" * 45)

    print("Vocabulary size:", len(vocabulary))
    print("Prompt:", " ".join(prompt))
    print("Token IDs:", token_ids)

    print("\nNext token probabilities:")

    ranking = sorted(
        range(len(vocabulary)),
        key=lambda i: probabilities[i],
        reverse=True
    )

    for i in ranking[:5]:

        print(
            f"{vocabulary[i]:12} "
            f"{probabilities[i]:.4f}"
        )

    print("\nPredicted token:", vocabulary[next_token])

    generated = model.generate(
        token_ids,
        max_new_tokens=10,
        eos_id=word_to_id["<EOS>"]
    )

    generated_text = " ".join(
        vocabulary[i] for i in generated
    )

    print("\nGenerated text:")
    print(generated_text)

    # Validate logits dimensions
    logits = model.forward(token_ids)

    assert len(logits) == len(token_ids)

    assert all(
        len(row) == len(vocabulary)
        for row in logits
    )

    # Validate probability distribution
    assert abs(sum(probabilities) - 1.0) < 1e-9

    # Validate generated tokens
    assert all(
        0 <= token < len(vocabulary)
        for token in generated
    )

    # Validate original prompt preservation
    assert generated[:len(token_ids)] == token_ids

    # Validate generation limit
    assert len(generated) <= len(token_ids) + 10

    # Validate causal independence
    assert model.forward(token_ids[:-1]) == logits[:-1]

    print("\nLogits dimensions: PASSED")
    print("Probability distribution: PASSED")
    print("Token validity: PASSED")
    print("Prompt preservation: PASSED")
    print("Generation limit: PASSED")
    print("Causal independence: PASSED")

    print("\nLanguage model validation: PASSED")


if __name__ == "__main__":
    main()
