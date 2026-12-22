"""Render the core and bonus claims from the archived experiment records."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "results" / (name + ".json")).read_text(encoding="utf8"))


def delta(x):
    return f"{x['mean']:+.1f} [{x['ci_low']:+.1f}, {x['ci_high']:+.1f}]"


def table(header, rows):
    return [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
        *["| " + " | ".join(map(str, x)) + " |" for x in rows],
        "",
    ]


def transition_result(prefix=""):
    r = read("edge_adaption")
    e = r["effect"]
    return [
        f"**Mixed, inconclusive effect.** The [held-out transition evaluation]({prefix}results/edge_adaption.json) compared {r['paired_rows']:,} matched training prompts after excluding {r['quarantined_conflicts']} conflicting identifier from both arms. The {r['holdout_rows']:,} original holdout rows cover {r['holdout_groups']} unseen scenarios. Rewriting slightly improved ranking and worsened Brier error. Every paired 95% interval includes zero.",
        "",
        *table(["Metric", "Raw text", "Adapted text", "Adapted minus raw", "95% CI"], [
            [label, f"{e['raw'][i]:.5f}", f"{e['adapted'][i]:.5f}", f"{e['delta'][i]:+.5f}",
             f"[{e['ci95'][0][i]:+.5f}, {e['ci95'][1][i]:+.5f}]"] for i,label in enumerate(r["metrics"])]),
        f"Intervals resample entire validation scenarios over {e['draws']:,} draws. The structured model remains deployed. [Methods]({prefix}ADAPTION_INTEGRATION.md).", ""
    ]


def intro():
    b, k, a, d = map(read, ["blackout", "kernel", "causality", "core_comparison"])
    metrics = b["macro_brier"]
    blind = b["files"]["blind_predictions_all.csv"]
    n = len(d["seed_info"]["seeds"])
    confidence = read("release_audit")["relative_brier"]["ci95"]
    baseline = metrics["open"][1]
    belief = metrics["belief"][1]
    cal = d["summary"]["CAL01"]["0"]
    model = k["model"]
    low, high = model["ci95"]["auc"]
    rare = read("invent_stress")
    service = read("adaption_ignition")
    quality = service["adaption_run"]["evaluation_response"]["quality"]
    lines = [
        "## Results at a glance",
        "",
        f"- **Blind delivery** · {blind['rows']:,} probability rows across {len(a['proof'])} scenario checkpoints. "
        "All forecasts reproduced byte for byte after injecting delayed observations. The organizers supplied no blind labels.",
        f"- **CAL01 reconstruction** · Thermal assimilation reduced mean affected-state Brier error from {baseline:.4f} to {belief:.4f} "
        f"({1-belief/baseline:.1%}, paired spatial 95% interval {confidence[0]:.1%} to {confidence[1]:.1%}) against the open-loop simulator with scenario weather and no thermal packets. Both scores precede temperature scaling. The checkpoints share one evolving fire.",
        "- **Probability calibration** uses nested CAL01 validation. [Compare reliability before and after calibration](docs/CORE_EVIDENCE.md#held-out-calibration). Blind exports use the calibrated probabilities.",
        f"- **Containment** · On simulated CAL01 trials, belief dispatch averaged {cal['belief']['burned_area_ha']:.1f} ha affected "
        f"versus {cal['observed_static']['burned_area_ha']:.1f} ha for the observed static baseline. "
        f"Still, {cal['belief']['censored']:.1%} of belief runs reached the time limit with active fire.",
        "",
        "![Blind checkpoint forecasts on a shared probability scale](figures/forecast_loop.gif)",
        "",
        "## Bonus Mission · The Blackout",
        "",
        "Each checkpoint starts from the supplied ignition. The filter selects packets by arrival time, then replays them in measurement order. "
        "It scores competing fire histories with sensor-specific thermal likelihoods, discounts conflict and delay, and resamples local regions. "
        "Future winds mix persistence with abrupt shifts. Each particle tracks whether a cell was already affected before forecasting new spread.",
        "",
        "### Which estimator produced the CSVs?",
        "",
        f"The submitted forecasts use the **localized trust-weighted particle filter** with {b['seed_info']['k']} particles and joint temperature {b['blind_temperature']:.2f}. The comparison below averages Brier over targets and checkpoints before recalibration. Lower is better. [Blind growth, wind response and limitations](docs/RESULTS_AUDIT.md#blind-sanity-checks).",
        "",
        *table(["Estimator", "CAL01 held-out Brier", "Matched twins Brier"], [[name,f"{value:.5f}", f"{read('estimators')['summary']['twin'][arm]:.5f}"] for arm,value in read("estimators")["summary"]["cal"].items() for name in [{"particle":"Localized particles","smoother":"Trajectory smoother","grid":"Bayesian grid"}[arm]]]),
        "### CAL01 probability scores",
        "",
        "Mean Brier error across held-out checkpoints. Lower is better. The reference control uses hourly weather only. The latest-reading rule predicts no new spread.",
        "",
    ]
    arms = [
        ("Reference only", a["reference_brier"]),
        ("Scenario weather", metrics["open"]),
        ("Latest thermal", metrics["latest"]),
        ("Unweighted filter", metrics["unweighted"]),
        ("Weighted filter", metrics["belief"]),
    ]
    lines += table(
        ["Method", "Active", "Affected", "New 30 min", "New 60 min"],
        [[label, *[f"{v:.5f}" for v in x]] for label, x in arms],
    )
    lines += [
        "![Held-out state reconstruction and forecast](figures/blackout_maps.png)",
        "",
        "[Sensor coverage and trust](figures/blackout_trust.png) · [Calibration curves](figures/blackout_calibration.png) · "
        "[Per-checkpoint metrics and intervals](docs/CORE_EVIDENCE.md) · [Causality audit](results/causality.json)",
        "",
        "## Mission 01 · Simulation and containment",
        "",
        f"The transition model used {model['rows']:,} deduplicated edges with whole scenarios held out. ROC AUC was "
        f"{model['metrics']['auc']:.4f} [{low:.4f}, {high:.4f}], average precision {model['metrics']['ap']:.4f} and Brier error "
        f"{model['metrics']['brier']:.4f}. The simulator combines incoming edge hazards using elevation, distance, wind, moisture and fuel. "
        "A benchmark-specific north–south response correction improved development fit. See [methods and limitations](docs/RESULTS_AUDIT.md).",
        "",
        f"The following **simulations** use {n} paired physical seeds per weather scenario. Scenario names identify the weather and sensor schedule. "
        "The oracle sees the current simulated fire. The belief planner sees delayed observations. Neither sees future spread. "
        "Differences are planner minus baseline in hectares with paired bootstrap intervals. Negative values favor the planner.",
        "",
    ]
    rows = []
    for s, g in d["summary"].items():
        q = g["0"]
        for p, left, right in [
            ("oracle", "nearest", "static"),
            ("belief", "observed", "observed_static"),
        ]:
            x = q[p]
            rows.append(
                [
                    s,
                    "Full state" if p == "oracle" else "Belief",
                    f"{x['burned_area_ha']:.1f}",
                    delta(x["vs_" + left]),
                    delta(x["vs_" + right]),
                    f"{x['censored']:.1%}",
                ]
            )
    lines += table(
        [
            "Weather",
            "Information",
            "Area (ha)",
            "vs nearest [95% CI]",
            "vs static [95% CI]",
            "Still burning",
        ],
        rows,
    )
    lines += [
        "Belief dispatch used more charges than the observation-only baselines and travelled farther than observed nearest dispatch. "
        "The large gap to the oracle shows the cost of incomplete information. No asset map was supplied. The protected fraction counts burnable cells spared.",
        "",
        f"**Stress test** · {len(d['twins'])} twin and dropout combinations, {len(d['episodes']):,} intervention and control episodes. "
        "The twins test internal consistency and share the simulator’s assumptions. Losses can be non-monotonic.",
        "",
        "![Dropout and intervention comparisons](figures/core_dispatch.png)",
        "",
        "[Every KPI, tail risk and oracle gap](docs/CORE_EVIDENCE.md) · [Episode records](results/core_comparison.json) · [Dispatch fairness](docs/FAIRNESS.md)",
        "",
        "## Adaption AI",
        "",
        *transition_result(),
        f"The completed training-only rewrite processed {service['parse_stats']['total_adapted_rows']} development examples. "
        f"Adaption's text score rose from {quality['score_before']} to {quality['score_after']}. "
        "The numeric features matched a serialization control, so the rewrite added no predictive signal. "
        f"The Invent retry generated {rare['profile']['rows']} fictional scenarios. We extracted stress conditions from the prompts and replayed them in the simulator. The prompt-weighted mix changed raw twin Brier by {rare['delta']:+.5f} [95% paired interval {rare['ci95'][0]:+.5f}, {rare['ci95'][1]:+.5f}] versus matched input. [Stress profiles](docs/CORE_EVIDENCE.md#invent-stress-profiles).",
        "",
        "The first Invent attempt failed. The separate local augmentation test did not improve original accuracy. Only training examples were sent for the transition rewrite. "
        "[Integration and ablations](ADAPTION_INTEGRATION.md) · [Run log](docs/adaption/run_log.md)",
        "",
    ]
    return lines


def details():
    b, k, a, d = map(read, ["blackout", "kernel", "causality", "core_comparison"])
    data = read("data_quality_report")
    lines = [
        "# Organizer evidence",
        "",
        "Generated from the tagged core reports. All intervals are percentile bootstrap intervals. See [the audit](RESULTS_AUDIT.md) for limitations.",
        "",
        "## Input inventory",
        "",
        f"Archive SHA-256 `{data['archive_sha256']}`",
        "",
    ]
    lines += table(
        ["Table", "Raw rows", "Duplicates", "Retained", "Missing", "Sentinels"],
        [
            [
                name,
                x["rows"],
                x["duplicates"],
                x["retained"],
                sum(x["missing"].values()),
                sum(x["sentinels"].values()),
            ]
            for name, x in data["files"].items()
        ],
    )
    lines += [
        "Missing and sentinel counts are measured after removing duplicate records. Per-field counts, bytes, columns and file digests are in [the inventory](../results/data_quality_report.json).",
        "",
    ]
    lines += table(
        ["Scenario", "Wrapped directions", "Rejected outliers"],
        [[s, x["wrapped"], x["rejected"]] for s, x in data["directions"].items()],
    )
    lines += ["## Historical edge classifier", ""]
    m = k["model"]
    lines += table(
        ["Metric", "Estimate", "95% scenario interval"],
        [
            [key, f"{val:.5f}", " – ".join(f"{v:.5f}" for v in m["ci95"][key])]
            for key, val in m["metrics"].items()
        ],
    )
    lines += [
        "## Physical calibration",
        "",
        "Final fit uses all CAL01 checkpoints. Expected counts average simulated cells over seeds. The separate fold table below excludes that checkpoint from selection.",
        "",
    ]
    ch = k["chosen"]
    lines += [
        f"Selected duration {ch['duration']} steps, hazard multiplier {ch['scale']}, north-response sign {ch['north']}.",
        "",
    ]
    lines += table(
        ["Step", "Active true / fit", "Affected true / fit", "New 30 true / fit", "New 60 true / fit"],
        [
            [c, *[f"{y} / {p:.1f}" for y, p in zip(ys, ps)]]
            for c, ys, ps in zip(k["cuts"], k["truth"], ch["counts"])
        ],
    )
    lines += table(
        [
            "Held-out step",
            "Duration",
            "Multiplier",
            "North sign",
            "Mean affected Brier, standard / reversed",
        ],
        [
            [
                r["cutoff_step"],
                r["duration"],
                r["scale"],
                r["north"],
                " / ".join(
                    f"{sum(v['affected_brier'])/len(k['cuts']):.5f}"
                    for v in k["grid"]
                    if v["duration"] == r["duration"] and v["scale"] == r["scale"]
                ),
            ]
            for r in b["scores"]
        ],
    )
    lines += [
        "The last column is a diagnostic over the entire grid of checkpoints for each chosen pair. It is descriptive, not the held-out score.",
        "",
        "## Observation model",
        "",
        "Mean thermal-bin negative log likelihood, with and without splitting on the quality hint. Lower is better.",
        "",
    ]
    ob = b["observation_model"]
    lines += table(
        ["Source", "Samples", "Plain", "Quality split", "Use split"],
        [
            [s, n, f"{x[0]:.4f}", f"{x[1]:.4f}", use]
            for s, n, x, use in zip(ob["sources"], ob["counts"], ob["emission_nll"], ob["quality_used"])
        ],
    )
    lines += [
        "## CAL01 leave-one-checkpoint-out validation",
        "",
        "Each metric shows its estimate and spatial-block 95% interval. Probability threshold 0.5 for F1 and IoU. AP is average precision. ECE uses equal-width bins.",
        "",
    ]
    names = ["brier", "log_loss", "auc", "ap", "ece", "f1", "iou"]
    for i, r in enumerate(b["scores"]):
        lines += [f"### Step {r['cutoff_step']}", ""]
        rows = []
        for arm in ("reference", "open", "latest", "unweighted", "belief"):
            x = a["reference_only"][i]["scores"] if arm == "reference" else r[arm]
            for target, v in x.items():
                rows.append(
                    [
                        arm,
                        target,
                        *[f"{v[n]:.4f} [{v['ci95'][n][0]:.4f}, {v['ci95'][n][1]:.4f}]" for n in names],
                    ]
                )
        lines += table(["Arm", "Target", *names], rows)
    lines += [
        "## Synthetic containment",
        "",
        "Full state includes nearest, static and oracle. Partial observations include observed nearest, observed static and belief. Tail is the mean of the worst decile by area. The time average includes the cutoff for unfinished fires. Oracle gap is paired excess area in ha. Decision timing includes online inference for belief. No-intervention timing is a placeholder zero.",
        "",
    ]
    for scenario, levels in d["summary"].items():
        lines += [f"### {scenario} forcing", ""]
        rows = []
        for loss, q in levels.items():
            for policy, x in q.items():
                if loss != "0" and policy in ("none", "nearest", "static", "oracle"):
                    continue
                rows.append(
                    [
                        f"{float(loss):.0%}",
                        policy,
                        f"{x['burned_area_ha']:.1f}",
                        f"{x['tail_ha']:.1f}",
                        f"{x['containment_time_min']:.1f}",
                        f"{x['censored']:.1%}",
                        f"{x['use']:.1f}",
                        f"{x['successful_actions']:.1f}",
                        f"{x['travel_m']/1000:.2f}",
                        f"{x['protected_ratio']:.1%}",
                        f"{x['decision_ms']:.2f}",
                        delta(x["vs_oracle"]),
                    ]
                )
        lines += table(
            [
                "Loss",
                "Policy",
                "Area ha",
                "Tail ha",
                "Min",
                "Censored",
                "Charges",
                "Hits",
                "km",
                "Spared",
                "ms",
                "Oracle gap [95% CI]",
            ],
            rows,
        )
    lines += ["## Twin Brier scores", ""]
    lines += table(
        ["Loss", "Active", "Affected", "New 30 min", "New 60 min"],
        [[f"{float(loss):.0%}", *[f"{v:.5f}" for v in x]] for loss, x in d["dropout_brier"].items()],
    )
    study = read("estimators")
    lines += ["## Matched estimators", "", "Lower raw macro Brier is better. The original combined ranking gives each suite equal weight. Deployment requires improvement over the calibrated skeleton in both suites. Each case uses identical observations across methods.", ""]
    lines += table(["Method", "CAL01", "Synthetic twins", "Combined"], [
        [arm, f"{v:.5f}", f"{study['summary']['twin'][arm]:.5f}", f"{(v+study['summary']['twin'][arm])/2:.5f}"]
        for arm, v in study["summary"]["cal"].items()])
    lines += [f"Selected **{study['selected']}** across {len(study['records'])} cases. See [case records](../results/estimators.json).", ""]
    stress = read("stress")
    lines += ["## Wind and sensor resilience", "", "Mean target Brier and paired change in macro Brier from the matched twin. Positive changes mean higher error. Intervals resample worlds.", ""]
    lines += table(["Input", *stress["targets"], "Change [95% interval]"], [
        [arm,*[f"{v:.5f}" for v in x["mean"]], f"{x['delta']:+.5f} [{x['ci95'][0]:+.5f}, {x['ci95'][1]:+.5f}]"]
        for arm,x in stress["summary"].items()])
    reliability = read("reliability")
    scores = reliability["scores"]
    lines += ["## Held-out calibration", "", f"Temperature fitted on the complete CAL01 out-of-fold set for blind deployment is {read('blackout')['blind_temperature']:.2f}. The table uses nested fits, keeping each evaluation checkpoint out of the tuning loop. Lower is better for Brier and expected calibration error (ECE).", "", "![Reliability curves](../figures/heldout_reliability.png)", ""]
    lines += table(["Target", "Raw Brier", "Calibrated Brier", "Raw ECE", "Calibrated ECE"], [
        [target, *[f"{scores[a][target][metric]:.5f}" for metric in ("brier","ece") for a in ("raw","calibrated")]]
        for target in scores["raw"]])
    control = read("transition_control")
    lines += ["## Grouped transition control", "", f"Training values rounded to {control['training_decimal_places']} decimal places on {len(control['folds'])} scenario-disjoint folds. Validation retains original precision. This isolates serialization effects. The service-backed comparison uses a separate held-out scenario group.", ""]
    lines += table(["Training data", "AUROC", "Average precision", "Brier"], [
        [name, *[f"{row[field]:.8f}" for field in ("auc","ap","brier")]]
        for name,row in control["metrics"].items()])
    rare = read("invent_stress")
    profile = rare["profile"]
    lines += ["## Invent stress profiles", "", f"Adaption generated {profile['rows']} records. Of {profile['unique']} distinct prompts, {profile['uncertainty_mentions']} responses mentioned uncertainty. These are lexical checks. We use only prompt tags to select simulator perturbations, never generated commands or labels.", "",
        "Wind tags map to a rotated forecast, conflict to a biased likelihood and outage to alternating sector loss. The mapped stresses approximate those themes. Text frequencies describe this generated sample only. Unrecognized prompts count as matched conditions. Repeated synthetic worlds are paired across all combinations.", ""]
    profiles = [" + ".join(flag for j,flag in enumerate(rare["flags"]) if i & (1<<j)) or "matched" for i in range(8)]
    lines += table(["Profile", "Prompts", *rare["targets"]], [[name,profile["counts"][i],*[f"{v:.5f}" for v in rare["means"][i]]] for i,name in enumerate(profiles)])
    lines += [f"Weighted mean change {rare['delta']:+.5f} with paired 95% interval [{rare['ci95'][0]:+.5f}, {rare['ci95'][1]:+.5f}]. A positive value indicates degradation under stress, with no claim of accuracy gain from generation. Intervals resample world seeds conditional on the generated mix.", ""]
    return "\n".join(lines)


def update_failures():
    path = ROOT / "docs/RESULTS_AUDIT.md"
    section = "## Where forecasts fail"
    old = path.read_text(encoding="utf8")
    start = old.partition(section)[0].rstrip()
    end = old.partition("<!-- end failures -->")[2].strip()
    data = read("failure_cases")
    rows = data["records"]
    peak = max(rows, key=lambda x:x["macro"])
    lines = [start, "", section, "",
        f"The largest mean Brier error occurred at step {peak['cut']}. The expected area of new spread over the following hour differed from the observed total by {peak['bias_ha'][3]:+.1f} ha. At step {rows[-1]['cut']} the difference was {rows[-1]['bias_ha'][3]:+.1f} ha. A uniform downward adjustment would worsen an existing underestimate. These are held-out CAL01 results after calibration.", "",
        "![Signed forecast errors across checkpoints](../figures/calibration_errors.png)", "",
        f"Each block spans {data['block_side_cells']} cells on each side. The ring marks the block and target with the highest mean squared error in that row. Opposite errors can cancel within a block. Signed area is expected minus observed. See [the case records](../results/failure_cases.json).", ""]
    lines += table(["Step","Mean Brier","Active","Affected","New 30 min","New 60 min","New 60 min bias (ha)","Worst block target"], [
        [r["cut"],f"{r['macro']:.5f}",*[f"{v:.5f}" for v in r["brier"]],f"{r['bias_ha'][3]:+.1f}",r["peak"]["target"]] for r in rows])
    lines += ["<!-- end failures -->",end]
    path.write_text("\n".join(lines).rstrip()+"\n",encoding="utf8")

def wind_report():
    r = read("wind_conventions")
    descriptions = {
        "skeleton": "Flip north/south (current)",
        "standard": "Standard compass from",
        "flip_x": "Flip east/west only",
        "swap_from_to": "Interpret from as to",
        "math_from": "From east, counterclockwise",
        "minus10": "Current with negative offset",
        "plus10": "Current with positive offset",
    }
    def cell(row):
        return f"{row['mean']:.6f} / {row['delta']:+.6f} [{row['ci95'][0]:+.6f}, {row['ci95'][1]:+.6f}]"
    lines = ["# Wind convention decision", "",
        "Retain skeleton-v1. No alternative lowers mean Brier with a paired 95% interval wholly below zero in both suites." if not r["eligible"] else "Passed the statistical gate: " + ", ".join(r["eligible"]),
        "", "## Paired results", "",
        "Entries show mean Brier across all targets, then change from the skeleton and the paired interval. Negative changes favor the alternative. Reproduce with `python scripts/tasks.py conventions` and `python scripts/tasks.py evidence`.", ""]
    lines += table(["Hypothesis", "Sign, multiplier, offset (degrees)", "CAL01", "Synthetic twins"], [
        [descriptions[a], ", ".join(map(str,settings)), cell(r["summary"]["cal"][a]),cell(r["summary"]["twin"][a])]
        for a,settings in r["arms"].items()])
    lines += ["## What changed in the test", "",
        "The grid retains north at the top and east to the right. Multiply the reported angle by the multiplier and add the offset. For this transformed angle, the unit spread vector in row and column order is (sign times cosine, negative sine). Thus the skeleton itself is the vertical reflection of standard meteorological spread. The horizontal flip and the from/to swap are relative to standard. The offsets perturb the skeleton. No terrain or cell IDs move.",
        "", "Unlike the earlier [rollout-only check](RESULTS_AUDIT.md#test-a-physical-forecast-direction), each candidate changes wind interpretation during both reconstruction and forecasting. All candidates reuse the same observations, seeds, duration, scale, sensor model and temperature within each case. Each CAL01 checkpoint is excluded from its own fitted parameters, including the nested calibration procedure. The candidate list is fixed and there is no retuning per arm.",
        "", "Twin fires and synthetic packet values are generated once per seed under the original simulator. The scenario names identify weather and observation schedules. No submitted probability files or blind truth enter selection. The twins therefore test stability under a known generator and favor its convention. CAL01 is only one evolving incident.",
        "", f"Paired percentile intervals use {r['seed_info']['draws']:,} draws. CAL01 resamples {r['seed_info']['block_side']} by {r['seed_info']['block_side']} spatial blocks while retaining each block's full time series. The second suite resamples whole twin worlds. These exploratory intervals do not account for multiple comparisons or refitting.",
        "", "See [per-case scores](../results/wind_conventions.json) and [blind direction limitations](RESULTS_AUDIT.md#wind-and-front-direction). The fitted sign is benchmark-specific. It does not establish a physical mapping error.", ""]
    return "\n".join(lines)
