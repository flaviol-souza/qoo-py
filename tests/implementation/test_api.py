from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from qoo_py import (
    MalformedInput,
    compute_qoo,
    load_case,
    parse_case,
    score_to_dict,
)

from ..helpers import base_case as _case


def test_load_case_and_per_percentile_scores(tmp_path: Path) -> None:
    path = tmp_path / "case.json"
    path.write_text(json.dumps(_case()))
    score = compute_qoo(*load_case(path))
    assert [p for p, _ in score.per_percentile] == [99, 99.9]
    assert [s for _, s in score.per_percentile] == pytest.approx([50, 75])


def test_score_to_dict_returns_metadata_and_extra_keys() -> None:
    case = _case()
    case["measurement"]["metadata"]["note"] = {"anything": [1, 2]}
    out = score_to_dict(compute_qoo(*parse_case(case)))
    assert out["metadata"]["note"] == {"anything": [1, 2]}
    assert out["metadata"]["method"]["class"] == "active"
    assert out["direction"] == "two-way"
    assert out["sample_count"] == 10000


def test_score_without_context_has_none_fields() -> None:
    case = _case()
    del case["measurement"]["metadata"], case["measurement"]["direction"]
    del case["requirement"]["direction"]
    out = score_to_dict(compute_qoo(*parse_case(case)))
    assert (out["metadata"], out["direction"]) == (None, None)
    assert out["qoo"] == pytest.approx(50)


Edit = Callable[[dict[str, Any]], Any]


def _node(case: dict[str, Any], path: str) -> tuple[dict[str, Any], str]:
    *parents, last = path.split(".")
    node = case
    for key in parents:
        node = node[key]
    return node, last


def _set(path: str, value: Any) -> Edit:
    def edit(case: dict[str, Any]) -> dict[str, Any]:
        node, last = _node(case, path)
        node[last] = value
        return case

    return edit


def _drop(path: str) -> Edit:
    def edit(case: dict[str, Any]) -> dict[str, Any]:
        node, last = _node(case, path)
        del node[last]
        return case

    return edit


def _chain(*edits: Edit) -> Edit:
    def edit(case: dict[str, Any]) -> Any:
        for each in edits:
            case = each(case)
        return case

    return edit


_USE_SAMPLES = _chain(
    _drop("measurement.latency"), _set("measurement.samples_ms", [1.0, 2.0])
)


MALFORMED = [
    ("case-not-object", lambda case: [], "case must be an object"),
    ("requirement-field-missing", _drop("requirement.rop"), "missing field 'rop'"),
    (
        "number-is-bool",
        _set("measurement.loss_ratio", True),
        "loss_ratio must be a number",
    ),
    (
        "direction-not-string",
        _set("requirement.direction", 5),
        "direction must be a string or null",
    ),
    (
        "latency-not-list",
        _set("requirement.rop.latency", "x"),
        "rop.latency must be a list",
    ),
    (
        "text-field-not-string",
        _set("measurement.metadata.method.class", 5),
        "method.class must be a string",
    ),
    (
        "metadata-group-empty-list",
        _set("measurement.metadata.path", []),
        "metadata.path must be an object",
    ),
    (
        "segments-not-list",
        _set("measurement.metadata.path.network_segments", "x"),
        "network_segments must be a list of strings",
    ),
    (
        "probe-size-not-integer",
        _set("measurement.metadata.configuration.probe_packet_size_bytes", 1.5),
        "probe_packet_size_bytes must be an integer",
    ),
    (
        "sample-count-not-integer",
        _set("measurement.sample_count", "many"),
        "sample_count must be an integer",
    ),
    (
        "samples-and-latency-together",
        _set("measurement.samples_ms", [1.0]),
        "both 'samples_ms' and 'latency'",
    ),
    (
        "samples-not-list",
        _chain(_USE_SAMPLES, _set("measurement.samples_ms", "x")),
        "samples_ms must be a list",
    ),
    (
        "unknown-percentile-method",
        _chain(_USE_SAMPLES, _set("measurement.percentile_method", "bogus")),
        "percentile_method must be one of",
    ),
    (
        "unknown-direction",
        _set("requirement.direction", "sideways"),
        "unknown direction",
    ),
    ("negative-sample-count", _set("measurement.sample_count", -1), "is negative"),
]


@pytest.mark.parametrize(
    ("edit", "message"),
    [(edit, message) for _, edit, message in MALFORMED],
    ids=[name for name, _, _ in MALFORMED],
)
def test_malformed_input(edit: Edit, message: str) -> None:
    document = edit(_case())
    with pytest.raises(MalformedInput, match=message):
        compute_qoo(*parse_case(document))


def test_measurement_and_score_are_hashable() -> None:
    requirement, measurement = parse_case(_case())
    assert isinstance(hash(measurement), int)
    assert isinstance(hash(compute_qoo(requirement, measurement)), int)
