"""Generate README.md evidence tables from results/*.json and build root STATUS.md.

Rule: ZERO hand-typed metrics. Every reported number in README.md is rendered
programmatically between <!-- BEGIN:EVIDENCE --> and <!-- END:EVIDENCE -->.
"""

from __future__ import annotations

import json
from review import audit_text, registry
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
README_PATH = ROOT / "README.md"
STATUS_PATH = ROOT / "STATUS.md"

BEGIN_MARKER = "<!-- BEGIN:EVIDENCE -->"
END_MARKER = "<!-- END:EVIDENCE -->"


def _load(name: str) -> dict[str, Any] | None:
    p = RESULTS / name
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def _fmt_num(val: Any, nd: int = 1) -> str:
    if val is None:
        return "—"
    try:
        return f"{float(val):.{nd}f}"
    except (TypeError, ValueError):
        return str(val)


def _fmt_p(val: Any) -> str:
    if val is None:
        return "—"
    p = float(val)
    if p < 1e-4:
        return f"{p:.2e}"
    return f"{p:.4f}"


def render_evidence_markdown() -> str:
    from core_evidence import intro
    lines = intro() + ["<details>", "<summary>Earlier development experiments and Adaption ablations</summary>", "",
                       "The following results use the old procedural world or supplementary datasets. They are excluded from the organizer benchmarks above.", ""]
    comp = _load("comparison.json")
    if comp:
        prov = comp.get("data_provenance", "unknown")
        world_src = comp.get("world_source", "unknown")
        n_seeds = comp.get("seed_info", {}).get("n_seeds", "?")
        seed_list = comp["seed_info"]["seeds"]
        shift = comp["scenarios"]["wind_shift"]["policies"]
        spot = comp["scenarios"]["second_spot_fire"]["policies"]["optimised_rh"]
        lines.extend([
            f"During the wind shift, forecast dispatch affected **{shift['optimised_rh']['burned_area_ha']['mean']:.1f} ha** "
            f"on average versus **{shift['B1_greedy_nearest']['burned_area_ha']['mean']:.1f} ha** for nearest-fire dispatch. "
            f"With a second ignition, **{spot['censored_fraction']:.0%}** of planner runs were still burning at the cutoff.",
            "",
            f"**Development comparison** · {n_seeds} paired seeds per scenario ({seed_list[0]}–{seed_list[-1]}). "
            "Each policy faced the same starting conditions and spread draws. Fleet and spread parameters remain assumptions.",
            "",
            "| Scenario | Mean area (ha) | vs nearest (ha) [95% CI] | vs static risk (ha) [95% CI] | Planner still burning at cutoff |",
            "|---|---:|---:|---:|---:|",
        ])
        for sc, d in comp["scenarios"].items():
            m = d["policies"]["optimised_rh"]
            cells = []
            for key in ("optimised_vs_B1", "optimised_vs_B2"):
                pair = d["paired_tests"][key]["burned_area_ha"]
                lo, hi = pair["ci95_diff"]
                cells.append(f"{pair['mean_diff']:+.1f} [{lo:+.1f}, {hi:+.1f}]")
            lines.append(f"| {sc} | {m['burned_area_ha']['mean']:.1f} | {cells[0]} | {cells[1]} | {m['censored_fraction']:.1%} |")
        lines.extend(["", "Negative area differences favor forecast dispatch. These are paired bootstrap intervals conditional on the development scenarios. "
                      "The spot fire remains uncontained at the cutoff. Heat and secondary ignition increase travel relative to both active baselines. "
                      "The planner costs more compute per decision. See [fairness](docs/FAIRNESS.md).", "",
                      "![Paired area results](figures/comparison_burned_area.png)", "",
            f"### Planner vs Baselines (`data_provenance: \"{prov}\"`, `{world_src}`, `n={n_seeds}` paired CRN seeds)",
            "",
            "| Scenario | B0 Burned (ha) | B1 Burned (ha) | B2 Burned (ha) | RH Burned (ha) | p (RH vs B1) | B1 Assets Prot. | RH Assets Prot. | p (Assets) | RH Contain (min) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ])
        for sc, d in comp.get("scenarios", {}).items():
            pols = d["policies"]
            pt = d["paired_tests"]["optimised_vs_B1"]
            lines.append(
                f"| `{sc}` "
                f"| {_fmt_num(pols['B0_no_intervention']['burned_area_ha']['mean'])} "
                f"| {_fmt_num(pols['B1_greedy_nearest']['burned_area_ha']['mean'])} "
                f"| {_fmt_num(pols['B2_static_risk']['burned_area_ha']['mean'])} "
                f"| {_fmt_num(pols['optimised_rh']['burned_area_ha']['mean'])} "
                f"| {_fmt_p(pt['burned_area_ha']['p_value'])} "
                f"| {_fmt_num(pols['B1_greedy_nearest']['assets_protected_ratio']['mean'], 3)} "
                f"| {_fmt_num(pols['optimised_rh']['assets_protected_ratio']['mean'], 3)} "
                f"| {_fmt_p(pt['assets_protected_ratio']['p_value'])} "
                f"| {_fmt_num(pols['optimised_rh']['containment_time_min']['mean'])} |"
            )
        lines.append("")

        lines += [
            "### Operational tradeoffs",
            "",
            "Runs still burning at the cutoff contribute the full horizon to mean time. Tail area averages the largest 10% of affected areas, rounding the number of runs up. Water is measured in simulated charges.",
            "",
            "| Scenario | Dispatch | Mean ha | Worst decile ha | Mean min | Censored | Water | Break cells | Resource index | Travel km | Assets saved | Decision ms mean / p95 |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for sc, d in comp["scenarios"].items():
            for policy, m in d["policies"].items():
                lines.append(
                    f"| {sc} | {policy} | {m['burned_area_ha']['mean']:.1f} | {m['worst_decile_mean_ha']:.1f} | {m['containment_time_min']['mean']:.1f} "
                    f"| {m['censored_fraction']:.1%} | {m['water_used']['mean']:.1f} | {m['firebreak_cells']['mean']:.1f} "
                    f"| {m['resource_use']['mean']:.1f} | {m['travel_m']['mean']/1000:.2f} | {m['assets_protected_ratio']['mean']:.1%} "
                    f"| {m['decision_ms']['mean']:.2f} / {m['decision_ms']['p95']:.2f} |"
                )
        lines.append("")

    abl = _load("ablations.json")
    if abl:
        n_ab = abl.get("seed_info", {}).get("n_seeds", "?")
        lines.extend([
            f"### Planner Ablations (`data_provenance: \"{abl.get('data_provenance', '?')}\"`, `n={n_ab}` paired seeds, burned area ha)",
            "",
            "| Scenario | `full` | `no_delay_discount` | `no_ensemble` | `no_wind_uncertainty` | `greedy_assignment` | `direct_attack_only` |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ])
        for sc, d in abl.get("scenarios", {}).items():
            vs = d["variants"].copy()
            if "no_wind_forecast" in vs:
                vs["no_wind_uncertainty"] = vs["no_wind_forecast"]
            lines.append(
                f"| `{sc}` "
                f"| {_fmt_num(vs['full']['burned_area_ha']['mean'])} "
                f"| {_fmt_num(vs['no_delay_discount']['burned_area_ha']['mean'])} "
                f"| {_fmt_num(vs['no_ensemble']['burned_area_ha']['mean'])} "
                f"| {_fmt_num(vs['no_wind_uncertainty']['burned_area_ha']['mean'])} "
                f"| {_fmt_num(vs['greedy_assignment']['burned_area_ha']['mean'])} "
                f"| {_fmt_num(vs['direct_attack_only']['burned_area_ha']['mean'])} |"
            )
        lines.append("")

    sens = _load("sensitivity.json")
    if sens:
        lines.extend([
            f"### Resource Sensitivity (`{sens.get('scenario', '?')}`, `n={sens.get('seed_info', {}).get('n_seeds', '?')}`, runtime `{sens.get('runtime_seconds', '?')}s`)",
            "",
            "Each value changes one factor. Negative differences favor forecast dispatch. Crossings are limited to sampled values. The water-strength sweep includes wetting. Mechanical firebreaks remain available.",
            "",
            "| Factor | Value | B1 ha | B2 ha | Planner ha | Difference vs best ha |",
            "|---|---:|---:|---:|---:|---:|",
        ])
        crossings = []
        for factor, rows in sens["sweeps"].items():
            for row in rows:
                lines.append(f"| {factor} | {row['value']} | {row['B1_greedy_nearest']['burned_area_ha']['mean']:.1f} "
                             f"| {row['B2_static_risk']['burned_area_ha']['mean']:.1f} "
                             f"| {row['optimised_rh']['burned_area_ha']['mean']:.1f} | {row['rh_minus_best_ha']:+.1f} |")
            losses = [str(r["value"]) for r in rows if r["rh_minus_best_ha"] >= 0]
            crossings.append(f"- {factor} ties or losses at " + (", ".join(losses) or "no tested value"))
        lines.extend(["", *crossings, ""])

    obs = _load("observations.json")
    if obs:
        lines.extend(["### Independent satellite transfer test", "",
            f"On {obs['patches']} Next Day Wildfire Spread test patches, {obs['new_detections']:,} of {obs['eligible_cells']:,} "
            f"known, previously inactive pixels had next-day detections. Average precision was {obs['average_precision']:.4f} "
            f"versus {obs['neighbor_average_precision']:.4f} for a neighborhood rule. Brier was {obs['brier']:.7f} "
            f"versus {obs['persistence_brier']:.7f} for persistence. Ranking improved but probability error worsened.",
            "", "This coarse terrain-only experiment uses assumed weather and fuels. Cumulative ignition and daily satellite detections differ.", ""])

    ml = _load("ml_metrics.json")
    if ml:
        lines.extend([
            f"### Ignition Risk Model (`data_provenance: \"{ml.get('data_provenance', '?')}\"`, frozen region-month val `n={ml.get('dataset', {}).get('val_rows', '?')}`)",
            "",
            "| Feature Set | Model | Val ROC-AUC [95% CI] | Val PR-AUC | Val Brier [95% CI] |",
            "|---|---|---:|---:|---:|",
        ])
        for fset, models in ml.get("experiments", {}).items():
            for mname, mdata in models.items():
                hv = mdata["frozen_val_holdout"]
                lines.append(
                    f"| `{fset}` | `{mname}` "
                    f"| {_fmt_num(hv['roc_auc'], 4)} {hv['roc_auc_ci95']} "
                    f"| {_fmt_num(hv['pr_auc'], 4)} "
                    f"| {_fmt_num(hv['brier'], 4)} {hv['brier_ci95']} |"
                )
        lines.append("")

    prop = _load("ml_propagation.json")
    if prop:
        lines.extend([
            f"### Ensemble Burn-Probability Validation (`data_provenance: \"{prop.get('data_provenance', '?')}\"`, simulated truth caveat)",
            "",
            "| Horizon | Steps | IoU (mean) | F1 (mean) | Brier (mean) |",
            "|---|---:|---:|---:|---:|",
        ])
        for h_lbl, d in prop.get("summary_by_horizon", {}).items():
            lines.append(
                f"| `{h_lbl}` | {d['steps']} "
                f"| {_fmt_num(d['iou_mean'], 4)} "
                f"| {_fmt_num(d['f1_mean'], 4)} "
                f"| {_fmt_num(d['brier_mean'], 4)} |"
            )
        lines.append("")

    smoke = _load("adaption_smoke.json")
    use_a = _load("adaption_ignition.json")
    copilot = _load("adaption_copilot.json")
    lines.extend([
        "### Adaption AI Evidence Summary",
        "",
        "| Use Case | Status | ID / Artifact | Measured Result |",
        "|---|---|---|---|",
    ])
    if smoke:
        ev = smoke.get("run", {}).get("evaluation_response", {})
        q = ev.get("quality", {})
        rid = smoke.get("run", {}).get("adapt_response", {}).get("dataset_id", "—")
        lines.append(
            f"| Smoke test (B-1) | `{ev.get('status', 'unknown')}` | `{rid}` "
            f"| score {_fmt_num(q.get('score_before'), 1)} -> {_fmt_num(q.get('score_after'), 1)} "
            f"(+{_fmt_num(q.get('improvement_percent'), 1)}%, grade {q.get('grade_before', '?')}->{q.get('grade_after', '?')}) |"
        )
    if use_a:
        ar = use_a.get("adaption_run", {})
        st = ar.get("status_response", {}).get("status", "unknown")
        quality = ar["evaluation_response"]["quality"]
        lines.append(
            f"| Use A: Ignition (B-4) | `{st}` | `{ar.get('output_dataset_id', '—')}` "
            f"| est. {_fmt_num(ar.get('estimated_credits'), 1)} credits. Text quality {quality['score_before']} to {quality['score_after']} |"
        )
    if copilot:
        ob = copilot.get("template_sanity_check", {}).get("template_fallback", {})
        lf = copilot.get("live_finetune", {})
        lines.append(
            f"| Use B: Copilot (B-6) | `offline ready / fine-tuning {lf.get('status', 'pending')}` "
            f"| `results/adaption_copilot.json` "
            f"| template consistency only, agreement {_fmt_num(ob.get('action_agreement'), 2)}, "
            f"validity {_fmt_num(ob.get('constraint_validity'), 2)}, "
            f"grounding {_fmt_num(ob.get('grounding_score'), 2)} |"
        )
    lines.append("")

    if copilot and "topic_retrieval" in copilot:
        tr = copilot["topic_retrieval"]
        lines += [
            f"Offline simulation topic retrieval on {len(tr['cases'])} author-written queries scored "
            f"{tr['original']['accuracy']:.1%} with original prompts and {tr['augmented']['accuracy']:.1%} "
            f"after adding Adaption rewrites. Synthetic invent job status is "
            f"`{copilot.get('live_invent_run', {}).get('status', 'unknown')}`.",
            "",
        ]
    for model, scores in (use_a.get("raw_vs_adapted_eval") or {}).get("models", {}).items():
        lines.append(f"- {model} adapted minus raw on frozen validation = `{scores['delta_adapted_minus_raw']}`. "
                     f"Paired 95% intervals = `{scores['paired_delta_ci95']}`. "
                     f"Maximum change vs serialization control = {scores['max_abs_prediction_change_vs_serialized']:.6g}.")
    lines.append("")
    clf = copilot["local_action_classifier"]
    lines += ["### Held-out Copilot diagnostic", "",
              f"An offline random forest learned action types from {clf['training_actions']} wind-shift orders. "
              f"On {clf['validation_actions']} second-ignition orders it achieved {clf['forest']['action_type_accuracy']:.1%} accuracy "
              f"versus {clf['always_hold']['action_type_accuracy']:.1%} for always holding. "
              f"Macro F1 was {clf['forest']['macro_f1']:.3f}. Classes absent from training were {clf['unseen_classes']}. "
              "This diagnostic does not select coordinates, control dispatch or generate explanations. No LLM was fine-tuned.", ""]
    extra = copilot["local_augmentation"]
    lines += ["**Local augmentation experiment** · The Adaption Invent request failed. It supplied no training examples. "
              "The simulator produced separate wind-shift runs at normal and reduced capacity, matched by seed and decision count. "
              "All variants use the same unmodified secondary-ignition holdout. These are exploratory results.", "",
              "| Training set | Actions | Accuracy | Available-unit accuracy | Macro F1 | Unseen classes |",
              "|---|---:|---:|---:|---:|---|"]
    for condition, group in [("Original", clf), ("Extra ordinary runs", extra["normal"]),
                             (f"Extra runs at {extra['capacity_multiplier']:.0%} capacity", extra["limited"])]:
        metrics = group["forest"]
        lines.append(f"| {condition} | {group['training_actions']} | {metrics['action_type_accuracy']:.1%} | "
                     f"{metrics['available_accuracy']:.1%} | {metrics['macro_f1']:.4f} | "
                     f"{', '.join(group['unseen_classes']) or 'None'} |")
    lines.extend(["", "Reduced capacity broadened action coverage. Neither augmentation improved on the original accuracy.", ""])
    physics = _load("physics.json")
    lines += ["### Wind-shape diagnostic", "",
              "The shape test uses a uniform fuel bed. Footprints are much rounder than the modified Anderson reference. "
              "This is a failed shape check. See [research notes](docs/RESEARCH_NOTES.md).", "",
              "| Wind m/s | Modified reference L/W | Simulated mean span ratio | Mean head advance m/min |",
              "|---:|---:|---:|---:|"]
    for r in physics["rows"]:
        lines.append(f"| {r['wind_ms']} | {r['reference_lb']:.3f} | {r['mean_axis_ratio']:.3f} | {r['head_m_min']:.2f} |")
    lines.append("")
    rate = physics["rate_check"]
    lines.extend([f"The grid permits at most {rate['axis_ceiling_m_min']:.1f} m/min along a cardinal axis. "
                  f"Anderson's illustrative short-grass case at {rate['wind_mph']} mph and {rate['moisture_pct']}% moisture "
                  f"reaches {rate['reference_m_min']:.1f} m/min. The engine cannot represent that regime. "
                  "This illustrates a resolution limit. Fuel conditions differ between cases.", ""])
    dqr = _load("dev_data_quality_report.json")
    if dqr:
        cr = dqr.get("chaos_cleaning_report", {})
        lines.extend([
            "### Data Quality & Chaos-Cleaning Report",
            "",
            f"- Source report: `results/dev_data_quality_report.json` (`data_provenance: \"{dqr.get('data_provenance', '?')}\"`)",
            f"- Fault injection converted {cr['clean_rows']} source rows to {cr['messy_rows']}. Cleaning returned {cr['cleaned_rows']}. "
            "Row count recovery alone does not guarantee value recovery.",
            f"- Mock swap repairs = `{_load('swap_rehearsal.json')['repairs']}`. [Rehearsal instructions](docs/CORE_DATA_SWAP.md).",
            "",
        ])

    lines.append("</details>")
    return "\n".join(lines).rstrip() + "\n"


def update_readme() -> None:
    if not README_PATH.exists():
        raise FileNotFoundError(f"{README_PATH} does not exist")
    text = README_PATH.read_text(encoding="utf-8")
    if BEGIN_MARKER not in text or END_MARKER not in text:
        raise ValueError(f"{README_PATH} must contain {BEGIN_MARKER} and {END_MARKER}")
    block = f"{BEGIN_MARKER}\n{render_evidence_markdown()}{END_MARKER}"
    pattern = re.compile(re.escape(BEGIN_MARKER) + r".*?" + re.escape(END_MARKER), re.DOTALL)
    new_text = pattern.sub(block, text, count=1)
    README_PATH.write_text(new_text, encoding="utf-8")
    print(f"[build_evidence] injected evidence tables into {README_PATH}")


def build_root_status() -> None:
    status_a = ROOT / "status" / "A.md"
    status_b = ROOT / "status" / "B.md"
    parts = [
        "# FIRELINE — Consolidated Handoff Status (`STATUS.md`)",
        "",
        "> Auto-generated by `python scripts/build_evidence.py` from `status/A.md` and `status/B.md`.",
        "",
        "---",
        "",
        status_a.read_text(encoding="utf-8").strip() if status_a.exists() else "_`status/A.md` missing._",
        "",
        "---",
        "",
        status_b.read_text(encoding="utf-8").strip() if status_b.exists() else "_`status/B.md` missing._",
        "",
    ]
    STATUS_PATH.write_text("\n".join(parts), encoding="utf-8")
    print(f"[build_evidence] rebuilt {STATUS_PATH}")


def main() -> int:
    from core_evidence import details, update_failures, transition_result, wind_report
    (ROOT / "docs/WIND_CONVENTION.md").write_text(wind_report(),encoding="utf8")
    (ROOT / "docs/ADAPTION_INTEGRATION.md").write_text(
        "# Adaption AI | Grouped transition holdout\n\n" + "\n".join(transition_result("../")), encoding="utf8")
    update_failures()
    from release_tables import update
    update()
    (ROOT / "docs/CORE_EVIDENCE.md").write_text(details(),encoding="utf8")
    update_readme()
    build_root_status()
    (ROOT / "submission_manifest.json").write_text(json.dumps(registry(), indent=2) + "\n", encoding="utf8")
    (ROOT / "docs/SELF_AUDIT.md").write_text(audit_text(), encoding="utf8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
