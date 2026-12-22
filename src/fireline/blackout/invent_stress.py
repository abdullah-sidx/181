"""Map private Invent prompts to public stress profiles. Never execute generated advice."""

import json, re, hashlib
from collections import Counter
from pathlib import Path
import numpy as np
from .data import RESULTS, ROOT, TARGETS, report

PATTERNS = {
    "wind": r"\b(?:revers\w*|shift\w*|veer\w*|gust\w*|wind change\w*)\b",
    "conflict": r"\b(?:conflict\w*|disagree\w*|contradict\w*|inconsistent|discrepanc\w*)\b",
    "outage": r"\b(?:outage\w*|offline|silent|blackout|lost|missing|unavailable|down|fail\w*)\b",
}
ARMS = {0: "matched", 1: "rotated_forecast", 2: "sensor_bias", 4: "sector_outage", 7: "combined"}


def classify(prompt):
    # Exclude crew cooldown wording from the outage detector.
    text = re.sub(r"cool(?:ing)?[ -]?down", "", prompt, flags=re.I)
    return sum(1 << i for i, expr in enumerate(PATTERNS.values()) if re.search(expr, text, re.I))


def inventory(path):
    prompts = set()
    counts = Counter()
    acknowledged = 0
    total = 0
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        r = json.loads(line)
        text = r["enhanced_prompt"].strip()
        answer = r["enhanced_completion"].strip()
        if not text or not answer:
            raise ValueError("Missing synthetic fields")
        total += 1
        key = " ".join(text.lower().split())
        if key in prompts:
            continue
        prompts.add(key)
        acknowledged += int(bool(re.search("uncertain", answer, re.I)))
        counts[classify(text)] += 1
    return dict(
        rows=total,
        unique=len(prompts),
        uncertainty_mentions=acknowledged,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        counts=[counts[i] for i in range(8)],
    )


def main():
    from .studies import Terrain, twin, replay, observations, observation_model, validate, load

    private = ROOT / "scratch/release-service/invent.jsonl"
    read = lambda key: json.loads((RESULTS / (key + ".json")).read_text())
    profile = inventory(private) if private.exists() else read("invent_stress")["profile"]
    weights = np.array(profile["counts"]) / profile["unique"]
    data = load()
    obs = observation_model(data)
    wrong = dict(obs, emission=0.65 * obs["emission"] + 0.35 * obs["emission"][..., ::-1])
    kernel = read("kernel")
    study = read("estimators")
    original = {r["world_seed"]: r["brier"] for r in read("stress")["records"]}
    env = Terrain(data, kernel["model"])
    records = []
    for case in study["records"]:
        if case["kind"] != "twin":
            continue
        s, c, seed = case["scenario"], case["cut"], case["world_seed"]
        params = kernel["chosen"]
        frame, wx, y = twin(env, data, obs, params, s, seed, c, case["shift"], case["degrees"])
        outage = frame[(frame.index_cell % 64 < 32) == (frame.event_step // 8 % 2 == 0)]
        biased = wx.copy()
        biased[-1, 1] += 90
        scores = np.zeros((8, 4))
        for i in range(8):
            if i in ARMS:
                scores[i] = original[seed][ARMS[i]]
                continue
            packets, _ = observations(
                {"thermal_packets": outage if i & 4 else frame}, s, c, wrong if i & 2 else obs
            )
            p = replay(
                env,
                s,
                params,
                study["seed_info"]["twin_particles"],
                case["seed"],
                biased if i & 1 else wx,
                packets,
                "particle",
            )
            validate(p, env.mask)
            scores[i] = ((p - y) ** 2).mean(0)
        records.append(dict(seed=seed, brier=scores))
    scores = np.array([r["brier"] for r in records])
    diff = (scores.mean(2) @ weights) - scores[:, 0, :].mean(1)
    idx = np.random.default_rng(771).integers(len(records), size=(2000, len(records)))
    report(
        "invent_stress",
        dict(
            profile=profile,
            targets=TARGETS,
            flags=list(PATTERNS),
            records=records,
            means=scores.mean(0),
            weighted=weights @ scores.mean(0),
            delta=diff.mean(),
            ci95=np.percentile(diff[idx].mean(1), [2.5, 97.5]),
        ),
        dict(bootstrap=771, resamples=len(idx)),
    )
    print(profile["counts"], diff.mean(), flush=True)


if __name__ == "__main__":
    main()
