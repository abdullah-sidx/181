"""Audit portable release outputs even when source data must stay with participants."""

import json
import numpy as np
import pandas as pd
from fireline.contracts import compute_config_hash
from .data import ROOT, RESULTS, CFG, IDS, TARGETS, CONFIGS, digest
from .dispatch import BASE, PARTIAL, LEVELS, summarize_rows
from .forecast import validate, ARMS
from .model import select


def check_exports(folder, meta, mask, cuts):
    blocks = []
    for s in ("BLIND01", "BLIND02", "all"):
        path = folder / f"blind_predictions_{s}.csv"
        a = pd.read_csv(path)
        if list(a.columns) != ["scenario_id", "cutoff_step", "cell_id", *TARGETS]:
            raise ValueError(f"Invalid export header in {s}")
        if s == "all":
            pd.testing.assert_frame_equal(a, pd.concat(blocks, ignore_index=True), check_exact=True)
        else:
            expected = pd.MultiIndex.from_product([[s], cuts, IDS])
            if not pd.MultiIndex.from_frame(a.iloc[:, :3]).equals(expected):
                raise ValueError(f"Missing, repeated or unordered checkpoint cells in {s}")
            for _, g in a.groupby("cutoff_step"):
                validate(g[TARGETS].to_numpy(), mask)
            blocks.append(a)
        if meta[path.name] != dict(rows=len(a), sha256=digest(path)):
            raise ValueError(f"Blind file hash or size changed in {s}")


def verify():
    def read(key):
        r = json.loads((RESULTS / f"{key}.json").read_text(encoding="utf8"))
        if (
            r["data_provenance"] != "core"
            or r["config_hash"] != compute_config_hash(*CONFIGS)
            or r["archive_sha256"] != CFG["sha256"]
        ):
            raise ValueError(f"Core metadata mismatch in {key}")
        return r

    archive = ROOT / CFG["archive"]
    if archive.exists() and digest(archive) != CFG["sha256"]:
        raise ValueError("Source archive changed")
    for name in ("wind_conventions", "edge_adaption", "wind_test", "invent_stress", "release_audit", "estimators", "stress", "reliability", "failure_cases", "transition_control"):
        read(name)
    if (RESULTS / "panel_review.json").exists():
        if read("panel_review")["pilot"]:
            raise ValueError("Pilot evidence cannot replace a full review")
    data = read("data_quality_report")
    for group in ("core", "bonus"):
        for key in CFG[group]:
            path = ROOT / "data/raw" / group / f"{key}.csv"
            row = data["files"][key]
            if row["unique_rows"] + row["duplicates"] != row["rows"] or (
                path.exists() and digest(path) != row["sha256"]
            ):
                raise ValueError(f"Source inventory mismatch for {key}")
    k = read("kernel")
    cuts = k["cuts"]
    if cuts != [18, 30, 42, 54, 66] or select(k["grid"]) != k["chosen"]:
        raise ValueError("Calibration grid or checkpoint mismatch")
    proof = read("causality")
    blind = {(s, c) for s in ("BLIND01", "BLIND02") for c in cuts}
    if {
        (p["scenario"], p["cutoff_step"]) for p in proof["proof"] if p["raw_equal"] and p["export_equal"]
    } != blind:
        raise ValueError("Missing future-packet counterfactual")
    mask = np.ones(4096, bool)
    mask[proof["rock_cells"]] = False
    if mask.sum() != data["burnable"]:
        raise ValueError("Rock mask mismatch")
    scores = read("blackout")
    check_exports(ROOT / "outputs", scores["files"], mask, cuts)
    for s, c in blind | {("CAL01", c) for c in cuts}:
        if scores["packets"][f"{s}_{c}"]["max_arrival"] > c:
            raise ValueError("Future packet accepted")
    if [r["cutoff_step"] for r in scores["scores"]] != cuts:
        raise ValueError("Missing CAL01 score")
    for i, r in enumerate(scores["scores"]):
        if any(r[key] != select(k["grid"], i)[key] for key in ("duration", "scale", "north")):
            raise ValueError("Leave-checkpoint-out mismatch")
    for arm in ARMS:
        actual = [np.mean([r[arm][t]["brier"] for r in scores["scores"]]) for t in TARGETS]
        np.testing.assert_allclose(scores["macro_brier"][arm], actual)
    core = read("core_comparison")
    seeds = core["seed_info"]["seeds"]
    if seeds != list(range(4100, 4130)):
        raise ValueError("Unexpected held-out seeds")
    for s in ("CAL01", "BLIND01", "BLIND02"):
        for loss in LEVELS:
            rows = [x for x in core["episodes"] if x["scenario"] == s and x.get("drop", loss) == loss]
            if sorted((x["policy"], x["seed"]) for x in rows) != sorted(
                (p, i) for p in BASE + PARTIAL for i in seeds
            ):
                raise ValueError(f"Missing pairs {s} {loss}")
            for x in rows:
                if (
                    not 0 <= x["successful_actions"] <= x["use"] <= 59
                    or not 0 <= x["burned_area_ha"] <= mask.sum()
                ):
                    raise ValueError("Impossible episode metrics")
            # Check all means, tail and paired intervals from per-seed records.
            if summarize_rows(rows) != core["summary"][s][str(loss)]:
                raise ValueError(f"Summary mismatch {s} {loss}")
            sample = [x for x in core["twins"] if x["scenario"] == s and x["drop"] == loss]
            if sorted(x["seed"] for x in sample) != seeds:
                raise ValueError("Missing synthetic twin")
    for loss in LEVELS:
        actual = np.mean([x["brier"] for x in core["twins"] if x["drop"] == loss], axis=0)
        np.testing.assert_allclose(core["dropout_brier"][str(loss)], actual)
    return "release ZIP checked" if archive.exists() else "cached evidence only, release ZIP absent"
