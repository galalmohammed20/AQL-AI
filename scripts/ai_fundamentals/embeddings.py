"""Context-based educational word embeddings."""

import math


corpus = [
    "router connects network",
    "switch connects network",
    "apple tastes sweet",
    "banana tastes sweet",
    "الموجه يربط الشبكة",
    "المبدل يربط الشبكة",
    "التفاح طعمه حلو",
    "الموز طعمه حلو",
]

sentences = [
    text.lower().split()
    for text in corpus
]

vocabulary = sorted({
    word
    for sentence in sentences
    for word in sentence
})

word_to_id = {
    word: i
    for i, word in enumerate(vocabulary)
}

size = len(vocabulary)

embedding_table = [
    [0.0] * size
    for _ in range(size)
]


# Learn context co-occurrences.

window_size = 2

for sentence in sentences:

    for i, word in enumerate(sentence):

        word_id = word_to_id[word]

        start = max(0, i - window_size)
        end = min(len(sentence), i + window_size + 1)

        for j in range(start, end):

            if i == j:
                continue

            context_id = word_to_id[sentence[j]]

            embedding_table[word_id][context_id] += 1.0


def get_embedding(word):

    token_id = word_to_id[word]

    return embedding_table[token_id]


def cosine_similarity(a, b):

    dot_product = sum(
        x * y for x, y in zip(a, b)
    )

    norm_a = math.sqrt(sum(x ** 2 for x in a))
    norm_b = math.sqrt(sum(y ** 2 for y in b))

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot_product / (norm_a * norm_b)


print("Vocabulary size:", size)
print("Embedding dimensions:", size)

print("\nRouter ID:", word_to_id["router"])
print("Router vector:", get_embedding("router"))

pairs = [
    ("router", "switch"),
    ("router", "apple"),
    ("apple", "banana"),
    ("الموجه", "المبدل"),
    ("الموجه", "التفاح"),
]

for first, second in pairs:

    score = cosine_similarity(
        get_embedding(first),
        get_embedding(second)
    )

    print(f"{first} / {second}: {score:.4f}")


assert cosine_similarity(
    get_embedding("router"),
    get_embedding("switch")
) > 0.99

assert cosine_similarity(
    get_embedding("router"),
    get_embedding("apple")
) < 0.1

assert cosine_similarity(
    get_embedding("الموجه"),
    get_embedding("المبدل")
) > 0.99

print("\nEmbedding validation: PASSED")
