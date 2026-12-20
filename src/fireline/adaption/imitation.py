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


def compare_training_extra(train, val, batches):
    """Match additions by seed and decision count before training either arm."""
    if not batches:
        raise ValueError("Need paired training rollouts")
    existing = {row["seed"] for row in train + val}
    train_scenarios = {row["scenario"] for row in train}
    normal, limited = [], []
    counts = {}
    for seed, (control, stress) in batches.items():
        n = min(len(control), len(stress))
        if not n or seed in existing:
            raise ValueError("Empty or reused training seed")
        for episode in (control, stress):
            if any(r["seed"] != seed or r["scenario"] not in train_scenarios for r in episode):
                raise ValueError("Augmentation must use training scenarios only")
        normal.extend(control[:n])
        limited.extend(stress[:n])
        counts[str(seed)] = n
    return {"source": "local FIRELINE simulator", "paired_decisions": counts,
            "normal": evaluate_imitation(train + normal, val),
            "limited": evaluate_imitation(train + limited, val)}


def simulate_training_extra(train, val):
    """Draw additional planner labels on the training incident only."""
    import yaml
    from fireline.agents.runner import run_episode
    from fireline.agents.units import instantiate_fleet
    from fireline.evaluation.run_eval import (
        SCENARIOS_PATH, build_scenario_inputs, load_base_world, _scale_fleet,
    )
    from fireline.planner.policy import RecedingHorizonPolicy

    cfg = yaml.safe_load(SCENARIOS_PATH.read_text(encoding="utf8"))
    ev = cfg["evaluation"]
    scenario = "wind_shift"
    world, wx, initial, spots = build_scenario_inputs(
        load_base_world()[0], cfg["scenarios"][scenario], ev["n_steps"])
    fleet = instantiate_fleet(world.shape)
    multiplier = min(cfg["sensitivity_sweeps"]["capacity_multipliers"])

    def generate(seed, scale):
        ep = run_episode(world=world, weather=wx, ignitions=initial, seed=seed,
                         policy=RecedingHorizonPolicy(**ev["planner"]), scenario=scenario,
                         units=_scale_fleet(fleet, capacity_mult=scale), n_steps=ev["n_steps"],
                         spot_ignitions=spots, log_decisions=True)
        return [record.to_dict() for record in ep.decision_records]

    batches = {s: (generate(s, 1.0), generate(s, multiplier)) for s in range(3100, 3106)}
    result = compare_training_extra(train, val, batches)
    result["capacity_multiplier"] = multiplier
    return result
