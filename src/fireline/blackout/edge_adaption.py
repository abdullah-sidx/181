"""Training-only release experiment with a frozen, scenario-disjoint holdout."""

import json
import numpy as np
from .data import CFG, RESULTS, ROOT, load, report

WORK = ROOT / "scratch/release-service"
FIELDS = CFG["features"]


def partition(df, groups):
    valid = df.scenario_id.isin(groups)
    train = df.loc[~valid].reset_index(drop=True)
    test = df.loc[valid].reset_index(drop=True)
    if set(train.scenario_id) & set(test.scenario_id) or not len(train) or not len(test):
        raise ValueError("Invalid grouped split")
    return train, test


def rows():
    groups = json.loads((RESULTS / "kernel.json").read_text())["model"]["validation_groups"][0]
    return partition(load()["historical_transitions"], groups)


def render(train):
    for i, row in enumerate(train.to_dict("records")):
        values = ", ".join(
            f"{name}={row[name]:.4f}" if np.isfinite(row[name]) else f"{name}=missing" for name in FIELDS
        )
        yield dict(
            prompt=f"Simulated wildfire edge E{i:05d}. {values}. Predict whether the neighbor ignites next step. Preserve the record code, field names and measurements.",
            completion="ignites" if row["ignited_next_step"] else "does not ignite",
        )


def prepare_training():
    train, test = rows()
    WORK.mkdir(parents=True, exist_ok=True)
    with (WORK / "train.jsonl").open("w", encoding="utf8", newline="\n") as f:
        for row in render(train):
            f.write(json.dumps(row) + "\n")
    print(
        "Training and holdout",
        len(train),
        len(test),
        train.scenario_id.nunique(),
        test.scenario_id.nunique(),
    )


def align(train, records, *, quarantine=None):
    """Join by the exact unmodified input. Never learn labels from generated outputs."""
    import re

    templates = {v["prompt"]: i for i, v in enumerate(render(train))}
    if len(templates) != len(train):
        raise ValueError("Ambiguous original prompts")
    matched = {}
    duplicates = set()
    for record in records:
        original = record.get("prompt", "")
        if original not in templates:
            raise ValueError("Unknown source prompt")
        i = templates[original]
        if i in matched:
            duplicates.add(i)
            continue
        text = record.get("enhanced_prompt", "")
        if not isinstance(text, str) or not text.strip():
            continue
        if any(int(code) != i for code in re.findall(r"\bE(\d{5})\b", text)):
            if quarantine is None:
                raise ValueError("Conflicting training ID")
            quarantine.add(i)
            duplicates.add(i)
            continue
        matched[i] = text
    for i in duplicates:
        matched.pop(i, None)
    return matched


def train_text(prompts, y, holdout):
    import re
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    def strip_id(text):
        return re.sub(r"\bE\d{5}\b", "", text)

    encoder = TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=30000, sublinear_tf=True
    )
    x = encoder.fit_transform([strip_id(p) for p in prompts])
    model = LogisticRegression(C=4, max_iter=500).fit(x, y)
    return model.predict_proba(encoder.transform([strip_id(p) for p in holdout]))[:, 1]


def physical(train, test):
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression

    x = train[FIELDS + ["moisture_missing"]].to_numpy(dtype=float)
    h = test[FIELDS + ["moisture_missing"]].to_numpy(dtype=float)
    med = np.nanmedian(x[:, 1])
    scale = StandardScaler().fit(np.nan_to_num(x, nan=med))
    model = LogisticRegression(max_iter=500).fit(
        scale.transform(np.nan_to_num(x, nan=med)), train.ignited_next_step
    )
    return model.predict_proba(scale.transform(np.nan_to_num(h, nan=med)))[:, 1]


def interval(y, groups, a, b, seed=424, n=1200):
    from sklearn.metrics import roc_auc_score, average_precision_score

    ids = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    rng = np.random.default_rng(seed)

    def score(idx, p):
        t = y[idx]
        s = p[idx]
        return np.array([((t - s) ** 2).mean(), roc_auc_score(t, s), average_precision_score(t, s)])

    base = score(slice(None), a)
    revised = score(slice(None), b)
    diffs = []
    for draw in rng.integers(len(ids), size=(n, len(ids))):
        idx = np.concatenate([ids[j] for j in draw])
        if np.unique(y[idx]).size == 2:
            diffs.append(score(idx, b) - score(idx, a))
    return dict(
        raw=base,
        adapted=revised,
        delta=revised - base,
        ci95=np.percentile(diffs, [2.5, 97.5], axis=0),
        draws=len(diffs),
    )


def evaluate(path):
    import hashlib
    from threadpoolctl import threadpool_limits

    train, test = rows()
    records = [json.loads(s) for s in path.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    quarantine = set()
    matched = align(train, records, quarantine=quarantine)
    ids = sorted(matched)
    labels = train.ignited_next_step.to_numpy()[ids]
    if len(np.unique(labels)) != 2:
        raise ValueError("No complete two-class training sample")
    originals = list(render(train))
    raw = [originals[i]["prompt"] for i in ids]
    revised = [matched[i] for i in ids]
    valid = [r["prompt"] for r in render(test)]
    with threadpool_limits(limits=1):
        a = train_text(raw, labels, valid)
        b = train_text(revised, labels, valid)
        structured = physical(train, test)
    y = test.ignited_next_step.to_numpy()
    groups = test.scenario_id.to_numpy()
    effect = interval(y, groups, a, b)
    from sklearn.metrics import roc_auc_score, average_precision_score

    report(
        "edge_adaption",
        dict(
            training_groups=train.scenario_id.nunique(),
            holdout_groups=test.scenario_id.nunique(),
            groups=sorted(set(groups)),
            training_rows=len(train),
            holdout_rows=len(test),
            output_rows=len(records),
            paired_rows=len(ids),
            quarantined_conflicts=len(quarantine),
            changed_prompts=sum(x != z for x, z in zip(raw, revised)),
            metrics=["Brier", "AUROC", "Average precision"],
            effect=effect,
            structured=[
                ((structured - y) ** 2).mean(),
                roc_auc_score(y, structured),
                average_precision_score(y, structured),
            ],
            source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        ),
        dict(cluster_bootstrap=424, draws=1200),
    )
    print("paired rows", len(ids), "effect", effect)


if __name__ == "__main__":
    import sys

    if "--prepare" in sys.argv:
        prepare_training()
    elif (WORK / "adapt.jsonl").is_file():
        evaluate(WORK / "adapt.jsonl")
    else:
        raise SystemExit("Private service export required. Use verify for public evidence. See ADAPTION_INTEGRATION.md.")
