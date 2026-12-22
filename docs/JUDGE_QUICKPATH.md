# Final evaluation

See the [dashboard screenshot](../figures/blackout.preview.png). After cloning, open `figures/blackout.html` locally in a browser. [The prediction files](../outputs/FORMAT_NOTE.md) are ready for format review. Run python scripts/tasks.py verify --final after setup. The [report](CORE_EVIDENCE.md) separates CAL01 validation, blind inference and simulated dispatch. See [rebuild instructions](CORE_DATA_SWAP.md) for local access to the participant archive.

## Historical checkpoint instructions below

# Reproduce the checkpoint

From the repository root with Python dependencies installed, run

    python scripts/tasks.py verify
    python scripts/tasks.py evaluate --quick
    python scripts/tasks.py topic "water tank nearly empty"

The quick run writes only to scratch/quick. Compare its scenario structure with [the episode summary](../results/comparison.summary.md). Seed counts differ. For a full offline regeneration run

    python scripts/tasks.py all
    python scripts/tasks.py verify

Read the [results audit](RESULTS_AUDIT.md), inspect the [replay frames](../figures/b1_vs_optimised_strip.png), and compare [Adaption inputs and predictions](../results/adaption_copilot.json). The cached examples are sufficient for offline reproduction. No API key is needed.

This checkpoint uses development data. The [swap runbook](CORE_DATA_SWAP.md) identifies the outstanding organizer integration.
See the [historical dashboard screenshot](../figures/replay.preview.png). Open `figures/replay.html` locally to compare dispatch and fleet choices. The stricter python scripts/tasks.py verify --final check rejects development-only comparison results. It is expected to fail until the core swap.
