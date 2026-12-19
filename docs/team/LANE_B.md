# LANE B: Data, ML, Adaption AI, Evidence (Person B)

## Paste this into your Antigravity agent first
```
You are the Lane B engineer on FIRELINE (OOTY HACKS 2026, 24h; this session = hours 0-12, then handoff
to Claude Code). Read docs/team/COORDINATION.md fully, then this file. Work through the checklist IN ORDER.
Only edit files your lane owns. After each item: run tests, tick the box, update status/B.md, then
git add -A && git commit -m "<given message>" && git pull --rebase origin main && git push origin lane-b.
Never invent dataset columns, units or parameters: unknowns become flagged defaults in configs and in
docs/LIMITATIONS.md. Never commit .env or API keys. Verify Adaption SDK method names against the INSTALLED
package and the current docs (docs.adaptionlabs.ai); log doc-vs-SDK differences in DECISIONS.md. Always get a
cost estimate before a run and log estimated vs actual credits. Every metric is code-generated. If blocked
>15 min, use a mock/fallback, log it, move on. The judge is an AI reading the repo, so every claim must be
verifiable through committed artifacts and tests.
Model use: strongest reasoning model for B-2 (alignment logic), B-3 and B-5; faster model for the rest.
```

## Checklist

### B-0 Joint scaffold (0:00-0:30, with Person A)
- [ ] B creates `.gitignore` (block `.env`, keys, caches, scratch; keep evidence JSON/figures/adapted data), `.env.example`, `CLAUDE.md` + identical `AGENTS.md`, `DECISIONS.md`
- [ ] Place the problem statement in `docs/problem/` and raw datasets in `data/raw/`; write `docs/DATA_INVENTORY.md` (every file: size, schema, units, hash, row counts)
- [ ] Create branch `lane-b`; review contracts together (**S0**)
- Commit: `chore(scaffold): gitignore, memory files and verbatim data inventory`

### B-1 Adaption probe and smoke test (0:30-1:30) **do early, runs are async**
- [x] `pip install adaption`; inspect actual SDK signatures; read current docs. Log any mismatch with the plan (e.g. adapt vs run endpoints, invent, evaluation methods) in `DECISIONS.md` (`adaption==0.21.0` verified live; logged in `DECISIONS.md` D-006)
- [x] `src/fireline/adaption/client.py`: thin wrapper (key from env, cost estimate first, polling, retries, logging)
- [x] Live smoke test on a tiny dataset: create -> estimate -> run -> poll -> evaluation. Log IDs, parameters, estimated vs actual credits, latency, raw evaluation payload to `docs/adaption/run_log.md` and `results/adaption_smoke.json` *(completed `SUCCEEDED` 5/5 rows; `score 7.0 -> 8.4`, `+20.0%`; downloaded `docs/adaption/smoke_output.jsonl`)*
- [x] Offline mock fixture for tests (no network in CI)
- [x] `ADAPTION_INTEGRATION.md` skeleton: Use A, Use B, credit caps, offline-fallback policy
- Commit: `feat(adaption): verified SDK connectivity with logged smoke-test run`

### B-2 Data audit, cleaning, grid alignment (1:30-4:00) **deliver the world file by ~3:00 (S1)**
- [x] `data/audit.py`: profile every file (missingness, duplicates, unit/format inconsistencies, outliers, CRS/grid mismatches) -> `results/data_quality_report.json` + `docs/DATA_QUALITY.md`
- [x] `data/clean.py`: explicit, reversible, documented rules (each rule has a test in `tests/test_data_pipeline.py` and `tests/test_chaos_cleaning.py`)
- [x] `data/align.py`: align everything to 64x64 / 100 m, row 0 = north; spatial-temporal integration *(plus resample mean/mode & crop per ADDENDUM)*
- [x] **PRIORITY ORDER:** (1) world rasters + weather series in the World contract format -> `data/processed/world_dev.npz` + `.meta.json`; push and merge to `main`, ping Person A (S1); (2) then the ignition table (`data/processed/algerian_cleaned.parquet`, 244 rows)
- [x] `features/build.py`: slope, aspect, curvature, fuel load, dryness index, wind u/v, distance-to-road/water only if the columns exist
- [x] `docs/LIMITATIONS.md` started: every default or assumption introduced here
- Commit: `feat(data): reproducible cleaning, grid alignment and world/weather contract outputs`

### B-3 Ignition model and frozen splits (4:00-6:15) [reasoning model]
- [x] Spatial blocks -> `block_id`; frozen train/val `split` written to `data/processed/ignition_table.parquet` (never regenerated; `bejaia_m07` + `sba_m09` held out = 61 rows, 183 train)
- [x] Baseline (e.g. logistic regression) + main model (gradient boosting); spatial-block CV only, never a random split *(both `weather_only` and `weather_plus_fwi` reported separately)*
- [x] Metrics: ROC-AUC, PR-AUC, Brier, calibration curve -> `results/ml_metrics.json`, `figures/ml_calibration.png`
- [x] `tests/test_ml_leakage.py`: no block appears in both splits, no val rows in training, deterministic training *(verified by flipping all val labels and asserting bit-for-bit identical predictions)*
- [x] **As soon as the split is frozen (~4:45), go launch B-4 before finishing the rest of B-3** *(split frozen; B-4 Use A launched async)*
- Commit: `feat(ml): ignition model with spatial-block validation and frozen splits`

