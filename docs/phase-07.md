# Phase 07 - AI Orchestrator

## Project

AQL AI v0.1.0

## Objective

Build a modular AI orchestration layer responsible
for request preparation, model execution coordination,
and response processing.

## Implemented Components

- Orchestration request and response models
- Prompt builder
- Centralized system prompt management
- Sliding-window context management
- Token budget management
- Real llama.cpp token counting
- Request processing pipeline
- Response processing
- Controlled retry policy
- Asynchronous timeout and cancellation
- AIOrchestrator
- StreamingOrchestrator
- Backend and CLI integration
- Dependency injection

## Architecture

Client
    |
    v
FastAPI / CLI
    |
    v
Chat Service / Stream Chat Service
    |
    v
AI Orchestrator / Streaming Orchestrator
    |
    v
Request Pipeline
    |
    +-- Context Manager
    +-- System Prompt Manager
    +-- Token Budget Manager
    |
    v
LLM Provider
    |
    v
Local Inference Engine

## Model Configuration

Model: Qwen2.5-0.5B-Instruct
Runtime: llama.cpp
Runtime context: 2048 tokens
Training context: 32768 tokens
Output budget: 256 tokens
Safety margin: 32 tokens
Default input budget: 1760 tokens
Default history window: 6 complete turns

## Token Counting Validation

| Language | Estimated | Tokenizer | Actual |
|----------|-----------|-----------|--------|
| English  | 271       | 67        | 67     |
| Arabic   | 304       | 74        | 74     |

The local tokenizer matched actual inference
prompt token counts in both validation samples.

## Execution Policies

- Maximum two attempts by default
- Retry selected temporary HTTP errors
- No automatic retry of streaming responses
- Preserve conversation history on failure
- Reject requests exceeding the context budget
- Close asynchronous generators on cancellation
- Validate runtime context against configured budget

## Testing Results

- Automated tests: 260 passed
- Overall backend coverage: 87%
- AIOrchestrator coverage: 100%
- ContextManager coverage: 100%
- SystemPromptManager coverage: 100%
- StreamingOrchestrator coverage: 93%
- LlamaCppTokenCounter coverage: 82%

## Local Inference Validation

- Real local model generation verified
- System instructions injected successfully
- Provider-aware token counting verified
- Conversation history updated after successful generation

## Known Limitations

- Local context window configured at 2048 tokens
- Requires matching runtime context configuration
- Repeated token-counting requests can add latency
- Streaming CLI requires additional automated tests
- No persistent semantic memory yet
- No cloud provider integration yet
- Prompt injection protection requires further work
- Synchronous inference has no strict end-to-end deadline
- Model output validation does not guarantee factual accuracy

## Next Phase

Phase 08 - Memory System
