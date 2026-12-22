"""Subjective review anchors plus conservative paired scoring for optional dispatch variants."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "results" / (name + ".json")).read_text())


def assessment(review):
    k = read("kernel")["model"]
    a = read("causality")
    b = read("blackout")
    raw = read("reliability")["scores"]["calibrated"]
    stress = read("stress")["summary"]
    core = read("core_comparison")["summary"]["CAL01"]["0"]
    table = review["summary"]

    # No upgrade unless the targeted paired interval excludes zero and mean
    # area, censoring and capped time are each no worse than the baseline.
    def credit(index):
        return int(
            any(row["ci95"][1][index] < 0 and max(row["delta"][:3]) <= 0 for row in table.values())
        )

    rows = [
        (
            "Core / preprocessing",
            9,
            "data_quality_report",
            f"{len(read('data_quality_report')['files'])} input tables with hashes and repair counts. Some missing values still require assumptions.",
            0,
        ),
        (
            "Core / predictive validation",
            8,
            "kernel",
            f"Grouped AUROC {k['metrics']['auc']:.4f}. Synthetic edges only.",
            0,
        ),
        (
            "Core / simulation consistency",
            7,
            "kernel",
            f"{len(read('kernel')['grid'])} spread settings. North response depends on benchmark calibration.",
            0,
        ),
        (
            "Core / allocation and coordination",
            7,
            "core_comparison",
            f"Full-state oracle {core['oracle']['burned_area_ha']:.1f} ha on CAL01. Early state visibility matters.",
            0,
        ),
        (
            "Core / area and containment time",
            5,
            "core_comparison",
            f"Belief policy still burning in {core['belief']['censored']:.1%} of CAL01 trials at nominal coverage.",
            credit(1),
        ),
        (
            "Core / consumption and distance",
            5,
            "core_comparison",
            f"CAL01 belief used {core['belief']['use']:.1f} charges versus {core['observed_static']['use']:.1f} for observed static.",
            max(credit(3), credit(4)),
        ),
        (
            "Core / adaptability",
            7,
            "stress",
            f"Combined stress increased macro Brier by {stress['combined']['delta']:.5f}.",
            0,
        ),
        (
            "Core / implementation and explanation",
            9,
            "causality",
            f"{len(a['proof'])} checkpoint replays. Portal format still assumed.",
            0,
        ),
        (
            "Blackout / state reconstruction",
            8,
            "estimators",
            f"Particle CAL01 macro Brier {read('estimators')['summary']['cal']['particle']:.5f}. Smoother wins CAL01 alone.",
            0,
        ),
        (
            "Blackout / sensor reliability",
            7,
            "blackout",
            f"Active Brier {b['macro_brier']['belief'][0]:.5f} vs {b['macro_brier']['unweighted'][0]:.5f} unweighted. Shared bias remains possible.",
            0,
        ),
        (
            "Blackout / per-cell forecasts",
            8,
            "reliability",
            f"Nested new-spread Brier {raw['new_affected_3']['brier']:.5f} and {raw['new_affected_6']['brier']:.5f}. One incident.",
            0,
        ),
        (
            "Blackout / arrival discipline",
            9,
            "causality",
            f"{sum(r['export_equal'] for r in a['proof'])} exported slices matched delayed-packet replay.",
            0,
        ),
        (
            "Blackout / uncertain containment",
            5,
            "core_comparison",
            f"CAL01 nominal belief gap to oracle {core['belief']['vs_oracle']['mean']:+.1f} ha.",
            credit(0),
        ),
        (
            "Adaption / utilization and evaluation",
            6,
            "adaption_ignition",
            f"{read('adaption_ignition')['export_info']['train_rows_exported']} development records. Invent retry supplied stress prompts. No Copilot fine-tuning quote.",
            0,
        ),
    ]
    lines = [
        "## Both missions | Independent dispatch challenge",
        "",
        "These are subjective engineering scores out of ten. They are independent of the organizers. The initial scores reflect validation breadth, observed performance and deployment gaps. The after column scores the available alternatives, with no changes to primary mission benchmarks.",
        "",
        "| Criterion | Before | After | Evidence and limitation |",
        "|---|---:|---:|---|",
    ]
    for name, score, file, why, gain in rows:
        lines.append(f"| {name} | {score} | {score+gain} | [{file}](../results/{file}.json) · {why} |")
    lines += [
        "",
        "### Testing changes for the lowest scores",
        "",
        "The larger ensemble targets missed fronts. The reserve rule preserves charges for likely active cells. Interception limits pursuit of weak contacts beyond immediate reach. The latter rules start after initial attack and use the original ensemble size. Every variant faces the same world seeds and packet schedules.",
        "",
        "A point requires a paired interval entirely below zero on the targeted metric and no worsening of mean area, capped time or censoring. The targets are capped time for containment, consumption or travel for resources, and burned area for uncertain containment. Unchanged scores indicate insufficient evidence. The comparison is exploratory and intervals have no multiplicity adjustment.",
        "",
        f"[Episode data](../results/panel_review.json) include {len(review['records'])} matched cases. Differences below are relative to the original belief policy. Intervals resample whole seeds across scenarios and outage settings. Negative favors the variant. Minutes count unresolved runs through the horizon.",
        "",
        "| Policy | Censored | Area change ha | Minutes change | Charges change | Travel change m |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, row in table.items():

        def interval(j):
            lo, hi = row["ci95"]
            return f"{row['delta'][j]:+.2f} [{lo[j]:+.2f}, {hi[j]:+.2f}]"

        lines.append(
            "| "
            + " | ".join([name, f"{row['mean'][2]:.1%}", *[interval(j) for j in (0, 1, 3, 4)]])
            + " |"
        )
    return lines + [
        "",
        "Reproduce with `python scripts/tasks.py review` then `python scripts/tasks.py evidence`. The primary exports and dispatch remain unchanged.",
        "",
    ]
