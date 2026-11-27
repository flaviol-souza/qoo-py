"""JSON input and output.

The case format (requirement, measurement, units and the Section 3.1.2
metadata layout) is described in ``vectors/README.md``. ``direction``,
``sample_count`` and ``metadata`` may be absent; ``validate_report`` checks
whether they are given. A value of the wrong shape raises ``MalformedInput``.
Keys other than the four metadata groups are kept in
``MeasurementMetadata.extra``.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, TypeVar, cast

from .errors import MalformedInput
from .model import (
    Direction,
    LatencyPoint,
    Measurement,
    MeasurementMetadata,
    Requirement,
    Score,
    Thresholds,
)
from .percentile import METHODS, PercentileMethod

T = TypeVar("T")


def _mapping(value: Any, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise MalformedInput(f"{name} must be an object")
    return cast("Mapping[str, Any]", value)


def _need(d: Mapping[str, Any], key: str, ctx: str) -> Any:
    if key not in d:
        raise MalformedInput(f"{ctx}: missing field {key!r}")
    return d[key]


def _num(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise MalformedInput(f"{name} must be a number")
    return float(value)


def _direction(value: Any, name: str) -> Direction | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise MalformedInput(f"{name} must be a string or null")
    return cast("Direction", value)  # the value is checked by validate


def _points(value: Any, name: str) -> tuple[LatencyPoint, ...]:
    if not isinstance(value, list):
        raise MalformedInput(f"{name} must be a list")
    out = []
    for i, item in enumerate(value):
        d = _mapping(item, f"{name}[{i}]")
        out.append(
            LatencyPoint(
                _num(_need(d, "percentile", f"{name}[{i}]"), "percentile"),
                _num(_need(d, "latency_ms", f"{name}[{i}]"), "latency_ms"),
            )
        )
    return tuple(out)


def _thresholds(value: Any, name: str) -> Thresholds:
    d = _mapping(value, name)
    return Thresholds(
        latency=_points(_need(d, "latency", name), f"{name}.latency"),
        loss_ratio=_num(_need(d, "loss_ratio", name), f"{name}.loss_ratio"),
    )


METADATA_GROUPS = ("method", "configuration", "path", "duration")


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise MalformedInput(f"{name} must be a string")
    return value


def _text_list(value: Any, name: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise MalformedInput(f"{name} must be a list of strings")
    return tuple(_text(v, f"{name} item") for v in value)


def _opt(value: Any, parse: Callable[[Any, str], T], name: str) -> T | None:
    return None if value is None else parse(value, name)


def parse_metadata(value: Any) -> MeasurementMetadata | None:
    """Parse the Section 3.1.2 metadata. ``None`` means "not given".

    Only the shape of the values given is checked. Whether the report is
    complete is checked by ``validate_report``.
    """
    if value is None:
        return None
    d = _mapping(value, "metadata")
    method, conf, path, dur = (
        _mapping({} if d.get(group) is None else d[group], f"metadata.{group}")
        for group in METADATA_GROUPS
    )
    size = conf.get("probe_packet_size_bytes")
    if size is not None and (isinstance(size, bool) or not isinstance(size, int)):
        raise MalformedInput("probe_packet_size_bytes must be an integer or null")
    method_class = _opt(method.get("class"), _text, "method.class")
    return MeasurementMetadata(
        method_class=None if method_class is None else method_class.lower(),
        protocol_layer=_opt(
            method.get("protocol_layer"), _text, "method.protocol_layer"
        ),
        traffic_class=_opt(
            conf.get("traffic_class"), _text, "configuration.traffic_class"
        ),
        sampling_method=_opt(
            conf.get("sampling_method"), _text, "configuration.sampling_method"
        ),
        source=_opt(path.get("source"), _text, "path.source"),
        destination=_opt(path.get("destination"), _text, "path.destination"),
        network_segments=_opt(
            path.get("network_segments"), _text_list, "path.network_segments"
        ),
        first_sample_timestamp=_opt(
            dur.get("first_sample_timestamp"), _text, "duration.first_sample_timestamp"
        ),
        duration_ms=_opt(dur.get("duration_ms"), _num, "duration.duration_ms"),
        method_name=_opt(method.get("name"), _text, "method.name"),
        probe_packet_size_bytes=size,
        measurement_points=_opt(
            path.get("measurement_points"), _text_list, "path.measurement_points"
        ),
        extra={k: v for k, v in d.items() if k not in METADATA_GROUPS},
    )


def parse_requirement(value: Any) -> Requirement:
    """Build a ``Requirement`` from its JSON form."""
    d = _mapping(value, "requirement")
    return Requirement(
        rop=_thresholds(_need(d, "rop", "requirement"), "rop"),
        cpup=_thresholds(_need(d, "cpup", "requirement"), "cpup"),
        min_throughput_mbps=_num(
            _need(d, "min_throughput_mbps", "requirement"), "min_throughput_mbps"
        ),
        direction=_direction(d.get("direction"), "direction"),
    )


def parse_measurement(value: Any, requirement: Requirement) -> Measurement:
    """Build a ``Measurement`` from its JSON form.

    With ``samples_ms``, the percentiles named in ``requirement`` are
    estimated from the samples.
    """
    d = _mapping(value, "measurement")
    loss = _num(_need(d, "loss_ratio", "measurement"), "loss_ratio")
    thr = _num(_need(d, "throughput_mbps", "measurement"), "throughput_mbps")
    direction = _direction(d.get("direction"), "direction")
    metadata = parse_metadata(d.get("metadata"))
    if "samples_ms" in d:
        if "latency" in d:
            raise MalformedInput("measurement has both 'samples_ms' and 'latency'")
        samples = d["samples_ms"]
        if not isinstance(samples, list):
            raise MalformedInput("samples_ms must be a list")
        method = d.get("percentile_method", "linear")
        if method not in METHODS:
            raise MalformedInput(f"percentile_method must be one of {METHODS}")
        return Measurement.from_samples(
            [_num(x, "samples_ms item") for x in samples],
            [pt.percentile for pt in requirement.rop.latency],
            loss_ratio=loss,
            throughput_mbps=thr,
            direction=direction,
            metadata=metadata,
            method=cast("PercentileMethod", method),
        )
    sample_count = d.get("sample_count")
    if sample_count is not None and (
        isinstance(sample_count, bool) or not isinstance(sample_count, int)
    ):
        raise MalformedInput("sample_count must be an integer or null")
    return Measurement(
        latency=_points(_need(d, "latency", "measurement"), "measurement.latency"),
        loss_ratio=loss,
        throughput_mbps=thr,
        sample_count=sample_count,
        direction=direction,
        metadata=metadata,
    )


def parse_case(doc: Any) -> tuple[Requirement, Measurement]:
    """Build a requirement and a measurement from a case document."""
    d = _mapping(doc, "case")
    requirement = parse_requirement(_need(d, "requirement", "case"))
    measurement = parse_measurement(_need(d, "measurement", "case"), requirement)
    return requirement, measurement


def load_case(path: str | Path) -> tuple[Requirement, Measurement]:
    """Read a case document from a JSON file."""
    with open(path, encoding="utf-8") as fh:
        return parse_case(json.load(fh))


def _as_list(value: tuple[str, ...] | None) -> list[str] | None:
    return None if value is None else list(value)


def metadata_to_dict(md: MeasurementMetadata) -> dict[str, Any]:
    """Return metadata in the same layout that ``parse_metadata`` reads."""
    out: dict[str, Any] = {
        "method": {
            "name": md.method_name,
            "class": md.method_class,
            "protocol_layer": md.protocol_layer,
        },
        "configuration": {
            "probe_packet_size_bytes": md.probe_packet_size_bytes,
            "traffic_class": md.traffic_class,
            "sampling_method": md.sampling_method,
        },
        "path": {
            "source": md.source,
            "destination": md.destination,
            "network_segments": _as_list(md.network_segments),
            "measurement_points": _as_list(md.measurement_points),
        },
        "duration": {
            "first_sample_timestamp": md.first_sample_timestamp,
            "duration_ms": md.duration_ms,
        },
    }
    out.update(md.extra)
    return out


def score_to_dict(score: Score) -> dict[str, Any]:
    """Return a JSON-ready form of a score."""
    return {
        "qoo": score.qoo,
        "latency": score.latency,
        "loss": score.loss,
        "throughput": score.throughput,
        "per_percentile": [
            {"percentile": p, "score": s} for p, s in score.per_percentile
        ],
        "direction": score.direction,
        "sample_count": score.sample_count,
        "metadata": None
        if score.metadata is None
        else metadata_to_dict(score.metadata),
    }
