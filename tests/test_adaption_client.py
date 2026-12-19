"""Offline unit tests for `fireline.adaption.client` (no network calls)."""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from fireline.adaption.client import (
    AdaptionService,
    CreditCapExceededError,
    MissingAPIKeyError,
    build_provenance_meta,
    extract_estimated_credits,
    redact_secret,
)
from tests.fixtures.adaption_mock import MockAdaptionClient


def test_missing_api_key_raises(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    with pytest.raises(MissingAPIKeyError):
        AdaptionService(env_path=tmp_path / "does_not_exist.env")


def test_estimate_before_run_and_happy_path(tmp_path: pathlib.Path) -> None:
    mock = MockAdaptionClient(estimated_credits=8.0)
    svc = AdaptionService(client=mock)

    ds_id = svc.upload_file(tmp_path / "sample.jsonl", name="smoke")
    assert ds_id == "mock-ds-001"

    rec = svc.run_adapt_with_guard(
        ds_id,
        name="smoke",
        credit_cap=50.0,
        column_mapping={"prompt": "prompt", "completion": "completion"},
        recipe={"prompt_rephrase": True, "deduplication": True},
        training_type="instruction_dataset",
    )
    assert rec.estimated_credits == 8.0
    assert rec.evaluation_response["grade_after"] == "B"
    adapt_calls = [payload for name, payload in mock.datasets.calls if name == "adapt"]
    assert len(adapt_calls) == 2
    assert adapt_calls[0]["estimate"] is True
    assert adapt_calls[1]["estimate"] is False


def test_credit_cap_blocks_billed_run() -> None:
    mock = MockAdaptionClient(estimated_credits=120.0)
    svc = AdaptionService(client=mock)
    with pytest.raises(CreditCapExceededError):
        svc.run_adapt_with_guard("mock-ds-001", name="too-big", credit_cap=50.0)
    adapt_calls = [payload for name, payload in mock.datasets.calls if name == "adapt"]
    assert len(adapt_calls) == 1
    assert adapt_calls[0]["estimate"] is True


def test_dry_run_skips_billed_call() -> None:
    mock = MockAdaptionClient(estimated_credits=5.0)
    svc = AdaptionService(client=mock)
    rec = svc.run_adapt_with_guard("mock-ds-001", name="dry", credit_cap=50.0, dry_run=True)
    assert rec.dry_run is True
    adapt_calls = [payload for name, payload in mock.datasets.calls if name == "adapt"]
    assert len(adapt_calls) == 1


def test_download_dataset_writes_file(tmp_path: pathlib.Path) -> None:
    svc = AdaptionService(client=MockAdaptionClient())
    out = svc.download_dataset("mock-ds-001", tmp_path / "out.jsonl")
    assert out.exists()
    assert "prompt" in out.read_text(encoding="utf-8")


def test_extract_estimated_credits_nested() -> None:
    assert extract_estimated_credits({"quote": {"total_credits": 42}}) == 42.0
    assert extract_estimated_credits({"estimated_credits_consumed": 1.0}) == 1.0
    assert extract_estimated_credits({"estimatedCreditsConsumed": 3}) == 3.0
    assert extract_estimated_credits({"unrelated": "value"}) is None


def test_provenance_meta_and_secret_redaction(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADAPTION_API_KEY", "sk-secret-value-123456")
    assert "sk-secret-value-123456" not in redact_secret("err: sk-secret-value-123456 leaked")
    meta = build_provenance_meta(data_provenance="dev", seed_info={"seed": 42})
    for field in ("schema_version", "data_provenance", "generated_at", "git_commit", "seed_info", "config_hash"):
        assert field in meta
    assert meta["data_provenance"] == "dev"
