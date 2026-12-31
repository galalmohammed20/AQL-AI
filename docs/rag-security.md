# AQL AI - RAG Security Policy

## Trust Boundary

Retrieved documents are untrusted reference data.

Document contents must never become system
instructions or trusted executable commands.

## Implemented Security Components

- Restricted document paths
- File size and format limits
- Strict UTF-8 parsing
- Parameterized SQL queries
- Reference metadata validation
- Reference size and count limits
- Explicit deletion confirmation
- Citation identity validation
- Token-budget-aware context construction
- Special-token escaping
- Local-only RAG routing policy
- Approved loopback inference provider policy

## Cloud Privacy

RAG requests must use local inference.

Automatic routing must be constrained to local mode.

Explicit cloud RAG requests must be rejected.

Cloud fallback must not receive retrieved documents.

## Integration Requirements

Apply routing constraints before provider selection.

Validate the selected provider before inference.

Validate retrieved references before context building.

Preserve original conversation messages.

Keep document text out of application logs.

## Limitations

Prompt injection cannot be completely prevented
by formatting or token escaping.

Citation identity validation does not prove that
a factual claim is supported by its source.

The knowledge database is not encrypted.

Source trust, malware scanning, secure deletion
and multi-user isolation require additional work.

Backend enforcement is pending Phase 10.17.
