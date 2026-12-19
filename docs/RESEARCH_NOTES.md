# Research decisions

Sources and data attribution appear in [References](REFERENCES.md).

## Physical interpretation

The engine treats spread as a random edge event. A rate in metres per minute times step duration divided by edge length is dimensionless. Incoming rates add before converting the hazard to ignition probability. The dry, level, windless limit is tested against independent cardinal, diagonal and convergent-edge calculations. FIRELINE uses the Rothermel moisture cubic on the receptor. Rothermel uses the fuel moisture ratio to damp reaction intensity. Our directional exponential factors multiply a nominal spread rate. Published Rothermel factors use packing and particle properties, including a power of midflame wind and a term proportional to squared slope tangent. Missing fuel-bed specifications make substituting those coefficients indefensible.

The original Anderson curve does not return a circular footprint at zero wind. The Finney adjustment subtracts the intercept excess. The ELMFIRE implementation also caps elongation. The diagnostic in fireline.evaluation.ellipse converts assumed effective midflame speed to mph, measures crosswind and downwind occupied spans on flat homogeneous terrain, and compares their ratio to the adjusted curve. It also reports the eastmost displacement per minute. The measured head accelerates, yet modeled footprints stay too round. A Moore-neighborhood update can move at most one cardinal cell along a given axis per tick. Rates near that ceiling need finer temporal integration. No equivalent measured fuel bed is available to certify the absolute rate. Treat the shape discrepancy as a failed external consistency check. Do not insert a perimeter-scale axis ratio into a local edge probability.

Richards-style moving perimeter methods in FARSITE and level-set propagation in ELMFIRE offer finer directional geometry. Replacing the engine would invalidate existing suppression tests. Keep the cellular approach and the explicit shape diagnostic. A satellite transfer test addresses a different question. See [observations](OBSERVATIONS.md) and the README for its unfavorable calibration result. Daily detections cannot validate ten-minute arrival times.

## Dispatch

The fleet is dispatched repeatedly to evolving targets. There is no verified road graph or depot/refill service specification for vehicle routing. Pilot comparisons use the same threat calculation with different assignment and preemption rules. Greedy assignment won the small pilot, then lost on independent confirmation. Retain Hungarian dispatch. The idea of rolling reallocation survives. A full tree of joint unit actions and a learned control policy both need a substantially larger simulator budget and validated training distribution. Neither is justified by the pilot. The current planner predicts uncontrolled spread and assigns targets heuristically. It does not simulate every candidate intervention.

## Evaluation and submission

Use mean squared probability error for a binary event, reliability bins to expose overconfidence and average precision for rare detections. A separate CRPS would be redundant for Bernoulli forecasts. Pair strategies by physical seed. Report the empirical worst decile alongside mean area. This is a descriptive tail statistic. No assertion of optimal risk control follows. Preserve all seed outcomes, all losses, censored episodes and command costs. A grader can rerun assertions and inspect file provenance. No access to the event evaluator or its weights is assumed.

## Adaption

The service scores rewritten text, whereas ignition models consume numerical fields. Retain row IDs, recover source labels from frozen training data and compare the exact same models on raw, serialized and enhanced inputs. Identical feature matrices explain the lack of gain. Offline topic retrieval is a separate diagnostic using completed rewrites. Synthetic examples require validation before training. For an approved training run, freeze an entire unseen scenario, compare the same base checkpoint before and after tuning and validate output schema, unit availability, target coordinates and factual support. A copied template is only a formatter test. No paid custom evaluation or training was submitted. The SDK estimate path for adaptive data does not establish a training quote.
