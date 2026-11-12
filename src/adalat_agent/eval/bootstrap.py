"""Question-level percentile bootstrap, shared by diagnostics and later evaluation."""

import numpy as np


def bootstrap_mean(
    values, *, resamples: int = 1000, confidence: float = 0.95, seed: int = 42
) -> dict:
    values = np.asarray(values, dtype=np.float64)
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all():
        raise ValueError("Bootstrap needs a nonempty finite one-dimensional sample")
    if resamples <= 0 or not 0 < confidence < 1:
        raise ValueError("Invalid bootstrap resamples or confidence level")
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(values), size=(resamples, len(values)))
    means = values[indices].mean(axis=1)
    tail = (1 - confidence) / 2
    low, high = np.quantile(means, [tail, 1 - tail])
    return {
        "mean": float(values.mean()),
        "ci_low": float(low),
        "ci_high": float(high),
        "n": len(values),
    }
