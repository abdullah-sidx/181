"""Rebuild blind outputs without putting the published files at risk."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .check import check_exports
from .data import RESULTS, ROOT, load, prepare
from .forecast import benchmark
from .model import Terrain


def main():
    work = ROOT / "scratch"
    work.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=work, prefix="blind-replay-") as tmp:
        dest = Path(tmp)
        prepare(dest)
        data = load()
        kernel = json.loads((RESULTS / "kernel.json").read_text())
        approved = json.loads((RESULTS / "blackout.json").read_text())
        env = Terrain(data, kernel["model"])
        benchmark(env, data, kernel, False, dest)
        # The same checks cover the regenerated and submitted copies. Changed
        # predictions require a separate, reviewed replacement decision.
        for folder in (dest / "outputs", ROOT / "outputs"):
            check_exports(folder, approved["files"], env.mask, kernel["cuts"])
        print("All regenerated CSVs match the approved exports byte for byte.")


if __name__ == "__main__":
    main()
