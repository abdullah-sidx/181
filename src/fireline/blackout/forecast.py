"""Blind output, leave-checkpoint-out experiment and spatial uncertainty."""

import numpy as np
import pandas as pd
from .data import ROOT, RESULTS, IDS, TARGETS, report, digest
from .model import bins, truth, select
from .filter import observation_model, observations, infer

ARMS = ["open", "latest", "unweighted", "belief"]


def score(y, p, reps=120):
    # Multiplicity weights of 8 x 8 spatial blocks, retaining exact ties in scores.
    block = np.arange(4096) // 512 * 8 + np.arange(4096) % 64 // 8
    rng = np.random.default_rng(482)
    mult = np.vstack([np.ones(64, int), rng.multinomial(64, [1 / 64] * 64, size=reps)])
    vals, idx = np.unique(p, return_inverse=True)

    def grouped(mask):
        out = np.zeros((64, len(vals)))
        np.add.at(out, (block, idx), mask)
        return mult @ out

    pos, neg = grouped(y), grouped(1 - y)
    n = (pos + neg).sum(1)
    tp = np.cumsum(pos[:, ::-1], 1)[:, ::-1]
    fp = np.cumsum(neg[:, ::-1], 1)[:, ::-1]
    total, negative = tp[:, 0], fp[:, 0]
    with np.errstate(invalid="ignore", divide="ignore"):
        auc = (neg * (tp - 0.5 * pos)).sum(1) / (total * negative)
        ap = (pos * tp / np.maximum(1, tp + fp)).sum(1) / total
    brier = (pos @ (1 - vals) ** 2 + neg @ vals**2) / n
    cross = (
        -(pos @ np.log(vals.clip(1e-6, 1 - 1e-6)) + neg @ np.log((1 - vals).clip(1e-6, 1 - 1e-6))) / n
    )
    bucket = np.minimum((10 * vals).astype(int), 9)
    ece = np.abs((pos - (pos + neg) * vals) @ np.eye(10)[bucket]).sum(1) / n
    hit = pos[:, vals >= 0.5].sum(1)
    false = neg[:, vals >= 0.5].sum(1)
    values = dict(
        brier=brier,
        log_loss=cross,
        auc=auc,
        ap=ap,
        ece=ece,
        f1=2 * hit / np.maximum(1, total + hit + false),
        iou=hit / np.maximum(1, total + false),
    )
    return {
        **{k: v[0] for k, v in values.items()},
        "ci95": {k: np.nanpercentile(v[1:], [2.5, 97.5]) for k, v in values.items()},
        "truth_cells": int(sum(y)),
        "expected_cells": p.sum(),
        "calibration": bins(y, p),
    }


def validate(p, mask):
    if not (
        np.isfinite(p).all()
        and p.min() >= 0
        and p.max() <= 1
        and np.all(p[:, 0] <= p[:, 1])
        and np.all(p[:, 2] <= p[:, 3])
        and np.all(p[:, 1] + p[:, 3] <= 1 + 1e-12)
        and np.all(p[~mask] == 0)
    ):
        raise ValueError("Probability constraints violated")


def frame(s, c, p):
    # Floor to avoid rounding a complementary pair above one.
    f = pd.DataFrame(np.floor(p * 1e8) / 1e8, columns=TARGETS)
    f.insert(0, "cell_id", IDS)
    f.insert(0, "cutoff_step", c)
    f.insert(0, "scenario_id", s)
    return f


