# Phase 17 - Model Improvement and Multilingual AI Engineering

## Verified Quality Improvements

- Combined exact match: 16/36 -> 25/36.
- English: 11/18 -> 17/18.
- Arabic: 5/18 -> 8/18.
- Improved cases: 9.
- Regressed cases: 0.
- Agent correctness: 7/8 -> 8/8.
- Network analysis median latency: 1120 ms -> 114 ms.
- Additional synthetic retrieval Hit@5: 2/8 -> 8/8.

## Limitations

- The evaluation corpus is small and non-blind.
- Arabic generation remains limited.
- RAG citation formatting remains inconsistent.
- The experimental RAG prompt achieved only 2/6
  grounded answers and was rejected.
- Strict citation validation remains enabled.
- Real semantic embeddings were not benchmarked.
- Multiple model quantizations were not benchmarked.
- Experimental profiles remain optional.

## Status

Engineering implementation completed.
Model quality limitations remain open and documented.
