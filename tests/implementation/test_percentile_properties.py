"""Properties of the percentile estimators (D-01), checked with hypothesis."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from qoo_py import percentile
from qoo_py.percentile import PercentileMethod

METHODS: tuple[PercentileMethod, ...] = ("linear", "nearest_rank", "higher")
samples_strategy = st.lists(
    st.floats(min_value=0.0, max_value=1e6, allow_nan=False), min_size=1, max_size=60
)
percentile_strategy = st.floats(min_value=0.0, max_value=100.0, allow_nan=False)


def _tolerance(value: float) -> float:
    return 1e-9 * max(1.0, abs(value))


@given(samples_strategy, percentile_strategy)
def test_higher_is_never_below_linear(samples: list[float], p: float) -> None:
    higher = percentile(samples, p, "higher")
    assert higher >= percentile(samples, p, "linear") - _tolerance(higher)


@given(samples_strategy, percentile_strategy, percentile_strategy)
def test_percentile_does_not_decrease_with_p(
    samples: list[float], p1: float, p2: float
) -> None:
    low, high = sorted((p1, p2))
    for method in METHODS:
        a = percentile(samples, low, method)
        b = percentile(samples, high, method)
        assert a <= b + _tolerance(b)
