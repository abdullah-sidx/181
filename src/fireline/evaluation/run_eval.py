"""Paired evaluation harness, ablations, sensitivity study, and comparison plots.

Invoked via: python scripts/tasks.py evaluate
Outputs:
- results/comparison.json
- results/ablations.json
- results/sensitivity.json
- results/decision_logs/<scenario>_<seed>.jsonl
- figures/comparison_burned_area.png
- figures/comparison_assets_protected.png
- figures/comparison_ablations.png
- figures/comparison_sensitivity.png
"""

from __future__ import annotations

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
import json
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

from fireline.agents.policies import GreedyNearestPolicy, NoInterventionPolicy, StaticRiskPolicy
from fireline.agents.runner import EpisodeResult, run_episode, write_decision_log
from fireline.agents.units import UnitState, instantiate_fleet
from fireline.contracts import WeatherSeries, World, build_results_metadata, load_world
from fireline.evaluation.stats import paired_wilcoxon, summarize_metric
from fireline.planner.policy import RecedingHorizonPolicy
from fireline.sim.engine import prepare_landscape
from fireline.sim.rothermel import load_sim_config

ROOT = Path(__file__).resolve().parents[3]
SCENARIOS_PATH = ROOT / "configs" / "scenarios.yaml"
SIM_CONFIG_PATH = ROOT / "configs" / "sim.yaml"
UNITS_CONFIG_PATH = ROOT / "configs" / "units.yaml"
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"
DECISION_LOG_DIR = RESULTS_DIR / "decision_logs"


def load_base_world() -> tuple[World, str]:
    """Prefer Lane B's data/processed/world_dev.npz if available, else synthetic fixture."""
    dev_npz = ROOT / "data" / "processed" / "world_dev.npz"
    if dev_npz.exists():
        world, _w = load_world(dev_npz)
        return world, "data/processed/world_dev.npz"
    from tests.fixtures.synthetic_world import make_synthetic_world

    return make_synthetic_world(), "tests/fixtures/synthetic_world.py"


def _frac_to_rc(frac: list[float] | tuple[float, float], shape: tuple[int, int]) -> tuple[int, int]:
    h, w = shape
    r = max(0, min(h - 1, int(round(float(frac[0]) * (h - 1)))))
    c = max(0, min(w - 1, int(round(float(frac[1]) * (w - 1)))))
    return (r, c)


def build_scenario_inputs(
    base_world: World,
    sc_cfg: dict[str, Any],
    n_steps: int,
) -> tuple[World, WeatherSeries, list[tuple[int, int]], dict[int, list[tuple[int, int]]]]:
    """Construct scenario-specific world copy (moisture offset), weather, and ignitions."""
    from tests.fixtures.synthetic_world import make_weather_series

    moff = float(sc_cfg.get("moisture_offset", 0.0))
    sc_world = replace(
        base_world,
        moisture=np.clip(base_world.moisture + np.float32(moff), 0.02, 0.98).astype(np.float32),
    )
    # Ensure initial ignitions lie on flammable cells
    h, w = sc_world.shape
    ignitions: list[tuple[int, int]] = []
    for frac in sc_cfg.get("ignitions_frac", [[0.5, 0.3]]):
        r, c = _frac_to_rc(frac, sc_world.shape)
        r, c = _nearest_flammable(sc_world, r, c)
        ignitions.append((r, c))

    spot_map: dict[int, list[tuple[int, int]]] = {}
    for sp in sc_cfg.get("spot_ignitions", []):
        st = int(sp["step"])
        sr, sc = _frac_to_rc(sp["frac"], sc_world.shape)
        sr, sc = _nearest_flammable(sc_world, sr, sc)
        spot_map.setdefault(st, []).append((sr, sc))

    weather = make_weather_series(
        n_steps=n_steps,
        wind_speed_ms=float(sc_cfg["wind_speed_ms"]),
        wind_dir_deg=float(sc_cfg["wind_dir_deg"]),
        temp_c=float(sc_cfg["temp_c"]),
        rel_humidity=float(sc_cfg["rel_humidity"]),
        wind_shift=bool(sc_cfg.get("wind_shift", False)),
        shift_step=int(sc_cfg.get("shift_step", 24)),
        shift_dir_deg=float(sc_cfg.get("shift_dir_deg", sc_cfg["wind_dir_deg"])),
        shift_speed_ms=float(sc_cfg["shift_speed_ms"]) if "shift_speed_ms" in sc_cfg else None,
    )
    return sc_world, weather, ignitions, spot_map


