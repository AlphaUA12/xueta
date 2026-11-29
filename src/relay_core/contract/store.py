"""Atomic local JSON persistence for Continuation Contracts.

Atomic replacement prevents truncated or partially written JSON, but it does not
protect against lost updates between independent writers. A caller must serialize
read-modify-write operations externally. Cross-process locking is outside the
scope of the local MVP.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from relay_core.contract.models import ContinuationContract, ContractValidationError


class ContractStoreError(Exception):
    """Raised when a contract cannot be safely read from or written to disk."""


class _DuplicateJsonKeyError(Exception):
    """Raised internally when JSON object parsing finds a repeated key."""


_FIELDS = {
    "schema_version",
    "task_id",
    "session_id",
    "status",
    "handoff_reason",
    "task",
    "current_plan",
    "completed_steps",
    "pending_steps",
    "modified_files",
    "last_agent_notes",
    "created_at",
    "updated_at",
}


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateJsonKeyError
        result[key] = value
    return result


def _to_dict(contract: ContinuationContract) -> dict[str, Any]:
    contract.validate()
    return {
        "schema_version": contract.schema_version,
        "task_id": contract.task_id,
        "session_id": contract.session_id,
        "status": contract.status.value,
        "handoff_reason": contract.handoff_reason,
        "task": contract.task,
        "current_plan": contract.current_plan,
        "completed_steps": contract.completed_steps,
        "pending_steps": contract.pending_steps,
        "modified_files": contract.modified_files,
        "last_agent_notes": contract.last_agent_notes,
        "created_at": contract.created_at.isoformat(),
        "updated_at": contract.updated_at.isoformat(),
    }


def _from_dict(data: object) -> ContinuationContract:
    if not isinstance(data, dict):
        raise ContractStoreError("Contract JSON root must be an object")
    missing = _FIELDS - data.keys()
    extra = data.keys() - _FIELDS
    if missing or extra:
        raise ContractStoreError(
            f"Invalid contract fields; missing={sorted(missing)}, extra={sorted(extra)}"
        )
    values = dict(data)
    for name in ("created_at", "updated_at"):
        value = values[name]
        if not isinstance(value, str):
            raise ContractStoreError(f"'{name}' must be an ISO 8601 string")
        try:
            values[name] = datetime.fromisoformat(value)
        except ValueError as exc:
            raise ContractStoreError(f"'{name}' is not a valid ISO 8601 timestamp") from exc
    try:
        return ContinuationContract(**values)
    except (TypeError, ContractValidationError) as exc:
        raise ContractStoreError("Contract data failed validation") from exc


class ContractStore:
    """Read and atomically replace one local JSON contract file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def save(self, contract: ContinuationContract) -> None:
        """Validate and atomically write a UTF-8 JSON contract."""
        try:
            payload = json.dumps(_to_dict(contract), ensure_ascii=False, indent=2) + "\n"
        except (TypeError, ValueError) as exc:
            raise ContractStoreError("Contract could not be serialized") from exc

        temporary_path: str | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary_path = temporary.name
                temporary.write(payload)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, self.path)
            temporary_path = None
        except OSError as exc:
            raise ContractStoreError("Could not write contract file") from exc
        finally:
            if temporary_path is not None:
                active_error = sys.exception()
                try:
                    os.unlink(temporary_path)
                except FileNotFoundError:
                    pass
                except OSError as cleanup_error:
                    if active_error is None:
                        raise ContractStoreError(
                            "Could not remove temporary contract file"
                        ) from cleanup_error
                    active_error.add_note(
                        f"Could not remove temporary contract file: {cleanup_error}"
                    )

    def load(self) -> ContinuationContract:
        """Load and validate the contract from disk."""
        try:
            with self.path.open("r", encoding="utf-8") as source:
                data = json.load(source, object_pairs_hook=_reject_duplicate_keys)
        except FileNotFoundError as exc:
            raise ContractStoreError("Contract file does not exist") from exc
        except _DuplicateJsonKeyError as exc:
            raise ContractStoreError("Contract JSON contains duplicate object keys") from exc
        except (OSError, UnicodeError) as exc:
            raise ContractStoreError("Could not read contract file") from exc
        except json.JSONDecodeError as exc:
            raise ContractStoreError("Contract file contains invalid JSON") from exc
        return _from_dict(data)
