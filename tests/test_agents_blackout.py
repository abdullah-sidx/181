from types import SimpleNamespace
import numpy as np
import pandas as pd
from fireline.blackout.data import clean
from fireline.blackout.dispatch import Fleet, apply


def test_exact_speed_capacity_distinct_targets_and_cooldown():
    rows = pd.DataFrame(
        [["U1", "C0000", 85, 1, 35], ["U2", "C0001", 90, 2, 45]],
        columns=["unit_id", "start_cell", "speed_m_per_min", "capacity_cells", "cooldown_min"],
    )
    units, _ = clean("resources", rows)
    assert units.cells_per_step.tolist() == [8.5, 9.0]
    assert units.cooldown_steps.tolist() == [4, 5]
    env = SimpleNamespace(
        units=units,
        xy=np.stack(divmod(np.arange(4096), 64), axis=1),
        start={"x": 10},
        static=np.zeros((4096, 8)),
        mask=np.ones(4096, bool),
    )
    fleet = Fleet(env, "x")
    p = np.zeros(4096)
    p[[11, 12]] = 1
    assert fleet.act(5, "nearest", p, p, None) == []
    np.testing.assert_allclose(fleet.travel, [8.5, 9.0])
    actions = fleet.act(6, "nearest", p, p, None)
    assert sorted(actions) == [11, 12] and fleet.used == 2
    for t in range(7, 12):
        assert fleet.act(t, "nearest", p, p, None) == []
    assert len(fleet.act(12, "nearest", p, p, None)) == 1
    assert fleet.used == 3
    assert fleet.act(40, "nearest", p, p, None) == []


def test_suppression_only_hits_active_cells():
    state = np.array([[-1, 0, 3, 7], [-1, 2, -1, 8]])
    apply(state, [0, 1, 2, 3], 5)
    np.testing.assert_array_equal(state, [[-1, 5, 5, 7], [-1, 5, -1, 8]])
