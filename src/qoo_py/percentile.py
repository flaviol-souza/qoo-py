"""Exact percentile estimation.

Units: a requirement uses a *percentile* in 0..100 (``percentile``). The
internal function works on a *quantile* in 0..1 (``quantile``).
Percentile 0 is the minimum sample and percentile 100 is the maximum.

The draft does not define an estimation method (docs/DECISIONS.md D-01).
Three methods are offered; ``linear`` is the default.

* ``linear``: interpolates between the two nearest ranks (NumPy's default,
  also known as Hyndman-Fan type 7).
* ``nearest_rank``: the sample at rank ``ceil(q * n)``, at least rank 1.
* ``higher``: the sample at index ``ceil((n - 1) * q)``. It never
  underestimates the tail.

Indices are computed with exact fractions so that, for example, the 99.9th
percentile of 1000 samples is not shifted by float rounding.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from fractions import Fraction
from typing import Literal, get_args

from .errors import UnspecifiedInput

PercentileMethod = Literal["linear", "nearest_rank", "higher"]
METHODS: tuple[str, ...] = get_args(PercentileMethod)


def _frac(x: float) -> Fraction:
    # str() gives the shortest decimal that round-trips, so 99.9 -> 999/10.
    return Fraction(str(x))


def quantile(
    samples: Sequence[float], q: float, method: PercentileMethod = "linear"
) -> float:
    """Return the quantile ``q`` (0..1) of ``samples``."""
    if not math.isfinite(q) or not 0 <= q <= 1:
        raise UnspecifiedInput(f"quantile {q} outside 0..1", decision="D-02")
    return _quantile(samples, _frac(q), method)


def percentile(
    samples: Sequence[float], p: float, method: PercentileMethod = "linear"
) -> float:
    """Return the percentile ``p`` (0..100) of ``samples``."""
    if not math.isfinite(p) or not 0 <= p <= 100:
        raise UnspecifiedInput(f"percentile {p} outside 0..100", decision="D-14")
    return _quantile(samples, _frac(p) / 100, method)


def _quantile(samples: Sequence[float], q: Fraction, method: str) -> float:
    if method not in METHODS:
        raise ValueError(f"unknown percentile method {method!r}; use {METHODS}")
    n = len(samples)
    if n == 0:
        raise UnspecifiedInput("no latency samples", decision="D-05")
    if any(not math.isfinite(x) for x in samples):
        raise UnspecifiedInput("non-finite latency sample", decision="D-06")
    s = sorted(samples)
    if method == "linear":
        h = (n - 1) * q
        lo = math.floor(h)
        hi = min(lo + 1, n - 1)
        return float(s[lo]) + float(h - lo) * (float(s[hi]) - float(s[lo]))
    if method == "nearest_rank":
        rank = max(1, math.ceil(q * n))
        return float(s[rank - 1])
    return float(s[math.ceil((n - 1) * q)])