def _nearest_flammable(world: World, r0: int, c0: int) -> tuple[int, int]:
    if bool(world.flammable[r0, c0]):
        return (r0, c0)
    flam_rc = np.argwhere(world.flammable)
    if len(flam_rc) == 0:
        return (r0, c0)
    dists = np.hypot(flam_rc[:, 0] - r0, flam_rc[:, 1] - c0)
    idx = int(np.argmin(dists))
    return (int(flam_rc[idx, 0]), int(flam_rc[idx, 1]))


def _scale_fleet(
    base_fleet: list[UnitState],
    *,
    speed_mult: float = 1.0,
    capacity_mult: float = 1.0,
) -> list[UnitState]:
    scaled: list[UnitState] = []
    for u in base_fleet:
        new_spec = replace(
            u.spec,
            speed_cells_per_step=max(0.5, float(u.spec.speed_cells_per_step) * speed_mult),
            water_capacity=max(1.0, float(u.spec.water_capacity) * capacity_mult),
        )
        scaled.append(
            UnitState(
                unit_id=u.unit_id,
                spec=new_spec,
                rc=u.rc,
                water_left=float(new_spec.water_capacity),
            )
        )
    return scaled


def _collect_policy_summary(episodes: list[EpisodeResult]) -> dict[str, Any]:
    return {
        "n_seeds": len(episodes),
        "worst_decile_mean_ha": float(np.mean(sorted(
            (e.burned_area_ha for e in episodes), reverse=True
        )[:int(np.ceil(len(episodes) / 10))])),
        "water_used": summarize_metric([e.water_used for e in episodes]),
        "firebreak_cells": summarize_metric([e.firebreak_cells for e in episodes]),
        "burned_area_ha": summarize_metric([e.burned_area_ha for e in episodes]),
        "assets_protected_ratio": summarize_metric([e.assets_protected_ratio for e in episodes]),
        "containment_time_min": summarize_metric([e.containment_time_min for e in episodes]),
        "censored_fraction": round(float(np.mean([1.0 if e.censored else 0.0 for e in episodes])), 4),
        "resource_use": summarize_metric([e.resource_use for e in episodes]),
        "travel_m": summarize_metric([e.travel_m for e in episodes]),
    }


