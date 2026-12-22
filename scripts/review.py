"""Evidence registry and a transparent, subjective rubric for the checkpoint."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = {
    "Both-suite wind convention gate": ("conventions", "wind_conventions.json"),
    "Standard and reflected forecast wind ablation": ("studies", "wind_test.json"),
    "Adaption Invent profiles replayed on paired simulator worlds": ("studies", "invent_stress.json"),
    "Paired CAL01 improvement, fold trace and blind wind diagnostics": ("studies", "release_audit.json"),
    "Paired wind and sensor perturbations": ("studies", "stress.json"),
    "Nested calibration and target reliability": ("studies", "reliability.json"),
    "Training precision on grouped organizer transitions": ("studies", "transition_control.json"),
    "Held-out checkpoint residuals and peak errors": ("studies", "failure_cases.json"),
    "Matched CAL01 and synthetic estimator comparison": ("studies", "estimators.json"),
    "Blind cell probabilities, CAL01 scores, model and sensor diagnostics": ("forecast", "blackout.json"),
    "Counterfactual arrival replay and no-packet control": ("causality", "causality.json"),
    "Full-state and partial dispatch, regret, twin dropout and fleet traces": ("dispatch", "core_comparison.json"),
    "Grouped transition probabilities and CAL01 simulation": ("kernel", "kernel.json"),
    "Paired area, containment, assets, resources, timing and travel": ("dev-evaluate", "comparison.json"),
    "Marginal value of dispatch components": ("dev-evaluate", "ablations.json"),
    "Resource envelope and break-even samples": ("dev-evaluate", "sensitivity.json"),
    "Pilot selection before the water correction": ("pilot", "pilot.json"),
    "Shape and spread limits": ("physics", "physics.json"),
    "Daily detection transfer": ("observations", "observations.json"),
    "Fire-day discrimination and Brier intervals": ("dev-train", "ml_metrics.json"),
    "Simulated footprint scores": ("dev-train", "ml_propagation.json"),
    "Data repairs": ("data", "data_quality_report.json"),
    "Historical development cleaning": ("dev-data", "dev_data_quality_report.json"),
    "Mock layout conversion and intervention smoke run": ("rehearse", "swap_rehearsal.json"),
    "Cached service grades and rewritten prompts": ("copilot", "adaption_smoke.json"),
    "Frozen validation and paired rewrite effects": ("adapted", "adaption_ignition.json"),
    "Template checks, imitation, matched simulator augmentation, topic retrieval and generation status": ("copilot", "adaption_copilot.json"),
}


def read(name):
    return json.loads((ROOT / "results" / name).read_text(encoding="utf8"))


def registry():
    entries = [dict(claim="Scenario-held-out Adaption rewrite with paired confidence intervals",
                    command="python scripts/tasks.py edge-adaption", evidence="results/edge_adaption.json",
                    scope="Refitting requires private training export. Public verification checks the aggregate report.")]
    if (ROOT / "results/panel_review.json").exists():
        entries.append({"claim":"Matched dispatch challenge and score review", "command":"python scripts/tasks.py review", "evidence":"results/panel_review.json"})
    for claim, (target, file) in REGISTRY.items():
        item = {"claim": claim, "evidence": "results/" + file, "command": "python scripts/tasks.py " + target}
        if file == "pilot.json":
            item["revision"] = "checkpoint-before-moisture"
        if file.startswith("adaption_"):
            item["scope"] = "Recompute local analysis from cached exports. Service grades and run state are historical."
        if file == "adaption_smoke.json":
            item["command"] = "python scripts/tasks.py verify"
            item["scope"] = "Verify cached API evidence only. Live regeneration requires a new quote."
        entries.append(item)
    for claim, path, task in [
        ("Forecast demonstration","figures/forecast_loop.gif","demo"),
        ("Held-out reliability","figures/heldout_reliability.png","studies"),
        ("Failure maps","figures/calibration_errors.png","studies"),
        ("Detailed core metrics and uncertainty", "docs/CORE_EVIDENCE.md", "evidence"),
        ("Organizer scenario viewer","figures/blackout.html","dashboard"),
        ("Source coverage and trust","figures/blackout_trust.png","forecast"),
        ("CAL01 state and forecast maps","figures/blackout_maps.png","forecast"),
        ("Probability reliability","figures/blackout_calibration.png","forecast"),
        ("Synthetic dropout curves","figures/core_dispatch.png","dispatch"),
        *[(f"Blind export {s}",f"outputs/blind_predictions_{s}.csv","forecast") for s in ("BLIND01","BLIND02","all")],
        ("Offline interactive incident comparison", "figures/replay.html", "replay"),
        ("Decision trace", "results/decision_logs/second_spot_fire_2000.jsonl", "dev-evaluate"),
        ("Fairness and constraints", "tests/test_agents_fairness.py", "test"),
        ("Numerical invariants and water dose", "tests/test_sim_properties.py", "test"),
        ("Comparison plot", "figures/comparison_burned_area.png", "dev-evaluate"),
        ("Application and core provenance gate", "scripts/verify_submission.py", "verify"),
        ("Reviewer estimates", "docs/SELF_AUDIT.md", "evidence"),
    ]:
        entries.append(dict(claim=claim, evidence=path, command="python scripts/tasks.py " + task))
    return {"schema_version": "1.0", "claims": entries}


def audit_rows():
    scenarios = read("comparison.json")["scenarios"]
    rh = {sc: d["policies"]["optimised_rh"] for sc, d in scenarios.items()}
    fire = rh["second_spot_fire"]
    obs = read("observations.json")
    q = read("adaption_ignition.json")
    cp = read("adaption_copilot.json")
    clf = cp["local_action_classifier"]
    wind = rh["wind_shift"]
    physics = read("physics.json")["rows"][-1]
    # Author scores for the pre-overnight tag and this checkpoint, not computed contest grades.
    return [
        ("Data integration", 6, 7, "swap_rehearsal.json", f"{read('swap_rehearsal.json')['n_weather']} weather steps", "Organizer files missing"),
        ("Predictive validation", 5, 7, "observations.json", f"AP {obs['average_precision']:.4f}, Brier {obs['brier']:.7f}", "Probability error exceeds persistence"),
        ("Simulation consistency", 6, 6, "physics.json", f"Axis ratio {physics['mean_axis_ratio']:.2f} vs {physics['reference_lb']:.2f}", "Wind elongation too weak"),
        ("Multi-unit coordination", 6, 8, "comparison.json", f"Shift decision p95 {wind['decision_ms']['p95']:.1f} ms", "No route network"),
        ("Burned area and containment", 6, 6, "comparison.json", f"Spot {fire['burned_area_ha']['mean']:.1f} ha, {fire['censored_fraction']:.1%} censored", "Failure to contain secondary starts"),
        ("Resources and travel", 6, 7, "comparison.json", f"Spot travel {fire['travel_m']['mean']/1000:.1f} km", "Longer trips under stress"),
        ("Adaptation to weather", 5, 7, "comparison.json", f"Shift area {wind['burned_area_ha']['mean']:.1f} ha", "Persistence misses sudden changes"),
        ("Functional implementation", 7, 8, "sensitivity.json", f"{len(read('sensitivity.json')['sweeps'])} resource axes", "Replay choices precomputed"),
        ("Adaption data optimization", 4, 7, "adaption_ignition.json", f"{q['parse_stats']['total_adapted_rows']} rows parsed", "No improvement over serialization"),
        ("Synthetic generation", 3, 4, "adaption_copilot.json", f"Invent {cp['live_invent_run']['status']}, local trials added {cp['local_augmentation']['normal']['training_actions'] - clf['training_actions']} actions per arm", "No Invent output or gain over original accuracy"),
        ("Training and fine-tuning", 2, 4, "adaption_copilot.json", f"{clf['training_actions']} local training actions", "No authorized AutoScientist quote"),
        ("Model testing", 5, 7, "adaption_ignition.json", f"{q['raw_vs_adapted_eval']['val_rows']} held-out development rows", "Small correlated sample"),
        ("Custom model development", 6, 7, "adaption_copilot.json", f"Action macro F1 {clf['forest']['macro_f1']:.3f}", "Action type only, no target selection"),
    ]


def audit_text():
    lines = ["# Submission review", "",
             "The organizer release is integrated. Inspect the [rubric traceability table](../README.md#rubric-traceability), [measurements](CORE_EVIDENCE.md), [checks](../results/causality.json) and [methods](RESULTS_AUDIT.md).",
             "", "Remaining limits include correlated CAL01 checkpoints, no blind labels, high partial-observation censoring and an assumed portal file layout. No ranking or field-readiness claim is made.",
             "", "## Historical development checkpoint", "",
             "These subjective estimates compare checkpoint-pre-overnight with checkpoint-pre-blackout. They predate the organizer data and are not contest scores.",
             "", "| Criterion | Before | After | Evidence under results/ | Reproduce with python scripts/tasks.py | Finding | Biggest gap then |",
             "|---|---:|---:|---|---|---|---|"]
    commands = {file: task for task, file in REGISTRY.values()}
    for criterion, start, end, file, metric, gap in audit_rows():
        lines.append(f"| {criterion} | {start} | {end} | [{file}](../results/{file}) | {commands[file]} | {metric} | {gap} |")
    lines.extend(["", "## Three weakest starting areas", "",
        "- Training gained an offline action classifier evaluated on a whole unseen scenario. It is a small diagnostic. No LLM was trained.",
        "- The service failed. Credit here reflects a separate local experiment that matched training examples by seed and length. Neither variant beat original accuracy.",
        "- Optimization gained label recovery, source-order alignment, a numeric serialization control and paired bootstrap intervals. The control explains the apparent change.",
        "", "See [fairness](FAIRNESS.md), [observation scope](OBSERVATIONS.md) and [human decisions](NEEDS_FROM_HUMAN.md).", ""])
    if (ROOT / "results/panel_review.json").exists():
        from panel_scores import assessment
        lines[6:6] = assessment(read("panel_review.json"))
    return "\n".join(lines)
