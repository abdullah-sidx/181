"""Inventory actual files without guessing units or assigning dataset roles."""
import argparse
import hashlib
import json
from pathlib import Path

from fireline.data.ingest import load_any


def inventory(root):
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name == ".gitkeep" or path.name.startswith(".env"):
            continue
        with path.open("rb") as stream:
            checksum = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                checksum.update(chunk)
            digest = checksum.hexdigest()
        entry = {"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size, "sha256": digest}
        try:
            artifact = load_any(path)
            data = artifact.data
            entry["kind"] = artifact.kind
            if hasattr(data, "shape"):
                entry["shape"] = list(data.shape)
            if hasattr(data, "columns"):
                entry["columns"] = list(map(str, data.columns))
                entry["missing"] = data.isna().sum().astype(int).tolist()
            elif isinstance(data, dict):
                entry["fields"] = {str(k): list(getattr(v, "shape", ())) for k, v in data.items()}
        except Exception as exc:
            entry["review_required"] = type(exc).__name__
        yield entry


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", type=Path, required=True)
    args = parser.parse_args()
    rows = list(inventory(args.path))
    if not rows:
        parser.error("No source files found")
    print(json.dumps(rows, indent=2))
