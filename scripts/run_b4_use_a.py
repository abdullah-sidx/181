"""CLI driver for B-4 Adaption Use A (ignition data optimisation, train-split only).

Modes:
  python scripts/run_b4_use_a.py --estimate     # render + upload + cost quote (0 credits)
  python scripts/run_b4_use_a.py --execute      # render + upload + estimate + cap check + submit async adapt
  python scripts/run_b4_use_a.py --fetch        # poll existing output dataset_id, download, evaluate raw vs adapted
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

import pandas as pd
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from fireline.adaption.client import (
    AdaptionService,
    CreditCapExceededError,
    _to_plain_dict,
    build_provenance_meta,
    redact_secret,
)
from fireline.adaption.use_a_ignition import (
    compare_raw_vs_adapted,
    extract_features_from_adapted_jsonl,
    render_train_jsonl,
)

RESULT_JSON = REPO_ROOT / "results" / "adaption_ignition.json"
RUN_LOG = REPO_ROOT / "docs" / "adaption" / "run_log.md"
INPUT_JSONL = REPO_ROOT / "docs" / "adaption" / "use_a_ignition_train_input.jsonl"
OUTPUT_JSONL = REPO_ROOT / "docs" / "adaption" / "use_a_ignition_adapted_output.jsonl"
FROZEN_PARQUET = REPO_ROOT / "data" / "processed" / "ignition_table.parquet"


def _append_log(title: str, body_lines: list[str]) -> None:
    ts = dt.datetime.now(dt.timezone.utc).isoformat()
    with RUN_LOG.open("a", encoding="utf-8") as f:
        f.write(f"\n## {ts} — {title}\n")
        for ln in body_lines:
            f.write(f"- {ln}\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--estimate", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--cached", action="store_true")
    parser.add_argument("--dataset-id", default=None, help="Existing input or output dataset_id.")
    args = parser.parse_args()

    cfg = yaml.safe_load((REPO_ROOT / "configs" / "adaption.yaml").read_text(encoding="utf-8"))
    use_a_cfg = cfg["use_a_ignition"]
    dev_cap = float(cfg["credits"]["use_a_dev_phase_cap"])  # <= 495 (55% of Use A cap)
    if not args.cached:
        svc = AdaptionService(env_path=REPO_ROOT / ".env", max_retries=int(cfg["max_retries"]))

    if args.fetch or args.cached:
        existing = json.loads(RESULT_JSON.read_text(encoding="utf-8"))
        target_id = args.dataset_id or existing["adaption_run"]["output_dataset_id"]
        if args.cached:
            status_d = existing["adaption_run"]["status_response"]
            eval_d = existing["adaption_run"]["evaluation_response"]
        else:
            status_d = _to_plain_dict(svc.client.datasets.get_status(target_id))
            print("STATUS:", status_d.get("status"), status_d.get("progress"))
            if status_d.get("status") != "succeeded":
                existing["adaption_run"]["status_response"] = status_d
                RESULT_JSON.write_text(redact_secret(json.dumps(existing, indent=2, default=str)) + "\n", encoding="utf-8")
                print("Not yet succeeded; saved latest status.")
                return 0
            eval_d = _to_plain_dict(svc.client.datasets.get_evaluation(target_id))
            dl = svc.client.datasets.download(target_id, file_format="jsonl")
            OUTPUT_JSONL.write_bytes(dl.read())

        full_df = pd.read_parquet(FROZEN_PARQUET)
        raw_train = full_df.loc[full_df["split"] == "train"].reset_index(drop=True)
        forbidden = set(full_df.loc[full_df["split"] == "val", "block_id"].unique().tolist())
        adapted_df, parse_stats = extract_features_from_adapted_jsonl(
            OUTPUT_JSONL,
            forbidden_val_blocks=forbidden,
            fallback_raw_train=raw_train,
        )
        downstream = compare_raw_vs_adapted(FROZEN_PARQUET, adapted_df, seed=42)
        existing["adaption_run"]["status_response"] = status_d
        existing["adaption_run"]["evaluation_response"] = eval_d
        existing["adaption_run"]["adapted_output_file"] = OUTPUT_JSONL.relative_to(REPO_ROOT).as_posix()
        from fireline.contracts import build_results_metadata
        existing.update(build_results_metadata(data_provenance="dev", seed_info={"seed": 42, "bootstrap": 1000},
                                               config_paths=[REPO_ROOT / "configs/adaption.yaml", FROZEN_PARQUET, OUTPUT_JSONL]))
        existing["parse_stats"] = parse_stats
        existing["raw_vs_adapted_eval"] = downstream
        RESULT_JSON.write_text(redact_secret(json.dumps(existing, indent=2, default=str)) + "\n", encoding="utf-8")
        if args.cached:
            return 0
        q = eval_d.get("quality") or {}
        _append_log(
            f"Use A (`{target_id}`) COMPLETED",
            [
                f"**status:** `{status_d.get('status')}` ({status_d.get('row_count')} rows)",
                f"**quality:** `{q.get('grade_before')} -> {q.get('grade_after')}` | score `{q.get('score_before')} -> {q.get('score_after')}` (`{q.get('improvement_percent')}%`)",
                f"**parse_stats:** `{json.dumps(parse_stats)}`",
                f"**raw_vs_adapted_deltas:** `{json.dumps({m: d['delta_adapted_minus_raw'] for m, d in downstream['models'].items()})}`",
            ],
        )
        print("Saved completed evaluation & raw-vs-adapted comparison to results/adaption_ignition.json")
        return 0

    # Render ONLY frozen train split -> structured JSONL
    export_info = render_train_jsonl(FROZEN_PARQUET, INPUT_JSONL)
    export_info["output_jsonl"] = INPUT_JSONL.relative_to(REPO_ROOT).as_posix()
    print("Exported train-only JSONL:", export_info)

    if args.dataset_id:
        input_id = args.dataset_id
    else:
        input_id = svc.upload_file(
            INPUT_JSONL,
            name=use_a_cfg["name"],
            column_mapping={"prompt": "prompt", "completion": "completion"},
        )
        print(f"Uploaded Use A input dataset_id={input_id}")

    est_payload, est_credits = svc.estimate_adapt(
        input_id,
        column_mapping={"prompt": "prompt", "completion": "completion"},
        recipe=use_a_cfg["recipe"],
        training_type=use_a_cfg["training_type"],
    )
    print(f"Cost estimate: {est_credits} credits (dev-phase cap: {dev_cap})")
    print("Estimate payload:", json.dumps(est_payload, default=str))

    if est_credits is not None and est_credits > dev_cap:
        raise CreditCapExceededError(f"Use A estimate ({est_credits}) exceeds dev-phase cap ({dev_cap})!")

    adapt_resp: dict = {}
    out_id: str | None = None
    run_id: str | None = None
    status_resp: dict = {"status": "estimate_only"}
    if args.execute:
        raw_resp = svc.client.datasets.adapt(
            input_id,
            column_mapping={"prompt": "prompt", "completion": "completion"},
            recipe_specification={"recipes": dict(use_a_cfg["recipe"])},
            training_type=use_a_cfg["training_type"],
            estimate=False,
        )
        adapt_resp = _to_plain_dict(raw_resp)
        out_id = str(adapt_resp.get("dataset_id") or "")
        run_id = str(adapt_resp.get("run_id") or "")
        status_resp = {"status": "submitted_async"}
        print(f"Submitted Use A async! run_id={run_id} output_dataset_id={out_id}")

    payload = {
        **build_provenance_meta(
            data_provenance="dev",
            seed_info={"train_rows": export_info["train_rows_exported"], "seed": 42},
            config_obj=use_a_cfg,
        ),
        "rendering_note": "Structured-text prompt/completion rendering (DECISIONS.md D-006): adapt() requires text column_mapping, not raw tabular CSV.",
        "dev_phase_credit_cap": dev_cap,
        "export_info": export_info,
        "adaption_run": {
            "input_dataset_id": input_id,
            "output_dataset_id": out_id,
            "run_id": run_id,
            "estimated_credits": est_credits,
            "estimate_response": est_payload,
            "adapt_response": adapt_resp,
            "status_response": status_resp,
            "evaluation_response": {},
        },
        "parse_stats": None,
        "raw_vs_adapted_eval": None,
    }
    RESULT_JSON.parent.mkdir(parents=True, exist_ok=True)
    RESULT_JSON.write_text(redact_secret(json.dumps(payload, indent=2, default=str)) + "\n", encoding="utf-8")

    _append_log(
        f"Use A `{use_a_cfg['name']}` ({'submitted_async' if args.execute else 'estimate_only'})",
        [
            f"**input_dataset_id:** `{input_id}` ({export_info['train_rows_exported']} train rows ONLY; val blocks excluded: `{export_info['val_blocks_excluded']}`)",
            f"**output_dataset_id:** `{out_id}` | **run_id:** `{run_id}`",
            f"**estimated_credits:** `{est_credits}` (dev-phase cap `{dev_cap}`, <= 55% of Use A total cap `{cfg['credits']['use_a_total_cap']}`)",
            f"**estimate_minutes:** `{est_payload.get('estimated_minutes')}`",
        ],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
