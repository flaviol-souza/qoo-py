"""Data model. Units are in the field names: ms, ratio (0..1), Mbps."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, get_args

from .errors import UnspecifiedInput
from .percentile import PercentileMethod, percentile

Direction = Literal["two-way", "source-to-destination", "destination-to-source"]
MethodClass = Literal["active", "passive", "hybrid"]
DIRECTIONS: tuple[str, ...] = get_args(Direction)
METHOD_CLASSES: tuple[str, ...] = get_args(MethodClass)


@dataclass(frozen=True)
class MeasurementMetadata:
    """Metadata reported with a measurement (Section 3.1.2).

    The fields follow the four groups of the draft: method (class, protocol
    layer, optional name), configuration (traffic class, sampling method,
    optional probe size), path (endpoints, network segments, optional
    measurement points) and duration (first-sample timestamp, length).

    The metadata gives context to a result and is not used by the
    calculation, so every field may be absent. ``validate_report`` checks
    that a report is complete (D-09). The path direction and the number of
    samples are attributes of ``Measurement``. ``extra`` keeps any additional
    keys and is left out of the hash because a ``dict`` is not hashable.
    """

    method_class: str | None = None  # RFC 7799; the draft writes it capitalized
    protocol_layer: str | None = None
    traffic_class: str | None = None
    sampling_method: str | None = None
    source: str | None = None
    destination: str | None = None
    network_segments: tuple[str, ...] | None = None
    first_sample_timestamp: str | None = None
    duration_ms: float | None = None
    method_name: str | None = None
    probe_packet_size_bytes: int | None = None
    measurement_points: tuple[str, ...] | None = None
    extra: Mapping[str, Any] = field(default_factory=dict, hash=False)


@dataclass(frozen=True)
class LatencyPoint:
    """A (percentile, latency) pair. ``percentile`` is in 0..100."""

    percentile: float
    latency_ms: float


@dataclass(frozen=True)
class Thresholds:
    """One side of a requirement: ROP or CPUP."""

    latency: tuple[LatencyPoint, ...]
    loss_ratio: float


@dataclass(frozen=True)
class Requirement:
    rop: Thresholds
    cpup: Thresholds
    min_throughput_mbps: float
    direction: Direction | None = None


@dataclass(frozen=True)
class Measurement:
    latency: tuple[LatencyPoint, ...]
    loss_ratio: float
    throughput_mbps: float
    sample_count: int | None = None
    direction: Direction | None = None
    metadata: MeasurementMetadata | None = None

    @classmethod
    def from_samples(
        cls,
        samples_ms: Sequence[float],
        percentiles: Sequence[float],
        *,
        loss_ratio: float,
        throughput_mbps: float,
        direction: Direction | None = None,
        metadata: MeasurementMetadata | None = None,
        method: PercentileMethod = "linear",
    ) -> Measurement:
        """Build a measurement by estimating ``percentiles`` from raw samples."""
        if any(math.isfinite(x) and x < 0 for x in samples_ms):
            raise UnspecifiedInput("negative latency sample", decision="D-06")
        points = tuple(
            LatencyPoint(p, percentile(samples_ms, p, method)) for p in percentiles
        )
        return cls(
            latency=points,
            loss_ratio=loss_ratio,
            throughput_mbps=throughput_mbps,
            sample_count=len(samples_ms),
            direction=direction,
            metadata=metadata,
        )


@dataclass(frozen=True)
class Score:
    """Scores are in 0..100."""

    qoo: float
    latency: float
    loss: float
    throughput: float
    per_percentile: tuple[tuple[float, float], ...]
    direction: Direction | None
    sample_count: int | None
    metadata: MeasurementMetadata | None
