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
