# **AGENTS.md**

This file contains the mandatory working rules for AI agents operating in the Relay Core repository.

## **Before Starting Work**

1. Read this file and review `SPECIFICATION.md` in its entirety.
2. Verify the actual state of the repository: current branch, `git status`, file structure, existing tests, and unfinished changes.
3. Do not assume roadmap items have been implemented unless confirmed by the code.
4. Define one specific objective for the current task and outline a brief implementation plan.
5. If a requirement is ambiguous or conflicts with the specification, do not invent behavior. Document the conflict and ask the user for a decision.

## **Change Rules**

- Follow the architecture, constraints, and completion criteria defined in `SPECIFICATION.md`.
- The primary project language is Python 3.11+.
- Work in a separate branch and Git worktree. Do not make working changes directly in the main branch.
- Do not modify or delete existing user changes that were not created as part of the current task.
- Keep each task limited in scope. If the expected changes exceed 5 files or 300 lines, stop and obtain user approval before making those changes.
- Do not add runtime dependencies, external services, or new architectural mechanisms without justification. Prefer the Python standard library for the MVP.
- Use type hints for public functions and core data structures.
- Do not tie the Relay core to a specific AI SDK, CLI, or provider. Implement integrations through separate adapters.
- Do not modify public interfaces, the Continuation Contract format, or the structure of persisted data without checking compatibility and explicitly explaining the consequences.
- Do not execute irreversible or potentially destructive commands without prior user approval.

## **Security**

- Do not add API keys, tokens, passwords, private keys, `.env` files, or other secrets to the repository.
- Do not expose secrets in console output, logs, reports, tests, or the Continuation Contract.
- Apply the `redact` module before passing context to another agent or writing logs. If the module has not yet been implemented, do not forward unverified content that may contain secrets.
- Run external processes with controlled arguments, timeouts, and error handling. Do not use `shell=True` for commands containing user or agent input without separate justification and safeguards.
- Do not weaken worktree isolation or main branch protection to simplify implementation.

## **Quality and Verification**

- Handle expected errors explicitly. Do not suppress exceptions or use empty `except` blocks.
- Add or update tests alongside functional changes.
- Use pytest for testing and Ruff for formatting and static analysis if these tools are configured in the project.
- Run relevant tests, formatting, and static checks. Do not claim a check passed if it was not actually run.
- Do not fix unrelated issues as part of the current task.
- Do not use the Unicode em-dash character in UI messages or documentation. Use hyphens, commas, or colons instead.

## **Task Completion and Handoff**

Upon completing a task, report:

1. What was done.
2. Which files were changed.
3. Which verification commands were run and their results.
4. What remains unfinished or what risks were identified.
5. The single most logical next step.

Update the Continuation Contract according to the schema defined in the specification: completed steps, pending steps, modified files, agent notes, and task status. Do not substitute assumptions for the actual state.

Do not merge changes into the main branch or publish changes on behalf of the user without explicit instructions.