"""Context management and token sampling."""

from random import Random

from transformer import softmax

from language_model import TinyLanguageModel

from training import VOCABULARY, encode, decode


def context_window(token_ids, max_context):

    if max_context < 1:
        raise ValueError("Context size must be positive")

    return list(token_ids[-max_context:])


def sampling_distribution(
    logits,
    temperature=1.0,
    top_k=None,
    top_p=1.0
):

    if not logits:
        raise ValueError("Logits cannot be empty")

    if temperature < 0:
        raise ValueError("Invalid temperature")

    if top_k is not None and top_k < 1:
        raise ValueError("Invalid top_k")

    if not 0 < top_p <= 1:
        raise ValueError("Invalid top_p")

    if temperature == 0:

        best = max(
            range(len(logits)),
            key=lambda i: logits[i]
        )

        return {
            best: 1.0
        }

    probabilities = softmax([
        value / temperature
        for value in logits
    ])

    ranked = sorted(
        range(len(probabilities)),
        key=lambda i: probabilities[i],
        reverse=True
    )

    if top_k is not None:

        ranked = ranked[:top_k]

    total = sum(
        probabilities[i] for i in ranked
    )

    selected = {}
    cumulative = 0.0

    for i in ranked:

        probability = probabilities[i] / total

        selected[i] = probability

        cumulative += probability

        if cumulative >= top_p:
            break

    total = sum(selected.values())

    return {
        i: probability / total
        for i, probability in selected.items()
    }


def generate(
    model,
    token_ids,
    max_context=8,
    max_new_tokens=10,
    temperature=1.0,
    top_k=None,
    top_p=1.0,
    eos_id=None,
    seed=42
):

    if not token_ids:
        raise ValueError("Prompt cannot be empty")

    if max_new_tokens < 0:
        raise ValueError("Invalid generation limit")

    rng = Random(seed)

    generated = list(token_ids)

    for _ in range(max_new_tokens):

        context = context_window(
            generated, max_context
        )

        logits = model.next_token_logits(context)

        distribution = sampling_distribution(
            logits,
            temperature=temperature,
            top_k=top_k,
            top_p=top_p
        )

        next_token = rng.choices(
            list(distribution.keys()),
            weights=list(distribution.values()),
            k=1
        )[0]

        generated.append(next_token)

        if next_token == eos_id:
            break

    return generated


def main():

    print("AQL AI - Text Generation")
    print("=" * 45)

    model = TinyLanguageModel(
        vocab_size=len(VOCABULARY)
    )

    prompt = encode("AQL AI can")

    configurations = [
        ("Greedy", 0.0, None, 1.0),
        ("Low temperature", 0.3, None, 1.0),
        ("High temperature", 1.5, None, 1.0),
        ("Top-K", 1.0, 3, 1.0),
        ("Top-P", 1.0, None, 0.8)
    ]

    for name, temperature, top_k, top_p in configurations:

        result = generate(
            model,
            prompt,
            max_context=8,
            max_new_tokens=10,
            temperature=temperature,
            top_k=top_k,
            top_p=top_p,
            eos_id=0
        )

        print(f"\n{name}:")
        print(decode(result))

    # Validate context truncation
    assert context_window(
        [1, 2, 3, 4, 5], 3
    ) == [3, 4, 5]

    # Validate greedy decoding
    assert sampling_distribution(
        [1.0, 3.0, 2.0],
        temperature=0
    ) == {1: 1.0}

    # Validate Top-K
    distribution = sampling_distribution(
        [1.0, 3.0, 2.0],
        top_k=2
    )

    assert len(distribution) == 2
    assert 0 not in distribution

    # Validate Top-P
    distribution = sampling_distribution(
        [3.0, 1.0, 0.0],
        top_p=0.7
    )

    assert len(distribution) == 1

    # Validate probability normalization
    assert abs(
        sum(distribution.values()) - 1
    ) < 1e-9

    # Validate reproducible sampling
    first = generate(model, prompt, seed=42)

    second = generate(model, prompt, seed=42)

    assert first == second

    # Validate generation limit
    assert len(first) <= len(prompt) + 10

    # Validate original prompt preservation
    assert first[:len(prompt)] == prompt

    # Validate EOS stopping
    class EOSModel:

        def next_token_logits(self, token_ids):
            return [10.0, 0.0]

    result = generate(
        EOSModel(),
        [1],
        temperature=0,
        eos_id=0
    )

    assert result == [1, 0]

    print("\nContext window: PASSED")
    print("Greedy decoding: PASSED")
    print("Top-K sampling: PASSED")
    print("Top-P sampling: PASSED")
    print("Probability normalization: PASSED")
    print("Reproducibility: PASSED")
    print("Generation limit: PASSED")
    print("Prompt preservation: PASSED")
    print("EOS stopping: PASSED")

    print("\nText generation validation: PASSED")


if __name__ == "__main__":
    main()
