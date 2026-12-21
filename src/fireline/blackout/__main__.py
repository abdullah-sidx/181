import sys
from .data import CACHE, ROOT, RESULTS, load, prepare, report
from .model import fit, simulate_grid, select, truth, Terrain
import json


def main():
    command = sys.argv[1]
    quick = "--quick" in sys.argv
    dest = ROOT / "scratch/blackout" if quick else RESULTS
    dest.mkdir(exist_ok=True, parents=True)
    if command in ("data", "blackout") or not (CACHE / "thermal_packets.parquet").exists():
        prepare(dest)
    if command == "data":
        return
    d = load()
    path = dest / "kernel.json"
    if quick and command in ("forecast", "dispatch") and (RESULTS / "kernel.json").exists():
        path = RESULTS / "kernel.json"
    if command in ("kernel", "blackout") or not path.exists():
        m = fit(d["historical_transitions"])
        n = 3 if quick else 16
        g = simulate_grid(Terrain(d, m), d, n)
        cuts = sorted(d["calibration_truth"].cutoff_step.unique())
        report(
            "kernel",
            dict(model=m, grid=g, chosen=select(g), cuts=cuts, truth=[truth(d, c).sum(0) for c in cuts]),
            dict(fit=720, grid=901, particles=n),
            dest,
        )
    kernel = json.loads(path.read_text())
    env = Terrain(d, kernel["model"])
    if command in ("forecast", "blackout"):
        from .forecast import benchmark

        benchmark(env, d, kernel, quick, dest)
    if command in ("dispatch", "blackout"):
        from .dispatch import evaluate

        evaluate(env, d, kernel, quick, dest)
    if not quick:
        if command in ("blackout", "forecast"):
            from .audit import main as audit

            audit()
        if (
            command in ("blackout", "forecast", "dispatch")
            and (RESULTS / "core_comparison.json").exists()
            and (RESULTS / "blackout.json").exists()
        ):
            from .viewer import main as dashboard

            dashboard()


if __name__ == "__main__":
    main()
