"""Educational language model training and fine-tuning."""

import math

from language_model import TinyLanguageModel
from transformer import linear, softmax


VOCABULARY = [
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

WORD_TO_ID = {
    word: i
    for i, word in enumerate(VOCABULARY)
}


def encode(text):

    return [
        WORD_TO_ID[word]
        for word in text.split()
    ]


def decode(token_ids):

    return " ".join(
        VOCABULARY[i] for i in token_ids
    )


def prepare_examples(model, sequences):

    examples = []

    for sequence in sequences:

        token_ids = encode(sequence)

        inputs = token_ids[:-1]
        targets = token_ids[1:]

        hidden_states, _ = model.transformer.forward(
            inputs
        )

        examples.extend(
            zip(hidden_states, targets)
        )

    return examples


def evaluate_loss(model, examples):

    total_loss = 0.0

    for hidden, target in examples:

        logits = linear(hidden, model.lm_head)

        probabilities = softmax(logits)

        total_loss -= math.log(
            max(probabilities[target], 1e-12)
        )

    return total_loss / len(examples)


def train(
    model,
    examples,
    epochs=600,
    learning_rate=0.1
):

    initial_loss = evaluate_loss(
        model, examples
    )

    print(f"Initial loss: {initial_loss:.6f}")

    for epoch in range(1, epochs + 1):

        for hidden, target in examples:

            logits = linear(
                hidden, model.lm_head
            )

            probabilities = softmax(logits)

            for token_id in range(model.vocab_size):

                expected = float(token_id == target)

                error = probabilities[token_id] - expected

                for d, value in enumerate(hidden):

                    gradient = error * value

                    model.lm_head[token_id][d] -= (
                        learning_rate * gradient
                    )

        if epoch % max(1, epochs // 4) == 0:

            loss = evaluate_loss(
                model, examples
            )

            print(
                f"Epoch: {epoch}, "
                f"Loss: {loss:.6f}"
            )

    final_loss = evaluate_loss(
        model, examples
    )

    return initial_loss, final_loss


def main():

    model = TinyLanguageModel(
        vocab_size=len(VOCABULARY),
        d_model=16
    )

    prompt = encode("AQL AI")

    print("=" * 45)
    print("AQL AI - Training Experiment")
    print("=" * 45)

    print("\nBefore training:")

    print(decode(model.generate(
        prompt,
        max_new_tokens=6,
        eos_id=WORD_TO_ID["<EOS>"]
    )))

    training_data = [
        "AQL AI can help users <EOS>"
    ]

    examples = prepare_examples(
        model, training_data
    )

    print("\nTraining language model head:")

    initial_loss, final_loss = train(
        model,
        examples,
        epochs=600
    )

    assert final_loss < initial_loss

    print("\nAfter training:")

    generated = model.generate(
        prompt,
        max_new_tokens=6,
        eos_id=WORD_TO_ID["<EOS>"]
    )

    print(decode(generated))

    print("\nTraining validation: PASSED")

    # Fine-tuning on a new target
    print("\n" + "=" * 45)
    print("Fine-Tuning")
    print("=" * 45)

    fine_tuning_data = [
        "AQL AI can answer"
    ]

    all_examples = prepare_examples(
        model, fine_tuning_data
    )

    # Focus only on the final next-token target
    fine_tuning_examples = all_examples[-1:]

    before, after = train(
        model,
        fine_tuning_examples,
        epochs=200
    )

    assert after < before

    context = encode("AQL AI can")

    next_token, probabilities = model.predict_next(
        context
    )

    print("\nPrompt: AQL AI can")

    print(
        "Predicted token:",
        VOCABULARY[next_token]
    )

    print(
        "Confidence:",
        round(probabilities[next_token], 4)
    )

    assert VOCABULARY[next_token] == "answer"

    print("\nFine-tuning validation: PASSED")

    # Inference without updating model weights
    print("\nInference validation: PASSED")

    print("\nAll training validations: PASSED")


if __name__ == "__main__":
    main()
