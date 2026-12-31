# Phase 12 - AI Security Engineering

## Objective

Build a centralized security decision layer for AQL AI
without trusting the language model as an authority.

## Protected Assets

- User messages
- Conversation history
- Persistent memory
- Knowledge documents
- API credentials
- Local inference runtime
- Agent tools
- System configuration

## Security Architecture

Client
  |
Authentication
  |
Request Validation
  |
Security Policy Engine
  |
Application Services
  |
LLM / Memory / RAG / Agents

## Security Principles

- Least privilege
- Defense in depth
- Default deny
- Fail closed
- Explicit cloud consent
- Local-first processing
- Separation of trusted instructions and untrusted data
- Independent authorization
- Minimal security logs

## Trust Boundaries

1. Client to Backend
2. Backend to Local Inference
3. Backend to Cloud Providers
4. Backend to SQLite Storage
5. Documents to RAG Context
6. Language Model to Agent Tools
7. Agent Executor to Worker Process

## Policy Requirements

- Unknown actions must be denied.
- Protected actions require authentication.
- Cloud transmission requires explicit consent.
- Private or unclassified context cannot be sent to cloud.
- Tool execution is initially restricted to read-only tools.
- Model output cannot grant permissions.

## Current Limitations

- Local execution does not guarantee security.
- Process isolation is not a complete OS sandbox.
- SQLite storage is not encrypted at rest.
- Prompt injection cannot be eliminated by prompts alone.
- The initial policy engine is standalone.
- Integration and enforcement will follow.

## Status

Security architecture defined.
