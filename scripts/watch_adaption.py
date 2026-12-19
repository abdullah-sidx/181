"""Poll existing datasets only. Stage untrusted downloads outside the tracked evidence."""
import argparse
import datetime as dt
import json
import time
from pathlib import Path

import pandas as pd

from fireline.adaption.client import AdaptionService, redact_secret
from fireline.adaption.use_a_ignition import compare_raw_vs_adapted, extract_features_from_adapted_jsonl

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "scratch" / "adaption"
FROZEN = ROOT / "data" / "processed" / "ignition_table.parquet"


def fetch(client, name, dataset_id):
    status = client.datasets.get_status(dataset_id)
    result = {"dataset_id": dataset_id, "status": status.status, "rows": status.row_count}
    if status.status != "succeeded":
        return result
    path = CACHE / f"{dataset_id}.jsonl"
    if not path.exists():
        download = client.datasets.download(dataset_id, file_format="jsonl")
        raw = download.read().decode("utf-8-sig")
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
        if not rows or any(not isinstance(row, dict) for row in rows):
            raise ValueError("Invalid dataset")
        if status.row_count and len(rows) != status.row_count:
            raise ValueError("Incomplete download")
        path.write_text(redact_secret(raw), encoding="utf8")
    if name == "ignition":
        df = pd.read_parquet(FROZEN)
        train = df[df.split == "train"]
        val = set(df[df.split == "val"].block_id)
        parsed, stats = extract_features_from_adapted_jsonl(path, forbidden_val_blocks=val, fallback_raw_train=train)
        result["parse_stats"] = stats
        if not parsed.empty and parsed.label.nunique() == 2:
            result["raw_vs_adapted_eval"] = compare_raw_vs_adapted(FROZEN, parsed)
        else:
            result["review"] = "Insufficient traceable two-class data"
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--polls", type=int, default=1, choices=range(1, 73), metavar="1..72")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    client = AdaptionService(env_path=ROOT / ".env", max_retries=1).client
    ignition = json.loads((ROOT / "results/adaption_ignition.json").read_text(encoding="utf8"))
    copilot = json.loads((ROOT / "results/adaption_copilot.json").read_text(encoding="utf8"))
    jobs = {"ignition": ignition["adaption_run"]["output_dataset_id"],
            "invent": copilot["live_invent_run"]["dataset_id"]}
    report = {}
    for attempt in range(args.polls):
        if attempt:
            time.sleep(300)
        for name, dataset_id in jobs.items():
            if report.get(name, {}).get("status") in {"succeeded", "failed", "cancelled", "canceled"}:
                continue
            try:
                report[name] = fetch(client, name, dataset_id)
            except Exception as error:
                report[name] = {"status": "retry", "error_type": type(error).__name__}
        report["checked_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        report["core_files_present"] = any(p.is_file() and p.name != ".gitkeep" for p in (ROOT / "data/raw/core").rglob("*"))
        (CACHE / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
        print({name: report[name]["status"] for name in jobs}, flush=True)
        if all(report[name]["status"] in {"succeeded", "failed", "cancelled", "canceled"} for name in jobs):
            break


if __name__ == "__main__":
    main()
