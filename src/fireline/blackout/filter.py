"""Causal packet assimilation and forecasts with a shared-state ensemble."""

import numpy as np
from scipy.special import softmax
from .data import available, A
from .model import weather, summarize


def observation_model(d, exclude=None):
    cal = d["calibration_truth"]
    if exclude is not None:
        cal = cal[cal.cutoff_step != exclude]
    # Fit a fixed emission table separately from the operational packet stream.
    samples = d["thermal_packets"].merge(
        cal,
        left_on=["scenario_id", "event_step", "cell_id"],
        right_on=["scenario_id", "cutoff_step", "cell_id"],
    )
    sources = sorted(d["sensor_sources"].source_id)
    src = samples.source_id.map(dict(zip(sources, range(len(sources))))).to_numpy()
    state = (samples.burning_now + samples.affected_now).to_numpy()
    val = np.minimum((samples.thermal_value * 10).astype(int), 9).to_numpy()
    quality = (samples.quality_hint >= 0.75).to_numpy().astype(int)

    def tables(mask):
        hist = np.ones((len(sources), 3, 10)) * 0.5
        split = np.zeros((len(sources), 3, 2, 10))
        np.add.at(hist, (src[mask], state[mask], val[mask]), 1)
        np.add.at(split, (src[mask], state[mask], quality[mask], val[mask]), 1)
        hist /= hist.sum(-1, keepdims=True)
        split += 12 * hist[:, :, None, :]
        split /= split.sum(-1, keepdims=True)
        return hist, split

    lose = np.zeros((len(sources), 2))
    count = np.bincount(src, minlength=len(sources))
    for c in sorted(samples.event_step.unique()):
        m = samples.event_step.to_numpy() == c
        h, s = tables(~m)
        scores = np.stack([h[src[m], state[m], val[m]], s[src[m], state[m], quality[m], val[m]]], axis=1)
        np.add.at(lose, src[m], -np.log(scores))
    h, s = tables(np.ones(len(samples), bool))
    use = lose[:, 1] < lose[:, 0]
    emit = np.where(use[:, None, None, None], s, h[:, :, None, :])
    return dict(
        sources=sources,
        emission=emit,
        base=h,
        quality_used=use,
        counts=count,
        emission_nll=lose / np.maximum(count[:, None], 1),
    )


