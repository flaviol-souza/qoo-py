"""Input validation.

A rule the draft states raises ``SpecViolation`` and cites the section. An
input the draft does not cover raises ``UnspecifiedInput`` and cites the
``docs/DECISIONS.md`` entry. A value of the wrong shape raises
``MalformedInput``.
"""

from __future__ import annotations

import math
import warnings
from fractions import Fraction

from .errors import (
    MalformedInput,
    SampleSizeWarning,
    SpecViolation,
    UnspecifiedInput,
)
from .model import (
    DIRECTIONS,
    METHOD_CLASSES,
    LatencyPoint,
    Measurement,
    MeasurementMetadata,
    Requirement,
)


def _check_direction(direction: str) -> None:
    if direction not in DIRECTIONS:
        raise MalformedInput(f"unknown direction {direction!r}; use {DIRECTIONS}")


def _check_non_negative(
    value: float, what: str, decision: str, *, is_requirement: bool
) -> None:
    """Reject a negative or non-finite number.

    The draft requires the values of a requirement to be non-negative (3.2.1),
    so a negative one there is a ``SpecViolation``. For measured values the
    same check is a policy of this implementation.
    """
    if is_requirement and math.isfinite(value) and value < 0:
        raise SpecViolation(
            f"{what} is negative; requirement values must be non-negative",
            section="3.2.1",
        )
    if not math.isfinite(value) or value < 0:
        raise UnspecifiedInput(
            f"{what} is not a finite non-negative number", decision=decision
        )


def _check_points(
    points: tuple[LatencyPoint, ...], who: str, *, is_requirement: bool
) -> None:
    seen: set[float] = set()
    for pt in points:
        p = pt.percentile
        if not math.isfinite(p) or not 0 <= p <= 100:
            raise UnspecifiedInput(
                f"{who}: percentile {p} outside 0..100", decision="D-14"
            )
        if p in seen:
            raise UnspecifiedInput(f"{who}: percentile {p} repeated", decision="D-13")
        seen.add(p)
        _check_non_negative(
            pt.latency_ms,
            f"{who}: latency {pt.latency_ms} ms at percentile {p}",
            "D-06",
            is_requirement=is_requirement,
        )


def _check_loss(loss: float, who: str, *, is_requirement: bool) -> None:
    _check_non_negative(
        loss, f"{who}: loss_ratio {loss}", "D-07", is_requirement=is_requirement
    )
    if loss > 1:
        raise UnspecifiedInput(
            f"{who}: loss_ratio {loss} is above 1 (a fraction, not a percentage)",
            decision="D-07",
        )


def _check_throughput(value: float, who: str, *, is_requirement: bool) -> None:
    _check_non_negative(
        value,
        f"{who}: throughput {value} Mbps",
        "D-12",
        is_requirement=is_requirement,
    )


def _check_order(rop: float, cpup: float, what: str) -> None:
    if rop == cpup:
        raise UnspecifiedInput(f"{what}: ROP equals CPUP ({rop})", decision="D-03")
    if cpup < rop:
        raise UnspecifiedInput(
            f"{what}: CPUP ({cpup}) is below ROP ({rop})", decision="D-04"
        )


def validate_requirement(requirement: Requirement) -> None:
    """Check a requirement on its own (Sections 3.2 and 3.2.1)."""
    rop, cpup = requirement.rop, requirement.cpup
    if not rop.latency and not cpup.latency:
        raise UnspecifiedInput("requirement has no latency percentile", decision="D-11")
    _check_points(rop.latency, "ROP", is_requirement=True)
    _check_points(cpup.latency, "CPUP", is_requirement=True)
    rop_ms = {pt.percentile: pt.latency_ms for pt in rop.latency}
    cpup_ms = {pt.percentile: pt.latency_ms for pt in cpup.latency}
    if rop_ms.keys() != cpup_ms.keys():
        raise SpecViolation(
            "ROP and CPUP must use the same latency percentiles "
            f"(ROP: {sorted(rop_ms)}, CPUP: {sorted(cpup_ms)})",
            section="3.2.1",
        )
    for p in sorted(rop_ms):
        _check_order(rop_ms[p], cpup_ms[p], f"latency at percentile {p}")
    _check_loss(rop.loss_ratio, "ROP", is_requirement=True)
    _check_loss(cpup.loss_ratio, "CPUP", is_requirement=True)
    _check_order(rop.loss_ratio, cpup.loss_ratio, "loss")
    _check_throughput(
        requirement.min_throughput_mbps, "requirement", is_requirement=True
    )
    if requirement.direction is not None:
        _check_direction(requirement.direction)


