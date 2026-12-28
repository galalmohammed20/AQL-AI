# Phase 04 - AI & LLM Fundamentals

## Project

AQL AI - Hybrid Local and Cloud AI Assistant

## Objective

Understand the mathematical and computational foundations
of artificial intelligence and large language models.

## Implemented Tasks

- 4.1 AI, Machine Learning and Deep Learning
- 4.2 Neural Networks
- 4.3 Tokenization
- 4.4 Embeddings
- 4.5 Transformer Architecture
- 4.6 Attention and Self-Attention
- 4.7 Large Language Models
- 4.8 Training, Fine-Tuning and Inference
- 4.9 Quantization and Model Optimization
- 4.10 Context Window and Text Generation
- 4.11 Model Evaluation
- 4.12 Practical Integration and Documentation

## Implementation

Educational experiments were implemented from scratch
using the Python standard library.

Location:

scripts/ai_fundamentals/

## Validation

The experiments include validation checks for:

- Neural network predictions
- Tokenization and decoding
- Attention and causal masking
- Next-token prediction
- Training loss reduction
- Weight quantization
- Text generation
- Model evaluation
- Integrated execution

## Limitations

These experiments are educational implementations,
not production-ready large language models.

The integration experiment trains only the language
model head while keeping the transformer frozen.

The quantization experiment measures packed weight
storage and reconstruction error. It does not implement
optimized quantized inference kernels.

## Next Phase

Phase 05 - Local AI Engine

Integrate a real local language model runtime with
the existing AQL AI provider architecture.
