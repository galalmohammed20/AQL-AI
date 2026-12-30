# Phase 09 - Hybrid AI and Model Routing

## Objective

Build a secure hybrid AI architecture that supports
local and cloud language model providers.

## Proposed Components

- Model Registry
- Provider Capabilities
- Cloud Provider Abstraction
- Provider Health Monitor
- Task Complexity Classifier
- Model Router
- Fallback Policy
- Circuit Breaker
- Token Usage Tracker
- Cost Tracker
- Privacy-Aware Routing

## Routing Modes

- Local
- Cloud
- Auto

## Architecture Decisions

- Local inference is the default.
- Cloud execution requires explicit authorization.
- Model selection is performed per request.
- Provider configurations remain independent.
- Token budgets are provider-specific.
- Existing application services are preserved.
- Routing rules are deterministic initially.
- Mock providers are used for automated tests.

## Privacy Requirements

- Long-term memory remains local.
- Memory consent does not authorize cloud transfer.
- Existing local conversation history is not
  transmitted to cloud providers in the initial design.
- Cloud provider credentials remain separate
  from backend authentication credentials.
- Credentials must not appear in logs or Git.
- Routing must fail closed when authorization
  requirements are not satisfied.

## Reliability Requirements

- Support offline local inference.
- Distinguish transient failures from permanent errors.
- Apply bounded retries and timeouts.
- Avoid automatic fallback on authentication failures.
- Do not switch providers after streaming output begins.
- Do not assume failed cloud requests are free.

## Existing Infrastructure

- Python 3.14
- FastAPI
- SQLite
- HTTPX
- llama.cpp
- Qwen2.5-0.5B-Instruct
- Request Pipeline
- AI Orchestrator
- Persistent Memory Services

## Baseline

- Automated tests: 361
- Backend coverage: 88%
- Phase 08 commit: 43bdef8

## Status

Architecture defined.
Implementation pending.
