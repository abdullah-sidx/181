from types import SimpleNamespace
import json
import numpy as np
from fireline.blackout.data import RESULTS
from fireline.blackout.panel import Fleet, Reserve, Intercept, VARIANTS, summarize


def test_low_confidence_rule_only_after_attack(monkeypatch):
    monkeypatch.setattr(Fleet, "act", lambda self, t, p, a, b, w: a)
    a = np.array([0.3, 0.9, 0.1])
    for cls in [Reserve, Intercept]:
        planner = object.__new__(cls)
        planner.env = SimpleNamespace(xy=np.array([[3, 0], [4, 0], [0, 0]]))
        planner.ready = np.zeros(1)
        planner.capacity = np.ones(1)
        planner.speed = np.ones(1)
        planner.xy = np.zeros((1, 2))
        assert planner.act(5, "belief", a, None, None) is a
        out = planner.act(6, "belief", a, None, None)
        assert out[0] == 0 and out[1] == a[1]
        assert out[2] == (0 if cls is Reserve else 0.1)
        assert a[0] == 0.3


def test_seed_cluster_uncertainty():
    rows = [
        dict(seed=s, outcomes={arm: np.full(6, s + (arm != "baseline")) for arm in VARIANTS})
        for s in range(3)
    ]
    summary = summarize(rows)
    np.testing.assert_allclose(summary["intercept"]["ci95"], 1)
    np.testing.assert_allclose(summary["baseline"]["delta"], 0)


def test_published_panel_pairs():
    path = RESULTS / "panel_review.json"
    if not path.exists():
        return
    result = json.loads(path.read_text())
    assert not result["pilot"]
    rows = result["records"]
    unique = {(r["seed"], r["scenario"], r["drop"]) for r in rows}
    assert unique == {
        (i, s, d) for i in range(8100, 8112) for s in ("CAL01", "BLIND01", "BLIND02") for d in (0, 0.5)
    }
    assert len(unique) == len(rows)
    for arm, stats in summarize(rows).items():
        for k, v in stats.items():
            np.testing.assert_allclose(result["summary"][arm][k], v)