def _plot_comparison_burned(comparison: dict[str, Any], out_path: Path) -> None:
    scenarios = list(comparison["scenarios"].keys())
    policies = ["B0_no_intervention", "B1_greedy_nearest", "B2_static_risk", "optimised_rh"]
    labels = ["B0 (No Action)", "B1 (Greedy Nearest)", "B2 (Static Risk)", "Optimised (RH)"]
    colors = ["#7f8c8d", "#e67e22", "#168076", "#1f77b4"]

    x = np.arange(len(scenarios))
    width = 0.21
    fig, ax = plt.subplots(figsize=(10.5, 4.8), constrained_layout=True)

    for i, (pol, lbl, col) in enumerate(zip(policies, labels, colors)):
        means = [comparison["scenarios"][sc]["policies"][pol]["burned_area_ha"]["mean"] for sc in scenarios]
        lo = [means[j] - comparison["scenarios"][sc]["policies"][pol]["burned_area_ha"]["ci_low"] for j, sc in enumerate(scenarios)]
        hi = [comparison["scenarios"][sc]["policies"][pol]["burned_area_ha"]["ci_high"] - means[j] for j, sc in enumerate(scenarios)]
        ax.bar(x + (i - 1.5) * width, means, width, yerr=[lo, hi], capsize=3, label=lbl, color=col, alpha=0.92)

    ax.set_xticks(x)
    ax.set_xticklabels([s.replace("_", "\n") for s in scenarios])
    ax.set_ylabel("Burned Area (ha) [lower is better]")
    ax.set_title(
        f"Burned Area by Scenario & Policy (n={comparison['seed_info']['n_seeds']} paired seeds, 95% bootstrap CI)\n"
        f"provenance: {comparison['data_provenance']} | world: {comparison['world_source']}"
    )
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def _plot_comparison_assets(comparison: dict[str, Any], out_path: Path) -> None:
    scenarios = list(comparison["scenarios"].keys())
    policies = ["B0_no_intervention", "B1_greedy_nearest", "B2_static_risk", "optimised_rh"]
    labels = ["B0 (No Action)", "B1 (Greedy Nearest)", "B2 (Static Risk)", "Optimised (RH)"]
    colors = ["#7f8c8d", "#e67e22", "#168076", "#1f77b4"]
    x = np.arange(len(scenarios))
    width = 0.21

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6), constrained_layout=True)

    # Panel 1: Assets protected ratio
    ax = axes[0]
    for i, (pol, lbl, col) in enumerate(zip(policies, labels, colors)):
        means = [comparison["scenarios"][sc]["policies"][pol]["assets_protected_ratio"]["mean"] for sc in scenarios]
        lo = [means[j] - comparison["scenarios"][sc]["policies"][pol]["assets_protected_ratio"]["ci_low"] for j, sc in enumerate(scenarios)]
        hi = [comparison["scenarios"][sc]["policies"][pol]["assets_protected_ratio"]["ci_high"] - means[j] for j, sc in enumerate(scenarios)]
        ax.bar(x + (i - 1.5) * width, means, width, yerr=[lo, hi], capsize=3, label=lbl, color=col, alpha=0.92)
    ax.set_xticks(x)
    ax.set_xticklabels([s.replace("_", "\n") for s in scenarios])
    ax.set_ylabel("Assets Protected Ratio [higher is better]")
    ax.set_ylim(0.0, 1.05)
    ax.set_title("Assets Protected")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    # Panel 2: Containment time
    ax = axes[1]
    for i, (pol, lbl, col) in enumerate(zip(policies, labels, colors)):
        means = [comparison["scenarios"][sc]["policies"][pol]["containment_time_min"]["mean"] for sc in scenarios]
        lo = [means[j] - comparison["scenarios"][sc]["policies"][pol]["containment_time_min"]["ci_low"] for j, sc in enumerate(scenarios)]
        hi = [comparison["scenarios"][sc]["policies"][pol]["containment_time_min"]["ci_high"] - means[j] for j, sc in enumerate(scenarios)]
        ax.bar(x + (i - 1.5) * width, means, width, yerr=[lo, hi], capsize=3, label=lbl, color=col, alpha=0.92)
    ax.set_xticks(x)
    ax.set_xticklabels([s.replace("_", "\n") for s in scenarios])
    ax.set_ylabel("Containment Time (min) [lower is better]")
    ax.set_title("Containment Time (capped at horizon if censored=true)")
    ax.grid(axis="y", alpha=0.25)

    fig.suptitle(f"Assets Protected & Containment Time — provenance: {comparison['data_provenance']}", fontweight="bold")
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def _plot_ablations(ablations: dict[str, Any], out_path: Path) -> None:
    scenarios = list(ablations["scenarios"].keys())
    variants = ["full", "no_delay_discount", "no_ensemble", "no_wind_forecast", "greedy_assignment", "direct_attack_only"]
    fig, axes = plt.subplots(1, len(scenarios), figsize=(6.2 * len(scenarios), 4.4), constrained_layout=True)
    if len(scenarios) == 1:
        axes = [axes]

    for ax, sc in zip(axes, scenarios):
        data = ablations["scenarios"][sc]["variants"]
        means = [data[v]["burned_area_ha"]["mean"] for v in variants]
        lo = [means[j] - data[v]["burned_area_ha"]["ci_low"] for j, v in enumerate(variants)]
        hi = [data[v]["burned_area_ha"]["ci_high"] - means[j] for j, v in enumerate(variants)]
        y = np.arange(len(variants))
        colors = ["#1f77b4" if v == "full" else "#95a5a6" for v in variants]
        ax.barh(y, means, xerr=[lo, hi], capsize=3, color=colors)
        ax.set_yticks(y)
        ax.set_yticklabels([v.replace("_", " ") for v in variants])
        ax.invert_yaxis()
        ax.set_xlabel("Burned Area (ha) [lower is better]")
        ax.set_title(f"Ablation: {sc} (n={ablations['seed_info']['n_seeds']})")
        ax.grid(axis="x", alpha=0.25)

    fig.suptitle(f"Planner Component Ablations — provenance: {ablations['data_provenance']}", fontweight="bold")
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def _plot_sensitivity(sensitivity: dict[str, Any], out_path: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.4), constrained_layout=True)
    panels = [
        ("unit_count", "Unit Count (fleet size)", "burned_area_ha"),
        ("speed_multiplier", "Unit Speed Multiplier", "burned_area_ha"),
        ("capacity_multiplier", "Water Capacity Multiplier", "burned_area_ha"),
    ]
    for ax, (key, xlabel, metric) in zip(axes, panels):
        sweep = sensitivity["sweeps"][key]
        xs = [row["value"] for row in sweep]
        for pol, lbl, col, mk in (
            ("B1_greedy_nearest", "B1 (Greedy)", "#e67e22", "s"),
            ("optimised_rh", "Optimised (RH)", "#1f77b4", "o"),
        ):
            ys = [row[pol][metric]["mean"] for row in sweep]
            lo = [row[pol][metric]["ci_low"] for row in sweep]
            hi = [row[pol][metric]["ci_high"] for row in sweep]
            ax.plot(xs, ys, marker=mk, label=lbl, color=col, linewidth=2)
            ax.fill_between(xs, lo, hi, color=col, alpha=0.16)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Burned Area (ha)")
        ax.set_title(f"Sensitivity: {xlabel}")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)

    fig.suptitle(
        f"Resource Sensitivity Study ({sensitivity['scenario']}, n={sensitivity['seed_info']['n_seeds']} paired seeds) — "
        f"provenance: {sensitivity['data_provenance']}",
        fontweight="bold",
    )
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def run_evaluation(
    *,
    scenarios_path: Path = SCENARIOS_PATH,
    quick: bool = False,
) -> dict[str, Any]:
    workers = min(5, os.cpu_count() or 1)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return _evaluate(pool, scenarios_path, quick)


