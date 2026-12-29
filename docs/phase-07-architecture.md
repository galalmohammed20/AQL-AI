# Phase 07 - AI Orchestrator Architecture

## Project

AQL AI v0.1.0

## Objective

Introduce a modular orchestration layer for intelligent
request processing and language model interaction.

## Target Architecture

Client
    |
    v
FastAPI Backend
    |
    v
ChatService / StreamChatService
    |
    v
AI Orchestrator
    |
    +-- Prompt Manager
    +-- Context Manager
    +-- Token Budget Manager
    +-- Request Processing Pipeline
    +-- Response Processor
    +-- Retry and Timeout Policy
    |
    v
LLM Provider Interface
    |
    +-- EchoProvider
    +-- LlamaCppProvider
    +-- Future Cloud Providers

## Responsibilities

### API Layer

- HTTP request handling
- Authentication
- Request validation
- HTTP response serialization

### Chat Services

- Conversation lifecycle
- Conversation history management
- Successful message updates
- Repository interaction through the application layer

### AI Orchestrator

- Request preparation
- System prompt integration
- Context management
- Token budget management
- Model execution coordination
- Response processing
- Timeout and cancellation handling
- Streaming coordination

### LLM Provider

- Model communication
- Provider-specific implementation
- Normal and streaming inference
- Provider response handling

## Design Principles

- Separation of Concerns
- Single Responsibility Principle
- Dependency Inversion Principle
- Composition over Inheritance
- Provider Independence
- Dependency Injection
- Testability
- Privacy by Design

## Constraints

- Preserve existing API contracts
- Preserve existing CLI applications
- Preserve conversation history on generation failure
- Do not duplicate conversation storage
- Do not automatically retry partially delivered streams
- Do not silently truncate the current user message
- Keep provider-specific logic outside the orchestrator
- Keep API credentials outside application prompts
- Use the existing local model
- No additional external dependencies at this stage

## Future Integration

- Persistent memory
- Hybrid model routing
- Retrieval-Augmented Generation
- AI agents
- Tool calling
- Multimodal processing

## Status

Architecture designed.
Implementation pending.
