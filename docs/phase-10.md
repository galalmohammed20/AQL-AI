# Phase 10 - RAG Engineering

## Objective

Implement local-first retrieval-augmented generation
for the AQL AI hybrid assistant.

## Implemented Components

- Document ingestion
- TXT and Markdown parsing
- Unicode text normalization
- Text chunking
- Versioned document and chunk metadata
- Hash-based embeddings
- SQLite vector storage
- Keyword retrieval with FTS5
- Vector similarity search
- Hybrid retrieval
- Retrieval reranking
- Context construction and token budgets
- Source citation validation
- Knowledge management
- Authenticated knowledge REST API
- Normal and streaming RAG
- Persistent citation storage
- Conversation history citation recovery
- Database schema migration V3
- Local-only RAG history routing
- Trusted local provider validation

## Evaluation

Documents: 10

Queries: 10

| Method | Hit@1 | Hit@3 | MRR@3 | Median | P95 |
|--------|-------|-------|-------|--------|-----|
| keyword | 100.00% | 100.00% | 1.0000 | 0.484 ms | 0.630 ms |
| vector | 100.00% | 100.00% | 1.0000 | 2.002 ms | 2.345 ms |
| hybrid | 100.00% | 100.00% | 1.0000 | 2.990 ms | 6.327 ms |
| reranked | 100.00% | 100.00% | 1.0000 | 2.696 ms | 3.592 ms |

## Verification

- Automated tests: 797
- Test duration: 12.908 seconds
- Regression tests: PASSED
- Security tests: PASSED
- Real local inference: PASSED
- Real streaming: PASSED
- Persistent citations: PASSED
- Retrieval evaluation baseline: PASSED

## Limitations

- The evaluation corpus is small and synthetic.
- Hash embeddings are not semantic transformer embeddings.
- Citation labels do not prove factual entailment.
- Prompt injection is mitigated, not eliminated.
- SQLite databases are not encrypted at rest.
- Historical RAG responses created before citation
  persistence may lack privacy metadata.
- The system is currently intended for local,
  single-user operation.

## References

- https://sqlite.org/fts5.html
- https://sqlite.org/lang_transaction.html
- https://fastapi.tiangolo.com/
- https://genai.owasp.org/llm-top-10/
- https://nlp.stanford.edu/IR-book/

## Status

Phase 10 verification completed.
