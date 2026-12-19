"""Local action-class imitation diagnostic. Never issues simulator commands."""
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import make_pipeline


def examples(records):
    for row in records:
        s = row["situation"]
        front = s["fire_front_summary"]
        actions = {a["unit_id"]: a["action"] for a in row["actions"]}
        for unit in s["units"]:
            # No action, score, reason, seed, time, scenario or unit identifier as a feature.
            yield (dict(type=unit["type"], cooldown=unit["cooldown_left"], water=unit["water_left"],
                        available=int(unit["available"]), row=unit["rc"][0], col=unit["rc"][1],
                        burning=front["burning_cells"], burned=front["burned_cells"],
                        wind=s["wind_now"]["speed_ms"]), actions[unit["id"]])


def evaluate_imitation(train, val):
    if {r["scenario"] for r in train} & {r["scenario"] for r in val}:
        raise ValueError("Hold out an entire scenario")
    x, y = zip(*examples(train))
    v, truth = zip(*examples(val))
    model = make_pipeline(DictVectorizer(), RandomForestClassifier(n_estimators=100, random_state=42))
    pred = model.fit(x, y).predict(v)
    active = np.array([r["available"] for r in v], dtype=bool)
    report = {"training_actions": len(y), "validation_actions": len(v),
              "unseen_classes": sorted(set(truth)-set(y)), "available": int(active.sum())}
    for key, guess in {"always_hold": np.repeat("hold", len(v)), "forest": pred}.items():
        report[key] = {"action_type_accuracy": accuracy_score(truth, guess),
                       "macro_f1": f1_score(truth, guess, average="macro", zero_division=0),
                       "available_accuracy": accuracy_score(np.array(truth)[active], guess[active]) if active.any() else None,
                       "orders_when_unavailable": int(((guess != "hold") & ~active).sum())}
    return report
