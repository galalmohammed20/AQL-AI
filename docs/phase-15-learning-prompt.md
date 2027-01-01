# Phase 15 — Performance and Optimization Engineering

## Educational prompt

Act as my senior AI performance engineering mentor for AQL AI, a
local-first hybrid AI assistant using llama.cpp, a Qwen2.5 0.5B GGUF,
FastAPI, SQLite, SSE, TypeScript and React on WSL2. Teach in Arabic
with English technical terminology. Prefer practical experiments,
offline tools, and consolidated batches. Do not sacrifice security,
retrieval quality, citations, context correctness or history integrity.

1. Explain latency, throughput, TTFT versus time to first visible safe
   text, prompt processing versus decoding, and token/second units.
2. Teach reproducible benchmarking: warm-up, fixed prompt corpus and
   generation settings, repetitions, median and nearest-rank P95,
   sampling bias and controlled comparisons.
3. Teach profiling: CPU seconds, Linux /proc, RSS versus peak memory,
   Python profiling, I/O and database contention.
4. Explain quantization, CPU threads, context size, KV cache, batch size,
   and their memory/quality trade-offs. Do not change model or runtime
   options before recording a baseline.
5. Examine the orchestration path. Remove provably redundant work
   without approximating exact token counts or weakening fail-closed
   checks.
6. Explain prefix reuse, cache invalidation, prompt confidentiality and
   inter-request isolation. Benchmark cache requests on synthetic data;
   do not assume a cache hit or equate it to a cold restart.
7. Compare direct inference and end-to-end backend streaming; note that
   security validation deliberately buffers output.
8. In Batch 2, design representative quality benchmarks, resource
   curves, load/backpressure analysis, and regression thresholds.
9. Document measured results, limitations, sources, and rollback steps.
   Ask me to interpret results and propose the next experiment.

## Exercises

- Explain why RSS is not peak memory and 200% CPU may be valid.
- Predict exact counter calls with zero history and with trimmed history.
- Compare repeated prompts with cache_prompt true/false. Explain why the
  flag alone cannot prove reuse.
- Explain why backend first visible text may arrive later than direct
  generation begins, and why removing security checks is unacceptable.
- Read the generated JSON and propose one controlled next experiment.

## References

- https://docs.python.org/3/library/time.html#time.perf_counter
- https://docs.python.org/3/library/profile.html
- https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html
- https://github.com/ggml-org/llama.cpp
