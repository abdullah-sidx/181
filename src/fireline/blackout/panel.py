"""Supplemental paired review for resource use, containment and partial-state control."""

import json
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from .data import RESULTS, ROOT, report
from .dispatch import Fleet, Terrain, release, stream, Network, episode


class Reserve(Fleet):
    """Preserve charges when live-fire probability is low after initial attack."""

    def act(self, t, policy, active, affected, wx):
        if t >= 6:
            active = np.where(active >= 0.60, active, 0.0)
        return super().act(t, policy, active, affected, wx)


class Intercept(Fleet):
    """Avoid long pursuits of weak contacts beyond the reachable perimeter."""

    def act(self, t, policy, active, affected, wx):
        if t >= 6:
            free = (self.ready <= t) & (self.capacity > 0)
            ids = np.flatnonzero(active > 0.025)
            if free.any() and len(ids):
                dist = np.linalg.norm(self.xy[free, None, :] - self.env.xy[ids], axis=2)
                soonest = (dist / self.speed[free, None]).min(0)
                active = active.copy()
                active[ids[(soonest > 1) & (active[ids] < 0.8)]] = 0
        return super().act(t, policy, active, affected, wx)


VARIANTS = {
    "baseline": (Fleet, 16),
    "ensemble": (Fleet, 48),
    "reserve": (Reserve, 16),
    "intercept": (Intercept, 16),
}
KEYS = ["burned_area_ha", "containment_time_min", "censored", "use", "travel_m", "successful_actions"]


def trial(arg):
    scenario, seed, drop = arg
    kernel = json.loads((RESULTS / "kernel.json").read_text())
    d, obs = release()
    env = Terrain(d, kernel["model"])
    wx = stream(scenario)
    outcomes = {}
    for arm, (kind, k) in VARIANTS.items():
        net = Network(d, scenario, obs, seed)
        r, _, _ = episode(
            env, scenario, wx, kernel["chosen"], seed, "belief", net, drop, k, fleet_type=kind
        )
        outcomes[arm] = [float(r[key]) for key in KEYS]
    return dict(scenario=scenario, seed=seed, drop=drop, outcomes=outcomes)


def summarize(rows):
    rng = np.random.default_rng(502)
    seeds = sorted(set(r["seed"] for r in rows))
    idx = rng.integers(len(seeds), size=(2000, len(seeds)))
    result = {}
    for arm in VARIANTS:
        delta = np.array(
            [
                np.mean(
                    [
                        np.subtract(r["outcomes"][arm], r["outcomes"]["baseline"])
                        for r in rows
                        if r["seed"] == s
                    ],
                    0,
                )
                for s in seeds
            ]
        )
        result[arm] = dict(
            mean=np.mean([r["outcomes"][arm] for r in rows], 0),
            delta=delta.mean(0),
            ci95=np.percentile(delta[idx].mean(1), [2.5, 97.5], axis=0),
        )
    return result


def main(quick=False):
    seeds = [802] if quick else list(range(8100, 8112))
    scenarios = ["CAL01", "BLIND01", "BLIND02"]
    args = [(s, i, drop) for i in seeds for s in scenarios for drop in (0, 0.5)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(trial, args))
    summary = summarize(rows)
    for a, r in summary.items():
        print(a, r["mean"].round(2))
    report(
        "panel_review",
        dict(
            records=rows,
            keys=KEYS,
            summary=summary,
            by_dropout={str(v): summarize([r for r in rows if r["drop"] == v]) for v in (0, 0.5)},
            pilot=quick,
        ),
        dict(seeds=seeds, planner=199, bootstrap=502),
        ROOT / "scratch" if quick else RESULTS,
    )


if __name__ == "__main__":
    import sys

    main("--quick" in sys.argv)
