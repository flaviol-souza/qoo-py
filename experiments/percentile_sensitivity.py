"""Experiment: how much does the percentile method change the QoO score?

For each sample size and each requirement band width, draw many replicate
sample sets from one long-tailed latency distribution, score each set with
the three percentile methods (D-01), and record the largest score gap
between the methods.

Run from the repository root::

    python experiments/percentile_sensitivity.py

Output goes to ``experiments/results/``. Standard library only. The run is
deterministic for a given ``--seed``.

Latency model (milliseconds): 98.5% body, ``20 + lognormal(median 10, sigma
0.5)``; 1.5% tail, ``80 * Pareto(alpha 1.5)``. The tail has no finite
variance, as is typical of queueing delay under occasional congestion.

Requirement: percentiles 50, 90, 99, 99.9. For each percentile ``Q`` (taken
from a 1,000,000-sample reference set), ``ROP = Q * (1 - b)`` and
``CPUP = Q * (1 + b)``. A band of ``b = 0.5`` is wide and ``b = 0.1`` is
narrow. At the true distribution every percentile scores 50. Loss is 0 and
throughput is met, so QoO equals the latency score.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import statistics
import warnings
from pathlib import Path

from qoo_py import (
    LatencyPoint,
    Measurement,
    MeasurementMetadata,
    Requirement,
    SampleSizeWarning,
    Thresholds,
    compute_qoo,
    percentile,
)
from qoo_py.percentile import METHODS

PERCENTILES = (50.0, 90.0, 99.0, 99.9)
SIZES = (10, 100, 1_000, 10_000)
BANDS = {"wide (±50%)": 0.5, "narrow (±10%)": 0.1}
REFERENCE_SIZE = 1_000_000
# Section 3.1.2 metadata for a simulated measurement (D-09).
METADATA = MeasurementMetadata(
    method_class="active",
    protocol_layer="simulation",
    traffic_class="n/a",
    sampling_method="synthetic draws",
    source="simulator",
    destination="simulator",
    network_segments=("simulated",),
    first_sample_timestamp="1970-01-01T00:00:00Z",
    duration_ms=0.0,
)


def draw(rng: random.Random) -> float:
    if rng.random() < 0.015:
        return 80.0 * rng.paretovariate(1.5)
    return 20.0 + rng.lognormvariate(math.log(10.0), 0.5)


def reference_quantiles(seed: str) -> dict[float, float]:
    rng = random.Random(f"{seed}-reference")
    data = [draw(rng) for _ in range(REFERENCE_SIZE)]
    return {p: percentile(data, p, "linear") for p in PERCENTILES}


def requirement(ref: dict[float, float], band: float) -> Requirement:
    return Requirement(
        rop=Thresholds(
            tuple(LatencyPoint(p, ref[p] * (1 - band)) for p in PERCENTILES), 0.01
        ),
        cpup=Thresholds(
            tuple(LatencyPoint(p, ref[p] * (1 + band)) for p in PERCENTILES), 0.05
        ),
        min_throughput_mbps=1.0,
        direction="two-way",
    )


def run(reps: int, seed: str, ref: dict[float, float]) -> tuple[list, list]:
    reqs = {name: requirement(ref, b) for name, b in BANDS.items()}
    summary: list[dict[str, object]] = []
    per_pct: list[dict[str, object]] = []
    for n in SIZES:
        # spread[band] -> list of per-replicate overall spreads
        spreads: dict[str, list[float]] = {b: [] for b in BANDS}
        qoo_by_method: dict[str, dict[str, list[float]]] = {
            b: {m: [] for m in METHODS} for b in BANDS
        }
        pct_score_spread: dict[str, dict[float, list[float]]] = {
            b: {p: [] for p in PERCENTILES} for b in BANDS
        }
        pct_ms_spread: dict[float, list[float]] = {p: [] for p in PERCENTILES}
        pct_rel_spread: dict[float, list[float]] = {p: [] for p in PERCENTILES}
        warned = False
        for rep in range(reps):
            rng = random.Random(f"{seed}-{n}-{rep}")
            samples = [draw(rng) for _ in range(n)]
            meas: dict[str, Measurement] = {}
            for method in METHODS:
                meas[method] = Measurement.from_samples(
                    samples,
                    PERCENTILES,
                    loss_ratio=0.0,
                    throughput_mbps=10.0,
                    direction="two-way",
                    metadata=METADATA,
                    method=method,  # type: ignore[arg-type]
                )
            for p_idx, p in enumerate(PERCENTILES):
                vals = [meas[m].latency[p_idx].latency_ms for m in METHODS]
                pct_ms_spread[p].append(max(vals) - min(vals))
                pct_rel_spread[p].append(
                    (max(vals) - min(vals)) / statistics.median(vals)
                )
            for band, req in reqs.items():
                scores = {}
                for method in METHODS:
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter("always")
                        scores[method] = compute_qoo(req, meas[method])
                    warned = warned or any(
                        issubclass(w.category, SampleSizeWarning) for w in caught
                    )
                qoos = [scores[m].qoo for m in METHODS]
                spreads[band].append(max(qoos) - min(qoos))
                for m in METHODS:
                    qoo_by_method[band][m].append(scores[m].qoo)
                for p_idx, p in enumerate(PERCENTILES):
                    per = [scores[m].per_percentile[p_idx][1] for m in METHODS]
                    pct_score_spread[band][p].append(max(per) - min(per))
        for band in BANDS:
            sp = sorted(spreads[band])
            row: dict[str, object] = {
                "band": band,
                "n": n,
                "reps": reps,
                "spread_median": statistics.median(sp),
                "spread_p95": sp[int(0.95 * (len(sp) - 1))],
                "spread_max": sp[-1],
                "share_gap_above_5": sum(v > 5 for v in sp) / len(sp),
                "sample_size_warning": warned,
            }
            for m in METHODS:
                row[f"mean_qoo_{m}"] = statistics.fmean(qoo_by_method[band][m])
            summary.append(row)
            for p in PERCENTILES:
                per_pct.append(
                    {
                        "band": band,
                        "n": n,
                        "percentile": p,
                        "tail_samples": n * (1 - p / 100),
                        "median_gap_ms": statistics.median(pct_ms_spread[p]),
                        "median_gap_relative": statistics.median(pct_rel_spread[p]),
                        "median_score_gap": statistics.median(
                            pct_score_spread[band][p]
                        ),
                        "max_score_gap": max(pct_score_spread[band][p]),
                    }
                )
    return summary, per_pct


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def write_svg(path: Path, summary: list[dict[str, object]]) -> None:
    width, height = 720, 460
    left, right, top, bottom = 70, 30, 50, 100
    pw, ph = width - left - right, height - top - bottom
    ymax = 100.0
    xs = {n: left + pw * i / (len(SIZES) - 1) for i, n in enumerate(SIZES)}

    def y(v: float) -> float:
        return top + ph * (1 - v / ymax)

    series = [
        ("wide (±50%)", "spread_max", "#c0392b", "wide, worst replicate", ""),
        ("wide (±50%)", "spread_p95", "#c0392b", "wide, 95th percentile", "6 4"),
        ("narrow (±10%)", "spread_max", "#2471a3", "narrow, worst replicate", ""),
        ("narrow (±10%)", "spread_p95", "#2471a3", "narrow, 95th percentile", "6 4"),
    ]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        'font-family="sans-serif" font-size="12">',
        f'<rect width="{width}" height="{height}" fill="white"/>',
        f'<text x="{width / 2}" y="24" text-anchor="middle" font-size="15">'
        "Largest QoO gap between percentile methods (points of 0-100 score)</text>",
    ]
    for tick in range(0, 101, 20):
        out.append(
            f'<line x1="{left}" x2="{left + pw}" y1="{y(tick)}" y2="{y(tick)}" '
            'stroke="#ddd"/>'
        )
        out.append(
            f'<text x="{left - 8}" y="{y(tick) + 4}" text-anchor="end">{tick}</text>'
        )
    for n, x in xs.items():
        out.append(
            f'<text x="{x}" y="{top + ph + 20}" text-anchor="middle">{n:,}</text>'
        )
    out.append(
        f'<text x="{left + pw / 2}" y="{height - 52}" text-anchor="middle">'
        "samples per set (n)</text>"
    )
    out.append(
        f'<text transform="translate(18 {top + ph / 2}) rotate(-90)" '
        'text-anchor="middle">score gap (points)</text>'
    )
    for i, (band, key, color, label, dash) in enumerate(series):
        rows = [r for r in summary if r["band"] == band]
        pts = " ".join(f"{xs[int(r['n'])]},{y(float(r[key]))}" for r in rows)  # type: ignore[call-overload]
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(
            f'<polyline points="{pts}" fill="none" stroke="{color}" '
            f'stroke-width="2"{dash_attr}/>'
        )
        for r in rows:
            out.append(
                f'<circle cx="{xs[int(r["n"])]}" cy="{y(float(r[key]))}" r="3.5" '  # type: ignore[call-overload]
                f'fill="{color}"/>'
            )
        lx = left + 10 + (i % 2) * 300
        ly = height - 24 + (i // 2) * 18
        out.append(
            f'<line x1="{lx}" x2="{lx + 24}" y1="{ly - 4}" y2="{ly - 4}" '
            f'stroke="{color}" stroke-width="2"{dash_attr}/>'
        )
        out.append(f'<text x="{lx + 30}" y="{ly}">{label}</text>')
    out.append("</svg>")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def write_summary(
    path: Path,
    summary: list[dict[str, object]],
    per_pct: list[dict[str, object]],
    ref: dict[float, float],
    reps: int,
    seed: str,
) -> None:
    lines = [
        "# Percentile method sensitivity",
        "",
        f"Replicates per cell: {reps}. Seed: `{seed}`. "
        "Generated by `experiments/percentile_sensitivity.py`.",
        "",
        "Reference quantiles (ms): "
        + ", ".join(f"p{p:g} = {v:.1f}" for p, v in ref.items()),
        "",
        "## Largest QoO gap between the three methods (score points)",
        "",
        "| Band | n | median | p95 | max | replicates with gap > 5 "
        "| mean QoO linear / nearest-rank / higher |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in summary:
        lines.append(
            f"| {r['band']} | {r['n']:,} | {r['spread_median']:.1f} | "
            f"{r['spread_p95']:.1f} | {r['spread_max']:.1f} | "
            f"{r['share_gap_above_5']:.0%} | "
            f"{r['mean_qoo_linear']:.1f} / {r['mean_qoo_nearest_rank']:.1f} / "
            f"{r['mean_qoo_higher']:.1f} |"
        )
    lines += [
        "",
        "## Gap per percentile (median over replicates)",
        "",
        "Score gaps are clamped to 0..100, so a gap can show as 0 when every "
        "method falls beyond CPUP. The gap in ms is not clamped.",
        "",
        "| Band | n | percentile | tail samples n(1-p) | gap (ms) "
        "| gap / estimate | score gap | worst score gap |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in per_pct:
        lines.append(
            f"| {r['band']} | {r['n']:,} | {r['percentile']:g} | "
            f"{r['tail_samples']:g} | {r['median_gap_ms']:.2f} | "
            f"{r['median_gap_relative']:.1%} | "
            f"{r['median_score_gap']:.1f} | {r['max_score_gap']:.1f} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--seed", default="qoo-py-1")
    ap.add_argument("--out", type=Path, default=Path("experiments/results"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    ref = reference_quantiles(args.seed)
    summary, per_pct = run(args.reps, args.seed, ref)
    write_csv(args.out / "sensitivity.csv", summary)
    write_csv(args.out / "per_percentile.csv", per_pct)
    write_svg(args.out / "sensitivity.svg", summary)
    write_summary(args.out / "summary.md", summary, per_pct, ref, args.reps, args.seed)
    print((args.out / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
