from fireline.agents.units import instantiate_fleet
from fireline.evaluation.stats import paired_wilcoxon
from fireline.planner.assign import build_score_matrix
from fireline.planner.threat import CandidateTarget


def test_delay_only_discounts_unreachable_targets():
    unit = instantiate_fleet((64, 64))[0]
    cells = [unit.rc, (63, 0)]
    targets = [CandidateTarget(rc, "direct", 1, 0, 10, 1, 10, "test") for rc in cells]
    old = build_score_matrix([unit], targets, discount_delay=False)
    new = build_score_matrix([unit], targets)
    assert old[0, 0] == new[0, 0]
    assert old[0, 1] > new[0, 1]


def test_signed_rank_ties_cancel():
    assert paired_wilcoxon([0, 1], [1, 0])["rank_biserial"] == 0

def test_replay_matches_full_fleet_paired_results():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    text = (root / "figures/replay.html").read_text(encoding="utf8")
    payload, _ = json.JSONDecoder().raw_decode(text.split("const data=", 1)[1])
    comparison = json.loads((root / "results/comparison.json").read_text())
    rows = comparison["scenarios"][payload["scenario"]]["episodes"]
    runs = payload["runs"]
    for name, frames in runs[max(runs, key=int)].items():
        assert [f["step"] for f in frames] == list(range(len(frames)))
        matches = [row for row in rows if row["seed"] == payload["seed"] and row["policy"] == name]
        if payload["seed"] in comparison["seed_info"]["seeds"]:
            assert len(matches) == 1
            assert matches[0]["burned_area_ha"] == frames[-1]["area"]
