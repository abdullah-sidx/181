# Adaption AI integration

The [paired results and confidence intervals](docs/ADAPTION_INTEGRATION.md) show a mixed, inconclusive effect. See [the underlying report](results/edge_adaption.json).

## Ignition data

The uploaded prompts contain only the training partition. The service rewrote each row and scored the text. The offline command `python scripts/tasks.py adapted` restores row order, rejects conflicting holdout references, retrieves labels from frozen training IDs, and fits identical classifiers on original, serialized and enhanced features. The paired intervals resample the same validation rows for both predictors. They condition on fitted models and do not account for region-month correlation. See [the report](results/adaption_ignition.json) and [run log](docs/adaption/run_log.md).

The enhanced fields match the numerical serialization control. Higher text quality did not produce new predictive information. The raw-versus-serialized difference reflects rounding.

## Copilot

Run `python scripts/tasks.py copilot` to rebuild the wind-shift training set, the whole secondary-ignition holdout, a local random forest action-type diagnostic and offline template checks. The model does not choose targets or issue orders. The template echoes the planner. The live smoke rewrites feed a separate topic index. Run `python scripts/tasks.py topic "low water"`. Original versus augmented predictions are in [the Copilot report](results/adaption_copilot.json).

The [Invent status check](docs/adaption/invent_status.json) confirmed internal failure. No generated rows were available. Run `python scripts/tasks.py watch` for a read-only check. It stages any downloads under scratch/adaption. AutoScientist model listing succeeded. The installed create method exposes no cost-estimate parameter. No credit ceiling was entered in the overnight brief and no remote training was launched. Actual charges require dashboard confirmation. See [sources](docs/REFERENCES.md).

## Local augmentation experiment

The same Copilot command runs the simulator twice per extra training seed on the wind-shift incident. One run uses the original fleet. The other uses the smallest capacity multiplier from the sensitivity sweep. We keep the same number of initial decisions in each pair, stopping at the shorter episode. This controls sample count while excluding later decisions from longer episodes. The held-out logs stay unchanged. See [the comparison](README.md#held-out-copilot-diagnostic) and the seeds in [the report](results/adaption_copilot.json).

The original evaluation revealed a missing action type before this follow-up was designed. Treat these results as exploratory. They measure imitation of simulated orders. The experiment uses no Invent output and offers no evidence of field effectiveness.

## Release transition controls

See the [scenario-grouped comparison](docs/CORE_EVIDENCE.md#grouped-transition-control). The local experiment reproduces the raw edge model and isolates numerical rounding during training. The difference is negligible. The separate live service experiment uses a single frozen holdout. Existing weather rewrites cannot be joined to edge transitions.

The offline comparison function in src/fireline/blackout/transition_control.py accepts reviewed training-only feature mappings indexed by fold and local row position. The caller must check service lineage before use. The function rejects holdout IDs, incomplete training coverage and changes to missingness. Labels are always local. Its identity test is a software check only.

## Synthetic stress cases

The retry succeeded. A [deterministic mapper](src/fireline/blackout/invent_stress.py) classifies the private generated prompts by recognizable disruption phrases. Each combination selects matched simulator runs. Responses can reference incompatible grid rules or crew actions. Their wording is audited, but no generated instruction controls the simulator. Lexical tags can miss paraphrases and negations. No real frequency or safety claim follows from the synthetic sample.

See [profile counts and Brier shifts](docs/CORE_EVIDENCE.md#invent-stress-profiles). The public artifact includes a file digest and aggregate counts. With authorized organizer inputs, the studies command can repeat the experiment from the archived counts. Re-extracting them requires the private service output. The original failed Invent job remains in the development record.

## Predeclared transition rewrite evaluation

The service accepts instruction records. We render each training edge as a text classification example with measurements and a local identifier. The first scenario group in the existing kernel validation plan was reserved before rendering. No holdout row or identifier went into the upload. The same scenarios participated in earlier model development, so this is a held-out rewrite comparison within an existing benchmark.

The control uses original rendered prompts and the treatment uses rewritten prompts. Both arms receive the same matched training examples and local labels. Each uses the same character n-gram TF?IDF and logistic regression settings. The vocabulary is fitted separately within each training arm. We strip record codes before vectorization. The untouched holdout always uses the original format. Generated completions never become labels. A separate numerical edge model provides a reference for the value of preserving structure.

The paired bootstrap resamples entire validation scenarios. It conditions on the trained models, split and returned examples. Differences are adapted minus raw. Negative Brier and positive AUROC or average-precision differences favor adaptation. The simulator continues using the structured kernel.

For an authorized replay, preprocess the participant archive and supply the private provider export at `scratch/release-service/adapt.jsonl`. Run `python scripts/tasks.py edge-adaption` and then `python scripts/tasks.py evidence`. Neither command submits a job. Missing private files prevent refitting this optional experiment. The ordinary public verifier needs no account.
