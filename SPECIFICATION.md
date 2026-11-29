# SPECIFICATION.md - Relay Core

This document is the primary technical specification for Relay Core. It describes the project goals, architecture, constraints, development rules, and completion criteria.

## 1. MVP Goals and Scope

**Goal:** Build a local orchestration system that passes a single coding task between multiple AI agents or sessions, preserves the task state, and verifies changes.

**Implementation language:** Python 3.11 or later.

**Initial target platform:** Windows 11. The architecture should not be tied to Windows where platform-specific behavior is unnecessary.

**Integration strategy:**
1. **Phase 1:** One working adapter for Claude Code using the official Claude Agent SDK for Python.
2. **Phase 2:** Adapters for other agents and providers, such as Codex, Gemini, OpenCode, and local models.
3. **Future development:** Support for multiple projects, agent queues, recovery after restarts, and additional storage backends.

Direct calls to the Anthropic Messages API are not part of the initial implementation. They may be added as a separate adapter if justified. Do not mix the API adapter and Claude Code adapter in the same module.

**User:** Single user, local usage.

**Principles:** Local-first, minimal mandatory dependencies, isolated working changes, secret protection, and provider-independent core logic.

### Out of scope for the initial MVP

- Graphical user interface.
- Cloud synchronization as a mandatory requirement.
- Running a large number of agents simultaneously.
- Supporting all providers from the first release.
- Automatically merging changes into the main branch without review and explicit user approval.

## 2. Architecture

Relay should consist of an independent core and provider adapters.

```text
Initial Task
      |
      v
Orchestrator
      |
      +---- Worktree Manager
      |
      v
Provider Adapter ----> AI Agent
      |                    |
      |<---- Agent Result -+
      |
      v
Redactor
      |
      v
Continuation Contract
      |
      +----> Verifier
      |
      v
Next Agent / Waiting / Completion
```

### Core components

1. **Orchestrator**
   - Manages the task lifecycle.
   - Contains no provider-specific logic.
   - Receives a standardized result from the adapter and decides whether to continue, hand the task to another agent, or stop.

2. **Provider Adapter**
   - The single integration point for a specific agent.
   - Converts provider-specific commands, messages, and errors into Relay's internal types.
   - Does not modify the Continuation Contract directly.
   - First adapter: Claude Agent SDK for Python.

3. **Worktree Manager**
   - Creates a separate Git worktree for a task or session.
   - Prevents the agent from working directly in the main branch.
   - Checks repository state before creating or removing a worktree.
   - Does not remove a worktree containing uncommitted changes without explicit permission.

4. **Continuation Contract**
   - A standardized JSON document containing the minimum complete state required to resume a task.
   - Independent of provider name, model, or implementation language.
   - Serves as the source of truth for resuming work after a handoff or Relay restart.

5. **Redactor**
   - Masks known formats of API keys, tokens, passwords, and other secrets before context is passed on or logs are written.
   - Must not claim to detect absolutely all secrets.
   - If the safety of a content fragment cannot be confirmed, it must not be automatically forwarded to the next agent.

6. **Verifier**
   - Runs user-defined testing or verification commands.
   - Returns a structured result, exit code, and sanitized output.
   - Does not execute arbitrary commands received from an AI agent without an authorization policy.

7. **CLI**
   - Provides commands for initialization, task execution, status inspection, and configuration validation.
   - Initially uses the standard Python CLI. Complex CLI libraries should only be added if necessary.

## 3. States and Handoff

Minimum state model:

```text
NEW -> PREPARING -> RUNNING
                     |
           +---------+----------+
           |         |          |
           v         v          v
        HANDOFF   COMPLETED   FAILED
           |
           v
        RESUMING
           |
           v
        RUNNING
```

The system must also distinguish between stop reasons:
- Provider quota or usage limit reached.
- Temporary error or unavailability.
- Context limit reached.
- Voluntary handoff initiated by the agent.
- Waiting for user input or decision.
- Verification failure.

**Important:** Relay must not classify a quota exhaustion event solely based on a generic non-zero exit code or arbitrary error text. The adapter must classify errors based on actual provider signals. Unknown errors must remain unknown rather than being incorrectly classified as quota-exceeded.

Temporary errors and quota exhaustion are separate states. Limited retries with delays may be added later for temporary errors.

## 4. Continuation Contract

The contract is stored as a JSON document. The initial schema should include:

- `schema_version` - format version;
- `task_id` - unique task identifier;
- `session_id` - current session identifier;
- `status` - current task status;
- `handoff_reason` - handoff reason, if applicable;
- `task` - original task description;
- `current_plan` - current plan;
- `completed_steps` - completed steps;
- `pending_steps` - unfinished steps;
- `modified_files` - list of modified files;
- `last_agent_notes` - summary and important notes from the previous agent;
- `created_at` and `updated_at` - timestamps.

Schema changes must be versioned. The next agent should receive the contract and only the context necessary to continue, rather than the entire history of the previous conversation.

## 5. Security and Isolation

