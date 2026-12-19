"""Thin, cost-guarded wrapper around the official `adaption` Python SDK (v0.21.0).

All method names and parameter shapes were verified directly against the installed
`adaption==0.21.0` package (see DECISIONS.md D-006).

Key design guarantees:
- Loads `ADAPTION_API_KEY` from the environment or a local `.env` file (never logs it).
- Enforces cost-estimate-first before any billed dataset `adapt`, `augment`, or `invent` call.
- Works offline via dependency injection (`client=...`) for unit tests and CI.
- Emits provenance headers required by `docs/team/COORDINATION.md` and
  `docs/team/ADDENDUM_DATA_PHASES.md`.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import pathlib
import subprocess
from dataclasses import dataclass
from typing import Any, Mapping, MutableMapping, Optional

SCHEMA_VERSION = "1.0.0"


class CreditCapExceededError(RuntimeError):
    """Raised when an Adaption cost estimate exceeds the configured cap."""


class MissingAPIKeyError(RuntimeError):
    """Raised when ADAPTION_API_KEY is not present in the environment or .env."""


def load_dotenv(env_path: str | os.PathLike[str] = ".env") -> bool:
    """Load simple KEY=VALUE lines from `.env` into `os.environ` without overriding existing vars.

    Returns True if the file existed and was parsed. Never prints or returns secret values.
    """
    path = pathlib.Path(env_path)
    if not path.exists():
        return False
    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, val)
    return True


def redact_secret(text: str) -> str:
    """Mask ADAPTION_API_KEY if it ever appears inside an error message or payload string."""
    key = os.environ.get("ADAPTION_API_KEY", "")
    if key and len(key) >= 6:
        return text.replace(key, "***REDACTED***")
    return text


def get_git_commit(cwd: str | os.PathLike[str] = ".") -> str:
    """Return short git commit hash, or 'unknown' if unavailable."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(cwd),
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip() or "unknown"
    except Exception:
        return "unknown"


def config_hash(config_obj: Mapping[str, Any]) -> str:
    """Stable SHA-256 prefix for a config mapping."""
    payload = json.dumps(config_obj, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:12]


def build_provenance_meta(
    *,
    data_provenance: str = "dev",
    seed_info: Optional[Mapping[str, Any]] = None,
    config_obj: Optional[Mapping[str, Any]] = None,
    schema_version: str = SCHEMA_VERSION,
) -> dict[str, Any]:
    """Build standard provenance metadata required on every `results/*.json` file."""
    return {
        "schema_version": schema_version,
        "data_provenance": data_provenance,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "git_commit": get_git_commit(),
        "seed_info": dict(seed_info or {}),
        "config_hash": config_hash(config_obj or {}),
    }


