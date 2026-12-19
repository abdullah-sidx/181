"""Tests for statistical utilities and evaluation outputs schema."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from fireline.evaluation.stats import bootstrap_ci, paired_wilcoxon


def test_bootstrap_ci_and_wilcoxon() -> None:
    a = np.array([10.0, 12.0, 9.0, 11.0, 8.0, 10.5])
    b = np.array([15.0, 18.0, 14.0, 17.0, 13.0, 16.0])
    ci = bootstrap_ci(a)
    assert ci["ci_low"] <= ci["mean"] <= ci["ci_high"]

    res = paired_wilcoxon(a, b)
    assert res["n_pairs"] == 6
    assert res["mean_diff"] < 0
    assert res["p_value"] < 0.05
    assert res["cliffs_delta"] < 0

    # Zero-difference edge case
    same = paired_wilcoxon(a, a)
    assert same["n_nonzero"] == 0
    assert same["p_value"] == 1.0
    assert same["cohens_dz"] == 0.0


def test_results_json_have_provenance_and_schema_fields() -> None:
    required = {"schema_version", "generated_at", "git_commit", "seed_info", "config_hash", "data_provenance"}
    results_dir = Path(__file__).resolve().parents[1] / "results"
    for fname in ("comparison.json", "ablations.json", "sensitivity.json"):
        fpath = results_dir / fname
        if fpath.exists():
            payload = json.loads(fpath.read_text(encoding="utf-8"))
            assert required.issubset(payload.keys()), f"{fname} missing metadata keys"
            assert payload["data_provenance"] == "dev"
