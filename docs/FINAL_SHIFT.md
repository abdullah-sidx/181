# Single-PC handoff through the submission deadline

Keep one writer on main. Read AGENTS.md and the latest STATUS.md first. Use the checkpoint as the baseline. Check for incoming organizer files at each task boundary. On arrival, interrupt optional work and prioritize integration. Never substitute supplementary historical data for mandatory simulation inputs.

| Event hour | Task | Completion check | Suggested commit |
|---|---|---|---|
| 12–14 | Inventory raw data and specifications. Implement the actual mapping and verify orientation, weather alignment and fleet constraints. | Follow CORE_DATA_SWAP.md. Compare source samples to the loaded World. | feat(data) integrate organizer world and weather |
| 14–16 | Rebuild the comparison, sensitivity and prediction outputs. Preserve the development baseline in Git. | Confirm paired seeds, world source and independently verified units. | feat(eval) benchmark organizer scenarios |
| 16–18 | Check scratch/adaption/report.json. Inspect completed outputs and preserve untouched validation. | Report actual charges if available. Keep training deferred without an estimate within budget. | feat(adaption) evaluate completed datasets on frozen holdouts |
| 18–20 | Investigate persistent spread and resource constraints. Evaluate one change at a time on fresh seeds. | Compare against both active baselines and retain negative findings. | perf(planner) document paired response experiment |
| 20–21 | Rebuild decision logs, replay and evidence. Freeze features. | Confirm replay endpoints and source tags. Review RESULTS_AUDIT.md. | docs(evidence) publish core findings and caveats |
| 21–22 | Run all and verify from a new clone without a key. | Reproduce scenario outcomes and run verify --final. | test(submission) validate clean reproduction |
| 22–24 | Bug fixes only. Check the remote commit and organizer submission instructions. | Verify final artifacts and confirm submission separately. | fix(submission) resolve verified release blocker |

After each checklist item, update status and regenerate evidence. Stage only relevant files. Run python scripts/tasks.py verify for tests and secret scanning. Commit, then git pull --rebase origin main and git push origin main. Stop on rebase conflict. Never force-push. A passing development audit alone does not establish final eligibility.
