"""Every required item of Section 3.1.2 must be present."""

from __future__ import annotations

import pytest

from qoo_py import SpecViolation, compute_qoo, parse_case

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


def test_empty_metadata_lists_every_required_field() -> None:
    case = _case()
    case["measurement"]["metadata"] = {}
    with pytest.raises(SpecViolation) as exc:
        parse_case(case)
    assert exc.value.section == "3.1.2"
    assert all(f"{group}.{key}" in str(exc.value) for group, key in REQUIRED)


TEXT = [
    r
    for r in REQUIRED
    if r not in {("path", "network_segments"), ("duration", "duration_ms")}
]


@pytest.mark.parametrize(("group", "key"), TEXT)
def test_empty_text_is_rejected(group: str, key: str) -> None:
    case = _case()
    case["measurement"]["metadata"][group][key] = "  "
    with pytest.raises(SpecViolation) as exc:
        compute_qoo(*parse_case(case))
    assert exc.value.section == "3.1.2"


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
    assert compute_qoo(*parse_case(case)).qoo == pytest.approx(50)


@pytest.mark.parametrize("spelling", ["Active", "PASSIVE", "Hybrid"])
def test_method_class_is_compared_without_regard_to_case(spelling: str) -> None:
    case = _case()
    case["measurement"]["metadata"]["method"]["class"] = spelling
    requirement, measurement = parse_case(case)
    assert measurement.metadata is not None
    assert measurement.metadata.method_class == spelling.lower()
    assert compute_qoo(requirement, measurement).qoo == pytest.approx(50)


def test_unknown_method_class_is_rejected() -> None:
    case = _case()
    case["measurement"]["metadata"]["method"]["class"] = "semi-active"
    with pytest.raises(SpecViolation) as exc:
        compute_qoo(*parse_case(case))
    assert exc.value.section == "3.1.2"