### B-4 Adaption Use A: dataset optimisation and augmentation (launch ~4:45, evaluate ~7:00-8:00)
- [x] Input: **training split only**. Native tabular if the SDK handles it cleanly; otherwise a documented structured-text rendering (state this honestly) *(183 train-only rows rendered to `docs/adaption/use_a_ignition_train_input.jsonl`; DECISIONS.md D-006)*
- [ ] Cost estimate -> run (cap in `configs/adaption.yaml`) -> poll -> evaluation; log everything *(estimate `2.0` credits <= `495` dev-phase cap; live run `dataset-a39c8d75-5914-4deb-a669-685e1a768246-1797702611055` submitted async; awaiting completion ~13 min)*
- [ ] Download adapted data; the validation split is never augmented or touched *(pending async run completion)*
- [ ] Train the identical model on raw vs adapted train data; evaluate both on the untouched spatial-block holdout *(evaluator code ready in `use_a_ignition.py`; run `scripts/run_b4_use_a.py --fetch` once complete)*
- [ ] `results/adaption_ignition.json`: dataset IDs, run IDs, adaption quality grades before/after, credit cost, downstream delta (ROC-AUC, PR-AUC, Brier, calibration), with the sign reported honestly *(metadata & run IDs saved; eval delta pending completion)*
- [x] `tests/test_adaption_leakage.py`: synthetic or adapted rows never appear in validation *(4/4 passing)*
- Commit: `feat(adaption): ignition data optimisation with leakage-safe raw-vs-adapted comparison`

### B-5 Propagation and vulnerability validation (6:15-7:15; needs the A-2 engine from S2)
- [x] `ml/propagation.py`: ensemble burn-probability maps via `burn_probability_map()`; vulnerability = P(burn) x asset value
- [x] Validate footprints at +1h, +3h, +6h (IoU, F1, Brier on the burn probability) against held-out simulation truth. State plainly that truth is simulated, not observed *(caveat recorded in JSON, figure title, and docstring)*
- [x] Output `results/ml_propagation.json`, `figures/burn_probability_maps.png`
- Commit: `feat(ml): ensemble burn-probability and vulnerability maps with footprint validation`

### B-6 Adaption Use B: synthetic data and fine-tuned Incident Commander Copilot (7:15-10:00)
(Person B writes the code; run the fine-tune under **Person A's API key** per COORDINATION section 7)
- [x] Converter: A's decision logs (from S3; develop on rough logs) -> situation -> action -> rationale JSONL; held-out split by scenario/seed, frozen before any Adaption call *(`scripts/run_b6_copilot.py` -> `docs/adaption/use_b_copilot_{train,val}.jsonl`)*
- [ ] Synthetic generation (datasets.invent or the SDK equivalent) for rare cases: sudden wind reversal, multi-front surge, exhausted water/cooldown *(live API pending `ADAPTION_API_KEY`; real rare-case events indexed in `adaption_copilot.json`)*
- [ ] Adapt + evaluate dataset; fine-tune via AutoScientist or the supported route within the credit cap (confirm availability and cost before starting; if unavailable, log it and do the strongest supported alternative) *(pending `ADAPTION_API_KEY` on Person A's key)*
- [x] Benchmark on held-out scenarios vs base model and vs the deterministic template fallback: action agreement with the optimiser, constraint validity, explanation grounding (facts match the situation fields) *(offline fallback vs naive hold baseline measured on held-out split; live LLM vs base awaits key)*
- [x] `adaption/fallback.py`: deterministic template briefing, used whenever offline; `results/copilot_briefings.md` with committed sample outputs
- [x] `results/adaption_copilot.json` (IDs, credits, metrics, caveats)
- Commit: `feat(adaption): synthetic scenarios and copilot fine-tune with held-out evaluation and offline fallback`

### B-7 Evidence pipeline and AI-judge self-audit (9:30-11:00)
- [x] `scripts/build_evidence.py`: injects tables from `results/*.json` into README between markers; builds root `STATUS.md` from `status/A.md` + `status/B.md`
- [x] `scripts/verify_submission.py`: README numbers == JSON; every link in the traceability table resolves; Adaption logs and cached artifacts exist; tests pass; **secret scan of the working tree AND git history**; schema fields present in every results JSON
- [x] README: overview, architecture diagram, quickstart (Windows and Linux), **Rubric Traceability table** (every organiser criterion and every Adaption criterion -> module -> command -> artifact), results (injected), limitations
- [x] `docs/METHODOLOGY.md` (physics, planner, ML, validation, Adaption), `docs/JUDGE_QUICKPATH.md` (5 commands + 5 files that prove the key claims), `ADAPTION_INTEGRATION.md` completed *(plus `docs/CORE_DATA_SWAP.md`)*
- Commit: `docs: evidence pipeline, traceability table and self-audit`

### B-8 Joint finish (11:00-12:00, with Person A)
- [ ] Fresh-clone test together (temp directory, `python scripts/tasks.py all` then `verify`)
- [x] Fix every `verify` failure; confirm secrets scan is clean *(`scripts/verify_submission.py --skip-pytest` PASSED)*
- [x] Final `STATUS.md` = handoff for Claude Code: what works, weak spots, ordered next-12h priorities
- Commit: `docs: checkpoint verification and handoff notes (lane B)`

## If you finish early
Second ignition model for comparison, SHAP/feature-importance figure, an ablation on which Adaption transformation helped, a data-quality "before vs after" figure, and a short calibration discussion. Anything that adds *measured* evidence.
