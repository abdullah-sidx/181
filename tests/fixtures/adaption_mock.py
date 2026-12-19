"""Offline mock fixture mimicking the installed `adaption==0.21.0` SDK surface."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class _FakeBinaryResponse:
    payload: bytes

    def read(self) -> bytes:
        return self.payload


class MockDatasetsResource:
    def __init__(self, estimated_credits: float = 12.5) -> None:
        self.estimated_credits = estimated_credits
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def upload_file(self, path: str, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("upload_file", {"path": path, **kwargs}))
        return {"dataset_id": "mock-ds-001", "status": "uploaded"}

    def adapt(self, dataset_id: str, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("adapt", {"dataset_id": dataset_id, **kwargs}))
        if kwargs.get("estimate"):
            return {"estimated_credits": self.estimated_credits, "currency": "credits"}
        return {"dataset_id": dataset_id, "job_id": "mock-job-001", "status": "running"}

    def wait_for_completion(self, dataset_id: str, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("wait_for_completion", {"dataset_id": dataset_id, **kwargs}))
        return {"dataset_id": dataset_id, "status": "completed", "rows": 5}

    def wait_for_evaluation(self, dataset_id: str, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("wait_for_evaluation", {"dataset_id": dataset_id, **kwargs}))
        return {
            "status": "succeeded",
            "grade_before": "C",
            "grade_after": "B",
            "score_before": 6.1,
            "score_after": 7.8,
        }

    def invent(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("invent", dict(kwargs)))
        if kwargs.get("estimate"):
            return {"estimated_credits": self.estimated_credits}
        return {"dataset_id": "mock-invent-001", "status": "running"}

    def download(self, dataset_id: str, **kwargs: Any) -> _FakeBinaryResponse:
        self.calls.append(("download", {"dataset_id": dataset_id, **kwargs}))
        return _FakeBinaryResponse(b'{"prompt":"test","completion":"ok"}\n')


class MockAutoscientistResource:
    def list_models(self) -> dict[str, Any]:
        return {
            "models": [
                {"id": "Qwen/Qwen3.5-2B", "methods": ["sft", "dpo"], "training_types": ["lora", "full"]}
            ]
        }


class MockAdaptionClient:
    """Drop-in offline replacement for `adaption.Adaption` in unit tests."""

    def __init__(self, estimated_credits: float = 12.5) -> None:
        self.datasets = MockDatasetsResource(estimated_credits=estimated_credits)
        self.autoscientist = MockAutoscientistResource()