def benchmark(env, d, kernel, quick, dest):
    k = 12 if quick else 96
    reps = 10 if quick else 150
    out = ROOT / "outputs" if dest == RESULTS else dest / "outputs"
    out.mkdir(parents=True, exist_ok=True)
    from .reliability import TEMPERATURES, transform

    temperature = None
    frames, states, cal, audits = [], [], [], {}
    fit = observation_model(d)
    cases = d["checkpoints"].sort_values(["scenario_id", "cutoff_step"], ascending=[False, True])
    for row in cases.itertuples():
        s, c = row.scenario_id, row.cutoff_step
        if quick and c not in (18, 42, 66):
            continue
        training = s == "CAL01"
        fold = kernel["cuts"].index(c) if training else None
        params = select(kernel["grid"], fold)
        obs = observation_model(d, c) if training else fit
        inputs = observations(d, s, c, obs)
        result = dict(
            cutoff_step=c, duration=params["duration"], scale=params["scale"], north=params["north"]
        )
        for arm in (ARMS if training else ["belief"]):
            p, audit = infer(env, d, s, c, obs, params, k, 1600 + c, arm, inputs)
            validate(p, env.mask)
            if training:
                y = truth(d, c)
                result[arm] = {t: score(y[:, i], p[:, i], reps) for i, t in enumerate(TARGETS)}
            if arm == "belief":
                audits[f"{s}_{c}"] = audit
        if training:
            states.append((c, y, p))
            cal.append(result)
            print(
                s, c, [(arm, round(result[arm]["affected_now"]["brier"], 4)) for arm in ARMS], flush=True
            )
        else:
            if temperature is None:
                # Sorted CAL01 cases precede blind cases. Fit on out-of-fold probabilities.
                assert len(states) == len(kernel["cuts"])
                loss = [
                    np.mean([np.mean((transform(a, v) - y) ** 2) for _, y, a in states])
                    for v in TEMPERATURES
                ]
                temperature = TEMPERATURES[np.argmin(loss)]
            p = transform(p, temperature)
            validate(p, env.mask)
            frames.append(frame(s, c, p))
            print(s, c, p.sum(0).round(), flush=True)
    all_rows = pd.concat(frames).sort_values(["scenario_id", "cutoff_step", "cell_id"])
    files = {}
    for name, df in [*all_rows.groupby("scenario_id"), ("all", all_rows)]:
        path = out / f"blind_predictions_{name}.csv"
        df.to_csv(path, index=False, float_format="%.8f", lineterminator="\n")
        files[path.name] = dict(rows=len(df), sha256=digest(path))
    result = dict(
        blind_temperature=temperature,
        scores=cal,
        packets=audits,
        files=files,
        observation_model=fit,
        macro_brier={a: [np.mean([r[a][t]["brier"] for r in cal]) for t in TARGETS] for a in ARMS},
    )
    report("blackout", result, dict(filter_base=1600, k=k, bootstrap=482, reps=reps), dest)
    plots(states, result, ROOT / "figures" if dest == RESULTS else dest)


def plots(states, res, folder):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def save(name):
        plt.tight_layout()
        plt.savefig(folder / (name + ".png"), dpi=140)
        plt.close()

    fig, axes = plt.subplots(len(states), 6, figsize=(11, 2 * len(states)), squeeze=False)
    for ax, (cut, y, p) in zip(axes, states):
        for a, v in zip(ax, [y[:, 0], p[:, 0], y[:, 1], p[:, 1], y[:, 3], p[:, 3]]):
            a.imshow(v.reshape(64, 64), vmin=0, vmax=1, cmap="inferno")
            a.set_xticks([])
            a.set_yticks([])
        ax[0].set_ylabel(f"Step {cut}")
    for a, title in zip(
        axes[0],
        ["Active truth", "Active P", "Affected truth", "Affected P", "New 60m truth", "New 60m P"],
    ):
        a.set_title(title, fontsize=10)
    save("blackout_maps")
    fig, axes = plt.subplots(3, 2, figsize=(11, 7))
    for row, s in enumerate(["CAL01", "BLIND01", "BLIND02"]):
        record = res["packets"][s + "_66"]
        cov = record["coverage"]
        tr = record["trust"]
        for a, v, title in zip(
            axes[row],
            [cov.sum(1), (tr * cov).sum(1) / np.maximum(cov.sum(1), 1)],
            ["Packets", "Agreement weight"],
        ):
            im = a.imshow(
                v.T, aspect="auto", cmap="viridis", vmin=0, vmax=1 if title != "Packets" else None
            )
            a.set_yticks(range(4), res["observation_model"]["sources"])
            a.set_title(s + " · " + title)
            a.set_xticks(range(len(v)), np.arange(len(v)) * 6)
            fig.colorbar(im, ax=a)
    fig.supxlabel("Event step · six-step windows as received by step 66 (last window partial)")
    save("blackout_trust")
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.4))
    for ax, t in zip(axes, TARGETS):
        ax.plot([0, 1], [0, 1], "k--")
        for r in res["scores"]:
            n, x, y = np.array(r["belief"][t]["calibration"]).T
            ax.plot(x, y, ".-", label=r["cutoff_step"])
        ax.set_title(t)
        ax.set_xlabel("Predicted")
    axes[0].set_ylabel("Observed")
    axes[-1].legend(title="Step", fontsize=7)
    save("blackout_calibration")
