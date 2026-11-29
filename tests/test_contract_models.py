"""Unit tests for the Continuation Contract model (no I/O, no network)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest

from relay_core.contract.models import (
    SCHEMA_VERSION,
    ContinuationContract,
    ContractStatus,
    ContractValidationError,
)

CREATED = datetime(2025, 1, 2, 3, 4, 5, 123456, tzinfo=UTC)
UPDATED = CREATED + timedelta(hours=1)


def make(**overrides: Any) -> ContinuationContract:
    params: dict[str, Any] = {
        "task_id": "task-1",
        "session_id": "session-1",
        "task": "Реалізувати модуль",
        "status": ContractStatus.HANDOFF,
        "handoff_reason": "context limit",
        "current_plan": ["design", "code"],
        "completed_steps": ["design"],
        "pending_steps": ["code"],
        "modified_files": ["src/a.py"],
        "last_agent_notes": "Started a.py",
        "created_at": CREATED,
        "updated_at": UPDATED,
    }
    return ContinuationContract(**{**params, **overrides})


def new() -> ContinuationContract:
    """A contract built from the required fields only (all defaults applied)."""
    return ContinuationContract(task_id="t", session_id="s", task="x")


def test_defaults_are_applied() -> None:
    before = datetime.now(UTC)
    contract = new()
    after = datetime.now(UTC)
    assert contract.schema_version == SCHEMA_VERSION
    assert contract.status is ContractStatus.NEW
    assert contract.handoff_reason is None
    assert contract.last_agent_notes == ""
    lists = [contract.current_plan, contract.completed_steps, contract.pending_steps]
    assert lists == [[], [], []]
    assert contract.modified_files == []
    assert contract.created_at.utcoffset() == timedelta(0)  # timezone-aware UTC
    assert before <= contract.created_at <= after
    assert contract.updated_at == contract.created_at


def test_default_timestamps_are_identical_every_time() -> None:
    # Two separate now() calls would differ by microseconds on most runs.
    for _ in range(200):
        contract = new()
        assert contract.updated_at == contract.created_at


def test_supplied_timestamps_are_respected() -> None:
    contract = make()
    assert (contract.created_at, contract.updated_at) == (CREATED, UPDATED)
    only_created = ContinuationContract(task_id="t", session_id="s", task="x", created_at=CREATED)
    assert only_created.updated_at == CREATED
    tz = timezone(timedelta(hours=2))
    offset = make(created_at=CREATED.astimezone(tz), updated_at=UPDATED.astimezone(tz))
    assert offset.created_at.utcoffset() == timedelta(hours=2)


def test_required_fields() -> None:
    with pytest.raises(TypeError):
        ContinuationContract(task_id="t", session_id="s")  # type: ignore[call-arg]


def test_default_lists_are_not_shared() -> None:
    a, b = new(), new()
    a.pending_steps.append("step")
    assert b.pending_steps == []


def test_lists_are_copied() -> None:
    steps = ["one"]
    contract = make(pending_steps=steps)
    steps.append("two")
    assert contract.pending_steps == ["one"]


def test_status_string_is_converted_and_unknown_rejected() -> None:
    assert make(status="RUNNING", handoff_reason=None).status is ContractStatus.RUNNING
    with pytest.raises(ContractValidationError, match="status"):
        make(status="SLEEPING")


@pytest.mark.parametrize("status", [ContractStatus.HANDOFF, ContractStatus.RESUMING])
def test_handoff_states_require_reason(status: ContractStatus) -> None:
    contract = make(status=status, handoff_reason="context limit")
    assert contract.handoff_reason == "context limit"


@pytest.mark.parametrize(
    "status",
    [
        ContractStatus.HANDOFF,
        ContractStatus.RESUMING,
    ],
)
def test_handoff_states_reject_missing_or_blank_reason(status: ContractStatus) -> None:
    with pytest.raises(ContractValidationError, match="handoff_reason"):
        make(status=status, handoff_reason=None)
    with pytest.raises(ContractValidationError, match="handoff_reason"):
        make(status=status, handoff_reason="   ")


@pytest.mark.parametrize(
    "status",
    [
        ContractStatus.NEW,
        ContractStatus.PREPARING,
        ContractStatus.RUNNING,
        ContractStatus.COMPLETED,
        ContractStatus.FAILED,
    ],
)
def test_non_handoff_states_reject_reason(status: ContractStatus) -> None:
    with pytest.raises(ContractValidationError, match="handoff_reason"):
        make(status=status, handoff_reason="context limit")
    assert make(status=status, handoff_reason=None).status is status


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("task_id", 123),
        ("session_id", "   "),
        ("task", ""),
        ("status", 5),
        ("handoff_reason", 5),
        ("last_agent_notes", None),
        ("current_plan", "step"),
        ("pending_steps", ("a", "b")),
        ("modified_files", ["ok", None]),
        ("created_at", "2025-01-02T03:04:05+00:00"),
        ("created_at", None),  # None is "supplied but invalid", not "omitted"
        ("updated_at", None),
    ],
)
def test_invalid_values(name: str, value: object) -> None:
    with pytest.raises(ContractValidationError, match=name):
        make(**{name: value})


def test_timestamps_must_be_aware_and_ordered() -> None:
    with pytest.raises(ContractValidationError, match="timezone-aware"):
        make(created_at=datetime(2025, 1, 1), updated_at=UPDATED)
    with pytest.raises(ContractValidationError, match="updated_at"):
        make(updated_at=CREATED - timedelta(seconds=1))


@pytest.mark.parametrize("version", [0, 2, 999, -1, "1", 1.0, True, None])
def test_unsupported_or_invalid_version(version: object) -> None:
    with pytest.raises(ContractValidationError, match=r"schema.version"):
        make(schema_version=version)


def test_touch_updates_timestamp() -> None:
    contract = make()
    before = datetime.now(UTC)
    contract.touch()
    after = datetime.now(UTC)
    assert contract.updated_at > UPDATED
    assert before <= contract.updated_at <= after
    assert contract.updated_at.utcoffset() == timedelta(0)
    assert contract.created_at == CREATED  # never overwritten


def test_touch_refuses_to_break_invariants() -> None:
    future = datetime.now(UTC) + timedelta(days=1)
    contract = make(created_at=future, updated_at=future)
    with pytest.raises(ContractValidationError, match="created_at"):
        contract.touch()
    assert contract.updated_at == future  # unchanged after the failed touch

    contract = make(updated_at=datetime.now(UTC) + timedelta(days=1))
    with pytest.raises(ContractValidationError, match="updated_at"):
        contract.touch()
    assert contract.updated_at > datetime.now(UTC)

    contract = make()
    contract.task_id = ""
    with pytest.raises(ContractValidationError, match="task_id"):
        contract.touch()
    assert contract.updated_at == UPDATED
