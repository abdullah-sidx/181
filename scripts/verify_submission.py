"""AI-judge self-audit for FIRELINE (`scripts/verify_submission.py`).

Checks:
1. Required results/*.json files exist and contain metadata + data_provenance.
2. Core reports match the verified archive inventory and experiment configuration.
3. CLAUDE.md and AGENTS.md are byte-for-byte identical.
4. Local README and docs links resolve to small GitHub previews.
5. Key injected numeric values from comparison.json and ml_metrics.json appear in README.md.
6. Secret scan of tracked working-tree files AND git commit history.
7. Optionally runs pytest (pass --skip-pytest to skip).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "src"))
RESULTS = ROOT / "results"

REQUIRED_META_KEYS = {
    "schema_version",
    "generated_at",
    "git_commit",
    "seed_info",
    "config_hash",
    "data_provenance",
}

REQUIRED_RESULTS = [
    "blackout.json", "causality.json", "core_comparison.json",
    "kernel.json", "observations.json", "physics.json", "swap_rehearsal.json", "pilot.json",
    "comparison.json",
    "ablations.json",
    "sensitivity.json",
    "data_quality_report.json",
    "ml_metrics.json",
    "ml_propagation.json",
    "adaption_smoke.json",
    "adaption_ignition.json",
    "adaption_copilot.json",
]

SECRET_PATTERNS = [
    re.compile(r"ADAPTION_API_KEY\s*=\s*['\"]?[A-Za-z0-9_\-]{16,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
]


def _check_results_metadata(errors: list[str]) -> bool:
    core_dir = ROOT / "data" / "raw" / "core"
    core_files = [p for p in core_dir.rglob("*") if p.is_file() and p.name != ".gitkeep" and p.stat().st_size]
    has_core_data = len(core_files) > 0
    # A portable checkout includes the inventory and derived reports, not raw organizer data.
    inventory = json.loads((RESULTS / "data_quality_report.json").read_text(encoding="utf8"))
    has_core_data |= bool(inventory.get("archive_sha256") and len(inventory.get("files", {})) == 10)

    ok = True
    # Include supplemental studies and optional panel runs even in the fast gate.
    required = set(REQUIRED_RESULTS) | {p.name for p in RESULTS.glob("*.json")}
    for fname in sorted(required):
        fpath = RESULTS / fname
        if not fpath.exists():
            errors.append(f"Missing required result artifact: results/{fname}")
            ok = False
            continue
        payload = json.loads(fpath.read_text(encoding="utf-8"))
        missing = REQUIRED_META_KEYS - set(payload.keys())
        if missing:
            errors.append(f"results/{fname} missing metadata keys: {sorted(missing)}")
            ok = False
        prov = payload.get("data_provenance")
        if prov not in ("dev", "core", "core+dev"):
            errors.append(f"results/{fname} invalid data_provenance={prov!r}")
            ok = False
        if prov in ("core", "core+dev") and not has_core_data:
            errors.append(f"results/{fname} claims data_provenance={prov!r} without a release inventory")
            ok = False
    return ok


def _check_input_hashes(errors: list[str]) -> None:
    """Check inputs for active experiments. The historical pilot retains its own revision."""
    from fireline.contracts import compute_config_hash

    dispatch = ["configs/sim.yaml", "configs/scenarios.yaml", "configs/units_dev/units.yaml"]
    transfer = ["configs/transfer.yaml", "configs/sim.yaml"]
    inputs = {
        "comparison": dispatch, "ablations": dispatch, "sensitivity": dispatch,
        "physics": transfer,
        "observations": [*transfer, "data/processed/ndws_test_subset.npz"],
        "swap_rehearsal": ["configs/core_mock.yaml", *dispatch],
        "adaption_copilot": ["configs/adaption.yaml", *dispatch],
        "adaption_ignition": ["configs/adaption.yaml", "data/processed/ignition_table.parquet",
                              "docs/adaption/use_a_ignition_adapted_output.jsonl"],
    }
    for name, files in inputs.items():
        paths = [ROOT / f for f in files]
        payload = json.loads((RESULTS / f"{name}.json").read_text(encoding="utf8"))
        if any(not path.is_file() for path in paths) or compute_config_hash(*paths) != payload["config_hash"]:
            errors.append(f"Missing or changed inputs for {name}. Regenerate the affected evidence.")


def _check_paired_runs(errors: list[str], final: bool) -> None:
    from fireline.evaluation.stats import bootstrap_ci

    path = RESULTS / "comparison.json"
    if not path.exists():
        return
    comp = json.loads(path.read_text(encoding="utf8"))
    if comp.get("data_provenance") != "dev":
        errors.append("Legacy comparison must remain explicitly tagged dev")
    seeds = comp["seed_info"]["seeds"]
    pilot = json.loads((RESULTS / "pilot.json").read_text(encoding="utf8"))["seed_info"]
    if set(seeds) & set(pilot["seeds"] + pilot["validation"]) or len(seeds) != len(set(seeds)):
        errors.append("Duplicate or reused tuning seeds")
    for file in ("ablations.json", "sensitivity.json"):
        other = json.loads((RESULTS / file).read_text(encoding="utf8"))
        if (other["config_hash"] != comp["config_hash"] or other["data_provenance"] != comp["data_provenance"]
                or not set(other["seed_info"]["seeds"]).issubset(seeds)):
            errors.append("Mismatched comparison settings in " + file)
    for scenario, block in comp["scenarios"].items():
        for name, summary in block["policies"].items():
            rows = [r for r in block["episodes"] if r["policy"] == name]
            if sorted(r["seed"] for r in rows) != sorted(seeds) or not rows:
                errors.append(f"Unpaired seeds in {scenario}/{name}")
                continue
            if any(r["scenario"] != scenario or r["data_provenance"] != comp["data_provenance"] for r in rows):
                errors.append(f"Cross-scenario or provenance mismatch in {scenario}/{name}")
            tail = sorted((r["burned_area_ha"] for r in rows), reverse=True)[:(len(rows)+9)//10]
            if abs(sum(tail)/len(tail) - summary["worst_decile_mean_ha"]) > .001:
                errors.append(f"Tail risk mismatch in {scenario}/{name}")
            if abs(sum(r["censored"] for r in rows)/len(rows)-summary["censored_fraction"]) > .0001:
                errors.append(f"Censoring mismatch in {scenario}/{name}")
            for metric in ("burned_area_ha", "water_used", "firebreak_cells", "containment_time_min",
                           "travel_m", "resource_use", "assets_protected_ratio"):
                mean = sum(r[metric] for r in rows) / len(rows)
                if abs(mean - summary[metric]["mean"]) > 0.006:
                    errors.append(f"Inconsistent {metric} in {scenario}/{name}")
        # Join by seed even if the serialized episode rows have been reordered.
        area = {(r["policy"], r["seed"]): r["burned_area_ha"] for r in block["episodes"]}
        for label, policy in (("B1", "B1_greedy_nearest"), ("B2", "B2_static_risk")):
            reported = block["paired_tests"].get("optimised_vs_" + label, {}).get("burned_area_ha", {})
            if any((p, s) not in area for s in seeds for p in ("optimised_rh", policy)):
                errors.append(f"Missing comparison records in {scenario}/{label}")
                continue
            expected = bootstrap_ci([area["optimised_rh", s] - area[policy, s] for s in seeds])
            if (reported.get("mean_diff") != round(expected["mean"], 4)
                    or reported.get("ci95_diff") != [round(expected[k], 4) for k in ("ci_low", "ci_high")]):
                errors.append(f"Paired area estimate mismatch in {scenario}/{label}")
    for log in (RESULTS / "decision_logs").glob("*.jsonl"):
        for line in log.read_text(encoding="utf8").splitlines():
            record = json.loads(line)
            if any(record.get(k) != comp[k] for k in REQUIRED_META_KEYS):
                errors.append(f"Stale or incomplete decision log {log.name}")
                break


def _check_claude_agents_identical(errors: list[str]) -> None:
    c = ROOT / "CLAUDE.md"
    a = ROOT / "AGENTS.md"
    if not c.exists() or not a.exists():
        errors.append("CLAUDE.md or AGENTS.md is missing")
        return
    hc = hashlib.sha256(c.read_bytes()).hexdigest()
    ha = hashlib.sha256(a.read_bytes()).hexdigest()
    if hc != ha:
        errors.append("CLAUDE.md and AGENTS.md are NOT byte-for-byte identical")


# Only a link explicitly labelled "download only" may use these large exports.
DOWNLOAD_ONLY = {f"outputs/blind_predictions_{s}.csv" for s in ("BLIND01", "BLIND02", "all")}
LINK = re.compile(r'(!?)\[([^\]\n]*)\]\(\s*(?:<([^>]+)>|([^\s)]+))(?:\s+"[^"]*")?\s*\)')
REFERENCE = re.compile(r'^\s{0,3}\[[^\]]+\]:\s*<?([^>\s]+)>?', re.M)


def _check_links(root: Path, errors: list[str]) -> None:
    from urllib.parse import unquote, urlsplit

    root = root.resolve()
    for doc in [root / "README.md", *(root / "docs").rglob("*.md")]:
        if not doc.is_file():
            errors.append(f"Missing {doc.name}")
            continue
        text = re.sub(r"(?ms)^\x60\x60\x60.*?^\x60\x60\x60", "", doc.read_text(encoding="utf8"))
        links = [(m[3] or m[4], m[2] if not m[1] else "") for m in LINK.finditer(text)]
        links.extend((m[1], "") for m in REFERENCE.finditer(text))
        for href, label in links:
            url = urlsplit(href)
            if url.scheme in {"https", "http", "mailto"} or not url.path:
                continue
            target = (doc.parent / unquote(url.path)).resolve()
            source = f"{doc.relative_to(root)} -> {href}"
            if not target.is_relative_to(root) or not target.exists():
                errors.append("Broken link: " + source)
            elif target.suffix.lower() in {".htm", ".html"}:
                errors.append("Use a dashboard preview: " + source)
            elif target.is_file() and target.stat().st_size >= 300_000:
                if target.relative_to(root).as_posix() not in DOWNLOAD_ONLY or "download only" not in label.lower():
                    errors.append("Oversized link: " + source)


def _preview_links(text: str) -> str:
    """Apply the release link layer without changing generated metric text."""
    for name in ("blackout", "comparison", "core_comparison"):
        text = text.replace(f"results/{name}.json)", f"results/{name}.summary.md)")
    return text.replace("figures/forecast_loop.gif)", "figures/blackout.preview.png)").replace(
        "![Blind checkpoint forecasts on a shared probability scale]", "![Offline wildfire dashboard]"
    ).replace("[Episode records]", "[Episode summary]")


def _refresh_links() -> None:
    for name in ("README.md", "docs/SELF_AUDIT.md", "docs/RESULTS_AUDIT.md"):
        path = ROOT / name
        old = path.read_text(encoding="utf8")
        new = _preview_links(old)
        if old != new:
            path.write_text(new, encoding="utf8")




def _check_readme_links_and_numbers(errors: list[str]) -> None:
    readme = ROOT / "README.md"
    if not readme.exists():
        errors.append("README.md is missing")
        return
    text = readme.read_text(encoding="utf-8")
    if "dev" not in text.lower():
        errors.append("README.md must explicitly disclose development-data provenance")

    _check_links(ROOT, errors)

    # Verify key numbers from comparison.json and ml_metrics.json appear in README
    comp_path = RESULTS / "comparison.json"
    if comp_path.exists():
        comp = json.loads(comp_path.read_text(encoding="utf-8"))
        for sc, d in comp.get("scenarios", {}).items():
            rh_mean = f"{float(d['policies']['optimised_rh']['burned_area_ha']['mean']):.1f}"
            if rh_mean not in text:
                errors.append(f"README.md missing comparison.json value {rh_mean} for scenario {sc}")

    ml_path = RESULTS / "ml_metrics.json"
    if ml_path.exists():
        ml = json.loads(ml_path.read_text(encoding="utf-8"))
        gb_auc = f"{float(ml['experiments']['weather_only']['gradient_boosting']['frozen_val_holdout']['roc_auc']):.4f}"
        if gb_auc not in text:
            errors.append(f"README.md missing ml_metrics.json value {gb_auc}")


def _check_secrets(errors: list[str]) -> None:
    # 1. Tracked files check
    try:
        tracked = subprocess.check_output(["git", "ls-files"], cwd=str(ROOT), text=True).splitlines()
    except Exception as exc:
        errors.append(f"git ls-files failed during secret scan: {exc}")
        return

    for rel in tracked:
        if (rel.startswith(("data/raw/core/", "data/raw/bonus/", "data/processed/blackout/"))
                or rel.endswith(("PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip", "bonus_blackout.pdf",
                                 "PS1_THE_BLACKOUT_Participant_Release.pdf"))):
            errors.append("Private organizer material tracked in Git")
        if rel == ".env" or (rel.startswith(".env.") and rel != ".env.example"):
            errors.append(f"Secret file tracked in git: {rel}")
            continue
        p = ROOT / rel
        if not p.exists():
            continue
        if p.suffix.lower() in (".png", ".gif", ".npz", ".npy", ".parquet", ".zip", ".pdf"):
            continue
        try:
            content = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if re.search(r"(?i)(?:[a-z]:[\\/]+(?:users|documents and settings)[\\/]|/(?:home|users)/[a-z0-9_.-]+/)", content):
            errors.append(f"Private home path in {rel}")
        for pat in SECRET_PATTERNS:
            if pat.search(content):
                errors.append(f"Potential secret detected in {rel} (pattern: {pat.pattern})")

    # 2. Git history scan (exclude example placeholder)
    try:
        hist = subprocess.check_output(
            ["git", "log", "--all", "-p", "--", ".", ":!.env.example"],
            cwd=str(ROOT),
            text=True,
            errors="ignore",
        )
        for line in hist.splitlines():
            if not line.startswith("+"):
                continue
            for pat in SECRET_PATTERNS:
                if pat.search(line):
                    errors.append(f"Potential secret detected in git history (pattern: {pat.pattern})")
                    return
    except Exception as exc:
        errors.append(f"git log secret scan failed: {exc}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify FIRELINE submission integrity")
    parser.add_argument("--skip-pytest", action="store_true", help="Skip running pytest")
    parser.add_argument("--final", action="store_true", help="Require core simulation evidence")
    parser.add_argument("--refresh-links", action="store_true", help="Restore preview links after evidence rebuild")
    args = parser.parse_args(argv)
    if args.refresh_links:
        _refresh_links()

    errors: list[str] = []
    _check_results_metadata(errors)
    from review import registry, audit_text
    from build_evidence import render_evidence_markdown, BEGIN_MARKER, END_MARKER
    try:
        from core_evidence import details
        if (ROOT/"docs/CORE_EVIDENCE.md").read_text(encoding="utf8") != details():
            errors.append("Core tables are stale")
        _check_input_hashes(errors)
        service = json.loads((ROOT / "docs/adaption/invent_status.json").read_text(encoding="utf8"))
        cp = json.loads((RESULTS / "adaption_copilot.json").read_text(encoding="utf8"))
        if any(cp["live_invent_run"].get(k) != v for k, v in service.items()):
            errors.append("Invent status differs from the cached service check")
        extra = cp["local_augmentation"]
        if (extra["normal"]["training_actions"] != extra["limited"]["training_actions"]
                or any(extra[arm]["validation_actions"] != cp["local_action_classifier"]["validation_actions"]
                       for arm in ("normal", "limited"))):
            errors.append("Unmatched Copilot augmentation arms")
        manifest = json.loads((ROOT / "submission_manifest.json").read_text(encoding="utf8"))
        if manifest != registry():
            errors.append("Evidence registry drift. Regenerate evidence.")
        for entry in registry()["claims"]:
            if not (ROOT / entry["evidence"]).is_file():
                errors.append("Missing evidence for " + entry["claim"])
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        expected = BEGIN_MARKER + "\n" + _preview_links(render_evidence_markdown()) + END_MARKER
        if readme.count(BEGIN_MARKER) != 1 or expected not in readme:
            errors.append("README evidence differs from current artifacts")
        if (ROOT / "docs/SELF_AUDIT.md").read_text(encoding="utf8") != _preview_links(audit_text()):
            errors.append("Self audit differs from current artifacts")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append(f"Invalid evidence registry or inputs: {exc}")
    try:
        from fireline.blackout.check import verify as check_release
        print("[verify] Core + Blackout:", check_release())
        if args.final:
            for name in ("blackout.html","blackout_maps.png","blackout_calibration.png","blackout_trust.png","core_dispatch.png"):
                if not (ROOT/"figures"/name).is_file():
                    errors.append("Missing final artifact " + name)
    except (AssertionError, KeyError, TypeError, ValueError, OSError, IndexError) as exc:
        errors.append(f"Organizer evidence invalid: {exc}")
    _check_paired_runs(errors, args.final)
    _check_claude_agents_identical(errors)
    _check_readme_links_and_numbers(errors)
    _check_secrets(errors)

    if not args.skip_pytest:
        rc = subprocess.call([sys.executable, "-m", "pytest", "-q"], cwd=str(ROOT))
        if rc != 0:
            errors.append(f"pytest failed with exit code {rc}")

    if errors:
        print("[verify] FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1

    print("[verify] PASSED: metadata, provenance, CLAUDE==AGENTS, README links/metrics, and secret scan are clean.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
