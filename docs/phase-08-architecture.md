# Phase 08 - Memory System Architecture

## Project

AQL AI v0.1.0

## Objective

Build a modular and persistent memory system
for the AQL AI assistant.

## Memory Types

- Short-Term Memory
- Long-Term Memory
- Conversation History
- Episodic Memory
- Semantic Memory
- Conversation Summaries

## Target Architecture

AI Orchestrator
    |
    v
Memory Service
    |
    +-- Short-Term Memory
    +-- Long-Term Memory
    +-- Summarization
    +-- Memory Retrieval
    |
    v
Repository Interface
    |
    v
SQLite Database

## Storage Strategy

- SQLite as the initial persistent storage engine
- Preserve existing repository interfaces
- Preserve existing JSON conversation files
- Parameterized SQL queries
- Transactional conversation updates
- Versioned database migrations
- Indexed memory retrieval

## Proposed Database Entities

- Conversations
- Messages
- Memories
- Conversation Summaries

## Privacy Principles

- Explicit control over saved personal memories
- No automatic storage of API keys or credentials
- Separate conversation history from long-term facts
- Support memory deletion and correction
- Keep database files outside Git
- No cloud synchronization without authorization

## Initial Constraints

- Local single-user development
- Preserve existing API contracts
- Preserve existing orchestration behavior
- No additional database server
- No external embedding models in this phase
- Validate SQLite locking on the selected filesystem
- Do not remove existing user data

## Future Integration

- Hybrid AI
- Semantic retrieval
- Vector databases
- RAG
- AI agents
- Multi-user authorization

## Status

Architecture proposed.
Implementation pending.
