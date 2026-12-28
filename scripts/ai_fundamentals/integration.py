"""AQL AI integrated language model experiment."""

import math

from language_model import TinyLanguageModel

from training import (
    VOCABULARY,
    encode,
    decode,
    prepare_examples,
    train
)

from generation import generate

from evaluation import evaluate, print_result

from quantization import (
    quantize,
    dequantize,
    pack_weights,
    unpack_weights
)


def main():

    print("=" * 50)
    print("AQL AI - Integrated AI Fundamentals")
    print("=" * 50)

    # 1. Initialize the language model

    model = TinyLanguageModel(
        vocab_size=len(VOCABULARY),
        d_model=16
    )

    training_data = [
        "AQL AI can help users <EOS>",
        "users can learn Python <EOS>"
    ]

    test_data = [
        "AQL AI can answer users <EOS>",
        "users can learn security <EOS>"
    ]

    # 2. Evaluate before training

    before = evaluate(model, training_data)

    print_result("Before training", before)

    # 3. Train the language model head

    print("\nTraining model...")

    examples = prepare_examples(
        model, training_data
    )

    train(model, examples, epochs=600)

    trained = evaluate(model, training_data)

    print_result("After training", trained)

    assert trained.loss < before.loss

    # 4. Quantize the language model head

    print("\nQuantizing language model head...")

    rows = len(model.lm_head)
    columns = len(model.lm_head[0])

    weights = [
        weight
        for row in model.lm_head
        for weight in row
    ]

    quantized, scale = quantize(weights, 8)

    packed = pack_weights(quantized, 8)

    restored = dequantize(
        unpack_weights(packed, 8, len(weights)),
        scale
    )

    model.lm_head = [
        restored[i * columns:(i + 1) * columns]
        for i in range(rows)
    ]

    print("FP32 bytes:", len(weights) * 4)
    print("INT8 bytes:", len(packed))

    # 5. Evaluate the quantized model

    optimized = evaluate(model, training_data)

    print_result("After quantization", optimized)

    print(
        "\nQuantization loss change:",
        round(optimized.loss - trained.loss, 6)
    )

    assert math.isfinite(optimized.loss)

    # 6. Evaluate unseen sequences

    test_result = evaluate(model, test_data)

    print_result("Unseen data evaluation", test_result)

    # 7. Generate text

    prompt = encode("AQL AI")

    weights_before = tuple(
        tuple(row) for row in model.lm_head
    )

    generated = generate(
        model,
        prompt,
        max_context=16,
        max_new_tokens=8,
        temperature=0,
        eos_id=0
    )

    print("\nPrompt:", decode(prompt))
    print("Generated:", decode(generated))

    weights_after = tuple(
        tuple(row) for row in model.lm_head
    )

    assert weights_before == weights_after
    assert generated[:len(prompt)] == prompt

    print("\nTraining: PASSED")
    print("Quantization round-trip: PASSED")
    print("Evaluation: PASSED")
    print("Text generation: PASSED")
    print("Inference weight preservation: PASSED")

    print("\nAQL AI integration validation: PASSED")


if __name__ == "__main__":
    main()
