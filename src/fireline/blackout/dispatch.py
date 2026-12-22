"""Resource constrained feedback experiments. Only the environment owns the hidden grid."""

from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import math
import time
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.special import expit
from .data import ROOT, RESULTS, TARGETS, load, report
from .model import Terrain, weather, summarize
from .filter import Filter, observations, observation_model, infer

BASE = ("none", "nearest", "static", "oracle")
PARTIAL = ("observed", "observed_static", "belief")
LEVELS = (0, 0.25, 0.5, 0.75)


class Fleet:
    def __init__(self, env, scenario):
        self.env = env
        self.origin = env.xy[env.start[scenario]]
        self.reach = np.abs(env.xy - self.origin).max(axis=1)
        u = env.units
        self.xy = env.xy[u.start_cell.str[1:].astype(int)].astype(float)
        self.speed = u.cells_per_step.to_numpy()
        self.capacity = u.capacity_cells.to_numpy(copy=True)
        self.cool = u.cooldown_steps.to_numpy()
        self.ready = np.zeros(len(u), int)
        self.travel = np.zeros(len(u))
        self.used = 0
        self.risk = expit(env.static).mean(1)

    def act(self, t, policy, active, affected, wx):
        # No physical grid, future observations or episode seed in this interface.
        free = np.flatnonzero((self.ready <= t) & (self.capacity > 0))
        ids = np.flatnonzero((active > 0.025) & self.env.mask & (self.reach <= t))
        if not len(free) or not len(ids):
            if len(free) and t < 5:
                self.stage(free)
            return []
        dist = np.linalg.norm(self.xy[free, None, :] - self.env.xy[ids], axis=2)
        eta = dist / self.speed[free, None]
        if policy in ("nearest", "observed"):
            value = 1 / (1 + eta)
        elif policy in ("static", "observed_static"):
            value = self.risk[ids] / (1 + eta)
        else:
            # Estimated outgoing ignitions into still exposed neighbors.
            rad = np.radians(wx[1])
            vector = wx[0] * np.array([self.env.north_response * np.cos(rad), -np.sin(rad)])
            edge = expit(self.env.static[ids] + self.env.wind * (self.env.direction @ vector))
            exposed = (1 - affected[self.env.dest[ids]]) * self.env.valid[ids]
            benefit = active[ids] * (0.1 + (edge * exposed).sum(1))
            value = benefit / (1 + eta + 2 * np.maximum(eta - 1, 0))
        row, col = linear_sum_assignment(-value)
        targets = []
        for i, j in zip(row, col):
            u, cell = free[i], ids[j]
            length = dist[i, j]
            movement = min(length, self.speed[u])
            self.travel[u] += movement
            if length > 0:
                self.xy[u] += (self.env.xy[cell] - self.xy[u]) * (movement / length)
            if length <= self.speed[u]:
                targets.append(int(cell))
                self.capacity[u] -= 1
                self.ready[u] = t + 1 + self.cool[u]
                self.used += 1
        if t < 5:
            self.stage(np.delete(free, row))
        return targets

    def stage(self, units):
        for i in units:
            length = np.linalg.norm(self.xy[i] - self.origin)
            if length > 0:
                dist = min(length, self.speed[i])
                self.xy[i] += (self.origin - self.xy[i]) * (dist / length)
                self.travel[i] += dist


class Network:
    """Generate packet values from each twin, keeping empirical sampling gaps and delays."""

    def __init__(self, d, scenario, obs, seed):
        frame = d["thermal_packets"]
        p = frame[frame.scenario_id == scenario].sort_values("packet_id").reset_index(drop=True)
        rng = np.random.default_rng(seed + 110000)
        self.frame = p.copy()
        self.frame["thermal_value"] = np.nan
        self.frame["saturated"] = False
        self.obs = obs
        self.src = p.source_id.map(dict(zip(obs["sources"], range(4)))).to_numpy()
        self.cell = p.index_cell.to_numpy()
        self.q = (p.quality_hint.to_numpy() >= 0.75).astype(int)
        self.keep, self.draw, self.corrupt = rng.random((3, len(p)))
        self.event = p.groupby("event_step").indices
        self.arrival = p.groupby("available_step").indices
        self.delay = (p.available_step - p.event_step).to_numpy()
        self.v = np.zeros(len(p))

    def emit(self, t, age, duration):
        if t not in self.event:
            return
        i = self.event[t]
        a = age[self.cell[i]]
        state = np.where(a < 0, 0, np.where(a < duration, 2, 1))
        prob = self.obs["emission"][self.src[i], state, self.q[i]]
        b = (self.draw[i, None] > prob.cumsum(axis=1)).sum(1).clip(0, 9)
        self.v[i] = np.where(self.corrupt[i] < 0.04, 9 - b, b) * 0.1 + 0.05

    def receive(self, t, drop):
        if t not in self.arrival:
            return None
        i = self.arrival[t]
        i = i[self.keep[i] >= drop]
        if not len(i):
            return None
        v = self.v[i]
        likelihood = self.obs["emission"][self.src[i], :, self.q[i], (10 * v).astype(int)]
        # Online update only uses readings arriving now, with latency discount.
        cell = self.cell[i]
        region = cell // 512 * 8 + cell % 64 // 8
        count = np.bincount(region)[region] - 1
        other = (np.bincount(region, v)[region] - v) / np.maximum(count, 1)
        conflict = np.where(count > 0, np.abs(other - v), 0.25)
        weight = np.exp(-self.delay[i] / 4 - 1.4 * conflict)
        return (cell, np.log(likelihood), weight, v), self.delay[i]


