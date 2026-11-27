"""QoO calculation (draft-ietf-ippm-qoo-11, Section 3.3)."""

from __future__ import annotations

from .model import Measurement, Requirement, Score
from .validate import (
    validate_measurement,
    validate_pair,
    validate_requirement,
    warn_sample_size,
)


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _interpolate(measured: float, rop: float, cpup: float) -> float:
    """Sections 3.3.2 and 3.3.3: 1 - (M - ROP) / (CPUP - ROP), clamped to 0..1."""
    return _clamp01(1 - (measured - rop) / (cpup - rop))


def compute_qoo(requirement: Requirement, measurement: Measurement) -> Score:
    """Return the QoO score. Raises ``QooInputError`` on invalid input."""
    validate_requirement(requirement)
    validate_measurement(measurement)
    validate_pair(requirement, measurement)

    # Validation guarantees these; the asserts narrow the types for the result.
    assert measurement.direction is not None
    assert measurement.sample_count is not None
    assert measurement.metadata is not None
    warn_sample_size(requirement, measurement.sample_count)

    measured = {pt.percentile: pt.latency_ms for pt in measurement.latency}
    rop = {pt.percentile: pt.latency_ms for pt in requirement.rop.latency}
    cpup = {pt.percentile: pt.latency_ms for pt in requirement.cpup.latency}

    per_percentile = tuple(
        (p, _interpolate(measured[p], rop[p], cpup[p]) * 100) for p in sorted(rop)
    )
    latency = min(score for _, score in per_percentile)
    loss = (
        _interpolate(
            measurement.loss_ratio,
            requirement.rop.loss_ratio,
            requirement.cpup.loss_ratio,
        )
        * 100
    )
    throughput = (
        100.0 if measurement.throughput_mbps >= requirement.min_throughput_mbps else 0.0
    )
    return Score(
        qoo=min(latency, loss, throughput),
        latency=latency,
        loss=loss,
        throughput=throughput,
        per_percentile=per_percentile,
        direction=measurement.direction,
        sample_count=measurement.sample_count,
        metadata=measurement.metadata,
    )
