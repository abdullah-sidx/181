# Adaption AI integration

## Ignition data

The uploaded prompts contain only the training partition. The service rewrote each row and scored the text. The offline command `python scripts/tasks.py adapted` restores row order, rejects conflicting holdout references, retrieves labels from frozen training IDs, and fits identical classifiers on original, serialized and enhanced features. The paired intervals resample the same validation rows for both predictors. They condition on fitted models and do not account for region-month correlation. See [the report](results/adaption_ignition.json) and [run log](docs/adaption/run_log.md).

The enhanced fields match the numerical serialization control. Higher text quality did not produce new predictive information. The raw-versus-serialized difference reflects rounding.

## Copilot

Run `python scripts/tasks.py copilot` to rebuild the wind-shift training set, the whole secondary-ignition holdout, a local random forest action-type diagnostic and offline template checks. The model does not choose targets or issue orders. The template echoes the planner. The live smoke rewrites feed a separate topic index. Run `python scripts/tasks.py topic "low water"`. Original versus augmented predictions are in [the Copilot report](results/adaption_copilot.json).

Synthetic generation is a separate job. Run `python scripts/tasks.py watch` for a read-only check. It stages downloads under scratch/adaption. No synthetic example enters validation. AutoScientist model listing succeeded. The installed create method exposes no cost-estimate parameter. No credit ceiling was entered in the overnight brief and no training was launched. Actual charges require dashboard confirmation. See [sources](docs/REFERENCES.md).
