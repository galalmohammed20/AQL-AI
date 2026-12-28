"""Educational language model evaluation."""

import math
from dataclasses import dataclass
from time import perf_counter

from transformer import softmax

from language_model import TinyLanguageModel

from training import (
    VOCABULARY,
    encode,
    prepare_examples,
    train
)


@dataclass(frozen=True)
class EvaluationResult:

    accuracy: float
    loss: float
    perplexity: float
    latency_ms: float
    tokens_per_second: float
    total_tokens: int


def evaluate(model, dataset):

    correct = 0
    total_tokens = 0
    total_loss = 0.0

    started = perf_counter()

    for text in dataset:

        token_ids = encode(text)

        inputs = token_ids[:-1]
        targets = token_ids[1:]

        logits = model.forward(inputs)

        for row, target in zip(logits, targets):

            probabilities = softmax(row)

            prediction = max(
                range(len(row)),
                key=lambda i: probabilities[i]
            )

            if prediction == target:
                correct += 1

            total_loss -= math.log(
                max(probabilities[target], 1e-12)
            )

            total_tokens += 1

    elapsed = perf_counter() - started

    if total_tokens == 0:
        raise ValueError("Evaluation dataset is empty")

    loss = total_loss / total_tokens

    return EvaluationResult(
        accuracy=correct / total_tokens,
        loss=loss,
        perplexity=math.exp(loss),
        latency_ms=elapsed * 1000 / len(dataset),
        tokens_per_second=(
            total_tokens / max(elapsed, 1e-12)
        ),
        total_tokens=total_tokens
    )


def print_result(title, result):

    print(f"\n{title}")
    print("-" * 40)

    print(f"Accuracy: {result.accuracy * 100:.2f}%")
    print(f"Loss: {result.loss:.6f}")
    print(f"Perplexity: {result.perplexity:.4f}")
    print(f"Latency: {result.latency_ms:.4f} ms")
    print(f"Throughput: {result.tokens_per_second:.2f} tokens/s")
    print(f"Evaluated tokens: {result.total_tokens}")


def main():

    model = TinyLanguageModel(
        vocab_size=len(VOCABULARY),
        d_model=16
    )

    training_data = [
        "AQL AI can help users <EOS>",
        "users can learn Python <EOS>"
    ]

    test_data = [
        "AQL AI can understand networks <EOS>",
        "users can learn security <EOS>"
    ]

    assert not set(training_data) & set(test_data)

    print("AQL AI - Model Evaluation")
    print("=" * 45)

    before_train = evaluate(
        model, training_data
    )

    before_test = evaluate(
        model, test_data
    )

    print_result(
        "Training data - Before training",
        before_train
    )

    print_result(
        "Test data - Before training",
        before_test
    )

    examples = prepare_examples(
        model, training_data
    )

    print("\nTraining model:")

    train(
        model,
        examples,
        epochs=600
    )

    after_train = evaluate(
        model, training_data
    )

    after_test = evaluate(
        model, test_data
    )

    print_result(
        "Training data - After training",
        after_train
    )

    print_result(
        "Test data - After training",
        after_test
    )

    generalization_gap = (
        after_train.accuracy - after_test.accuracy
    )

    print(
        "\nGeneralization gap:",
        f"{generalization_gap * 100:.2f}",
        "percentage points"
    )

    # Validate learning on training data
    assert after_train.loss < before_train.loss

    # Validate evaluation metrics
    for result in [
        before_train,
        before_test,
        after_train,
        after_test
    ]:

        assert 0 <= result.accuracy <= 1
        assert result.loss >= 0
        assert math.isfinite(result.perplexity)
        assert result.perplexity >= 1
        assert result.latency_ms > 0
        assert result.tokens_per_second > 0
        assert result.total_tokens > 0

    print("\nDataset separation: PASSED")
    print("Training improvement: PASSED")
    print("Accuracy validation: PASSED")
    print("Loss validation: PASSED")
    print("Perplexity validation: PASSED")
    print("Performance metrics: PASSED")

    print("\nModel evaluation validation: PASSED")


if __name__ == "__main__":
    main()