def episode(env, scenario, wx, params, seed, policy, net=None, drop=0, k=16, trace=False, fleet_type=Fleet):
    env.north_response = params["north"]
    duration = params["duration"]
    age = env.initial(1, scenario)
    rng = np.random.default_rng(seed)
    fleet = fleet_type(env, scenario)
    pf = Filter(env, scenario, params, k, 199) if policy == "belief" else None
    observed = np.zeros(4096)
    observed[env.start[scenario]] = 1
    history, records, elapsed = [], [], []
    contained = None
    hits = 0
    for t in range(env.steps):
        active, affected = [x[0] for x in summarize(age, duration)]
        if policy == "none":
            history.append(np.stack([active, affected], axis=1))
        if not active.any() and contained is None:
            contained = t
        if policy in PARTIAL or policy == "none":
            net.emit(t, age[0], duration)
        if policy != "none":
            now = time.perf_counter()
            if policy in PARTIAL:
                received = net.receive(t, drop)
                observed *= 0.68
                if received:
                    packet, delay = received
                    idx, _, _, v = packet
                    possible = fleet.reach[idx] <= t - delay
                    observed[idx[possible]] = (v[possible] >= 0.65) * (0.68 ** delay[possible])
                    if pf is not None:
                        pf.update(packet, delay=delay)
                if pf is not None:
                    current, cumulative = [pf.mean(x) for x in summarize(pf.age, duration)]
                else:
                    current = cumulative = (observed > 0.28).astype(float)
            else:
                current, cumulative = active.astype(float), affected.astype(float)
            targets = fleet.act(t, policy, current, cumulative, wx[t])
            if trace:
                records.append(
                    dict(
                        step=t,
                        targets=targets,
                        positions=fleet.xy.round(3),
                        remaining=fleet.capacity.copy(),
                        ready=fleet.ready.copy(),
                        estimated_active=current.sum(),
                    )
                )
            if targets:
                hits += int(active[targets].sum())
                observed[targets] = 0
                apply(age, targets, duration)
                if pf is not None:
                    apply(pf.age, targets, duration)
            if pf is not None:
                pf.step(wx[t])
            elapsed.append(1000 * (time.perf_counter() - now))
        env.spread(age, wx[t], duration, params["scale"], rng)
    burning, burned = summarize(age, duration)
    if policy == "none":
        history.append(np.stack([burning[0], burned[0]], axis=1))
    if not burning.any() and contained is None:
        contained = env.steps
    area = int(burned.sum())
    result = dict(
        seed=seed,
        scenario=scenario,
        policy=policy,
        burned_area_ha=area,
        containment_time_min=10 * (env.steps if contained is None else contained),
        censored=contained is None,
        use=fleet.used,
        successful_actions=hits,
        travel_m=fleet.travel.sum() * 100,
        protected_ratio=1 - area / env.mask.sum(),
        decision_ms=np.mean(elapsed) if elapsed else 0.0,
        max_unit_actions=int(np.max(env.units.capacity_cells.to_numpy() - fleet.capacity)),
    )
    return result, history, records


def apply(age, targets, duration):
    v = age[:, targets]
    age[:, targets] = np.where((v >= 0) & (v < duration), duration, v)


def twin_scores(env, d, scenario, net, params, history, drop, k, cuts):
    df = net.frame.assign(thermal_value=net.v).loc[net.keep >= drop]
    inputs = dict(d, thermal_packets=df)
    scores = []
    for c in cuts:
        p, _ = infer(env, inputs, scenario, c, net.obs, params, k, 1600 + c)
        y = np.column_stack(
            [
                history[c],
                ~history[c][:, 1] & history[c + 3][:, 1],
                ~history[c][:, 1] & history[c + 6][:, 1],
            ]
        )
        scores.append(((p - y) ** 2).mean(0))
    return np.mean(scores, axis=0)


