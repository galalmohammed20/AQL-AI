# Phase 11 - AI Agents and Tool Calling

## Objective

Build a controlled agent execution architecture
for AQL AI.

## Components

- Agent request and result models
- Tool definitions
- Tool interface
- Tool registry
- Tool calling
- Planning
- Execution loop
- Agent state
- Permission management
- Human approval
- Memory integration
- RAG integration
- Agent API
- Evaluation

## Architecture Principles

- Separation of concerns
- Dependency inversion
- Explicit tool permissions
- Default deny for unsafe operations
- Bounded execution
- Input and output validation
- No arbitrary shell execution
- Local-first privacy
- Human approval for sensitive operations

## Initial Scope

Single-agent execution with explicitly registered tools.

Multi-agent coordination is outside the initial scope.

## Status

Implementation started.
