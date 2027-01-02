# Phase 16 — AI Evaluation & Quality Engineering

## Batch 1 target reference (2027-01-01)

- 1084 backend tests, 82 frontend tests passed; production build passed.
  Six lint warnings, zero errors.
- Qwen2.5 0.5B, temperature 0, max output 96; 24 matched-language
  prompts, one response each. Strict normalized exact match:
  13/24 (54.17%); English 9/12 (75%); Arabic 4/12 (33.33%).
- Facts 7/12, arithmetic 2/4, context 3/4, explicit abstention 1/4.
  No provider rejections. These are not general accuracy or hallucination
  percentages; output format contributes to the score.
- Grounded probes: 0/2 strict answer matches, 2/2 expected citation-source
  matches. This does not establish that the answer was wrong: the raw
  replies were deliberately not retained. Empty knowledge and cloud
  denial succeeded.
- Retrieval: all four methods Hit@1 11/14, Hit@5 12/14, MRR@5 0.8214;
  both cross-language cases missed. This is a tiny synthetic corpus.
- Reference chat case scores extracted from the user's target report,
  with matching suite SHA-256. Baseline stored in
  evaluations/phase16/baseline-v1.json (only IDs/labels/scores/settings).

## Batch 2

16.8 — Agent reliability: eight bilingual required-tool prompts, including
addition with negatives and IPv4/IPv6 CIDR analysis on documentation
networks. Check structured parsed arguments, tool, exact output,
answer consistency, two-step completion, joint result. Half use SSE;
check started/done IDs and tool-result consistency. Reject unauthenticated
calls, unsupported tools, combined private context and insufficient step
budget. All actions are predefined offline operations. Model quality misses
are reported, not counted as successful tool calls.

16.9 — Grounded-answer diagnostics: preserve strict exact match and
source match, additionally report if the literal synthetic code appears.
Literal presence is not entailment (could appear in a negated answer).

16.10 — Bilingual retrieval candidate: conservative fixed networking
glossary expands query tokens only within the experimental harness.
Compare reranked original/expanded queries on original 14 cases and
8 additional cases in six different documents. Additional set was
designed after seeing baseline and is not a truly blind holdout. This
is a narrow development experiment, not general translation. No change
to production retrieval, database or prompt. Use independent corpora
before permitting any production behavior change.

16.11 — Paired model/run comparison: require identical suite fingerprint,
identical case IDs/languages/categories and binary scores; report gains
and losses by language plus declared model/settings. A repeat of the
same model is a repeatability check, not comparison of two models.
Accept a comparable local JSON report via --baseline for future runs.
No external provider or new model downloaded. Configuration metadata
does not identify exact GGUF bytes; for future cross-model ranking,
record weight hash, runtime version, context and repetitions.

16.12 — Quality regression and automation: full software regression,
retest original retrieval, repeat live QA and RAG once, compare to
baseline, evaluate agents and privacy. Fail for infrastructure, wrong
routing or policy failure; report model misses and score drift separately.
No arbitrary pass threshold for small stochastic model evaluations.
Do not choose a new model based only on this suite or silently weaken
privacy or context validation.

## Verification

```bash
bash scripts/verify_phase16_batch2.sh --live
```

Without --live: software checks and comparative retrieval experiments.
Reports stored under ~/.local/share/aql-ai/quality. New report contains
only case IDs, metrics, labels, settings, elapsed times and status.
No live user databases accessed. The same local model is used with
no cloud. No real second model comparison, sustained repeated sampling,
or general hallucination certification claimed.

## References

- https://nlp.stanford.edu/IR-book/
- https://github.com/EleutherAI/lm-evaluation-harness
- https://docs.python.org/3/library/ipaddress.html


## Final Target Verification

- Backend: 1094 tests PASSED
- Frontend: 82 tests PASSED
- Production build: PASSED
- Lint: 6 warnings, 0 errors
- English exact match: 75%
- Arabic exact match: 33.33%
- Overall exact match: 54.17%
- Agent joint match: 87.5%
- Calculator: 4/4
- Network analysis: 3/4
- Agent security policy: 4/4
- Citation source match: 2/2
- Literal grounded code present: 2/2
- Quality regression: none on fixed suite
- Cross-lingual retrieval experiment: 6/6
- Cloud privacy: PASSED

Status: Phase 16 verification completed.
Model quality limitations remain documented.
