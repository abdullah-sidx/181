"""Training-only numerical transfer check on the organizer transition folds."""

import json
import numpy as np
from scipy.special import expit
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score
from .data import load, CFG, RESULTS, report


def compare(df, folds, adapted=None):
    # Optional reviewed features keyed by (fold, training row position).
    # Labels and evaluation features always come from the untouched local table.
    x = df[CFG["features"] + ["moisture_missing"]].to_numpy(float)
    y = df.ignited_next_step.to_numpy()
    groups = df.scenario_id.to_numpy()
    arms = ["raw", "serialized"]
    if adapted is not None:
        arms.append("adapted")
    pred = {a: np.zeros(len(y)) for a in arms}
    seen = np.zeros(len(y), int)
    scores = []
    for i, held in enumerate(folds):
        test = np.isin(groups, held)
        seen[test] += 1
        tr = np.flatnonzero(~test)
        original = x[tr]
        train = {"raw": original, "serialized": np.round(original, 2)}
        if adapted is not None:
            rows = adapted[i]
            if set(rows) != set(tr):
                raise ValueError("Only complete training folds may be adapted")
            values = np.asarray([rows[j] for j in tr], float)
            if (
                values.shape != (len(tr), x.shape[1] - 1)
                or np.isinf(values).any()
                or not np.array_equal(np.isnan(values), np.isnan(original[:, :-1]))
            ):
                raise ValueError("Adapted schema or missingness mismatch")
            train["adapted"] = np.column_stack([values, original[:, -1]])
        record = dict(validation_groups=len(held), rows=int(test.sum()), brier={})
        for arm, a in train.items():
            median = np.nanmedian(a[:, 1])
            clean = np.nan_to_num(a, nan=median)
            scaler = StandardScaler().fit(clean)
            model = LogisticRegression(max_iter=500).fit(scaler.transform(clean), y[tr])
            coef = model.coef_[0] / scaler.scale_
            bias = model.intercept_[0] - coef @ scaler.mean_
            pred[arm][test] = expit(np.nan_to_num(x[test], nan=median) @ coef + bias)
            record["brier"][arm] = np.mean((pred[arm][test] - y[test]) ** 2)
        scores.append(record)
    if not (seen == 1).all():
        raise ValueError("Expected one held-out score per transition")
    metrics = {
        a: dict(auc=roc_auc_score(y, p), ap=average_precision_score(y, p), brier=np.mean((p - y) ** 2))
        for a, p in pred.items()
    }
    return dict(
        folds=scores, metrics=metrics, adapted_available=adapted is not None, training_decimal_places=2
    )


def main():
    kernel = json.loads((RESULTS / "kernel.json").read_text())["model"]
    result = compare(load()["historical_transitions"], kernel["validation_groups"])
    np.testing.assert_allclose(result["metrics"]["raw"]["brier"], kernel["metrics"]["brier"])
    report("transition_control", result, {})
    print(result["metrics"])


if __name__ == "__main__":
    main()