def observations(d, scenario, cut, obs):
    frame = available(d["thermal_packets"], scenario, cut)
    idx = frame.index_cell.to_numpy()
    time = frame.event_step.to_numpy()
    src = frame.source_id.map(dict(zip(obs["sources"], range(4)))).to_numpy()
    v = frame.thermal_value.to_numpy()
    q = (frame.quality_hint.to_numpy() >= 0.75).astype(int)
    log = np.log(obs["emission"][src, :, q, np.minimum((v * 10).astype(int), 9)])
    # Leave-source-out neighborhood agreement within three measurement steps.
    r, c = divmod(idx, 64)
    block = time // 3 * 256 + r // 4 * 16 + c // 4

    def other(weights):
        return (
            np.bincount(block, weights)[block] - np.bincount(block * 4 + src, weights)[block * 4 + src]
        )

    n = other(np.ones(len(idx)))
    conflict = np.where(n > 0, np.abs(v - other(v) / np.maximum(n, 1)), 0.25)
    region = time // 6 * 16 + r // 16 * 4 + c // 16
    group = region * 4 + src
    size = (cut // 6 + 1) * 64
    coverage = np.bincount(group, minlength=size)
    trust = np.exp(-2 * (np.bincount(group, conflict, minlength=size) + 2) / (coverage + 8))
    trust[coverage == 0] = 0
    weight = trust[group] * np.exp(-1.5 * conflict - (frame.available_step.to_numpy() - time) / 10)
    weight *= np.where(frame.saturated, 0.35, 1)
    packets = {}
    for t in np.unique(time):
        mask = time == t
        packets[t] = idx[mask], log[mask], weight[mask], v[mask]
    return packets, dict(
        coverage=coverage.reshape(-1, 16, 4),
        trust=trust.reshape(-1, 16, 4),
        packets=len(frame),
        max_arrival=int(frame.available_step.max()) if len(frame) else -1,
    )


class Filter:
    def __init__(self, env, scenario, params, k, seed):
        self.env = env
        self.env.north_response = params["north"]
        self.age = env.initial(k, scenario)
        self.duration = params["duration"]
        self.k = k
        self.rng = np.random.default_rng(seed)
        self.scale = params["scale"] * self.rng.lognormal(0, 0.08, (k, 1))
        self.logw = np.zeros((k, 64))
        self.tile = np.arange(4096) // 512 * 8 + np.arange(4096) % 64 // 8
        self.cells = self.tile.argsort().reshape(64, 64)
        self.events = 0
        self.ess = []

    def update(self, packet, weighted=True, delay=0):
        if packet is None:
            return
        idx, logs, trust, _ = packet
        age = self.age[:, idx] - delay
        state = np.where(age < 0, 0, np.where(age < self.duration, 2, 1))
        ll = logs[np.arange(len(idx)), state]
        # Temper correlated likelihoods to avoid collapse across thousands of cells.
        # Local particle weights prevent a hot packet from replacing a distant front.
        tile = self.tile[idx]
        ll *= trust if weighted else 1
        inc = np.bincount(
            (np.arange(self.k)[:, None] * 64 + tile).ravel(), ll.ravel(), minlength=self.k * 64
        ).reshape(self.k, 64)
        self.logw += inc * 0.95
        prob = softmax(self.logw, axis=0)
        ess = 1 / np.sum(prob**2, axis=0)
        self.ess.append(float(ess.mean()))
        for j in np.flatnonzero(ess < self.k / 2):
            draws = (np.arange(self.k) + self.rng.random()) / self.k
            pick = np.searchsorted(prob[:, j].cumsum(), draws).clip(0, self.k - 1)
            self.rng.shuffle(pick)
            col = self.cells[j]
            self.age[:, col] = self.age[pick[:, None], col]
            self.logw[:, j] = 0
            self.events += 1

    def mean(self, a):
        return (softmax(self.logw, axis=0)[:, self.tile] * a).sum(0).clip(0, 1)

    def step(self, wx, block=None):
        actual = np.tile(wx, (self.k, 1)).astype(float)
        actual[:, :2] += self.rng.normal(size=(self.k, 2)) * [0.6, 8.0]
        actual[:, 0] = actual[:, 0].clip(0)
        self.env.spread(self.age, actual, self.duration, self.scale, self.rng, block)

    def forecast(self, wx):
        states = summarize(self.age, self.duration)
        perturbed = np.tile(wx, (self.k, 1)).astype(float)
        change = self.rng.integers(1, 7, self.k)
        delta = self.rng.choice([-1, 1], self.k) * self.rng.uniform(60, 160, self.k)
        delta *= self.rng.random(self.k) < A["forecast_shift_probability"]
        for h in range(1, 7):
            perturbed[:, 1] += (change == h) * delta
            self.env.spread(self.age, perturbed, self.duration, self.scale, self.rng)
            if h in (3, 6):
                states.append((self.age >= 0) & ~states[1])
        return np.stack([self.mean(a) for a in states], axis=-1)


def infer(env, d, scenario, cut, obs, params, k, seed, arm="belief", inputs=None):
    wx = weather(d, scenario, cut)
    packets, audit = inputs if inputs is not None else observations(d, scenario, cut, obs)
    if arm == "latest":
        out = np.zeros((4096, 4))
        for idx, _, _, v in packets.values():
            out[idx, :2] = (v > 0.5)[:, None]
        out[~env.mask] = 0
        return out, {}
    f = Filter(env, scenario, params, k, seed)
    for t in range(cut + 1):
        if arm != "open":
            f.update(packets.get(t), arm == "belief")
        if t < cut:
            f.step(wx[t])
    out = f.forecast(wx[-1])
    return out, dict(
        **audit, wind=wx[-1].tolist(), resamples=f.events, mean_ess=np.mean(f.ess) if f.ess else k
    )
