"""Continuation Contract data model (provider-independent).

NOT sanitized: the Redactor is not implemented yet, so a contract may contain secrets
and must not be sent to external services. Errors never echo free-text fields.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

SCHEMA_VERSION = 1
SUPPORTED_SCHEMA_VERSIONS = frozenset({1})
_TEXT_FIELDS = ("task_id", "session_id", "task")
_LIST_FIELDS = ("current_plan", "completed_steps", "pending_steps", "modified_files")
_DATE_FIELDS = ("created_at", "updated_at")
_UNSET: Any = object()  # "not supplied": __post_init__ derives the timestamps


class ContractValidationError(ValueError):
    """Raised when contract data is missing, malformed or unsupported."""


class ContractStatus(StrEnum):
    NEW = "NEW"
    PREPARING = "PREPARING"
    RUNNING = "RUNNING"
    HANDOFF = "HANDOFF"
    RESUMING = "RESUMING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


def _now() -> datetime:
    return datetime.now(UTC)


def _check_version(version: object) -> None:
    if isinstance(version, bool) or not isinstance(version, int):
        raise ContractValidationError("'schema_version' must be an integer")
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        supported = sorted(SUPPORTED_SCHEMA_VERSIONS)
        raise ContractValidationError(
            f"Unsupported schema version {version}; supported: {supported}"
        )


@dataclass(kw_only=True)
class ContinuationContract:
    """State of a coding task, sufficient to hand it over to another agent.

    A handoff reason is valid for HANDOFF and RESUMING states. The specification
    does not define separate reason fields or terminal stop-reason states, so
    terminal states (NEW, COMPLETED, FAILED) and RUNNING must not carry it.
    """

    schema_version: int = SCHEMA_VERSION
    task_id: str
    session_id: str
    status: ContractStatus = ContractStatus.NEW
    handoff_reason: str | None = None
    task: str
    current_plan: list[str] = field(default_factory=list)
    completed_steps: list[str] = field(default_factory=list)
    pending_steps: list[str] = field(default_factory=list)
    modified_files: list[str] = field(default_factory=list)
    last_agent_notes: str = ""
    created_at: datetime = _UNSET  # default: now (UTC)
    updated_at: datetime = _UNSET  # default: exactly created_at

    def __post_init__(self) -> None:
        # A valid status string becomes the enum; an invalid one is an error.
        if isinstance(self.status, str) and not isinstance(self.status, ContractStatus):
            try:
                self.status = ContractStatus(self.status)
            except ValueError as exc:
                allowed = [s.value for s in ContractStatus]
                raise ContractValidationError(
                    f"'status' must be one of {allowed}, got {self.status!r}"
                ) from exc
        if self.created_at is _UNSET:
            self.created_at = _now()
        if self.updated_at is _UNSET:  # a new contract: both stamps are the same instant
            self.updated_at = self.created_at
        self.validate()
        for name in _LIST_FIELDS:  # never share mutable state with the caller
            setattr(self, name, list(getattr(self, name)))

    def validate(self) -> None:
        """Check every field; raise ContractValidationError on the first problem."""
        _check_version(self.schema_version)
        for name in _TEXT_FIELDS:
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ContractValidationError(f"'{name}' must be a non-empty string")
        if not isinstance(self.status, ContractStatus):
            raise ContractValidationError("'status' must be a ContractStatus")
        if self.handoff_reason is not None and not isinstance(self.handoff_reason, str):
            raise ContractValidationError("'handoff_reason' must be a string or None")
        if self.handoff_reason is not None and not self.handoff_reason.strip():
            raise ContractValidationError("'handoff_reason' must be a non-empty string")
        if self.status in (ContractStatus.HANDOFF, ContractStatus.RESUMING):
            if self.handoff_reason is None:
                raise ContractValidationError(
                    "'handoff_reason' is required for HANDOFF and RESUMING statuses"
                )
        elif self.handoff_reason is not None:
            raise ContractValidationError(
                "'handoff_reason' is only valid for HANDOFF and RESUMING statuses"
            )
        if not isinstance(self.last_agent_notes, str):
            raise ContractValidationError("'last_agent_notes' must be a string")
        for name in _LIST_FIELDS:
            value = getattr(self, name)
            if not isinstance(value, list) or not all(isinstance(i, str) for i in value):
                raise ContractValidationError(f"'{name}' must be a list of strings")
        for name in _DATE_FIELDS:
            value = getattr(self, name)
            if not isinstance(value, datetime) or value.utcoffset() is None:
                raise ContractValidationError(f"'{name}' must be a timezone-aware datetime")
        if self.updated_at < self.created_at:
            raise ContractValidationError("'updated_at' must not be earlier than 'created_at'")

    def touch(self) -> None:
        """Set ``updated_at`` to the current UTC time; ``created_at`` is untouched."""
        self.validate()  # never stamp an already-invalid contract
        now = _now()
        if now < self.created_at:  # fail before mutating; keeps the invariant
            raise ContractValidationError("'created_at' is in the future; cannot touch")
        if now < self.updated_at:
            raise ContractValidationError("'updated_at' is in the future; cannot touch")
        self.updated_at = now
