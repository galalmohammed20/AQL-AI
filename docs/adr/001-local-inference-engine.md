# ADR-001: Local Inference Engine

## Status

Accepted as the initial implementation strategy.

## Context

AQL AI requires a local language model runtime.

The current development environment has limited
GPU memory and available system disk space.

## Decision

Use Ollama as the primary local inference runtime.

Keep llama.cpp as an alternative runtime.

Consider Hugging Face Transformers for future
research and model customization.

Defer vLLM until server deployment is required.

## Rationale

- Local CPU inference
- Simple model management
- HTTP API integration
- Support for quantized models
- Reduced application-level runtime dependencies
- Compatibility with the existing provider abstraction

## Constraints

- Intel Core i7-6700HQ
- NVIDIA Quadro M1000M with 4 GB VRAM
- Approximately 15 GiB WSL memory
- Limited space on the Windows system drive

## Consequences

- Ollama runs separately from the Python application.
- AQL AI communicates with Ollama through HTTP.
- GPU acceleration requires compatibility verification.
- Model performance must be benchmarked.
- The provider architecture remains runtime-independent.

## Validation

Hardware compatibility and runtime installation
will be evaluated in the following tasks.
