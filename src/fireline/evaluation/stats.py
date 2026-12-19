"""Statistical comparison utilities: paired Wilcoxon, bootstrap 95% CIs, effect sizes."""

from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
from scipy.stats import rankdata
from scipy.stats import wilcoxon


def bootstrap_ci(
    values: Sequence[float] | np.ndarray,
    *,
    n_boot: int = 2000,
    alpha: float = 0.05,
    seed: int = 12345,
) -> dict[str, float]:
    """Non-parametric percentile bootstrap CI for the mean."""
    arr = np.asarray(values, dtype=np.float64)
    n = int(arr.size)
    if n == 0:
        return {"mean": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"), "std": float("nan"), "median": float("nan")}
    mean = float(np.mean(arr))
    std = float(np.std(arr, ddof=1)) if n > 1 else 0.0
    median = float(np.median(arr))
    if n == 1 or np.allclose(arr, arr[0]):
        return {"mean": mean, "ci_low": mean, "ci_high": mean, "std": std, "median": median}

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(int(n_boot), n))
    boot_means = arr[idx].mean(axis=1)
    lo = float(np.quantile(boot_means, alpha / 2.0))
    hi = float(np.quantile(boot_means, 1.0 - alpha / 2.0))
    return {"mean": mean, "ci_low": lo, "ci_high": hi, "std": std, "median": median}


def cliffs_delta(a: np.ndarray, b: np.ndarray) -> float:
    """Cliff's delta dominance statistic in [-1, 1] (a vs b)."""
    n_a, n_b = a.size, b.size
    if n_a == 0 or n_b == 0:
        return 0.0
    diff = a[:, None] - b[None, :]
    greater = float(np.sum(diff > 0))
    less = float(np.sum(diff < 0))
    return (greater - less) / float(n_a * n_b)


def paired_wilcoxon(
    a: Sequence[float] | np.ndarray,
    b: Sequence[float] | np.ndarray,
    *,
    n_boot: int = 2000,
    seed: int = 12345,
) -> dict[str, Any]:
    """Paired Wilcoxon signed-rank test on diff = (a - b) plus bootstrap CI and effect sizes."""
    arr_a = np.asarray(a, dtype=np.float64)
    arr_b = np.asarray(b, dtype=np.float64)
    if arr_a.shape != arr_b.shape:
        raise ValueError(f"paired_wilcoxon requires equal shapes, got {arr_a.shape} vs {arr_b.shape}")
    diff = arr_a - arr_b
    n_pairs = int(diff.size)
    nonzero = diff[diff != 0.0]
    n_nonzero = int(nonzero.size)

    diff_ci = bootstrap_ci(diff, n_boot=n_boot, seed=seed)
    sd_diff = float(np.std(diff, ddof=1)) if n_pairs > 1 else 0.0
    cohens_dz = float(np.mean(diff) / sd_diff) if sd_diff > 1e-12 else 0.0

    if n_nonzero == 0:
        stat = 0.0
        p_val = 1.0
        rank_biserial = 0.0
    else:
        res = wilcoxon(nonzero, zero_method="wilcox", alternative="two-sided")
        stat = float(res.statistic)
        p_val = float(res.pvalue)
        # Paired rank-biserial correlation: r = (W+ - W-) / (n*(n+1)/2)
        total_rank_sum = n_nonzero * (n_nonzero + 1) / 2.0
        # Compute W+ directly
        abs_ranks = rankdata(np.abs(nonzero))
        w_plus = float(abs_ranks[nonzero > 0].sum())
        w_minus = total_rank_sum - w_plus
        rank_biserial = (w_plus - w_minus) / total_rank_sum

    return {
        "n_pairs": n_pairs,
        "n_nonzero": n_nonzero,
        "mean_diff": round(diff_ci["mean"], 4),
        "median_diff": round(diff_ci["median"], 4),
        "ci95_diff": [round(diff_ci["ci_low"], 4), round(diff_ci["ci_high"], 4)],
        "wilcoxon_stat": round(stat, 4),
        "p_value": float(p_val),
        "cohens_dz": round(cohens_dz, 4) if math.isfinite(cohens_dz) else 0.0,
        "rank_biserial": round(rank_biserial, 4),
        "cliffs_delta": round(cliffs_delta(arr_a, arr_b), 4),
    }


def summarize_metric(values: Sequence[float] | np.ndarray, *, seed: int = 12345) -> dict[str, float]:
    ci = bootstrap_ci(values, seed=seed)
    return {k: round(float(v), 4) for k, v in ci.items()}
