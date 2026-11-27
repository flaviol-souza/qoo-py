"""JSON input and output.

The case format (requirement, measurement, units and the Section 3.1.2
metadata layout) is described in ``vectors/README.md``. ``direction``,
``sample_count`` and ``metadata`` are required. A missing one, or a missing
metadata field, raises ``SpecViolation``. A value of the wrong shape raises
``MalformedInput``. Keys other than the four metadata groups are kept in
``MeasurementMetadata.extra``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast

from .errors import MalformedInput, SpecViolation
from .model import (
    Direction,
    LatencyPoint,
    Measurement,
    MeasurementMetadata,
    MethodClass,
    Requirement,
    Score,
    Thresholds,
)
from .percentile import METHODS, PercentileMethod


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


_METADATA_REQUIRED = {
    "method": ("class", "protocol_layer"),
    "configuration": ("traffic_class", "sampling_method"),
    "path": ("source", "destination", "network_segments"),
    "duration": ("first_sample_timestamp", "duration_ms"),
}


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise MalformedInput(f"{name} must be a string")
    return value


def _text_list(value: Any, name: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise MalformedInput(f"{name} must be a list of strings")
    return tuple(_text(v, f"{name} item") for v in value)


def parse_metadata(value: Any) -> MeasurementMetadata | None:
    """Parse the Section 3.1.2 metadata. ``None`` means "not given"."""
    if value is None:
        return None
    d = _mapping(value, "metadata")
    groups: dict[str, Mapping[str, Any]] = {}
    missing: list[str] = []
    for group, keys in _METADATA_REQUIRED.items():
        raw = d.get(group)
        gd = {} if raw is None else _mapping(raw, f"metadata.{group}")
        groups[group] = gd
        missing += [f"{group}.{k}" for k in keys if gd.get(k) is None]
    if missing:
        raise SpecViolation(
            "measurement metadata lacks required fields: " + ", ".join(missing),
            section="3.1.2",
        )
    method, conf, path, dur = (groups[g] for g in _METADATA_REQUIRED)
    size = conf.get("probe_packet_size_bytes")
    if size is not None and (isinstance(size, bool) or not isinstance(size, int)):
        raise MalformedInput("probe_packet_size_bytes must be an integer or null")
    name = method.get("name")
    points = path.get("measurement_points")
    return MeasurementMetadata(
        method_class=cast(
            "MethodClass", _text(method["class"], "method.class").lower()
        ),
        protocol_layer=_text(method["protocol_layer"], "method.protocol_layer"),
        traffic_class=_text(conf["traffic_class"], "configuration.traffic_class"),
        sampling_method=_text(conf["sampling_method"], "configuration.sampling_method"),
        source=_text(path["source"], "path.source"),
        destination=_text(path["destination"], "path.destination"),
        network_segments=_text_list(path["network_segments"], "path.network_segments"),
        first_sample_timestamp=_text(
            dur["first_sample_timestamp"], "duration.first_sample_timestamp"
        ),
        duration_ms=_num(dur["duration_ms"], "duration.duration_ms"),
        method_name=None if name is None else _text(name, "method.name"),
        probe_packet_size_bytes=size,
        measurement_points=(
            None if points is None else _text_list(points, "path.measurement_points")
        ),
        extra={k: v for k, v in d.items() if k not in _METADATA_REQUIRED},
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
            "network_segments": list(md.network_segments),
            "measurement_points": (
                None if md.measurement_points is None else list(md.measurement_points)
            ),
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
        "metadata": metadata_to_dict(score.metadata),
    }
