# Phase 16 Batch 1 — Bilingual evaluation baseline

The existing application, model, security policy, databases and
dependencies are unchanged. All files in this update are evaluation,
test or documentation assets.

Versioned suite: evaluations/phase16/suite-v1.json.
24 short-answer cases (12 English, 12 Arabic): facts, arithmetic,
context extraction and explicit abstention. English and Arabic prompts
are paired in topic and expected answer. Strict normalized exact match
accepts Unicode decimal digits, case and final punctuation, but not
negation, additional guesses or explanatory text. Consequently the
metric combines correctness with format compliance, not general answer
quality. The four abstention prompts ask for UNKNOWN if a provided
record lacks the answer. This is a narrow compliance probe.

Retrieval: ten synthetic documents, fourteen labeled queries including
literal, paraphrase, two-source and cross-lingual cases. Four methods
(keyword, vector, hybrid, reranked). Evaluate top five chunks; a document
can contribute at most one hit, duplicates still occupy rank positions.
Metrics are binary Hit@1, Hit@5, Recall@5, MRR@5, nDCG@5, reported by
language and category. Cross-lingual labels are intentional hard cases
for hash embeddings. No required score threshold yet.

Live evaluation uses a fresh temporary persistent FastAPI application,
loopback llama.cpp only, cloud disabled, fixed temperature zero and 96
output tokens. Each prompt starts a fresh independent conversation;
verify persisted content exactly. Test empty knowledge protection,
then a newly generated code in one synthetic document in both languages.
Report strict code match and cited source separately. A 502 provider
rejection is counted as an unsuccessful case; unexpected service errors,
wrong routing, missing history, and privacy violations fail execution.
Scores are a baseline, not a certificate of accuracy. No raw answer,
prompt, secret or conversation identifier in the private metrics report.
Temporary databases are cleaned up. No external cloud requests.
This is a small, handcrafted suite and no model tuning or held-out
quality threshold is claimed. Batch 2 will use the target baseline.

Run:
```bash
bash scripts/verify_phase16_batch1.sh --live
```

Without --live: full software regression and retrieval evaluation.
Standalone evaluation: .venv/bin/python -m scripts.evaluate_phase16 --live
Reports: ~/.local/share/aql-ai/quality/ (private Linux directory).
The dataset SHA-256 enables identifying comparable runs.
