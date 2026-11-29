# Relay Core

A local relay for transferring tasks and context between AI agent sessions. The project is being developed in Python, starting with a small MVP for Claude Code, with plans to support additional agents later.

## Goal

Relay manages the coding task execution cycle: it isolates working changes, stores structured state, transfers context to the next agent, and verifies the result. The system core must remain independent of any specific AI provider.

## Technologies

- Python 3.11+

- First integration: official Claude Agent SDK for Python

- pytest for testing

- Ruff for formatting and static analysis

- Git worktrees for agent workspace isolation

## Documentation

- [SPECIFICATION.md](./SPECIFICATION.md) - technical specification, architecture, development rules, and implementation roadmap.

- [AGENTS.md](./AGENTS.md) - mandatory rules for AI agents and developers.

## Architectural Principles

- **Local-first:** working state and contracts are stored locally.

- **Isolation:** each agent works in a separate Git worktree. The main branch remains protected until changes have been verified and explicitly approved by the user.

- **Provider independence:** AI platforms are integrated through separate adapters.

- **State transfer:** task continuation relies on a versioned Continuation Contract, not solely on chat history.

- **Security:** recognized secrets are redacted before context is transferred or written to logs.

- **Verification:** changes must pass the required checks and tests.

- **Incremental development:** start with one adapter and one complete execution cycle. Add other providers after the core has stabilized.

## Implementation Roadmap

1. Python package scaffold and CLI. **Completed.**

2. Continuation Contract and local JSON persistence. **Completed.**

3. Redactor and Git worktree isolation.

4. Claude Agent SDK adapter.

5. Orchestrator, task handoff, verification, and recovery.

The detailed roadmap and definition of done are documented in [SPECIFICATION.md](./SPECIFICATION.md).

## Current Status

**Core foundation implemented.**

The repository currently includes:

- Python package structure and CLI scaffold.

- Continuation Contract data model with validation.

- Local JSON persistence for Continuation Contracts.

- Automated tests for the implemented components.

The current test suite and code quality checks have passed.

Redactor, automated worktree management, provider adapters, orchestration, and the complete agent handoff cycle are not yet implemented.
