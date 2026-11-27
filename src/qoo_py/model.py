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
    """Metadata that must accompany a measurement (Section 3.1.2).

    The fields follow the four groups of the draft: method (class, protocol
    layer, optional name), configuration (traffic class, sampling method,
    optional probe size), path (endpoints, network segments, optional
    measurement points) and duration (first-sample timestamp, length).

    The path direction and the number of samples are attributes of
    ``Measurement``, not of this class, because the draft prescribes no
    serialization. Only presence and basic type are checked (D-09). ``extra``
    keeps any additional keys and is left out of the hash because a ``dict``
    is not hashable.
    """

    method_class: MethodClass  # RFC 7799; the draft writes it capitalized
    protocol_layer: str
    traffic_class: str
    sampling_method: str
    source: str
    destination: str
    network_segments: tuple[str, ...]
    first_sample_timestamp: str
    duration_ms: float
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
    # Required by 3.1.2. ``None`` is accepted here so that a missing value is
    # reported by validation with the section, not by a TypeError (D-09).
    metadata: MeasurementMetadata | None = None

    @classmethod
    def from_samples(
        cls,
        samples_ms: Sequence[float],
        percentiles: Sequence[float],
        *,
        loss_ratio: float,
        throughput_mbps: float,
        direction: Direction | None,
        metadata: MeasurementMetadata | None,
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
    direction: Direction
    sample_count: int
    metadata: MeasurementMetadata
