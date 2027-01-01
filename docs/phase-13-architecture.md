# Phase 13 - Frontend Engineering

## Objective

Build an original, secure, responsive and
local-first user interface for AQL AI.

## Technology Stack

- React
- TypeScript
- Vite
- CSS
- Fetch API
- Server-Sent Events
- Vitest
- Playwright

## Network Architecture

Frontend: 127.0.0.1:5173
Backend: 127.0.0.1:8000
Local inference: 127.0.0.1:8081

## Planned Features

- AI chat interface
- Streaming responses
- Request cancellation
- Conversation management
- Memory management
- Knowledge base and RAG
- Source citation display
- AI agents and tool execution
- Local and cloud model selection
- Settings
- Arabic and English support
- RTL and LTR layouts
- Dark and light themes
- Responsive design
- Accessibility

## Security Principles

- Local-first architecture
- Explicit cloud consent
- No direct access to inference server
- No API secrets in frontend source code
- No API secrets in localStorage
- No unrestricted CORS
- Safe rendering of AI-generated content
- Treat model output as untrusted data
- Preserve existing backend security policies

## Development Principles

- Component-based architecture
- Separation of concerns
- Type-safe API communication
- Reusable design system
- Automated testing
- Offline-first assets
- Minimal external dependencies

## Status

Architecture proposed.
Frontend implementation pending.
