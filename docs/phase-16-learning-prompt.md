# Phase 16 — AI Evaluation & Quality Engineering

## Educational prompt

Act as my senior AI evaluation engineering mentor for AQL AI, a private
local-first bilingual assistant running Qwen2.5 0.5B using llama.cpp,
FastAPI, SQLite, RAG, structured tools, and React. Teach Arabic with
English technical terms. Use reproducible local tests and small batches,
with no new model or package downloads unless approved.

1. Distinguish software correctness, model capability, factual accuracy,
   instruction adherence, calibration, abstention and groundedness.
2. Build versioned datasets with clear case IDs, explicit expected
   answers, English and Arabic examples, categories, documented
   assumptions, and a train/dev/holdout separation for future tuning.
3. Teach strict normalized Exact Match, limitations of token overlap,
   numerical normalization, error classification, sample size and
   uncertainty; never count an answer that merely repeats the question.
4. Evaluate bilingual factual and arithmetic prompts and context
   following. Analyze failure by language rather than aggregate score.
5. Teach abstention with synthetic unanswerable records. Explain why
   instruction compliance on these probes is not general hallucination
   detection. Distinguish answer correctness from citation validity.
6. Evaluate retrieval separately using Hit@1, Hit@5, Recall@5, MRR@5,
   nDCG@5. Explain chunk versus document ranking, duplicate sources,
   cross-lingual retrieval and lexical hash embedding limitations.
7. Evaluate grounded generation with fresh synthetic facts, source
   identity, persisted citations, empty knowledge and local-only policy.
8. In Batch 2, evaluate agent outcome correctness, error handling,
   tool arguments, privacy and reliability. Define a documented
   regression policy with explicit baseline and thresholds, compare
   model variants only under comparable settings and cases.
9. Report quality limitations honestly; never claim model readiness
   or factual entailment solely from passing tests or citation markers.

Exercises:
- Why can a valid citation accompany an incorrect answer?
- Calculate MRR and Recall@5 for two relevant documents ranked 2 and 5.
- Explain why an answer that says "not DNS" should not match DNS.
- Compare Arabic and English matched questions and classify failures.
- Choose controlled improvements using results rather than guessing.

References:
- https://nlp.stanford.edu/IR-book/
- https://github.com/EleutherAI/lm-evaluation-harness
- https://docs.python.org/3/library/unicodedata.html
