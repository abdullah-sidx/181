"""Physical edge geometry with a grouped transition model. Each row is a particle."""

import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.preprocessing import StandardScaler
from .data import CFG, A, world, weather_at


def fit(df):
    x = df[CFG["features"] + ["moisture_missing"]].to_numpy(float)
    y = df.ignited_next_step.to_numpy()
    groups = df.scenario_id.to_numpy()
    oof = np.zeros(len(y))
    folds = []
    for tr, va in [*GroupKFold(5).split(x, y, groups), (np.arange(len(y)), None)]:
        median = np.nanmedian(x[tr, 1])
        filled = np.nan_to_num(x, nan=median)
        scaler = StandardScaler().fit(filled[tr])
        model = LogisticRegression(max_iter=500).fit(scaler.transform(filled[tr]), y[tr])
        coef = model.coef_[0] / scaler.scale_
        bias = model.intercept_[0] - coef @ scaler.mean_
        if va is None:
            break
        assert not set(groups[tr]) & set(groups[va])
        folds.append(sorted(set(groups[va])))
        oof[va] = expit(filled[va] @ coef + bias)
    rng = np.random.default_rng(720)
    idx = [np.flatnonzero(groups == g) for g in np.unique(groups)]

    def scores(i):
        return [
            roc_auc_score(y[i], oof[i]),
            average_precision_score(y[i], oof[i]),
            np.mean((y[i] - oof[i]) ** 2),
        ]

    dist = [
        scores(np.concatenate([idx[j] for j in rng.integers(len(idx), size=len(idx))]))
        for _ in range(150)
    ]
    return dict(
        coefficients=coef,
        intercept=bias,
        median=median,
        validation_groups=folds,
        rows=len(y),
        positive_rate=y.mean(),
        metrics=dict(zip(["auc", "ap", "brier"], scores(slice(None)))),
        ci95=dict(zip(["auc", "ap", "brier"], np.percentile(dist, [2.5, 97.5], axis=0).T)),
        calibration=bins(y, oof),
    )


def bins(y, p):
    return [
        [len(p[m]), p[m].mean(), y[m].mean()]
        for j in range(10)
        if (m := (np.minimum((p * 10).astype(int), 9) == j)).any()
    ]


class Terrain:
    def __init__(self, d, model):
        w = world(d["terrain"])
        self.mask = w.flammable.ravel()
        self.start = {
            r.scenario_id: int(r.initial_ignition_cell[1:]) for r in d["scenario_catalog"].itertuples()
        }
        self.north_response = 1
        self.steps = int(d["scenario_catalog"].last_truth_step.max())
        self.id = np.arange(4096)
        self.xy = np.stack(divmod(self.id, 64), axis=1)
        offsets = np.array([(r, c) for r in (-1, 0, 1) for c in (-1, 0, 1) if r or c])
        norm = np.linalg.norm(offsets, axis=1)
        self.direction = offsets / norm[:, None]
        target = self.xy[:, None, :] + offsets
        self.dest = (target[:, :, 0] * 64 + target[:, :, 1]).clip(0, 4095)
        self.valid = ((target >= 0) & (target < 64)).all(axis=2) & self.mask[self.dest]
        dz = w.elevation.ravel()[self.dest] - w.elevation.ravel()[:, None]
        slope = np.degrees(np.arctan2(dz, 100 * norm))
        density = d["terrain"].fuel_density.to_numpy()
        a, b, c, self.wind, e, f = model["coefficients"]
        self.static = (
            model["intercept"]
            + a * density[self.dest]
            + b * w.moisture.ravel()[self.dest]
            + c * slope
            + e * 100 * norm
            + f * d["terrain"].fuel_moisture_missing.to_numpy()[self.dest]
        )
        self.units = d["resources"]

    def spread(self, age, wx, duration, scale, rng, blocked=None):
        # age -1 = untouched, 0 = newly ignited, age >= duration = spent
        k = len(age)
        p, src = np.where((age >= 0) & (age < duration))
        age[age >= 0] += 1
        rand = rng.random(age.shape, dtype=np.float32)
        if not len(src):
            return
        speed, deg, temp, rh = np.broadcast_to(wx, (k, 4)).T
        rad = np.radians(deg)
        wind = np.column_stack([self.north_response * np.cos(rad), -np.sin(rad)]) * speed[:, None]
        proj = wind @ self.direction.T
        # Add edge hazards, equivalent to independent competing arrivals.
        dest = self.dest[src]
        ok = self.valid[src] & (age[p[:, None], dest] < 0)
        if blocked is not None:
            ok &= ~blocked[dest]
        i, j = np.where(ok)
        q = p[i]
        logits = self.static[src[i], j] + self.wind * proj[q, j]
        hazard = np.logaddexp(0, logits)
        total = np.bincount(q * 4096 + dest[i, j], hazard, minlength=k * 4096).reshape(k, -1)
        weather_factor = np.clip(1 + 0.006 * (temp - 25) - 0.003 * (rh - 45), 0.65, 1.35)
        age[rand < -np.expm1(-total * scale * weather_factor[:, None])] = 0

    def initial(self, k, scenario):
        age = np.full((k, 4096), -1, np.int16)
        age[:, self.start[scenario]] = 0
        return age


def truth(d, cut):
    t = d["calibration_truth"]
    return t[t.cutoff_step == cut].sort_values("cell_id")[CFG["targets"]].to_numpy()


def weather(d, scenario, c):
    return weather_at(d["weather_packets"], d["weather"], scenario, c)[0]


def summarize(age, duration):
    return [(age >= 0) & (age < duration), age >= 0]


def simulate_grid(env, d, k):
    # Forecast from a cutoff-specific replay, never using weather after that cutoff.
    candidates = []
    cuts = sorted(d["calibration_truth"].cutoff_step.unique())
    weather_history = {cut: weather(d, "CAL01", cut) for cut in cuts}
    for duration in A["duration_steps"]:
        for scale in A["spread_scales"]:
            for sign in A["north_responses"]:
                env.north_response = sign
                losses, means, spatial = [], [], []
                for cut in cuts:
                    obs = weather_history[cut]
                    age = env.initial(k, "CAL01")
                    rng = np.random.default_rng(901)
                    for t in range(cut):
                        env.spread(age, obs[t], duration, scale, rng)
                    states = summarize(age, duration)
                    for j in range(6):
                        env.spread(age, obs[-1], duration, scale, rng)
                        if j in (2, 5):
                            states.append((age >= 0) & ~states[1])
                    pred = np.stack(states, axis=-1).sum(axis=1).mean(axis=0)
                    y = truth(d, cut).sum(axis=0)
                    spatial.append(np.mean((states[1].mean(0) - truth(d, cut)[:, 1]) ** 2))
                    losses.append(np.mean(abs(np.log((pred + 1) / (y + 1)))) + 2 * spatial[-1])
                    means.append(pred)
                candidates.append(
                    dict(
                        duration=duration,
                        scale=scale,
                        north=sign,
                        affected_brier=spatial,
                        loss=losses,
                        counts=means,
                    )
                )
                print(
                    duration,
                    scale,
                    round(np.mean(losses), 3),
                    np.array(means)[:, 1].astype(int),
                    flush=True,
                )
    return candidates


def select(grid, exclude=None):
    return min(grid, key=lambda row: np.mean([v for i, v in enumerate(row["loss"]) if i != exclude]))