def _to_plain_dict(obj: Any) -> Any:
    """Convert Pydantic/SDK response models into JSON-serializable plain Python objects."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, Mapping):
        return {str(k): _to_plain_dict(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_plain_dict(v) for v in obj]
    if hasattr(obj, "model_dump"):
        return _to_plain_dict(obj.model_dump())
    if hasattr(obj, "to_dict"):
        return _to_plain_dict(obj.to_dict())
    if hasattr(obj, "__dict__"):
        return _to_plain_dict({k: v for k, v in vars(obj).items() if not k.startswith("_")})
    return str(obj)


def extract_estimated_credits(estimate_payload: Any) -> Optional[float]:
    """Best-effort extraction of numeric credit cost from an Adaption estimate response."""
    data = _to_plain_dict(estimate_payload)
    if not isinstance(data, Mapping):
        return None
    for key in (
        "estimated_credits_consumed",
        "estimatedCreditsConsumed",
        "estimated_credits",
        "estimated_cost",
        "credits",
        "cost",
        "total_credits",
        "credit_cost",
    ):
        val = data.get(key)
        if isinstance(val, (int, float)):
            return float(val)
    for nested_key in ("estimate", "cost_estimate", "billing", "pricing", "quote"):
        nested = data.get(nested_key)
        if isinstance(nested, Mapping):
            found = extract_estimated_credits(nested)
            if found is not None:
                return found
    return None


@dataclass
class AdaptionRunRecord:
    """Structured record of one Adaption upload -> estimate -> adapt -> eval flow."""

    dataset_id: str
    name: str
    estimate_response: dict[str, Any]
    estimated_credits: Optional[float]
    adapt_response: dict[str, Any]
    status_response: dict[str, Any]
    evaluation_response: dict[str, Any]
    elapsed_seconds: float
    dry_run: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_id": self.dataset_id,
            "name": self.name,
            "dry_run": self.dry_run,
            "estimated_credits": self.estimated_credits,
            "elapsed_seconds": round(self.elapsed_seconds, 2),
            "estimate_response": self.estimate_response,
            "adapt_response": self.adapt_response,
            "status_response": self.status_response,
            "evaluation_response": self.evaluation_response,
        }


class AdaptionService:
    """Cost-guarded wrapper over `adaption.Adaption` (supports injected mock client)."""

    def __init__(
        self,
        client: Any = None,
        *,
        env_path: str | os.PathLike[str] = ".env",
        max_retries: int = 2,
    ) -> None:
        if client is not None:
            self.client = client
            return
        load_dotenv(env_path)
        api_key = os.environ.get("ADAPTION_API_KEY", "").strip()
        if not api_key:
            raise MissingAPIKeyError(
                "ADAPTION_API_KEY is not set. Copy .env.example to .env and add your key locally."
            )
        from adaption import Adaption  # lazy import so offline tooling stays lightweight

        self.client = Adaption(api_key=api_key, max_retries=max_retries)

    def list_autoscientist_models(self) -> list[dict[str, Any]]:
        """List models currently supported by AutoScientist on this account."""
        resp = self.client.autoscientist.list_models()
        data = _to_plain_dict(resp)
        return list(data.get("models", [])) if isinstance(data, Mapping) else []

    def upload_file(
        self,
        path: str | os.PathLike[str],
        *,
        name: Optional[str] = None,
        column_mapping: Optional[Mapping[str, Any]] = None,
    ) -> str:
        """Upload a local dataset file (.csv/.json/.jsonl/.parquet) and return `dataset_id`."""
        kwargs: dict[str, Any] = {}
        if name:
            kwargs["name"] = name
        if column_mapping is not None:
            kwargs["column_mapping"] = dict(column_mapping)
        resp = self.client.datasets.upload_file(str(path), **kwargs)
        data = _to_plain_dict(resp)
        dataset_id = (
            data.get("dataset_id")
            or data.get("id")
            or (data.get("dataset", {}) or {}).get("id")
        )
        if not dataset_id:
            raise RuntimeError(f"upload_file response missing dataset_id: {redact_secret(str(data))}")
        return str(dataset_id)

    def estimate_adapt(
        self,
        dataset_id: str,
        *,
        column_mapping: Optional[Mapping[str, Any]] = None,
        recipe: Optional[Mapping[str, bool]] = None,
        training_type: Optional[str] = None,
        max_rows: Optional[int] = None,
    ) -> tuple[dict[str, Any], Optional[float]]:
        """Request a cost quote for `datasets.adapt` without starting a billed run."""
        kwargs = self._build_adapt_kwargs(
            column_mapping=column_mapping,
            recipe=recipe,
            training_type=training_type,
            max_rows=max_rows,
            estimate=True,
        )
        resp = self.client.datasets.adapt(dataset_id, **kwargs)
        plain = _to_plain_dict(resp)
        return plain, extract_estimated_credits(plain)

    def run_adapt_with_guard(
        self,
        dataset_id: str,
        *,
        name: str,
        credit_cap: float,
        column_mapping: Optional[Mapping[str, Any]] = None,
        recipe: Optional[Mapping[str, bool]] = None,
        training_type: Optional[str] = None,
        max_rows: Optional[int] = None,
        dry_run: bool = False,
        poll_timeout_s: float = 1800.0,
    ) -> AdaptionRunRecord:
        """Estimate -> enforce cap -> adapt -> wait for completion -> fetch evaluation."""
        import time

        t0 = time.monotonic()
        est_payload, est_credits = self.estimate_adapt(
            dataset_id,
            column_mapping=column_mapping,
            recipe=recipe,
            training_type=training_type,
            max_rows=max_rows,
        )
        if est_credits is not None and est_credits > credit_cap:
            raise CreditCapExceededError(
                f"Adaption estimate ({est_credits} credits) exceeds cap ({credit_cap} credits) for {name}."
            )
        if dry_run:
            return AdaptionRunRecord(
                dataset_id=dataset_id,
                name=name,
                estimate_response=est_payload,
                estimated_credits=est_credits,
                adapt_response={},
                status_response={},
                evaluation_response={},
                elapsed_seconds=time.monotonic() - t0,
                dry_run=True,
            )

        kwargs = self._build_adapt_kwargs(
            column_mapping=column_mapping,
            recipe=recipe,
            training_type=training_type,
            max_rows=max_rows,
            estimate=False,
        )
        adapt_resp = _to_plain_dict(self.client.datasets.adapt(dataset_id, **kwargs))
        target_id = str(adapt_resp.get("dataset_id") or dataset_id)
        status_resp = _to_plain_dict(
            self.client.datasets.wait_for_completion(target_id, timeout=poll_timeout_s)
        )
        eval_resp: dict[str, Any] = {}
        try:
            eval_resp = _to_plain_dict(
                self.client.datasets.wait_for_evaluation(target_id, timeout=min(poll_timeout_s, 600.0))
            )
        except Exception as exc:
            eval_resp = {"error": redact_secret(f"{type(exc).__name__}: {exc}")}

        return AdaptionRunRecord(
            dataset_id=dataset_id,
            name=name,
            estimate_response=est_payload,
            estimated_credits=est_credits,
            adapt_response=adapt_resp,
            status_response=status_resp,
            evaluation_response=eval_resp,
            elapsed_seconds=time.monotonic() - t0,
            dry_run=False,
        )

    def estimate_invent(
        self,
        *,
        dataset_prompt: str,
        rows: int,
        name: str,
        training_type: str = "instruction_dataset",
    ) -> tuple[dict[str, Any], Optional[float]]:
        """Request a cost quote for `datasets.invent` without starting generation."""
        resp = self.client.datasets.invent(
            name=name,
            dataset_prompt=dataset_prompt,
            rows=rows,
            training_type=training_type,
            estimate=True,
        )
        plain = _to_plain_dict(resp)
        return plain, extract_estimated_credits(plain)

    def download_dataset(
        self,
        dataset_id: str,
        output_path: str | os.PathLike[str],
        *,
        file_format: str = "jsonl",
    ) -> pathlib.Path:
        """Download adapted dataset bytes to `output_path`."""
        resp = self.client.datasets.download(dataset_id, file_format=file_format)
        out = pathlib.Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        if hasattr(resp, "write_to_file"):
            resp.write_to_file(out)
        elif hasattr(resp, "read"):
            out.write_bytes(resp.read())
        elif isinstance(resp, (bytes, bytearray)):
            out.write_bytes(bytes(resp))
        else:
            out.write_text(str(resp), encoding="utf-8")
        return out

    @staticmethod
    def _build_adapt_kwargs(
        *,
        column_mapping: Optional[Mapping[str, Any]],
        recipe: Optional[Mapping[str, bool]],
        training_type: Optional[str],
        max_rows: Optional[int],
        estimate: bool,
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {"estimate": estimate}
        if column_mapping is not None:
            kwargs["column_mapping"] = dict(column_mapping)
        if recipe is not None:
            kwargs["recipe_specification"] = {"recipes": dict(recipe)}
        if training_type is not None:
            kwargs["training_type"] = training_type
        if max_rows is not None:
            kwargs["job_specification"] = {"max_rows": max_rows}
        return kwargs
