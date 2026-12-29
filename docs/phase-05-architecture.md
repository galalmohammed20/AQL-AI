# Phase 05 - Local AI Engine Architecture

## Objective

Integrate a real local language model with AQL AI
while preserving the existing modular architecture.

## Architecture

User / CLI
    |
    v
ChatService
    |
    v
LLMProvider Interface
    |
    +-- EchoProvider (Testing)
    |
    +-- OllamaProvider (Local AI)
            |
            v
        HTTP Client
            |
            v
        Ollama Server
            |
            v
        Local Language Model

## Design Principles

- Separation of Concerns
- Dependency Inversion
- Open/Closed Principle
- Adapter Pattern
- Dependency Injection
- Provider Independence

## Hardware Strategy

- CPU-first inference
- Quantized language models
- GPU acceleration only if compatibility is verified
- Controlled memory usage
- Store downloaded model weights on the E drive

## Proposed Model Storage

/mnt/e/AQL-Models

## Security Requirements

- Bind the local inference service to loopback by default
- Avoid exposing the inference API publicly
- Validate requests and responses
- Configure timeouts
- Protect conversation privacy

## Integration Requirements

- Preserve the existing LLMProvider interface
- Keep EchoProvider available for testing
- Implement OllamaProvider as a separate adapter
- Integrate with the provider factory
- Maintain compatibility with existing unit tests

## Status

Architecture design completed.
Runtime installation and implementation pending.
