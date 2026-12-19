# Judge Quickpath (`docs/JUDGE_QUICKPATH.md`)

Five commands and five files to verify FIRELINE's core claims in under 2 minutes (Windows or Linux).

---

## 5 Commands

1. **Run test suite (physics invariants, CRN, constraints, leakage, Copilot grounding):**
   ```bash
   python scripts/tasks.py test
   ```
2. **Generate simulator smoke test figure (`figures/sim_smoke.png`):**
   ```bash
   python scripts/tasks.py simulate
   ```
3. **Rebuild Copilot offline dataset, sample briefings & benchmark:**
   ```bash
   python scripts/tasks.py copilot
   ```
4. **Regenerate README injected tables and root `STATUS.md` from `results/*.json`:**
   ```bash
   python scripts/tasks.py evidence
   ```
5. **Run full AI-judge self-audit (metadata, provenance, links, numbers, secret scan):**
   ```bash
   python scripts/tasks.py verify --skip-pytest
   ```

*(Optional full end-to-end re-run including 30-seed × 4-scenario evaluation: `python scripts/tasks.py evaluate` — ~6.6 min on `world_dev.npz`.)*

---

## 5 Key Evidence Files

1. [`results/comparison.json`](../results/comparison.json) — paired Wilcoxon tests, bootstrap 95% CIs, and effect sizes across all 4 scenarios (`n=30` seeds, `data_provenance: "dev"`).
2. [`results/sensitivity.json`](../results/sensitivity.json) + [`figures/comparison_sensitivity.png`](../figures/comparison_sensitivity.png) — resource-scarcity curves (unit count, speed, water capacity) designed to survive the Hour-12 core-data swap.
3. [`figures/b1_vs_optimised_strip.png`](../figures/b1_vs_optimised_strip.png) — side-by-side spatial replay of `B1_greedy_nearest` vs `optimised_rh` on `wind_shift` (`world_dev.npz`).
4. [`results/ml_metrics.json`](../results/ml_metrics.json) + [`results/ml_propagation.json`](../results/ml_propagation.json) — frozen spatial-block ignition evaluation and ensemble burn-probability footprint validation.
5. [`results/adaption_smoke.json`](../results/adaption_smoke.json) + [`results/adaption_copilot.json`](../results/adaption_copilot.json) + [`results/copilot_briefings.md`](../results/copilot_briefings.md) — verified live Adaption SDK smoke run, honest Use A / Use B status, and zero-hallucination offline Copilot briefings.
