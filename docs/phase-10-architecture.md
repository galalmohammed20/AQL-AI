# Phase 10 - RAG and Knowledge Base Engineering

## Objective

Extend AQL AI with a local-first document
retrieval and knowledge base architecture.

## Indexing Pipeline

Document
    -> Validation
    -> Parsing
    -> Normalization
    -> Chunking
    -> Metadata
    -> Indexing
    -> Knowledge Base

## Retrieval Pipeline

User Query
    -> Query Processing
    -> Keyword Retrieval
    -> Semantic Retrieval
    -> Hybrid Ranking
    -> Context Construction
    -> Token Budget Management
    -> LLM Generation
    -> Source Citations

## Architecture Principles

- Separation of concerns
- Local-first processing
- Modular components
- Provider independence
- Repository abstraction
- Dependency injection
- Source traceability
- Privacy by default
- Testability

## Initial Technology Stack

- Python standard library
- SQLite
- SQLite FTS5
- Existing FastAPI backend
- Existing AQL AI orchestration
- Existing llama.cpp runtime

## Security Requirements

- Validate document types and sizes
- Treat document contents as untrusted data
- Prevent document path traversal
- Require authenticated knowledge base operations
- Prevent unauthorized cloud transmission
- Respect model context limits
- Exclude private documents from Git
- Preserve source references

## Constraints

- Support limited hardware resources
- Avoid unnecessary external dependencies
- Start with plain text and Markdown
- Add PDF parsing in a later task
- Introduce embeddings incrementally
- Keep RAG optional
- Preserve existing conversation memory
- Do not modify existing production databases during tests

## Status

Architecture designed.
Implementation pending.
