# Phase 15 — Performance and Optimization Engineering

Batch 1: token count deduplication, real inference, cache experiment,
resource snapshots and timing. Batch 2: exact vector query normalization
reuse, database microbenchmark, bounded concurrency and recovery.

## Recorded Batch 1 target baseline (WSL, 2027-01-01)

- Qwen2.5 0.5B, CPU, 8 logical CPUs, output cap 96, temperature 0.
- Target: 1062 Python tests passed, 82 frontend tests passed, build passed,
  lint 6 warnings and zero errors. 21 real integration groups passed.
- Synthetic counter calls: 2→1, 5→4, 8→7; identical accepted context.
- Direct latency median (English): cache requested false 1.648 s,
  true 1.293 s; Arabic: false 1.110 s, true 0.801 s.
- Backend median first **visible validated text**: English 0.751 s,
  Arabic 1.058 s; total latency 0.755 s and 1.062 s, respectively.
- llama RSS at boundaries: 622751744 to 632606720 bytes
  (about 594 to 603 MiB). CPU seconds 83.55 over 29.25 s
  (about 2.86 logical core-equivalents on average).
- Cloud without consent blocked. Real memory, RAG citations and
  agent integration preserved. Cloud feature tests used a mock.

These are exploratory measurements of the installed Batch 1 version,
not a measured before/after software speedup. Direct scenarios use
different prompt templates from the backend; subtracting their medians
does not estimate backend overhead. Cache requested true is not proof
of a cache hit. Three runs do not establish a reliable tail SLA.

## Batch 2

15.8: 1/2/4 concurrent independent chat requests, two short batches
each. Measure completed requests/sec and successful-request median/P95,
count 429 and 503 separately, verify unique persisted histories, recovery,
and cloud consent. This is not a sustained production stress test.

15.9: temporary SQLite with 500 synthetic conversations, timed catalog
list/search/history and pair writes, EXPLAIN QUERY PLAN, integrity and
foreign-key checks. No schema or journal-mode changes.

15.10: normalize the query vector once per search instead of once per
candidate, keeping the same stable floating-point operations, stored-vector
validation, filtering and tie ordering. Reuse only within one request.
Measure equal scores using fixed synthetic vectors and alternating runs.
This reduces temporary allocations and redundant CPU work; no claims
about end-to-end RAG latency until measured.

15.11: controlled configuration tuning protocol. Keep four threads,
context 2048, current model, single slot and default security settings
unless evidence supports a change. For a future controlled comparison,
record baseline settings, stop active chats, run
`AQL_LLAMA_THREADS=2 bash aql restart` and the same benchmark, then
repeat with 4 threads (restore the existing setting). Do not enlarge
context without matching the runtime and token-budget metadata. Do not
increase process concurrency by weakening admission or output checks.
No automatic parameter tuning or pressure on the live database.

15.12: full regression + report. Run:
```bash
bash scripts/verify_phase15_batch2.sh --live
```
This repeats Batch 1 and then executes database, retrieval and short load
benchmarks. No new dependencies. Private metric-only JSON reports
under ~/.local/share/aql-ai/performance. A 429/503 in the multi-request
groups is reported rather than counted as success; degradation must be
interpreted, and the single-request baseline and recovery must succeed.
No arbitrary wall-clock speed threshold; require score/history/integrity
equivalence. Real speed targets require comparable repeated runs.
No external cloud, Playwright, Docker or CI is executed here.

## References

- https://www.sqlite.org/eqp.html
- https://docs.python.org/3/library/concurrent.futures.html
- https://docs.python.org/3/library/math.html#math.fsum
- https://github.com/ggml-org/llama.cpp


## Final Target Verification

- Backend tests: 1070 PASSED
- Frontend tests: 82 PASSED
- Real integration: 21 groups PASSED
- Production build: PASSED
- Lint: 6 warnings, 0 errors
- Vector scoring: 72.84 ms to 41.40 ms
- Vector scoring improvement: 43.16%
- Score equivalence: PASSED
- Concurrent requests: 14/14 PASSED
- Recovery request: PASSED
- SQLite integrity: PASSED
- Cloud privacy: PASSED

Status: Phase 15 verification completed.
