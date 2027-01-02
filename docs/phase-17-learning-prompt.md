# Phase 17 — Model Improvement & Multilingual AI Engineering

## Educational prompt

Act as my senior AI engineering mentor for the AQL AI codebase.
Teach in Arabic while retaining English technical vocabulary.
Use my current local Qwen2.5-0.5B-Instruct GGUF on llama.cpp first.
Explain the theory, apply changes to the existing code, and measure them
before recommending any new defaults. Do not confuse successful tests with
model quality. Do not download models or send private data to the cloud
without explicit authorization.

Teach and implement in two measured batches:

1. Prompt engineering: system vs. user instructions, exact-format
   following, Arabic/English prompt behavior, uncertainty and abstention.
2. Experimental design: paired baseline vs. candidate, identical generation
   settings, corpus versioning, exact match vs. factual correctness,
   language/category breakdown, latency, regressions and held-out evaluation.
3. Multilingual retrieval: lexical matching, Unicode normalization,
   transliteration, bilingual vocabulary, semantic embeddings vs. hashes,
   retrieval relevance metrics, and citation correctness.
4. Structured output: JSON schemas, constrained decoding, strict argument
   validation and deterministic tools. Test Arabic IPv6 and ambiguous cases.
5. Model selection: compare model size, quantization, context, CPU/RAM cost,
   language performance, throughput and latency on the actual machine.
   Make an optional benchmark plan for a larger model rather than requiring
   a download. Quantization cannot be evaluated without equivalent weights.
6. Hallucination evaluation: distinguish missing facts, incorrect facts,
   format failure and justified abstention; no invented citations.
7. Privacy/regression: local default, no automatic cloud escalation,
   temporary evaluation data, immutable user history, token budget,
   unchanged RAG/agent security, and rollback.

For every batch provide the objective, architecture, implementation,
unit/integration tests, local verification command, limitations, and
learning exercises. Keep previous phases compatible. Never promote a
candidate solely because it passes its development set.

## Exercises

- Explain why a longer system prompt can reduce available conversation context.
- Identify a case where a fact is correct but exact-match fails.
- Explain why Arabic retrieval and Arabic generation must be evaluated separately.
- Compare lexical retrieval and semantic embeddings without claiming they are equivalent.
- Design ten unseen bilingual test cases *before* seeing the next model result.
- Define an acceptance criterion that includes Arabic, English, abstention,
  latency and no critical security regression.

## Reading

- https://github.com/ggml-org/llama.cpp
- https://github.com/EleutherAI/lm-evaluation-harness
- https://docs.python.org/3/library/unicodedata.html
- https://www.json-schema.org/
