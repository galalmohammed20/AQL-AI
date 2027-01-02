# Phase 17 — Batch 01: Local bilingual prompt evaluation

## Implementation

- Default baseline prompt is unchanged byte-for-byte.
- Optional trusted profile `bilingual-concise` adds format and abstention
  instructions in English and Arabic without accepting user-supplied system
  instructions. It is available only for the built-in local providers.
- Custom pipelines cannot be silently overridden.
- Existing pipeline, context budget and routing are retained.
- Production container reads the optional administrator environment variable
  `AQL_LOCAL_PROMPT_PROFILE`; absent means baseline. No default changed.
- The evaluation creates two isolated temporary API apps with distinct keys
  and databases, checks authentication and cloud denial, validates original
  history, and alternates the order of serial inference.
- Both profiles use the same local endpoint, model identifier, temperature,
  output budget, top-p, top-k and repeat penalty.
- 24 Phase 16 cases and 12 additional non-blind Phase 17 probes; 36 pairs
  (72 generations). Report: exact match by language and category, paired
  improved/regressed IDs, median latency, and provider rejections.
- Reports store metrics and case IDs, not model replies, in a private directory.

## Verification

Run from the project root:

```bash
bash aql status
bash scripts/verify_phase17_batch1.sh --live
```

Without `--live`, the command only validates the offline harness and runs
regression tests. With `--live`, llama.cpp must be running on 127.0.0.1:8081.
The running frontend/backend need not restart for this isolated evaluation.

## Interpretation and limitations

The old and new probes are small handcrafted sets, not a blind benchmark.
Exact match measures both content and formatting. A score improvement is
not proof of general Arabic understanding or absence of hallucinations.
Check regressions and abstention separately. No statistical confidence or
repeatability claim is made from one response per case. Report model
identifier is configured, not a cryptographic attestation of loaded weights.
RAG and agent planners have specialized prompts and are not independently
improved by this experiment. No semantic model or new weights are shipped.
The candidate is not activated automatically. Review the measured results
before any optional activation.

## Next batch

Evaluate retrieval changes independently, address structured Arabic tool
calls, and compare quality/latency tradeoffs before deciding which
experimental features are suitable for production.
