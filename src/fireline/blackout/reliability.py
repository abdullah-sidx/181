"""Nested checkpoint validation of a probability-preserving recalibration."""

import json
import numpy as np
from .data import ROOT, RESULTS, TARGETS, load, report
from .model import Terrain, truth, bins
from .filter import observation_model, infer
from .forecast import validate


TEMPERATURES = [0.65, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 2.0]


def transform(p, temp):
    burn, affected, near, far = p.T
    mass = np.column_stack([burn, affected - burn, near, far - near, 1 - affected - far])
    mass = mass.clip(0) ** (1 / temp)
    mass /= mass.sum(1, keepdims=True)
    return np.column_stack([mass[:, 0], mass[:, :2].sum(1), mass[:, 2], mass[:, 2:4].sum(1)]).clip(0, 1)


def metrics(y, p):
    rows = bins(y, p)
    return dict(
        bins=rows, ece=sum(n * abs(a - b) for n, a, b in rows) / len(y), brier=np.mean((p - y) ** 2)
    )


def main():
    d = load()
    kernel = json.loads((RESULTS / "kernel.json").read_text())
    env = Terrain(d, kernel["model"])
    cuts = kernel["cuts"]
    temperatures = TEMPERATURES
    labels = d["calibration_truth"]
    folds = []
    raw = []
    corrected = []
    actual = []
    with np.load(ROOT / "scratch/study_arrays.npz") as cache:
        for i, c in enumerate(cuts):
            losses = []
            train = [t for t in cuts if t != c]
            for t in train:
                keep = [cuts.index(v) for v in train if v != t]
                params = min(kernel["grid"], key=lambda row: np.mean(np.array(row["loss"])[keep]))
                fit = labels[labels.cutoff_step.isin([cuts[j] for j in keep])]
                obs = observation_model(dict(d, calibration_truth=fit))
                p, _ = infer(env, d, "CAL01", t, obs, params, 96, 1600 + t)
                y = truth(d, t)
                losses.append([np.mean((transform(p, v) - y) ** 2) for v in temperatures])
            loss = np.mean(losses, 0)
            temp = temperatures[np.argmin(loss)]
            a = cache[f"particle_{i}"]
            b = transform(a, temp)
            validate(b, env.mask)
            y = truth(d, c)
            folds.append(
                dict(
                    cut=c,
                    train=train,
                    temperature=temp,
                    loss=loss,
                    raw=((a - y) ** 2).mean(0),
                    calibrated=((b - y) ** 2).mean(0),
                )
            )
            raw.append(a)
            corrected.append(b)
            actual.append(y)
    y = np.vstack(actual)
    scores = {
        arm: {t: metrics(y[:, i], p[:, i]) for i, t in enumerate(TARGETS)}
        for arm, p in [("raw", np.vstack(raw)), ("calibrated", np.vstack(corrected))]
    }
    report(
        "reliability",
        dict(temperatures=temperatures, folds=folds, scores=scores),
        dict(filter_offset=1600, particles=96),
    )
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 4, figsize=(14, 4), layout="constrained")
    for ax, t, name in zip(
        axes, TARGETS, ["Burning now", "Affected to date", "New within 30 min", "New within 60 min"]
    ):
        ax.plot([0, 1], [0, 1], ls="--", color="#95a5ae")
        for arm, color in [("raw", "#006a80"), ("calibrated", "#ca5222")]:
            n, p, q = np.array(scores[arm][t]["bins"]).T
            ax.plot(p, q, color=color, label=arm)
            ax.scatter(p, q, s=12 + 70 * np.sqrt(n / n.max()), color=color)
        ax.set(
            title=name, xlim=(-0.04, 1.04), ylim=(-0.04, 1.04), xlabel="Mean prediction", aspect="equal"
        )
        ax.grid(alpha=0.18)
    axes[0].set_ylabel("Observed frequency")
    axes[0].legend(loc="upper left")
    fig.suptitle(
        "CAL01   /   Held-out reliability     •     Larger markers show more cells", fontsize=15
    )
    fig.savefig(ROOT / "figures/heldout_reliability.png", dpi=145)
    plt.close(fig)
    print({a: np.mean([v["brier"] for v in row.values()]) for a, row in scores.items()})


if __name__ == "__main__":
    main()