def validate_measurement(measurement: Measurement) -> None:
    """Check the measured values used by the calculation."""
    _check_points(measurement.latency, "measurement", is_requirement=False)
    _check_loss(measurement.loss_ratio, "measurement", is_requirement=False)
    _check_throughput(measurement.throughput_mbps, "measurement", is_requirement=False)
    if measurement.sample_count is not None:
        if measurement.sample_count < 0:
            raise MalformedInput("sample_count is negative")
        if measurement.sample_count == 0:
            raise UnspecifiedInput("measurement has zero samples", decision="D-05")
    if measurement.direction is not None:
        _check_direction(measurement.direction)


_METADATA_REQUIRED = (
    ("method_class", "method.class"),
    ("protocol_layer", "method.protocol_layer"),
    ("traffic_class", "configuration.traffic_class"),
    ("sampling_method", "configuration.sampling_method"),
    ("source", "path.source"),
    ("destination", "path.destination"),
    ("network_segments", "path.network_segments"),
    ("first_sample_timestamp", "duration.first_sample_timestamp"),
    ("duration_ms", "duration.duration_ms"),
)


def validate_metadata(metadata: MeasurementMetadata) -> None:
    """Check that every required Section 3.1.2 item is given (D-09).

    Only presence and basic type are checked. The content is not interpreted.
    """
    missing = [
        name for attr, name in _METADATA_REQUIRED if getattr(metadata, attr) is None
    ]
    if missing:
        raise SpecViolation(
            "measurement metadata lacks required fields: " + ", ".join(missing),
            section="3.1.2",
        )
    for attr, name in _METADATA_REQUIRED:
        value = getattr(metadata, attr)
        if isinstance(value, str) and not value.strip():
            raise SpecViolation(f"metadata field {name!r} is empty", section="3.1.2")
    cls = metadata.method_class
    if cls is not None and cls.lower() not in METHOD_CLASSES:
        raise SpecViolation(
            f"metadata method class {cls!r} is not one of {METHOD_CLASSES}",
            section="3.1.2",
        )
    duration = metadata.duration_ms
    if duration is not None and (not math.isfinite(duration) or duration < 0):
        raise SpecViolation(
            f"metadata duration {duration} ms is not a finite non-negative number",
            section="3.1.2",
        )


def validate_report(requirement: Requirement, measurement: Measurement) -> None:
    """Check that a report carries the context the draft asks for.

    The calculation does not need it (``compute_qoo`` does not call this).
    A report is complete when the requirement states its direction (3.2.1)
    and the measurement states its direction and number of samples and
    carries the metadata of Section 3.1.2.
    """
    if requirement.direction is None:
        raise SpecViolation(
            "the requirement does not state whether it is one-way "
            "(source-to-destination or destination-to-source) or two-way",
            section="3.2.1",
        )
    if measurement.direction is None:
        raise SpecViolation(
            "the measurement does not state its direction", section="3.1.2"
        )
    if measurement.sample_count is None:
        raise SpecViolation(
            "the measurement does not state its number of samples",
            section="3.1.2",
        )
    if measurement.metadata is None:
        raise SpecViolation("the measurement has no metadata", section="3.1.2")
    validate_metadata(measurement.metadata)


def validate_pair(requirement: Requirement, measurement: Measurement) -> None:
    """Check that a requirement and a measurement can be compared (3.2.1, 3.3).

    The calculation is agnostic to direction. If both sides state one, they
    must agree. If either is absent, agreement is the caller's responsibility.
    """
    directions = (requirement.direction, measurement.direction)
    if None not in directions and directions[0] != directions[1]:
        raise SpecViolation(
            f"requirement direction {requirement.direction!r} differs from "
            f"measurement direction {measurement.direction!r}",
            section="3.3",
        )
    measured = {pt.percentile for pt in measurement.latency}
    missing = sorted({pt.percentile for pt in requirement.rop.latency} - measured)
    if missing:
        raise SpecViolation(
            f"requirement uses percentiles {missing} that the measurement lacks",
            section="3.2.1",
        )


def warn_sample_size(requirement: Requirement, sample_count: int) -> None:
    """Warn when ``sample_count < 1 / (1 - p_max)`` (D-08).

    ``p_max`` is the highest requested percentile below 100. Percentile 100
    is the maximum and has no sample-size threshold.
    """
    below_100 = [
        p
        for p in (Fraction(str(pt.percentile)) for pt in requirement.rop.latency)
        if p < 100
    ]
    if not below_100:
        return
    p_max = max(below_100)
    if sample_count * (100 - p_max) < 100:
        warnings.warn(
            f"{sample_count} samples is fewer than 1/(1-p) for percentile "
            f"{float(p_max)}; the estimate is unreliable (D-08)",
            SampleSizeWarning,
            stacklevel=3,
        )