- Each task operates in a separate Git worktree.
- The main branch remains untouched until changes have been reviewed and explicitly approved.
- Do not store secrets in Git, the Continuation Contract, logs, or reports.
- Local configuration files containing secrets must be excluded through `.gitignore`.
- Apply the Redactor before handing context over.
- Run external processes without shell interpolation whenever possible: pass arguments as separate list elements.
- Set timeouts for external processes.
- Do not automatically delete or overwrite user files.
- Destructive actions, merges, and operations involving uncommitted changes require user approval.

Redaction is a protective layer, not a guarantee of absolute secret detection. Safe default behavior is more important than automatically continuing at any cost.

## 6. Project Structure

Target structure after the foundational implementation:

```text
relay-core/
├── pyproject.toml
├── README.md
├── AGENTS.md
├── SPECIFICATION.md
├── .gitignore
├── src/
│   └── relay_core/
│       ├── __init__.py
│       ├── cli.py
│       ├── orchestrator.py
│       ├── adapters/
│       │   ├── __init__.py
│       │   └── base.py
│       ├── contract/
│       │   ├── __init__.py
│       │   ├── models.py
│       │   └── store.py
│       ├── fsm/
│       │   ├── __init__.py
│       │   └── states.py
│       ├── redact/
│       │   ├── __init__.py
│       │   └── sanitizer.py
│       ├── verify/
│       │   ├── __init__.py
│       │   └── runner.py
│       └── worktree/
│           ├── __init__.py
│           └── manager.py
└── tests/
    ├── test_contract_models.py
    └── test_contract_store.py
```

Do not create all of these files in a single commit. The structure should evolve incrementally alongside implementation and tests.

## 7. Technology Choices

- Python 3.11+.
- Initially use the Python standard library wherever sufficient.
- For data modeling, initially consider `dataclasses` and standard Python typing. Add Pydantic or other dependencies only when justified.
- For the first Claude integration, use the official Claude Agent SDK for Python after separately verifying its API, error handling, and behavior on Windows.
- Use pytest for testing.
- Use Ruff for formatting and static analysis.
- Handle file paths using `pathlib`.
- Run external processes through `subprocess` with controlled arguments, timeouts, and error handling.
- Do not tie internal logic to a specific CLI library or AI SDK.

## 8. Development Rules

1. **Typing:** Add type hints to public functions and core data structures.
2. **Error handling:** Do not suppress exceptions. Catch specific expected exception types and return clear results.
3. **Testing:** New logic must include tests. Tests must not require a real AI API, GitHub, or paid provider unless they are integration tests.
4. **Dependencies:** Do not add a new runtime dependency without explaining why it is necessary.
5. **Change scope:** If a task requires changes to more than 5 files or more than 300 lines, stop and obtain user approval.
6. **Isolation:** Work in a separate branch and Git worktree. Do not modify the main branch directly.
7. **No Em-dashes:** Do not use Unicode em-dashes in UI text or messages. Use hyphens, commas, or colons instead.
8. **Documentation:** Update README and technical documentation when startup procedures, configuration, or architecture change.
9. **Honest reporting:** Do not claim that tests, checks, or capabilities were completed or verified if they were not actually verified.

## 9. Implementation Plan

### Stage 0. Python Foundation
- [x] Create `pyproject.toml` and configure the Python package.
- [x] Create `src/relay_core` and the CLI entry point.
- [x] Add the basic `relay --help` command and `relay status` command.
- [x] Configure pytest and Ruff.
- [x] Verify execution on Windows 11.

### Stage 1. Contract and Local State
- [x] Implement Continuation Contract models.
- [x] Implement JSON reading, writing, and validation.
- [x] Add schema versioning and validation for malformed files.
- [x] Write unit tests.

### Stage 2. Redactor and Git Worktree
- [ ] Implement the Redactor with tests for known secret formats.
- [ ] Implement safe worktree creation, validation, and cleanup.
- [ ] Add checks for uncommitted changes and protection of the main branch.

### Stage 3. First AI Adapter
- [ ] Verify the Claude Agent SDK for Python using a separate minimal prototype.
- [ ] Define normalized result and error types.
- [ ] Implement agent execution within the designated worktree.
- [ ] Verify result retrieval, session continuation, and limit classification.

### Stage 4. Orchestrator and Handoff
- [ ] Implement the state machine.
- [ ] Implement Continuation Contract handoff to the next agent.
- [ ] Add a controlled continuation and stopping loop.
- [ ] Implement the `relay run "task"` CLI command.

### Stage 5. Verification and Reliability
- [ ] Implement verification command execution.
- [ ] Add recovery after restarts.
- [ ] Add an event log that excludes secrets.
- [ ] Verify error scenarios, quota exhaustion, and the absence of an available agent.

## 10. Definition of Done

A task or module is considered complete when:

1. The code complies with typing and style rules.
2. Relevant unit tests have been written and passed.
3. Ruff checks have passed, or known warnings have been explained.
4. Changes are isolated in a working branch/worktree.
5. The main branch has not been modified without user approval.
6. No secrets have been included in code, logs, or contracts.
7. The task state can be recovered from the Continuation Contract.
8. The final report includes actual changes, test results, known limitations, and the next step.