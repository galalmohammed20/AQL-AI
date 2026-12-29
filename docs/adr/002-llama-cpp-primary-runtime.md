# ADR-002: Adopt llama.cpp as Primary Local Runtime

## Status

Accepted.

Supersedes the initial runtime selection in ADR-001.

## Context

Downloading the Ollama runtime was impractical
due to network interruptions and limited bandwidth.

## Decision

Use llama.cpp CPU inference as the primary
local runtime for the current implementation.

Retain Ollama as a future provider option.

## Rationale

- Smaller CPU runtime distribution
- GGUF compatibility
- Local REST API
- CPU-first inference
- No global installation required
- Compatible with the LLMProvider abstraction

## Consequences

AQL AI remains independent of a specific AI runtime.

Ollama support can be added later without replacing
the existing llama.cpp provider.
