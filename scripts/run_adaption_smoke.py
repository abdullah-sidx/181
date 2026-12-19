"""B-1 Adaption AI smoke test: upload -> estimate -> (optional) adapt -> poll -> evaluate.

Usage:
    python scripts/run_adaption_smoke.py            # estimate only (0 credits billed)
    python scripts/run_adaption_smoke.py --execute  # run full smoke test if estimate <= cap
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from fireline.adaption.client import (
    AdaptionService,
    build_provenance_meta,
    redact_secret,
)

SMOKE_ROWS = [
    {
        "prompt": "Wind shifts from NW 6 m/s to W 10 m/s with RH 22%. What should an engine crew prioritize on the eastern flank?",
        "completion": "Prioritize anchoring the new leeward head on the eastern flank where wind alignment accelerates forward spread, while maintaining escape routes and safety zones.",
    },
    {
        "prompt": "Humidity rises to 68% overnight and wind drops to 2 m/s. How does fireline planning adjust?",
        "completion": "Take advantage of reduced fire behavior during the nocturnal inversion to reinforce direct handline, complete mop-up near active perimeter pockets, and replenish water reserves.",
    },
    {
        "prompt": "A steep 28-degree upslope run approaches a dry timber ridge. What suppression tactic reduces breakout risk?",
        "completion": "Avoid positioning crews directly mid-slope ahead of the head; build an indirect firebreak or wet line along the ridge crest where slope alignment flattens.",
    },
    {
        "prompt": "Two spot fires ignite 400 m downwind of the main front while one unit is on cooldown. How should available units be allocated?",
        "completion": "Dispatch the highest-speed available unit to the most severe asset-threatening spot fire to prevent merger, and assign remaining units to hold the main flank closest to high-value assets.",
    },
    {
        "prompt": "A unit's water tank reaches 15% remaining capacity during active suppression. What is the correct operational action?",
        "completion": "Complete the immediate defensive knock-down on the highest-risk edge, transition off direct attack before exhaustion, and route to the nearest refill/cooldown point.",
    },
]


def write_smoke_jsonl(path: pathlib.Path) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in SMOKE_ROWS:
            f.write(json.dumps(row) + "\n")
    return path


def append_run_log(log_path: pathlib.Path, record: dict, mode: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    header_needed = not log_path.exists() or log_path.stat().st_size == 0
    lines = []
    if header_needed:
        lines.append("# Adaption AI Run Log (`docs/adaption/run_log.md`)\n")
        lines.append("Every Adaption API run (estimate, IDs, parameters, latency, credits, evaluation summary).\n")
    ts = dt.datetime.now(dt.timezone.utc).isoformat()
    lines.append(f"\n## {ts} — `{record['name']}` ({mode})\n")
    lines.append(f"- **dataset_id:** `{record['dataset_id']}`\n")
    lines.append(f"- **estimated_credits:** `{record['estimated_credits']}`\n")
    lines.append(f"- **elapsed_seconds:** `{record['elapsed_seconds']}`\n")
    eval_resp = record.get("evaluation_response") or {}
    if eval_resp:
        summary = eval_resp.get("summary") or eval_resp
        lines.append(
            f"- **evaluation_status:** `{eval_resp.get('status', 'n/a')}` | "
            f"**grade_before -> after:** `{summary.get('grade_before', 'n/a')} -> {summary.get('grade_after', 'n/a')}` | "
            f"**score_before -> after:** `{summary.get('score_before', 'n/a')} -> {summary.get('score_after', 'n/a')}`\n"
        )
    lines.append(f"- **estimate_response:** `{json.dumps(record.get('estimate_response', {}), default=str)[:400]}`\n")
    with log_path.open("a", encoding="utf-8") as f:
        f.writelines(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run B-1 Adaption AI smoke test.")
    parser.add_argument("--execute", action="store_true", help="Execute billed adapt run after estimate check.")
    parser.add_argument("--dataset-id", default=None, help="Reuse an already uploaded dataset_id.")
    parser.add_argument("--no-wait", action="store_true", help="Return immediately after launching async adapt run.")
    args = parser.parse_args()

    cfg_path = REPO_ROOT / "configs" / "adaption.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    smoke_cfg = cfg["smoke_test"]
    cap = float(cfg["credits"]["smoke_test_cap"])

    svc = AdaptionService(env_path=REPO_ROOT / ".env", max_retries=int(cfg["max_retries"]))

    if args.dataset_id:
        dataset_id = args.dataset_id
        print(f"Reusing dataset_id={dataset_id}")
    else:
        sample_path = write_smoke_jsonl(REPO_ROOT / "docs" / "adaption" / "smoke_input.jsonl")
        print(f"Uploading {len(SMOKE_ROWS)} smoke rows from {sample_path.relative_to(REPO_ROOT)}...")
        dataset_id = svc.upload_file(
            sample_path,
            name=smoke_cfg["name"],
            column_mapping={"prompt": "prompt", "completion": "completion"},
        )
        print(f"Uploaded dataset_id={dataset_id}")

    if args.execute and args.no_wait:
        est_payload, est_credits = svc.estimate_adapt(
            dataset_id,
            column_mapping={"prompt": "prompt", "completion": "completion"},
            recipe=smoke_cfg["recipe"],
            training_type=smoke_cfg["training_type"],
        )
        if est_credits is not None and est_credits > cap:
            raise RuntimeError(f"Estimate {est_credits} exceeds cap {cap}")
        adapt_raw = svc.client.datasets.adapt(
            dataset_id,
            column_mapping={"prompt": "prompt", "completion": "completion"},
            recipe_specification={"recipes": dict(smoke_cfg["recipe"])},
            training_type=smoke_cfg["training_type"],
            estimate=False,
        )
        from fireline.adaption.client import _to_plain_dict

        rec_dict = {
            "dataset_id": dataset_id,
            "name": smoke_cfg["name"],
            "dry_run": False,
            "estimated_credits": est_credits,
            "elapsed_seconds": 0.0,
            "estimate_response": est_payload,
            "adapt_response": _to_plain_dict(adapt_raw),
            "status_response": {"status": "submitted_async"},
            "evaluation_response": {},
        }
        mode = "submitted_async"
    else:
        rec = svc.run_adapt_with_guard(
            dataset_id,
            name=smoke_cfg["name"],
            credit_cap=cap,
            column_mapping={"prompt": "prompt", "completion": "completion"},
            recipe=smoke_cfg["recipe"],
            training_type=smoke_cfg["training_type"],
            dry_run=not args.execute,
            poll_timeout_s=float(cfg.get("default_timeout_s", 1800)),
        )
        rec_dict = rec.to_dict()
        mode = "execute" if args.execute else "estimate_only"

    out_json = REPO_ROOT / "results" / "adaption_smoke.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        **build_provenance_meta(
            data_provenance="dev",
            seed_info={"rows": len(SMOKE_ROWS), "mode": mode},
            config_obj=smoke_cfg,
        ),
        "sdk_version": cfg["sdk_version_verified"],
        "credit_cap": cap,
        "run": rec_dict,
    }
    safe_json = redact_secret(json.dumps(payload, indent=2, default=str))
    out_json.write_text(safe_json + "\n", encoding="utf-8")

    append_run_log(REPO_ROOT / "docs" / "adaption" / "run_log.md", rec_dict, mode)

    print(f"Done ({mode}): estimated_credits={rec_dict['estimated_credits']}, elapsed={rec_dict['elapsed_seconds']:.2f}s")
    print(f"Estimate payload: {json.dumps(rec_dict['estimate_response'], default=str)[:500]}")
    if rec_dict.get("adapt_response"):
        print(f"Adapt payload: {json.dumps(rec_dict['adapt_response'], default=str)[:500]}")
    if args.execute and not args.no_wait:
        print(f"Evaluation payload: {json.dumps(rec_dict['evaluation_response'], default=str)[:500]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
