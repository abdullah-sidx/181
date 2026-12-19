"""Optional extraction from Huot et al., CC BY 4.0, TheRootOf3 Zarr mirror."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import yaml
from numcodecs import blosc

root = Path(__file__).resolve().parents[1]
cfg = yaml.safe_load((root / "configs/transfer.yaml").read_text(encoding="utf8"))
source = root / "scratch/test.zarr.zip"
if hashlib.sha256(source.read_bytes()).hexdigest() != cfg["source_sha256"]:
    raise ValueError("Unexpected test archive")
arrays = {}
with ZipFile(source) as archive:
    for field in ("PrevFireMask", "FireMask", "elevation"):
        prefix = f"test.zarr/{field}/"
        meta = json.loads(archive.read(prefix + ".zarray"))
        count, h, w = meta["chunks"]
        n = cfg["sample_size"]
        assert n <= count and meta["shape"][1:] == [64, 64]
        out = np.empty((n, 64, 64), dtype=meta["dtype"])
        for i in range(64 // h):
            for j in range(64 // w):
                chunk = blosc.decompress(archive.read(prefix + f"0.{i}.{j}"))
                tile = np.frombuffer(chunk, dtype=meta["dtype"]).reshape(count, h, w)
                out[:, i*h:(i+1)*h, j*w:(j+1)*w] = tile[:n]
        if field.endswith("Mask") and not np.isin(out, [-1, 0, 1]).all():
            raise ValueError("Unrecognized mask values")
        arrays[field] = out
        print(field, out.shape, out.min(), out.max())
np.savez_compressed(root / "data/processed/ndws_test_subset.npz", **arrays)
