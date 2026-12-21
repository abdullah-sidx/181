"""Build Use B Copilot dataset, sample briefings, and honest offline benchmark (B-6).

Usage:
    python scripts/run_b6_copilot.py
"""

from __future__ import annotations

import json
from pathlib import Path

from fireline.adaption.copilot import (
    build_rare_case_templates,
    evaluate_fallback_on_holdout,
    load_decision_logs,
    record_to_sft_pair,

)
from fireline.adaption.fallback import generate_fallback_briefing
from fireline.adaption.imitation import evaluate_imitation, simulate_training_extra
from fireline.adaption.topics import benchmark
from fireline.contracts import build_results_metadata

ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT / "results" / "decision_logs"
OUT_ADAPTION_DIR = ROOT / "docs" / "adaption"
RESULTS_DIR = ROOT / "results"


def _write_jsonl(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + ("\n" if rows else ""), encoding="utf-8")


def main() -> int:
    records = load_decision_logs(LOG_DIR)
    train_recs = [r for r in records if r["scenario"] == "wind_shift"]
    val_recs = [r for r in records if r["scenario"] == "second_spot_fire"]
    if not train_recs or not val_recs:
        raise ValueError("Both frozen Copilot scenarios required")

    train_sft = [record_to_sft_pair(r) for r in train_recs]
    val_sft = [record_to_sft_pair(r) for r in val_recs]

    _write_jsonl(train_sft, OUT_ADAPTION_DIR / "use_b_copilot_train.jsonl")
    _write_jsonl(val_sft, OUT_ADAPTION_DIR / "use_b_copilot_val.jsonl")

    rare_cases = build_rare_case_templates(train_recs)
    bench = evaluate_fallback_on_holdout(val_recs)

    # Generate committed sample briefings from real held-out decision log records
    sample_recs = []
    seen_sc: set[str] = set()
    for r in val_recs:
        sc = str(r.get("scenario", ""))
        if sc not in seen_sc and int(r.get("step", 0)) >= 2:
            sample_recs.append(r)
            seen_sc.add(sc)
    if not sample_recs:
        sample_recs = val_recs[:3]
    briefing_lines = [
        "# Incident Commander Copilot — Sample Offline Briefings",
        "",
        "> **Mode:** Deterministic template fallback (`src/fireline/adaption/fallback.py`). "
        "Provenance: `dev`. All facts are extracted verbatim from `results/decision_logs/*.jsonl`.",
        "",
    ]
    for r in sample_recs[:6]:
        briefing_lines.append(generate_fallback_briefing(r))
        briefing_lines.append("")


    extra = simulate_training_extra(train_recs, val_recs)
    payload = {
        **build_results_metadata(
            data_provenance="dev",
            seed_info={"split_rule": "hold out entire second_spot_fire scenario", "train_rows": len(train_sft),
                       "val_rows": len(val_sft), "training_only_seeds": list(map(int, extra["paired_decisions"]))},
            config_paths=[ROOT / "configs" / name for name in
                          ("adaption.yaml", "scenarios.yaml", "sim.yaml", "units_dev/units.yaml")],
        ),
        "input_logs_count": len(records),
        "train_jsonl": "docs/adaption/use_b_copilot_train.jsonl",
        "val_jsonl": "docs/adaption/use_b_copilot_val.jsonl",
        "rare_case_events_detected": len(rare_cases),
        "rare_case_sample": rare_cases[:10],
        "local_action_classifier": evaluate_imitation(train_recs, val_recs),
        "local_augmentation": extra,
        "template_sanity_check": bench,
        "topic_retrieval": benchmark(),
        "live_finetune": {
            "status": "not_launched",
            "credits_used": 0,
            "caveat": "No verified preflight training quote within the authorised cap.",
        },
        "sample_briefings_path": "results/copilot_briefings.md",
    }
    out_json = RESULTS_DIR / "adaption_copilot.json"
    if out_json.exists():
        prev = json.loads(out_json.read_text(encoding="utf-8"))
        for key in ("live_api_probe", "live_invent_run"):
            if key in prev:
                payload[key] = prev[key]
        if prev.get("live_finetune", {}).get("run_id"):
            payload["live_finetune"] = prev["live_finetune"]
    status = json.loads((OUT_ADAPTION_DIR / "invent_status.json").read_text(encoding="utf8"))
    job = payload["live_invent_run"]
    if status["dataset_id"] != job["dataset_id"]:
        raise ValueError("Cached Invent status belongs to another job")
    job.update(status)
    manifest = {k: payload[k] for k in ("schema_version", "data_provenance", "seed_info", "generated_at", "git_commit", "config_hash")}
    (RESULTS_DIR / "copilot_briefings.md").write_text(
        "<!-- " + json.dumps(manifest) + " -->\n" + "\n".join(briefing_lines), encoding="utf-8"
    )
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"[b6] converted {len(records)} records (train={len(train_sft)}, val={len(val_sft)})")
    print(f"[b6] template sanity check: {bench['template_fallback']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