def _evaluate(pool: ProcessPoolExecutor, scenarios_path: Path, quick: bool) -> dict[str, Any]:
    results = ROOT / "scratch" / "quick" if quick else RESULTS_DIR
    figures = results / "figures" if quick else FIGURES_DIR
    logs = results / "decision_logs"
    t0 = time.perf_counter()
    raw_cfg = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    eval_cfg = raw_cfg["evaluation"]
    p_cfg = eval_cfg["planner"]
    sim_cfg = load_sim_config(SIM_CONFIG_PATH)

    base_world, world_source = load_base_world()
    n_steps = int(eval_cfg["n_steps"])
    seed_start = int(eval_cfg["seed_start"])
    n_seeds = 3 if quick else int(eval_cfg["n_seeds"])
    ab_seeds = 2 if quick else int(eval_cfg["ablation_seeds"])
    sens_seeds = 2 if quick else int(eval_cfg["sensitivity_seeds"])

    seeds = list(range(seed_start, seed_start + n_seeds))
    cfg_files = [SIM_CONFIG_PATH, UNITS_CONFIG_PATH, scenarios_path]

    manifest = build_results_metadata(
        data_provenance=base_world.data_provenance,
        seed_info={"seed_start": seed_start, "n_seeds": n_seeds, "seeds": seeds},
        config_paths=cfg_files,
    )

    def make_rh(name: str, **overrides: Any) -> RecedingHorizonPolicy:
        params: dict[str, Any] = {
            "name": name,
            "horizon_steps": int(p_cfg["horizon_steps"]),
            "ensemble_k": int(p_cfg["ensemble_k"]),
            "travel_cost_weight": float(p_cfg["travel_cost_weight"]),
            "hysteresis_bonus": float(p_cfg["hysteresis_bonus"]),
            "asset_weight": float(p_cfg["asset_weight"]),
        }
        params.update(overrides)
        return RecedingHorizonPolicy(**params)

    # ---- 1. Main paired comparison (all scenarios x 30 seeds x 3 policies) ----
    main_policies = [NoInterventionPolicy(), GreedyNearestPolicy(), StaticRiskPolicy(), make_rh("optimised_rh")]
    comparison_scenarios: dict[str, Any] = {}
    logs.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)

    for sc_name, sc_cfg in raw_cfg["scenarios"].items():
        sc_world, weather, ignitions, spot_map = build_scenario_inputs(base_world, sc_cfg, n_steps)
        land = prepare_landscape(sc_world, sim_cfg)
        base_fleet = instantiate_fleet(sc_world.shape, units_path=UNITS_CONFIG_PATH)

        eps_by_pol: dict[str, list[EpisodeResult]] = {}
        for pol in main_policies:
            jobs = []
            for s in seeds:
                save_log = (pol.name == "optimised_rh" and sc_name in ("wind_shift", "second_spot_fire") and s in (0, 1, 2))
                jobs.append(pool.submit(run_episode,
                    world=sc_world,
                    weather=weather,
                    ignitions=ignitions,
                    policy=pol,
                    seed=s,
                    n_steps=n_steps,
                    scenario=sc_name,
                    units=base_fleet,
                    cfg=sim_cfg,
                    landscape=land,
                    spot_ignitions=spot_map,
                    log_decisions=save_log,
                ))
            eps = [job.result() for job in jobs]
            for s, ep in zip(seeds, eps):
                if ep.decision_records:
                    write_decision_log(ep.decision_records, logs / f"{sc_name}_{s}.jsonl", metadata=manifest)
            eps_by_pol[pol.name] = eps

        stats_block: dict[str, Any] = {}
        for pair_name, a_pol, b_pol in (
            ("optimised_vs_B2", "optimised_rh", "B2_static_risk"),
            ("optimised_vs_B1", "optimised_rh", "B1_greedy_nearest"),
            ("optimised_vs_B0", "optimised_rh", "B0_no_intervention"),
            ("B1_vs_B0", "B1_greedy_nearest", "B0_no_intervention"),
        ):
            ea, eb = eps_by_pol[a_pol], eps_by_pol[b_pol]
            stats_block[pair_name] = {
                "burned_area_ha": paired_wilcoxon([e.burned_area_ha for e in ea], [e.burned_area_ha for e in eb]),
                "assets_protected_ratio": paired_wilcoxon(
                    [e.assets_protected_ratio for e in ea], [e.assets_protected_ratio for e in eb]
                ),
                "containment_time_min": paired_wilcoxon(
                    [e.containment_time_min for e in ea], [e.containment_time_min for e in eb]
                ),
                "resource_use": paired_wilcoxon([e.resource_use for e in ea], [e.resource_use for e in eb]),
                "travel_m": paired_wilcoxon([e.travel_m for e in ea], [e.travel_m for e in eb]),
            }

        comparison_scenarios[sc_name] = {
            "description": sc_cfg["description"],
            "policies": {p: _collect_policy_summary(eps) for p, eps in eps_by_pol.items()},
            "paired_tests": stats_block,
            "episodes": [e.metrics_dict() for group in eps_by_pol.values() for e in group],
        }
        b0_m = comparison_scenarios[sc_name]["policies"]["B0_no_intervention"]["burned_area_ha"]["mean"]
        b1_m = comparison_scenarios[sc_name]["policies"]["B1_greedy_nearest"]["burned_area_ha"]["mean"]
        rh_m = comparison_scenarios[sc_name]["policies"]["optimised_rh"]["burned_area_ha"]["mean"]
        pval = stats_block["optimised_vs_B1"]["burned_area_ha"]["p_value"]
        print(f"[eval] {sc_name:22s} | B0={b0_m:6.1f} | B1={b1_m:5.1f} | RH={rh_m:5.1f} ha | p(RH vs B1)={pval:.4f}")

    comparison = {
        **manifest,
        "world_source": world_source,
        "n_steps": n_steps,
        "scenarios": comparison_scenarios,
    }
    (results / "comparison.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    # ---- 2. Ablations ----
    ab_variants = [
        make_rh("full"),
        make_rh("no_delay_discount", discount_delay=False),
        make_rh("no_ensemble", use_ensemble=False),
        make_rh("no_wind_forecast", use_wind_forecast=False),
        make_rh("greedy_assignment", use_hungarian=False),
        make_rh("direct_attack_only", allow_preemptive=False),
    ]
    ab_seed_list = seeds[:ab_seeds]
    ab_out: dict[str, Any] = {}
    for sc_name in eval_cfg["ablation_scenarios"]:
        sc_cfg = raw_cfg["scenarios"][sc_name]
        sc_world, weather, ignitions, spot_map = build_scenario_inputs(base_world, sc_cfg, n_steps)
        land = prepare_landscape(sc_world, sim_cfg)
        base_fleet = instantiate_fleet(sc_world.shape, units_path=UNITS_CONFIG_PATH)

        eps_by_v: dict[str, list[EpisodeResult]] = {}
        for pol in ab_variants:
            jobs = [
                pool.submit(run_episode,
                    world=sc_world,
                    weather=weather,
                    ignitions=ignitions,
                    policy=pol,
                    seed=s,
                    n_steps=n_steps,
                    scenario=sc_name,
                    units=base_fleet,
                    cfg=sim_cfg,
                    landscape=land,
                    spot_ignitions=spot_map,
                )
                for s in ab_seed_list
            ]
            eps_by_v[pol.name] = [job.result() for job in jobs]
        full_eps = eps_by_v["full"]
        paired_vs_full = {
            v.name: {
                "burned_area_ha": paired_wilcoxon([e.burned_area_ha for e in eps_by_v[v.name]], [e.burned_area_ha for e in full_eps]),
                "assets_protected_ratio": paired_wilcoxon(
                    [e.assets_protected_ratio for e in eps_by_v[v.name]], [e.assets_protected_ratio for e in full_eps]
                ),
            }
            for v in ab_variants
            if v.name != "full"
        }
        ab_out[sc_name] = {
            "variants": {v: _collect_policy_summary(eps) for v, eps in eps_by_v.items()},
            "paired_vs_full": paired_vs_full,
        }
        print(f"[ablate] {sc_name}: " + ", ".join(f"{v}={ab_out[sc_name]['variants'][v]['burned_area_ha']['mean']:.1f}ha" for v in eps_by_v))

    ablations = {
        **build_results_metadata(
            data_provenance=base_world.data_provenance,
            seed_info={"seed_start": seed_start, "n_seeds": len(ab_seed_list), "seeds": ab_seed_list},
            config_paths=cfg_files,
        ),
        "world_source": world_source,
        "scenarios": ab_out,
    }
    (results / "ablations.json").write_text(json.dumps(ablations, indent=2), encoding="utf-8")

    # ---- 3. Sensitivity study (survives hour-12 core data swap!) ----
    sens_sc_name = str(eval_cfg["sensitivity_scenario"])
    sens_sc_cfg = raw_cfg["scenarios"][sens_sc_name]
    sens_world, sens_weather, sens_ign, sens_spot = build_scenario_inputs(base_world, sens_sc_cfg, n_steps)
    sens_land = prepare_landscape(sens_world, sim_cfg)
    sens_seed_list = seeds[:sens_seeds]
    sweeps_cfg = raw_cfg["sensitivity_sweeps"]
    sens_pols = [GreedyNearestPolicy(), make_rh("optimised_rh")]

    sweeps_out: dict[str, list[dict[str, Any]]] = {"unit_count": [], "speed_multiplier": [], "capacity_multiplier": []}

    for u_cnt in sweeps_cfg["unit_counts"]:
        fleet = instantiate_fleet(sens_world.shape, units_path=UNITS_CONFIG_PATH, max_units=int(u_cnt))
        row: dict[str, Any] = {"value": int(u_cnt)}
        for pol in sens_pols:
            jobs = [
                pool.submit(run_episode,
                    world=sens_world,
                    weather=sens_weather,
                    ignitions=sens_ign,
                    policy=pol,
                    seed=s,
                    n_steps=n_steps,
                    scenario=sens_sc_name,
                    units=fleet,
                    cfg=sim_cfg,
                    landscape=sens_land,
                    spot_ignitions=sens_spot,
                )
                for s in sens_seed_list
            ]
            eps = [job.result() for job in jobs]
            row[pol.name] = _collect_policy_summary(eps)
        sweeps_out["unit_count"].append(row)

    base_fleet_sens = instantiate_fleet(sens_world.shape, units_path=UNITS_CONFIG_PATH)
    for sm in sweeps_cfg["speed_multipliers"]:
        fleet = _scale_fleet(base_fleet_sens, speed_mult=float(sm))
        row = {"value": float(sm)}
        for pol in sens_pols:
            jobs = [
                pool.submit(run_episode,
                    world=sens_world,
                    weather=sens_weather,
                    ignitions=sens_ign,
                    policy=pol,
                    seed=s,
                    n_steps=n_steps,
                    scenario=sens_sc_name,
                    units=fleet,
                    cfg=sim_cfg,
                    landscape=sens_land,
                    spot_ignitions=sens_spot,
                )
                for s in sens_seed_list
            ]
            eps = [job.result() for job in jobs]
            row[pol.name] = _collect_policy_summary(eps)
        sweeps_out["speed_multiplier"].append(row)

    for cm in sweeps_cfg["capacity_multipliers"]:
        fleet = _scale_fleet(base_fleet_sens, capacity_mult=float(cm))
        row = {"value": float(cm)}
        for pol in sens_pols:
            jobs = [
                pool.submit(run_episode,
                    world=sens_world,
                    weather=sens_weather,
                    ignitions=sens_ign,
                    policy=pol,
                    seed=s,
                    n_steps=n_steps,
                    scenario=sens_sc_name,
                    units=fleet,
                    cfg=sim_cfg,
                    landscape=sens_land,
                    spot_ignitions=sens_spot,
                )
                for s in sens_seed_list
            ]
            eps = [job.result() for job in jobs]
            row[pol.name] = _collect_policy_summary(eps)
        sweeps_out["capacity_multiplier"].append(row)

    elapsed_s = time.perf_counter() - t0
    sensitivity = {
        **build_results_metadata(
            data_provenance=base_world.data_provenance,
            seed_info={"seed_start": seed_start, "n_seeds": len(sens_seed_list), "seeds": sens_seed_list},
            config_paths=cfg_files,
        ),
        "world_source": world_source,
        "scenario": sens_sc_name,
        "runtime_seconds": round(elapsed_s, 2),
        "sweeps": sweeps_out,
    }
    (results / "sensitivity.json").write_text(json.dumps(sensitivity, indent=2), encoding="utf-8")

    # ---- 4. Figures ----
    _plot_comparison_burned(comparison, figures / "comparison_burned_area.png")
    _plot_comparison_assets(comparison, figures / "comparison_assets_protected.png")
    _plot_ablations(ablations, figures / "comparison_ablations.png")
    _plot_sensitivity(sensitivity, figures / "comparison_sensitivity.png")

    print(f"[eval] completed evaluation in {elapsed_s:.1f}s -> {results}/{{comparison,ablations,sensitivity}}.json")
    return {"comparison": comparison, "ablations": ablations, "sensitivity": sensitivity, "runtime_seconds": elapsed_s}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    run_evaluation(quick=parser.parse_args().quick)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
