"""Shared test data and the runner for ``vectors/``."""

from __future__ import annotations

import copy
import json
import warnings
from pathlib import Path
from typing import Any

import pytest

from qoo_py import (
    MeasurementMetadata,
    QooInputError,
    Score,
    compute_qoo,
    parse_case,
    validate_report,
)

ROOT = Path(__file__).resolve().parent.parent

META = MeasurementMetadata(
    method_class="active",
    protocol_layer="UDP",
    traffic_class="best effort",
    sampling_method="cyclic, N = 10 ms",
    source="host-a",
    destination="host-b",
    network_segments=("access", "transit"),
    first_sample_timestamp="2026-11-18T12:00:00Z",
    duration_ms=100_000.0,
)

# A conformance vector checks a rule of the draft. An implementation vector
# checks a choice of qoo-py that the draft does not make (docs/DECISIONS.md).
CONFORMANCE = frozenset({"normative", "invalid_input"})
IMPLEMENTATION = frozenset({"implementation_policy", "statistical"})


def load_vector(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    return data


def _all_vectors() -> dict[Path, str]:
    paths = sorted((ROOT / "vectors").glob("*.json"))
    found = {path: load_vector(path).get("category", "") for path in paths}
    unknown = {
        p.name for p, c in found.items() if c not in CONFORMANCE | IMPLEMENTATION
    }
    if unknown:
        raise ValueError(f"vectors with an unknown category: {sorted(unknown)}")
    return found


_VECTORS = _all_vectors()


def vectors(categories: frozenset[str]) -> list[Path]:
    """Return the vector files whose category is in ``categories``."""
    return [path for path, category in _VECTORS.items() if category in categories]


def base_case() -> dict[str, Any]:
    """Return a fresh copy of the Section 3.4 example as a full report (v42)."""
    name = "v42-draft-example-full-report.json"
    case: dict[str, Any] = load_vector(ROOT / "vectors" / name)
    return copy.deepcopy(case["input"])


STAGES = ("calculation", "report")


def _run(case: dict[str, Any], stage: str) -> Score:
    """Score ``case``. A ``report`` vector also checks the Section 3.1.2 context."""
    requirement, measurement = parse_case(case)
    if stage == "report":
        validate_report(requirement, measurement)
    return compute_qoo(requirement, measurement)


def run_vector(path: Path) -> None:
    v = load_vector(path)
    for key in ("id", "draft_section", "category", "description", "input", "expected"):
        assert v.get(key), f"{path.name}: missing {key}"
    assert v["id"] == path.stem
    stage = v.get("stage", "calculation")
    assert stage in STAGES, f"{path.name}: unknown stage {stage!r}"
    expected = v["expected"]
    kind = expected.get("error", {}).get("kind")
    if kind == "spec_violation":
        assert v["category"] == "invalid_input"
    elif kind == "unspecified_input":
        assert v["category"] == "implementation_policy"
    else:
        assert v["category"] != "invalid_input"

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        if "error" in expected:
            with pytest.raises(QooInputError) as exc:
                _run(v["input"], stage)
            err = expected["error"]
            assert exc.value.kind == err["kind"]
            if "section" in err:
                assert exc.value.section == err["section"]
            if "decision" in err:
                assert exc.value.decision == err["decision"]
        else:
            score = _run(v["input"], stage)
            for field in ("qoo", "latency", "loss", "throughput"):
                assert getattr(score, field) == pytest.approx(
                    expected[field], abs=1e-9
                ), field

    assert {w.category.__name__ for w in caught} == set(v.get("expected_warnings", []))
