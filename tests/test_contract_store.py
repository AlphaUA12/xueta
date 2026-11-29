"""Tests for local Continuation Contract JSON persistence."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from relay_core.contract.models import ContinuationContract, ContractStatus
from relay_core.contract.store import ContractStore, ContractStoreError


def sample() -> ContinuationContract:
    created = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
    return ContinuationContract(
        task_id="task-1",
        session_id="session-1",
        status=ContractStatus.HANDOFF,
        handoff_reason="context limit",
        task="Реалізувати сховище",
        current_plan=["model", "store"],
        completed_steps=["model"],
        pending_steps=["store"],
        modified_files=["src/relay_core/contract/models.py"],
        last_agent_notes="Model is ready",
        created_at=created,
        updated_at=created + timedelta(minutes=5),
    )


def test_save_and_load_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "contract.json"
    store = ContractStore(path)
    original = sample()
    store.save(original)
    restored = store.load()
    assert restored == original
    assert path.read_text(encoding="utf-8").endswith("\n")
    assert "Реалізувати сховище" in path.read_text(encoding="utf-8")


def test_json_is_utf8_and_readable(tmp_path: Path) -> None:
    store = ContractStore(tmp_path / "contract.json")
    store.save(sample())
    raw = (tmp_path / "contract.json").read_bytes()
    assert "Реалізувати сховище".encode() in raw
    assert json.loads(raw.decode("utf-8"))["status"] == "HANDOFF"


def test_save_replaces_existing_file(tmp_path: Path) -> None:
    store = ContractStore(tmp_path / "contract.json")
    first = sample()
    store.save(first)
    second = sample()
    second.task_id = "task-2"
    store.save(second)
    assert store.load().task_id == "task-2"


def test_missing_file_is_a_store_error(tmp_path: Path) -> None:
    with pytest.raises(ContractStoreError, match="does not exist"):
        ContractStore(tmp_path / "missing.json").load()


def test_invalid_json_is_a_store_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(ContractStoreError, match="invalid JSON"):
        ContractStore(path).load()


@pytest.mark.parametrize(
    "document",
    [
        '{"task_id":"first","task_id":"second"}',
        '{"nested":{"key":"first","key":"second"},"extra":true}',
    ],
)
def test_duplicate_object_keys_are_rejected(tmp_path: Path, document: str) -> None:
    path = tmp_path / "duplicate.json"
    path.write_text(document, encoding="utf-8")
    with pytest.raises(
        ContractStoreError,
        match="duplicate object keys",
    ) as exc_info:
        ContractStore(path).load()
    assert "first" not in str(exc_info.value)
    assert "second" not in str(exc_info.value)


@pytest.mark.parametrize("root", [[], "text", None])
def test_json_root_must_be_object(tmp_path: Path, root: object) -> None:
    path = tmp_path / "root.json"
    path.write_text(json.dumps(root), encoding="utf-8")
    with pytest.raises(ContractStoreError, match="root must be an object"):
        ContractStore(path).load()


def test_missing_or_extra_fields_are_rejected(tmp_path: Path) -> None:
    store = ContractStore(tmp_path / "contract.json")
    store.save(sample())
    data = json.loads(store.path.read_text(encoding="utf-8"))
    data.pop("task_id")
    store.path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ContractStoreError, match="Invalid contract fields"):
        store.load()


def test_invalid_timestamp_is_rejected(tmp_path: Path) -> None:
    store = ContractStore(tmp_path / "contract.json")
    store.save(sample())
    data = json.loads(store.path.read_text(encoding="utf-8"))
    data["created_at"] = "not-a-date"
    store.path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ContractStoreError, match="ISO 8601"):
        store.load()


def test_naive_timestamp_is_rejected_by_model(tmp_path: Path) -> None:
    store = ContractStore(tmp_path / "contract.json")
    store.save(sample())
    data = json.loads(store.path.read_text(encoding="utf-8"))
    data["created_at"] = "2026-01-02T03:04:00"
    store.path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ContractStoreError, match="failed validation"):
        store.load()


def test_unsupported_schema_version_is_rejected(tmp_path: Path) -> None:
    store = ContractStore(tmp_path / "contract.json")
    store.save(sample())
    data = json.loads(store.path.read_text(encoding="utf-8"))
    data["schema_version"] = 999
    store.path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ContractStoreError, match="failed validation"):
        store.load()


def test_invalid_contract_cannot_be_saved(tmp_path: Path) -> None:
    contract = sample()
    contract.task_id = ""
    with pytest.raises(ContractStoreError, match="serialized"):
        ContractStore(tmp_path / "contract.json").save(contract)
    assert not (tmp_path / "contract.json").exists()


def test_extra_fields_are_rejected(tmp_path: Path) -> None:
    store = ContractStore(tmp_path / "contract.json")
    store.save(sample())
    data = json.loads(store.path.read_text(encoding="utf-8"))
    data["unexpected"] = "value"
    store.path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ContractStoreError, match="Invalid contract fields"):
        store.load()


def test_failed_replace_preserves_existing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = ContractStore(tmp_path / "contract.json")
    original = sample()
    store.save(original)
    original_bytes = store.path.read_bytes()

    replacement = sample()
    replacement.task_id = "task-2"

    def fail_replace(source: str, destination: Path) -> None:
        raise OSError("simulated replace failure")

    monkeypatch.setattr("relay_core.contract.store.os.replace", fail_replace)

    with pytest.raises(ContractStoreError, match="Could not write contract file"):
        store.save(replacement)

    assert store.path.read_bytes() == original_bytes
    assert store.load() == original


def test_cleanup_failure_does_not_hide_write_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = ContractStore(tmp_path / "contract.json")
    original = sample()
    store.save(original)
    original_bytes = store.path.read_bytes()

    replacement = sample()
    replacement.task_id = "task-2"

    def fail_replace(source: str, destination: Path) -> None:
        raise OSError("simulated replace failure")

    def fail_unlink(path: str) -> None:
        raise OSError("simulated cleanup failure")

    monkeypatch.setattr("relay_core.contract.store.os.replace", fail_replace)
    monkeypatch.setattr("relay_core.contract.store.os.unlink", fail_unlink)

    with pytest.raises(ContractStoreError, match="Could not write contract file") as exc_info:
        store.save(replacement)

    assert isinstance(exc_info.value.__cause__, OSError)
    assert str(exc_info.value.__cause__) == "simulated replace failure"
    assert any("simulated cleanup failure" in note for note in exc_info.value.__notes__)
    assert store.path.read_bytes() == original_bytes
