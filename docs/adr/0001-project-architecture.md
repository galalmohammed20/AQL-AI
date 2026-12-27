# ADR-0001: Initial Project Architecture

## Status

Accepted

## Context

AQL AI is a hybrid local and cloud AI assistant.
The project must be modular, secure, maintainable,
and suitable for limited hardware resources.

## Decision

- Adopt a Modular Monolith architecture.
- Use Python for backend development.
- Use Ubuntu WSL 2 as the development environment.
- Use an isolated Python virtual environment.
- Store project files on the E drive.
- Use Git and GitHub for version control.
- Use unittest for initial automated testing.
- Disable cloud integration and agents by default.
- Plan human approval for sensitive operations.

## Consequences

- Reduced initial architectural complexity.
- Clear separation of internal modules.
- Easier testing and maintenance.
- Potential filesystem performance limitations under WSL.
- AI library compatibility with Python 3.14 requires validation.
- Security policies still require implementation.

## Validation

- Application startup: Passed.
- Application name test: Passed.
- Application version test: Passed.
- Application output test: Passed.
