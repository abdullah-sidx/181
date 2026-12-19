"""Smoke test verifying package scaffold imports."""

import importlib


def test_fireline_packages_importable() -> None:
    for pkg in (
        "fireline",
        "fireline.sim",
        "fireline.agents",
        "fireline.planner",
        "fireline.evaluation",
        "fireline.viz",
        "fireline.data",
        "fireline.features",
        "fireline.ml",
        "fireline.adaption",
    ):
        mod = importlib.import_module(pkg)
        assert mod is not None
