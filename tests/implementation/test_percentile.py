from __future__ import annotations

import warnings

import pytest

from qoo_py import (
    LatencyPoint,
    Measurement,
    Requirement,
    SampleSizeWarning,
    Thresholds,
    UnspecifiedInput,
    compute_qoo,
    percentile,
    quantile,
)
from qoo_py.percentile import PercentileMethod

from ..helpers import META

METHODS: list[PercentileMethod] = ["linear", "nearest_rank", "higher"]


@pytest.mark.parametrize(
    ("method", "expected"),
    [("linear", 4.4), ("nearest_rank", 4.0), ("higher", 6.0)],
)
def test_methods_differ_between_ranks(
    method: PercentileMethod, expected: float
) -> None:
    # Five unsorted samples. The 30th percentile falls at index 1.2 of the
    # sorted list [2, 4, 6, 8, 10].
    assert percentile([10.0, 2.0, 6.0, 4.0, 8.0], 30, method) == pytest.approx(expected)


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(
    ("samples", "low", "high"),
    [([5.0, 1.0, 9.0, 3.0], 1.0, 9.0), ([42.0], 42.0, 42.0)],
    ids=["several-samples", "single-sample"],
)
def test_percentile_0_is_min_and_100_is_max(
    method: PercentileMethod, samples: list[float], low: float, high: float
) -> None:
    assert percentile(samples, 0, method) == low
    assert percentile(samples, 100, method) == high


def test_exact_fraction_at_99_9() -> None:
    # With 1000 samples the nearest rank is ceil(0.999 * 1000) = 999. In binary
    # floating point 0.999 * 1000 can land above 999 and give rank 1000.
    data = [float(i) for i in range(1, 1001)]
    assert percentile(data, 99.9, "nearest_rank") == 999.0


def test_quantile_is_percentile_over_100() -> None:
    data = [1.0, 2.0, 3.0, 4.0]
    assert quantile(data, 0.5) == percentile(data, 50)
    with pytest.raises(UnspecifiedInput) as exc:
        quantile(data, 1.5)
    assert exc.value.decision == "D-02"


@pytest.mark.parametrize("p", [-1, 100.1, float("nan")])
def test_percentile_out_of_range(p: float) -> None:
    with pytest.raises(UnspecifiedInput) as exc:
        percentile([1.0, 2.0], p)
    assert exc.value.decision == "D-14"


def test_non_finite_sample_is_rejected() -> None:
    with pytest.raises(UnspecifiedInput) as exc:
        percentile([1.0, float("inf")], 50)
    assert exc.value.decision == "D-06"


def test_unknown_method() -> None:
    with pytest.raises(ValueError, match="unknown percentile method"):
        percentile([1.0, 2.0], 50, "bogus")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("sample_count", "p", "warns"),
    [
        (999, 99.9, True),
        (1000, 99.9, False),
        (1, 100, False),
    ],
)
def test_sample_size_warning_rule(sample_count: int, p: float, warns: bool) -> None:
    requirement = Requirement(
        rop=Thresholds((LatencyPoint(p, 10),), 0.0),
        cpup=Thresholds((LatencyPoint(p, 20),), 0.1),
        min_throughput_mbps=1,
        direction="two-way",
    )
    measurement = Measurement(
        latency=(LatencyPoint(p, 5),),
        loss_ratio=0.0,
        throughput_mbps=2,
        sample_count=sample_count,
        direction="two-way",
        metadata=META,
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        compute_qoo(requirement, measurement)
    assert any(issubclass(w.category, SampleSizeWarning) for w in caught) is warns
