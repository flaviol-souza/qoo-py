"""The Section 3.1.2 context of a report (``validate_report``)."""

from __future__ import annotations

from typing import Any

import pytest

from qoo_py import SpecViolation, compute_qoo, parse_case, validate_report

from ..helpers import base_case as _case

REQUIRED = [
    ("method", "class"),
    ("method", "protocol_layer"),
    ("configuration", "traffic_class"),
    ("configuration", "sampling_method"),
    ("path", "source"),
    ("path", "destination"),
    ("path", "network_segments"),
    ("duration", "first_sample_timestamp"),
    ("duration", "duration_ms"),
]
TEXT = [
    r
    for r in REQUIRED
    if r not in {("path", "network_segments"), ("duration", "duration_ms")}
]


def _report_violation(case: dict[str, Any]) -> SpecViolation:
    with pytest.raises(SpecViolation) as exc:
        validate_report(*parse_case(case))
    assert exc.value.section == "3.1.2"
    return exc.value


def test_incomplete_metadata_lists_every_field_but_does_not_block_the_score() -> None:
    case = _case()
    case["measurement"]["metadata"] = {}
    error = _report_violation(case)
    assert all(f"{group}.{key}" in str(error) for group, key in REQUIRED)
    assert compute_qoo(*parse_case(case)).qoo == pytest.approx(50)


@pytest.mark.parametrize(("group", "key"), TEXT)
def test_empty_text_is_rejected(group: str, key: str) -> None:
    case = _case()
    case["measurement"]["metadata"][group][key] = "  "
    _report_violation(case)


@pytest.mark.parametrize(
    ("group", "key"),
    [
        ("method", "name"),
        ("configuration", "probe_packet_size_bytes"),
        ("path", "measurement_points"),
    ],
)
def test_if_applicable_items_may_be_absent(group: str, key: str) -> None:
    case = _case()
    case["measurement"]["metadata"][group].pop(key, None)
    validate_report(*parse_case(case))


@pytest.mark.parametrize("spelling", ["Active", "PASSIVE", "Hybrid"])
def test_method_class_is_compared_without_regard_to_case(spelling: str) -> None:
    case = _case()
    case["measurement"]["metadata"]["method"]["class"] = spelling
    requirement, measurement = parse_case(case)
    assert measurement.metadata is not None
    assert measurement.metadata.method_class == spelling.lower()
    validate_report(requirement, measurement)
