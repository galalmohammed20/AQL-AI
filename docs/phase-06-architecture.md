# Phase 06 - Backend Architecture

## Objective

Expose AQL AI functionality through a modular REST API
using FastAPI while preserving the existing architecture.

## Architecture

Client
    |
    v
FastAPI API Layer
    |
    v
Request and Response Validation
    |
    v
ChatService / StreamChatService
    |
    +-- Conversation Repository
    |
    +-- LLMProvider Interface
            |
            v
        LlamaCppProvider
            |
            v
        Local Inference Server

## Technology Stack

- Python
- FastAPI
- Pydantic
- Uvicorn
- HTTPX
- REST API
- Server-Sent Events

## Network Configuration

Backend: 127.0.0.1:8000
Local inference: 127.0.0.1:8081

## Proposed API Endpoints

- GET /health
- GET /ready
- POST /api/v1/chat
- POST /api/v1/chat/stream
- POST /api/v1/conversations
- GET /api/v1/conversations/{id}

## Architecture Principles

- Separation of Concerns
- Dependency Inversion
- API Versioning
- Dependency Injection
- Provider Independence
- Input Validation
- Testability

## Initial Constraints

- Local-only network binding
- Preserve the existing CLI applications
- Retain EchoProvider for automated testing
- Do not block the asynchronous event loop
- Use a single application worker initially
- Do not assume JSON conversation storage is concurrency-safe
- Keep inference credentials separate from backend credentials

## Status

Architecture proposed.
API implementation pending.
