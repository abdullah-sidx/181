"""Deterministic side-by-side PNG strip and animated GIF exporter (B1 vs Optimised).

Overlays:
- Elevation terrain + river/water mask
- Burned scar (dark charcoal/maroon) & active burning front (orange/yellow)
- Firebreak (cyan) and wet/suppressed cells (blue tint)
- Ensemble burn-probability contour/tint from initial state
- Wind arrow (meteorological FROM converted via wind_toward_unit_vector)
- Unit positions and cumulative movement trails
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml
from PIL import Image

from fireline.agents.policies import GreedyNearestPolicy
from fireline.agents.runner import EpisodeResult, run_episode
from fireline.agents.units import instantiate_fleet
from fireline.contracts import WeatherSeries, World
from fireline.evaluation.run_eval import build_scenario_inputs, load_base_world
from fireline.planner.policy import RecedingHorizonPolicy
from fireline.sim.engine import (
    apply_firebreak,
    apply_ignition,
    apply_suppression,
    burn_probability_map,
    init_sim_state,
    prepare_landscape,
    step_sim_state,
)
from fireline.sim.rothermel import load_sim_config
from fireline.sim.states import BURNED, BURNING, FIREBREAK, SUPPRESSED
from fireline.sim.weather import wind_toward_unit_vector

ROOT = Path(__file__).resolve().parents[3]
FIGURES_DIR = ROOT / "figures"
SCENARIOS_PATH = ROOT / "configs" / "scenarios.yaml"
UNITS_PATH = ROOT / "configs" / "units.yaml"
SIM_PATH = ROOT / "configs" / "sim.yaml"


def _record_frames(
    *,
    world: World,
    weather: WeatherSeries,
    ignitions: list[tuple[int, int]],
    spot_map: dict[int, list[tuple[int, int]]],
    policy: Any,
    scenario: str,
    seed: int,
    n_steps: int,
) -> list[dict[str, Any]]:
    sim_cfg = load_sim_config(SIM_PATH)
    land = prepare_landscape(world, sim_cfg)
    fleet = instantiate_fleet(world.shape, units_path=UNITS_PATH)
    seed_key = f"{scenario}|{seed}"
    sim_state = init_sim_state(world, ignitions, ensemble_k=1, cfg=sim_cfg, landscape=land)

    frames: list[dict[str, Any]] = []
    for t in range(n_steps):
        if t in spot_map:
            apply_ignition(sim_state, spot_map[t], land)
        frames.append(
            {
                "step": t,
                "state": sim_state.state[0].copy(),
                "burned": (sim_state.arrival_step[0] >= 0).copy(),
                "units": [(u.unit_id, u.rc, list(u.path)) for u in fleet],
                "wind_speed": float(weather.wind_speed_ms[min(t, weather.n_steps - 1)]),
                "wind_dir": float(weather.wind_dir_deg[min(t, weather.n_steps - 1)]),
            }
        )
        if not np.any(sim_state.state[0] == BURNING) and t > max(spot_map.keys(), default=-1):
            break

        was_cd = {u.unit_id: (u.cooldown_left > 0) for u in fleet}
        actions, _ctx = policy.plan_actions(
            step=t,
            world=world,
            sim_state=sim_state,
            landscape=land,
            weather=weather.slice(t, t + 1),
            units=fleet,
            cfg=sim_cfg,
            scenario="dispatch",
            seed=0,
        )
        from fireline.agents.runner import _execute_unit_action

        u_by_id = {u.unit_id: u for u in fleet}
        for act in actions:
            if act.unit_id in u_by_id:
                _execute_unit_action(u_by_id[act.unit_id], act, sim_state, world, sim_cfg, seed_key)
        for u in fleet:
            if was_cd[u.unit_id]:
                u.cooldown_left = max(0, u.cooldown_left - 1)

        wi = min(t, weather.n_steps - 1)
        step_sim_state(
            sim_state,
            world,
            land,
            wind_speed_ms=float(weather.wind_speed_ms[wi]),
            wind_dir_deg=float(weather.wind_dir_deg[wi]),
            rel_humidity=float(weather.rel_humidity[wi]),
            cfg=sim_cfg,
            seed_key=seed_key,
        )
    return frames


def _render_panel(
    ax: plt.Axes,
    world: World,
    frame: dict[str, Any],
    risk_map: np.ndarray,
    title: str,
) -> None:
    h, w = world.shape
    ax.imshow(world.elevation, cmap="terrain", origin="upper", alpha=0.85)
    # Subtle risk overlay (ensemble burn probability)
    risk_rgba = np.zeros((h, w, 4), dtype=np.float32)
    risk_rgba[..., 0] = 1.0
    risk_rgba[..., 1] = 0.75
    risk_rgba[..., 2] = 0.0
    risk_rgba[..., 3] = np.clip(risk_map * 0.30, 0.0, 0.30)
    ax.imshow(risk_rgba, origin="upper")

    if world.water_mask is not None:
        wat = np.zeros((h, w, 4), dtype=np.float32)
        wat[world.water_mask] = [0.1, 0.45, 0.9, 0.75]
        ax.imshow(wat, origin="upper")

    st = frame["state"]
    overlay = np.zeros((h, w, 4), dtype=np.float32)
    overlay[st == BURNED] = [0.15, 0.12, 0.12, 0.72]
    overlay[st == SUPPRESSED] = [0.20, 0.55, 0.95, 0.48]
    overlay[st == FIREBREAK] = [0.0, 0.9, 0.85, 0.80]
    overlay[st == BURNING] = [1.0, 0.25, 0.05, 0.95]
    ax.imshow(overlay, origin="upper")

    # Unit trails and markers
    for uid, rc, path in frame["units"]:
        if len(path) > 1:
            ys = [p[0] for p in path]
            xs = [p[1] for p in path]
            ax.plot(xs, ys, color="white", linewidth=1.0, alpha=0.65)
        ax.scatter([rc[1]], [rc[0]], c="#00ff88", edgecolors="black", s=34, linewidths=0.7, zorder=5)

    # Wind arrow
    we, wn = wind_toward_unit_vector(frame["wind_dir"])
    dx, dy = float(we) * 7.0, -float(wn) * 7.0
    ax.arrow(8, 8, dx, dy, color="black", head_width=2.0, length_includes_head=True)
    ax.text(3, 17, f"{frame['wind_speed']:.1f} m/s", fontsize=7, color="black",
            bbox={"boxstyle": "round,pad=0.15", "facecolor": "white", "alpha": 0.7, "edgecolor": "none"})
    ax.set_title(title, fontsize=9)
    ax.set_xticks([])
    ax.set_yticks([])


def export_visual_evidence(
    *,
    scenario_name: str = "wind_shift",
    seed: int = 2000,
    n_steps: int = 40,
) -> tuple[Path, Path]:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    raw_cfg = yaml.safe_load(SCENARIOS_PATH.read_text(encoding="utf-8"))
    base_world, _src = load_base_world()
    sc_cfg = raw_cfg["scenarios"][scenario_name]
    sc_world, weather, ignitions, spot_map = build_scenario_inputs(base_world, sc_cfg, n_steps)

    risk_maps = burn_probability_map(sc_world, weather, ignitions, k=16, horizons_steps=(36,), seed_key=f"viz|{scenario_name}")
    risk_map = risk_maps[36]

    b1_frames = _record_frames(
        world=sc_world,
        weather=weather,
        ignitions=ignitions,
        spot_map=spot_map,
        policy=GreedyNearestPolicy(),
        scenario=scenario_name,
        seed=seed,
        n_steps=n_steps,
    )
    rh_frames = _record_frames(
        world=sc_world,
        weather=weather,
        ignitions=ignitions,
        spot_map=spot_map,
        policy=RecedingHorizonPolicy(horizon_steps=10, ensemble_k=6),
        scenario=scenario_name,
        seed=seed,
        n_steps=n_steps,
    )

    max_len = max(len(b1_frames), len(rh_frames))
    while len(b1_frames) < max_len:
        b1_frames.append(b1_frames[-1])
    while len(rh_frames) < max_len:
        rh_frames.append(rh_frames[-1])

    # 1. Static PNG strip (4 evenly spaced snapshots)
    sample_idx = sorted({0, max(1, max_len // 3), max(1, (2 * max_len) // 3), max_len - 1})
    fig, axes = plt.subplots(2, len(sample_idx), figsize=(3.4 * len(sample_idx), 6.8), constrained_layout=True)
    for j, idx in enumerate(sample_idx):
        fb = b1_frames[idx]
        fr = rh_frames[idx]
        _render_panel(
            axes[0, j], sc_world, fb, risk_map,
            f"B1 Greedy — t={fb['step']*10}m\nburned={int(fb['burned'].sum())} ha",
        )
        _render_panel(
            axes[1, j], sc_world, fr, risk_map,
            f"Optimised RH — t={fr['step']*10}m\nburned={int(fr['burned'].sum())} ha",
        )
    fig.suptitle(
        f"B1 (Greedy) vs Optimised (RH) — scenario: {scenario_name}, seed={seed} | provenance: {sc_world.data_provenance}",
        fontsize=11,
        fontweight="bold",
    )
    strip_path = FIGURES_DIR / "b1_vs_optimised_strip.png"
    fig.savefig(strip_path, dpi=130)
    plt.close(fig)

    # 2. Animated GIF
    pil_frames: list[Image.Image] = []
    stride = 1 if max_len <= 28 else 2
    for idx in range(0, max_len, stride):
        fb = b1_frames[idx]
        fr = rh_frames[idx]
        fig_g, ax_g = plt.subplots(1, 2, figsize=(7.6, 3.9), constrained_layout=True)
        _render_panel(ax_g[0], sc_world, fb, risk_map, f"B1 Greedy | t={fb['step']*10}m | {int(fb['burned'].sum())} ha")
        _render_panel(ax_g[1], sc_world, fr, risk_map, f"Optimised RH | t={fr['step']*10}m | {int(fr['burned'].sum())} ha")
        fig_g.suptitle(f"{scenario_name} (seed={seed}) — provenance: {sc_world.data_provenance}", fontsize=10, fontweight="bold")
        fig_g.canvas.draw()
        buf = np.asarray(fig_g.canvas.buffer_rgba())
        pil_frames.append(Image.fromarray(buf).convert("RGB"))
        plt.close(fig_g)

    gif_path = FIGURES_DIR / "b1_vs_optimised.gif"
    pil_frames[0].save(
        gif_path,
        save_all=True,
        append_images=pil_frames[1:],
        duration=220,
        loop=0,
        optimize=True,
    )
    print(f"[viz] wrote {strip_path} and {gif_path} ({len(pil_frames)} frames)")
    return strip_path, gif_path


def main() -> int:
    export_visual_evidence()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
