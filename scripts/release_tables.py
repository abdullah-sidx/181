"""Rebuild public audit tables without private inputs."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(key):
    return json.loads((ROOT / "results" / (key + ".json")).read_text(encoding="utf8"))


def update():
    from core_evidence import table

    path = ROOT / "docs/RESULTS_AUDIT.md"
    marker = "<!-- release checks -->"
    original = path.read_text(encoding="utf8")
    start = original.partition(marker)[0].rstrip()
    end = original.partition("<!-- end release checks -->")[2].strip()
    audit = read("release_audit")
    effect = audit["relative_brier"]
    seed = audit["seed_info"]
    lines = [start, "", marker, "## Claim and validation ledger", ""]
    lines += table(
        ["Claim", "Fitted or specified using", "Scored against", "Primary evidence"],
        [
            [
                "Transition AUROC and AP",
                "Historical training scenarios, with fold-specific scaling and imputation",
                "Untouched historical scenario groups",
                "[Kernel](../results/kernel.json)",
            ],
            [
                "Reconstruction gain",
                "Other CAL01 checkpoints for emissions and spread",
                "Held-out CAL01 affected cells versus the open loop with scenario weather",
                "[Paired losses](../results/release_audit.json)",
            ],
            [
                "Temperature calibration",
                "Nested inner fits excluding the outer checkpoint",
                "Outer checkpoint labels versus unchanged particle marginals",
                "[Reliability](../results/reliability.json)",
            ],
            [
                "Estimator ranking",
                "Shared physics and observation assumptions",
                "Separate CAL01 and simulator-generated cases, before temperature adjustment",
                "[Estimator study](../results/estimators.json)",
            ],
            [
                "Containment, consumption and travel",
                "Release fleet and physics fitted on CAL01",
                "Matched synthetic episodes against observed static, nearest and oracle arms",
                "[Trial records](../results/core_comparison.json)",
            ],
            [
                "Blind files",
                "All CAL01 folds and historical groups",
                "Schema, replay and internal consistency only. No released labels",
                "[Arrival checks](../results/causality.json)",
            ],
            [
                "Development rewrite",
                "Training rows only",
                "Frozen development holdout versus raw and serialized inputs",
                "[Development ablation](../results/adaption_ignition.json)",
            ],
        ],
    )
    lines += [
        "### Paired reconstruction uncertainty",
        "",
        f"The open-loop simulator receives scenario weather and no thermal updates. Its mean affected-state Brier score was {effect['means'][0]:.6f}. The uncalibrated trust-weighted filter scored {effect['means'][1]:.6f}. One minus their filter-to-baseline ratio gives {effect['relative']:.1%} relative error reduction, with a paired 95% interval of {effect['ci95'][0]:.1%} to {effect['ci95'][1]:.1%}. The absolute Brier improvement interval is {effect['absolute_ci95'][0]:.5f} to {effect['absolute_ci95'][1]:.5f}.",
        "",
        f"Resample {seed['block_side']} × {seed['block_side']} spatial blocks with replacement for {seed['draws']:,} draws. Retain each block's entire checkpoint history in both arms. This conditions on fitted forecasts and the chosen spatial scale. It omits between-incident variation and tuning uncertainty.",
        "",
        "### Outer folds",
        "",
        "Every scored checkpoint is omitted from emission counts, source-quality model selection and spread selection. Temperature uses the same outer exclusion and a further inner holdout. Held-out observations available by the decision time remain valid inputs. This retrospective split can train on later checkpoints in the same incident.",
        "",
    ]
    lines += table(
        ["Held out", "Fit steps", "Duration", "Scale", "North sign", "Temperature", "Emission matches"],
        [
            [
                r["cut"],
                ", ".join(map(str, r["fit"])),
                r["duration"],
                r["scale"],
                r["north"],
                r["temperature"],
                sum(r["emission_counts"]),
            ]
            for r in audit["folds"]
        ],
    )
    lines += [
        "## Blind sanity checks",
        "",
        "Expected affected cells are sums of probabilities. CAL01 supplies a scale comparison only. A scenario may legitimately diverge from this curve. Each posterior is reconstructed separately, so monotonicity across releases is a diagnostic.",
        "",
    ]
    lines += table(
        ["Scenario", "Step", "Burning", "Affected", "CAL01 affected", "New short", "New long"],
        [
            [
                r["scenario"],
                r["cut"],
                *[f"{v:.1f}" for v in r["expected"][:2]],
                r["cal_affected"],
                *[f"{v:.1f}" for v in r["expected"][2:]],
            ]
            for r in audit["blind"]
        ],
    )
    lines += [
        "### Wind and front direction",
        "",
        "Bearings are clockwise from north. Front points from the current burning centroid toward expected new spread over the next hour. A short displacement makes this bearing unstable. To isolate wind response, reverse only the final forecast wind and subtract that counterfactual spread centroid from the original. This uses identical posterior histories and random draws. The response is a sensitivity test.",
        "",
    ]
    lines += table(
        [
            "Incident",
            "Step",
            "From °",
            "Physical downwind °",
            "Fitted downwind °",
            "Front °",
            "Offset cells",
            "Response °",
            "Physical gap °",
        ],
        [
            [
                r["scenario"],
                r["cut"],
                *[
                    f"{r[k]:.1f}"
                    for k in (
                        "wind_from",
                        "downwind",
                        "effective",
                        "front",
                        "offset_cells",
                        "wind_effect",
                        "physical_error",
                    )
                ],
            ]
            for r in audit["blind"]
        ],
    )
    lines += [
        f"The wind response follows the benchmark-specific reflected axis within {max(r['effective_error'] for r in audit['blind']):.1f}°. It differs from physical downwind by over a right angle in {sum(r['physical_error']>90 for r in audit['blind'])} of {len(audit['blind'])} cases. Terrain, previously burned cells and boundaries can also displace the front. These outputs are unsuitable for physical wind guidance. No blind labels establish which convention generalizes.",
        "",
        "### Probability distributions",
        "",
        "Each entry shows mean, median and upper decile across all cells. See [histograms and endpoint counts](../results/release_audit.json).",
        "",
    ]
    lines += table(
        ["Incident", "Step", *read("estimators")["targets"]],
        [
            [
                r["scenario"],
                r["cut"],
                *[
                    f"{v['mean']:.3f} / {v['q'][0]:.3f} / {v['q'][1]:.3f}"
                    for v in r["distribution"].values()
                ],
            ]
            for r in audit["blind"]
        ],
    )
    wind = read("wind_test")
    lines += [
        "### Test a physical forecast direction",
        "",
        "Freeze the assimilated particles, wind readings and future random draws. Change only the north component during the forecast or average both conventions before applying the same fold temperature. Raw current-state probabilities agree exactly before joint calibration. Positive differences mean higher error than skeleton-v1. Intervals resample CAL01 spatial blocks with their full histories or complete twin worlds.",
        "",
    ]
    lines += table(
        ["Suite", "Rollout", "Mean Brier", "Paired change", "95% interval"],
        [
            [
                suite,
                arm,
                f"{r['mean']:.6f}",
                f"{r['delta']:+.6f}",
                f"[{r['ci95'][0]:+.6f}, {r['ci95'][1]:+.6f}]",
            ]
            for suite, comparison in wind["summary"].items()
            for arm, r in comparison.items()
        ],
    )
    lines += [
        "Neither alternative improves both suites. The CAL01 differences are inconclusive. The twins reuse the fitted generator, which favors the original convention. This test cannot establish the correct coordinate convention for a real incident. [Forecast-only experiment](../results/wind_test.json).",
        "",
    ]
    lines += ["<!-- end release checks -->", end]
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf8")
