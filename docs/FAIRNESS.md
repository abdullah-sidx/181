# Dispatch fairness audit

## Information available

The runner passes only the current weather observation to each policy. The planner repeats it forward with zero-mean ensemble perturbations from configs/sim.yaml. This is an assumed persistence forecast. There is no local forecast-error archive for calibrating those standard deviations. A future wind shift is invisible until measured. The scenario schedule and future ignitions stay in the runner. Logs show central persistence rather than future truth. All policies see the full current fire, fleet and landscape, including perfect current moisture and burn timers. Field observability remains a limitation.

Scenario names and physical spread seeds are withheld from policy calls. Planner samples use their own dispatch namespace. Spread draws are keyed by event, seed and step. Replaying the same policy produces the same physical outcomes. Each dispatcher uses the same cloned fleet, action executor, movement limits, cooldown, charge checks and firebreak eligibility. A dry line builder under either active baseline now targets adjacent unburned fuel. The policies are trusted Python implementations, not sandboxed agents.

## Audit trail

Run python scripts/tasks.py test. The counterfactual test in tests/test_agents_fairness.py changes the future, real seed and weather while holding the first observation fixed. It also forces the whole fleet onto cooldown. The simulator invariant tests check the common spread stream. The README table reports wall time inside plan_actions per call, including idle decisions and excluding environment stepping. Concurrent workers and system load affect timings. The forecast planner spends materially more compute.

Pilot seeds 100–105 compare alternative assignments, preemption and delay. Seeds 200–211 check only the pilot winner against the original. See results/pilot.json. The earlier checkpoint used seeds 0–29. The initial overnight comparison uses seeds 1000–1029. The same scenarios remain familiar. Forecast perturbations and fleet parameters are assumptions. Signed paired intervals describe simulator draws conditional on this design.

## Final comparison

The initial overnight block exposed double wetting. It is retained at checkpoint-before-moisture. After the regression fix, the headline comparison uses seeds 2000–2029. No dispatch settings changed between these runs. The final strength sweep scales both direct knockdown and wetting. Firebreaks remain possible at zero water effectiveness. The zero-fleet case is a negative control. All break-even claims are discrete observations in the wind-shift scenario. The quick run reuses pilot seeds and writes to scratch only.
