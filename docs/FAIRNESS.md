# Organizer dispatch audit

The assignment method accepts the current operational clock, estimated active and affected probabilities and observed wind. Only the full-state baselines and oracle are given true current masks. The twin environment uses the hidden state to generate synthetic measurements and score outcomes. Its delayed queue releases them by arrival time. Control uses a lower-cost online filter that subtracts latency from modeled burn age to approximate the state at measurement. This approximation is weaker after suppression. The checkpoint forecast separately replays the entire available history. No future measurement or random seed is passed to assignment.

All policies share a start roster and movement executor. A ready unit moves at most its speed times the step duration, retaining fractional positions. On reaching a target, a unit spends one cell of capacity even on a miss. A successful hit stops an active source before the spread update. A unit then skips the ceiling of cooldown minutes divided by step minutes in complete later intervals, without movement or refill. Targets are assigned once per decision using a rectangular linear assignment. When there are fewer targets than available units early on, idle crews approach the known ignition. Simultaneous co-location is allowed.

The nearest policy favors short travel. Static priority also weights expected ignition from fixed fuel, moisture and slope. Their observation-limited versions use recent above-threshold thermal hits with expiry and reject cells outside the physically reachable envelope. The planner weights active probability by outgoing spread toward exposed neighbors and discounts travel delay. The oracle uses the same score with exact current state. No intervention is a separate reference.

The simulator draws a fixed grid of uniforms per step with the same physical seed across arms. Twin variants share sensor random numbers and scheduled coverage. Sensor values can diverge after interventions. All decisions use that scenario's latest arrived weather. Runtime varies with hardware. The [core episode summary](../results/core_comparison.summary.md) groups trials by scenario, policy and outage rate. See `results/core_comparison.json` locally for traces.

## Historical development audit follows

# Dispatch fairness audit

## Information available

The runner passes only the current weather observation to each policy. The planner repeats it forward with zero-mean ensemble perturbations from configs/sim.yaml. This is an assumed persistence forecast. There is no local forecast-error archive for calibrating those standard deviations. A future wind shift is invisible until measured. The scenario schedule and future ignitions stay in the runner. Logs show central persistence rather than future truth. All policies see the full current fire, fleet and landscape, including perfect current moisture and burn timers. Field observability remains a limitation.

Scenario names and physical spread seeds are withheld from policy calls. Planner samples use their own dispatch namespace. Spread draws are keyed by event, seed and step. Replaying the same policy produces the same physical outcomes. Each dispatcher uses the same cloned fleet, action executor, movement limits, cooldown, charge checks and firebreak eligibility. A dry line builder under either active baseline now targets adjacent unburned fuel. The policies are trusted Python implementations, not sandboxed agents.

## Audit trail

Run python scripts/tasks.py test. The counterfactual test in tests/test_agents_fairness.py changes the future, real seed and weather while holding the first observation fixed. It also forces the whole fleet onto cooldown. The simulator invariant tests check the common spread stream. The README table reports wall time inside plan_actions per call, including idle decisions and excluding environment stepping. Concurrent workers and system load affect timings. The forecast planner spends materially more compute.

Pilot seeds 100–105 compare alternative assignments, preemption and delay. Seeds 200–211 check only the pilot winner against the original. See results/pilot.json. The earlier checkpoint used seeds 0–29. The initial overnight comparison uses seeds 1000–1029. The same scenarios remain familiar. Forecast perturbations and fleet parameters are assumptions. Signed paired intervals describe simulator draws conditional on this design.

## Final comparison

The initial overnight block exposed double wetting. It is retained at checkpoint-before-moisture. After the regression fix, the headline comparison uses seeds 2000–2029. No dispatch settings changed between these runs. The final strength sweep scales both direct knockdown and wetting. Firebreaks remain possible at zero water effectiveness. The zero-fleet case is a negative control. All break-even claims are discrete observations in the wind-shift scenario. The quick run reuses pilot seeds and writes to scratch only.

## Supplemental panel challenge

Run `python scripts/tasks.py review --quick` for a pilot written only under scratch. The full `review` command uses a separate seed range, crosses each seed with every scenario at nominal and reduced coverage, and keeps each seed together in the paired bootstrap. The ensemble variant changes particle count. Reserve and intercept each change only one dispatch rule after initial attack. Reserve drops low-confidence targets. Intercept avoids uncertain contacts outside immediate fleet reach. Exact settings are in [panel.py](../src/fireline/blackout/panel.py). The rules were revised after a pilot in which they produced identical decisions. No pilot world enters the challenge.

The challenge supplements the original experiment. Scores reflect engineering judgment with explicit promotion criteria in [the review generator](../scripts/panel_scores.py). No claim of improvement follows from a pilot. When the full result is present, verification checks the complete pairing and recomputes the intervals.
