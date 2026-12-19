"""Lightweight cached-results viewer for FIRELINE (A-6 optional stretch goal).

Reads ONLY pre-generated JSON results, JSONL decision logs, and PNG/GIF figures.
Never runs simulations or modifies files.

Usage (optional):
    pip install streamlit
    streamlit run src/fireline/viz/app.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"
DECISION_LOG_DIR = RESULTS_DIR / "decision_logs"


def load_cached_json(name: str) -> dict[str, Any] | None:
    path = RESULTS_DIR / name
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def list_decision_logs() -> list[Path]:
    if not DECISION_LOG_DIR.exists():
        return []
    return sorted(DECISION_LOG_DIR.glob("*.jsonl"))


def load_decision_log(path: Path) -> list[dict[str, Any]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(ln) for ln in lines if ln.strip()]


def main() -> None:
    try:
        import streamlit as st
    except ImportError as exc:
        raise SystemExit(
            "streamlit is optional and not installed. Run: pip install streamlit"
        ) from exc

    st.set_page_config(page_title="FIRELINE Cached Results", layout="wide")
    st.title("FIRELINE — Cached Evaluation & Evidence Viewer")
    st.caption("Reads committed results/*.json, results/decision_logs/*.jsonl, and figures/* only.")

    comp = load_cached_json("comparison.json")
    abl = load_cached_json("ablations.json")
    sens = load_cached_json("sensitivity.json")

    if comp is not None:
        st.info(
            f"Provenance: `{comp.get('data_provenance', 'unknown')}` | "
            f"World: `{comp.get('world_source', 'unknown')}` | "
            f"Git commit: `{comp.get('git_commit', 'unknown')}` | "
            f"Seeds: `{comp.get('seed_info', {}).get('n_seeds', '?')}`"
        )

    tab_comp, tab_abl, tab_sens, tab_viz, tab_logs = st.tabs(
        ["Comparison", "Ablations", "Sensitivity", "Visual Replay", "Decision Logs"]
    )

    with tab_comp:
        if comp is None:
            st.warning("results/comparison.json not found.")
        else:
            rows = []
            for sc, data in comp.get("scenarios", {}).items():
                for pol, pdata in data.get("policies", {}).items():
                    rows.append(
                        {
                            "scenario": sc,
                            "policy": pol,
                            "burned_ha_mean": pdata["burned_area_ha"]["mean"],
                            "assets_protected_mean": pdata["assets_protected_ratio"]["mean"],
                            "containment_min_mean": pdata["containment_time_min"]["mean"],
                            "censored_frac": pdata["censored_fraction"],
                        }
                    )
            st.dataframe(rows, use_container_width=True)
        for img_name in ("comparison_burned_area.png", "comparison_assets_protected.png"):
            img = FIGURES_DIR / img_name
            if img.exists():
                st.image(str(img), caption=img_name, use_container_width=True)

    with tab_abl:
        if abl is None:
            st.warning("results/ablations.json not found.")
        else:
            img = FIGURES_DIR / "comparison_ablations.png"
            if img.exists():
                st.image(str(img), caption=img.name, use_container_width=True)
            st.json(abl.get("scenarios", {}), expanded=False)

    with tab_sens:
        if sens is None:
            st.warning("results/sensitivity.json not found.")
        else:
            img = FIGURES_DIR / "comparison_sensitivity.png"
            if img.exists():
                st.image(str(img), caption=img.name, use_container_width=True)
            st.json(sens.get("sweeps", {}), expanded=False)

    with tab_viz:
        for name in ("sim_smoke.png", "b1_vs_optimised_strip.png", "b1_vs_optimised.gif"):
            path = FIGURES_DIR / name
            if path.exists():
                st.subheader(name)
                st.image(str(path), use_container_width=True)

    with tab_logs:
        logs = list_decision_logs()
        if not logs:
            st.warning("No decision logs found in results/decision_logs/.")
        else:
            chosen = st.selectbox("Select decision log", logs, format_func=lambda p: p.name)
            records = load_decision_log(chosen)
            st.write(f"Steps recorded: {len(records)}")
            if records:
                step_idx = st.slider("Step index", 0, len(records) - 1, 0)
                rec = records[step_idx]
                st.markdown(f"**Rationale:** {rec.get('rationale_text', '')}")
                st.json(rec)


if __name__ == "__main__":
    main()