@lru_cache(maxsize=1)
def release():
    d = load()
    return d, observation_model(d)


@lru_cache(maxsize=3)
def stream(scenario):
    d, _ = release()
    # Reconstruct the latest available station consensus at each decision.
    return np.stack([weather(d, scenario, t)[-1] for t in range(72)])


def trial(args):
    scenario, seed, kernel, quick, trace = args
    d, obs = release()
    env = Terrain(d, kernel["model"])
    params = kernel["chosen"]
    wx = stream(scenario)
    net = Network(d, scenario, obs, seed)
    k = 6 if quick else 16
    rows, twins, logs = [], [], []
    for policy in BASE:
        result, h, _ = episode(env, scenario, wx, params, seed, policy, net)
        rows.append(result)
        if policy == "none":
            history = h
    for drop in LEVELS:
        score = twin_scores(
            env, d, scenario, net, params, history, drop, k, [30] if quick else kernel["cuts"]
        )
        twins.append(dict(scenario=scenario, seed=seed, drop=drop, brier=score))
        for policy in PARTIAL:
            keep = trace and drop == 0 and policy == "belief"
            r, _, events = episode(env, scenario, wx, params, seed, policy, net, drop, k, keep)
            r["drop"] = drop
            rows.append(r)
            if keep:
                logs = events
    return rows, twins, logs


def summarize_rows(rows):
    from fireline.evaluation.stats import bootstrap_ci

    by = {}
    for policy in BASE + PARTIAL:
        group = [x for x in rows if x["policy"] == policy]
        by[policy] = {
            key: np.mean([x[key] for x in group])
            for key in (
                "burned_area_ha",
                "containment_time_min",
                "censored",
                "use",
                "successful_actions",
                "travel_m",
                "protected_ratio",
                "decision_ms",
            )
        }
        by[policy]["tail_ha"] = np.mean(
            sorted([x["burned_area_ha"] for x in group], reverse=True)[: math.ceil(len(group) / 10)]
        )
    ref = {(r["scenario"], r["seed"], r["policy"]): r["burned_area_ha"] for r in rows}
    for policy in by:
        keys = sorted((s, i) for s, i, p in ref if p == policy)
        for other in ("none", "nearest", "static", "observed", "observed_static", "oracle"):
            delta = [ref[s, i, policy] - ref[s, i, other] for s, i in keys]
            by[policy]["vs_" + other] = bootstrap_ci(delta)
    return by


def evaluate(env, d, kernel, quick, dest):
    seeds = [750] if quick else list(range(4100, 4130))
    scenarios = d["scenario_catalog"].scenario_id.tolist()
    trials = [(s, i, kernel, quick, i == seeds[0]) for s in scenarios for i in seeds]
    rows, twins, traces = [], [], {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for i, (episodes, scores, trace) in enumerate(pool.map(trial, trials)):
            rows.extend(episodes)
            twins.extend(scores)
            if trace:
                traces[episodes[0]["scenario"]] = trace
            print("dispatch", i + 1, "of", len(trials), flush=True)
    summary = {
        s: {
            str(loss): summarize_rows(
                [r for r in rows if r["scenario"] == s and r.get("drop", loss) == loss]
            )
            for loss in LEVELS
        }
        for s in scenarios
    }
    transfer = {
        str(loss): np.mean([r["brier"] for r in twins if r["drop"] == loss], axis=0) for loss in LEVELS
    }
    report(
        "core_comparison",
        dict(episodes=rows, twins=twins, summary=summary, dropout_brier=transfer, traces=traces),
        dict(seeds=seeds, network_offset=110000, particles=6 if quick else 16, planner_seed=199),
        dest,
    )
    charts(summary, transfer, ROOT / "figures" if dest == RESULTS else dest)


def charts(summary, transfer, folder):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for i, t in enumerate(TARGETS):
        ax[0].plot(np.array(LEVELS) * 100, [v[i] for v in transfer.values()], "o-", label=t)
    ax[0].set(
        xlabel="Thermal packets removed (%)",
        ylabel="Mean Brier score",
        title="Twin reconstruction and forecast",
    )
    ax[0].legend(fontsize=8)
    for policy in ("observed", "observed_static", "belief", "oracle"):
        ax[1].plot(
            np.array(LEVELS) * 100,
            [np.mean([s[str(v)][policy]["burned_area_ha"] for s in summary.values()]) for v in LEVELS],
            "o-",
            label=policy,
        )
    ax[1].set(
        xlabel="Thermal packets removed (%)",
        ylabel="Mean affected area (ha)",
        title="Intervention under missing observations",
    )
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(folder / "core_dispatch.png", dpi=140)
    plt.close(fig)
