"""Simulation smoke test runner and figure generator (figures/sim_smoke.png).

Invoked via: python scripts/tasks.py simulate
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from fireline.contracts import load_world
from fireline.sim.engine import burn_probability_map, rollout

ROOT = Path(__file__).resolve().parents[3]


def _default_world_and_weather():
    dev_npz = ROOT / "data" / "processed" / "world_dev.npz"
    if dev_npz.exists():
        return load_world(dev_npz)
    from tests.fixtures.synthetic_world import make_synthetic_world, make_weather_series

    return make_synthetic_world(), make_weather_series(
        n_steps=72, wind_speed_ms=9.0, wind_dir_deg=270.0, wind_shift=True, shift_step=24, shift_dir_deg=190.0
    )


def generate_smoke_figure(out_path: str | Path | None = None) -> Path:
    world, weather = _default_world_and_weather()
    h, w = world.shape
    ignition = (h // 2, int(round(0.40 * (w - 1)))) if world.name == "dev" else (h // 2, max(4, w // 4))
    if not bool(world.flammable[ignition]):
        flam_rc = np.argwhere(world.flammable)
        idx = int(np.argmin(np.hypot(flam_rc[:, 0] - ignition[0], flam_rc[:, 1] - ignition[1])))
        ignition = (int(flam_rc[idx, 0]), int(flam_rc[idx, 1]))
    res = rollout(world, weather, [ignition], n_steps=48, seed_key="smoke_v1", ensemble_k=16)
    bp_maps = burn_probability_map(world, weather, [ignition], k=16, horizons_steps=(6, 18, 36), seed_key="smoke_bp")

    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5), constrained_layout=True)

    # Panel 1: Terrain + river + ignition + single-run scar
    ax = axes[0]
    ax.imshow(world.elevation, cmap="terrain", origin="upper")
    if world.water_mask is not None:
        water_rgba = np.zeros((h, w, 4), dtype=np.float32)
        water_rgba[world.water_mask] = [0.1, 0.45, 0.9, 0.7]
        ax.imshow(water_rgba, origin="upper")
    scar = np.zeros((h, w, 4), dtype=np.float32)
    scar[res.burned_final[0]] = [0.85, 0.2, 0.1, 0.55]
    ax.imshow(scar, origin="upper")
    ax.plot(ignition[1], ignition[0], "y*", markersize=12, label="Ignition")
    # Wind arrow (FROM -> TOWARD east for default 270 deg)
    wd_rad = np.deg2rad((float(weather.wind_dir_deg[0]) + 180.0) % 360.0)
    dx, dy = np.sin(wd_rad) * 7.0, -np.cos(wd_rad) * 7.0
    ax.arrow(8, 8, dx, dy, color="black", head_width=2.0, length_includes_head=True)
    ax.text(8, 5, f"Wind t=0 ({weather.wind_speed_ms[0]:.1f} m/s)", fontsize=8, color="black")
    ax.set_title(f"Single scar (48 steps, {int(res.burned_final[0].sum())} ha)")
    ax.legend(loc="lower right", fontsize=8)

    # Panel 2: Ensemble burn probability at +6h (step 36)
    ax = axes[1]
    im = ax.imshow(bp_maps[36], cmap="inferno", vmin=0.0, vmax=1.0, origin="upper")
    ax.plot(ignition[1], ignition[0], "c*", markersize=10)
    ax.set_title("Ensemble P(burn) at +6h (k=16)")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    # Panel 3: Arrival step mean (NaN for cells never burned)
    ax = axes[2]
    arr = res.arrival_step.astype(np.float32)
    arr[arr < 0] = np.nan
    counts = np.sum(~np.isnan(arr), axis=0)
    mean_arr = np.full((h, w), np.nan, dtype=np.float32)
    valid = counts > 0
    mean_arr[valid] = np.nansum(arr, axis=0)[valid] / counts[valid]
    im2 = ax.imshow(mean_arr, cmap="viridis_r", origin="upper")
    ax.set_title(f"Mean arrival step (world: {world.name})")
    fig.colorbar(im2, ax=ax, fraction=0.046, pad=0.04, label="step (10 min)")

    fig.suptitle(
        f"FIRELINE Simulator Smoke Test — provenance: {world.data_provenance} | "
        f"mean burned: {float(res.burned_final.sum(axis=(1,2)).mean()):.1f} ha",
        fontsize=11,
        fontweight="bold",
    )

    dest = Path(out_path) if out_path is not None else ROOT / "figures" / "sim_smoke.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest, dpi=140)
    plt.close(fig)
    print(f"[sim.smoke] wrote {dest}")
    return dest


def main() -> int:
    generate_smoke_figure()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
