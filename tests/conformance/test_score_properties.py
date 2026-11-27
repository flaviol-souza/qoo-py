"""Properties of the Section 3.3 calculation, checked with hypothesis."""

from __future__ import annotations

from dataclasses import replace

from hypothesis import given
from hypothesis import strategies as st

from qoo_py import LatencyPoint, Measurement, Requirement, Thresholds, compute_qoo

from ..helpers import META

PERCENTILES = (50.0, 90.0, 99.0, 99.9)
pos = st.floats(min_value=0.0, max_value=1e4, allow_nan=False, allow_infinity=False)
gap = st.floats(min_value=0.01, max_value=1e4, allow_nan=False, allow_infinity=False)


@st.composite
def requirements(draw: st.DrawFn) -> Requirement:
    rop = [draw(pos) for _ in PERCENTILES]
    cpup = [r + draw(gap) for r in rop]
    loss_rop = draw(st.floats(min_value=0.0, max_value=0.5))
    loss_cpup = loss_rop + draw(st.floats(min_value=0.001, max_value=0.5))
    return Requirement(
        rop=Thresholds(
            tuple(LatencyPoint(p, v) for p, v in zip(PERCENTILES, rop, strict=True)),
            loss_rop,
        ),
        cpup=Thresholds(
            tuple(LatencyPoint(p, v) for p, v in zip(PERCENTILES, cpup, strict=True)),
            min(loss_cpup, 1.0),
        ),
        min_throughput_mbps=draw(pos),
        direction="two-way",
    )


@st.composite
def measurements(draw: st.DrawFn) -> Measurement:
    return Measurement(
        latency=tuple(LatencyPoint(p, draw(pos)) for p in PERCENTILES),
        loss_ratio=draw(st.floats(min_value=0.0, max_value=1.0)),
        throughput_mbps=draw(pos),
        sample_count=10_000,
        direction="two-way",
        metadata=META,
    )


@given(requirements(), measurements())
def test_score_between_0_and_100(req: Requirement, m: Measurement) -> None:
    s = compute_qoo(req, m)
    assert 0.0 <= s.qoo <= 100.0
    assert s.qoo == min(s.latency, s.loss, s.throughput)


@given(requirements(), measurements(), gap)
def test_score_never_rises_when_latency_rises(
    req: Requirement, m: Measurement, delta: float
) -> None:
    worse = replace(
        m,
        latency=tuple(
            LatencyPoint(pt.percentile, pt.latency_ms + delta) for pt in m.latency
        ),
    )
    assert compute_qoo(req, worse).qoo <= compute_qoo(req, m).qoo + 1e-9


@given(requirements(), measurements(), st.floats(min_value=0.0, max_value=0.5))
def test_score_never_rises_when_loss_rises(
    req: Requirement, m: Measurement, delta: float
) -> None:
    worse = replace(m, loss_ratio=min(1.0, m.loss_ratio + delta))
    assert compute_qoo(req, worse).qoo <= compute_qoo(req, m).qoo + 1e-9
