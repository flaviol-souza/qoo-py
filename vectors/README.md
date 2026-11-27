# Test vectors

Language-neutral JSON test cases for the QoO calculation of
draft-ietf-ippm-qoo-11 (Sections 3.2 and 3.3). An implementation in any
language can read them. Nothing here depends on the Python code.

Each file is one vector. The file name is the `id` plus `.json`.

## Vector fields

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Unique name. Equals the file name without `.json`. |
| `draft_section` | string | Draft section the vector tests. |
| `category` | string | One of `normative`, `invalid_input`, `implementation_policy`, `statistical`. See below. |
| `stage` | string, optional | `calculation` (default) or `report`. See below. |
| `description` | string | What the vector shows. |
| `input` | object | A `requirement` and a `measurement`. See below. |
| `expected` | object | Either scores or an error. See below. |
| `expected_warnings` | list of strings, optional | Warning classes the run must raise. Absent means none. The only name used is `SampleSizeWarning`. |

## Units

| Name | Unit | Range |
|---|---|---|
| `percentile` | percent | 0 to 100 (99.9 means the 99.9th percentile) |
| `latency_ms` | milliseconds | 0 or more |
| `loss_ratio` | fraction | 0 to 1 (0.02 means 2%) |
| `throughput_mbps`, `min_throughput_mbps` | megabits per second | 0 or more |
| Scores (`qoo`, `latency`, `loss`, `throughput`) | percent | 0 to 100 |

## Categories

| `category` | What it tests | What an implementation must do |
|---|---|---|
| `normative` | A result the draft defines (Section 3.3, the example of 3.4) | Match the scores. A difference is a defect in one implementation. |
| `invalid_input` | An input that breaks a rule the draft states | Reject it. `expected.error.kind` is `spec_violation`. |
| `implementation_policy` | An input or behaviour the draft does not define (see `docs/DECISIONS.md`) | Anything is allowed. A difference is a finding, not a failure. |
| `statistical` | A result that depends on how percentiles are estimated from samples (D-01) | Match only if the implementation uses the same method. A difference is a finding. |

Run `normative` and `invalid_input` vectors for conformance. Run the others to
see where implementations differ.

## `input.requirement`

```json
{
  "direction": null,
  "min_throughput_mbps": 4,
  "rop":  {"latency": [{"percentile": 99, "latency_ms": 200}], "loss_ratio": 0.01},
  "cpup": {"latency": [{"percentile": 99, "latency_ms": 500}], "loss_ratio": 0.05}
}
```

`direction` is `"two-way"`, `"source-to-destination"`,
`"destination-to-source"` or absent. A complete report states it (Section 3.2.1).

## `input.measurement`

The latency comes in one of two forms.

**Percentiles already computed:**

```json
{
  "latency": [{"percentile": 99, "latency_ms": 350}],
  "loss_ratio": 0.02,
  "throughput_mbps": 28,
  "sample_count": 10000,
  "direction": "two-way",
  "metadata": {
    "method": {"name": null, "class": "active", "protocol_layer": "UDP"},
    "configuration": {"probe_packet_size_bytes": null,
                      "traffic_class": "best effort",
                      "sampling_method": "cyclic, N = 10 ms"},
    "path": {"source": "host-a", "destination": "host-b",
             "network_segments": ["access", "transit"],
             "measurement_points": null},
    "duration": {"first_sample_timestamp": "2026-11-18T12:00:00Z",
                 "duration_ms": 100000}
  }
}
```

`direction`, `sample_count` and `metadata` give context and do not enter the
calculation. A complete report carries all three (Section 3.1.2).
`sample_count` also drives the sample-size warning. With `samples_ms`, the
count is the length of the list and `sample_count` is ignored.

### Metadata

The layout is this project's own. The draft asks for the information, not a
format (see `docs/DECISIONS.md` D-09). Another implementation may carry the same
information differently. Required in a complete report: `method.class` (`active`, `passive` or
`hybrid`, compared without regard to case, as the draft capitalizes them), `method.protocol_layer`, `configuration.traffic_class`,
`configuration.sampling_method`, `path.source`, `path.destination`,
`path.network_segments` (a list, may be empty), `duration.first_sample_timestamp`
and `duration.duration_ms` (0 or more). Optional ("if applicable" in the draft):
`method.name`, `configuration.probe_packet_size_bytes`, `path.measurement_points`.
The content is not interpreted beyond that.

**Raw samples:** use `"samples_ms": [..]` instead of `"latency"`, and optionally
`"percentile_method"` (default `"linear"`). The implementation estimates the
percentiles listed in the requirement.

| Method | Value at quantile `q = percentile / 100`, on the sorted samples `s[0..n-1]` |
|---|---|
| `linear` | `h = (n-1)*q`; `s[floor(h)] + (h - floor(h)) * (s[floor(h)+1] - s[floor(h)])` (the last index is `n-1`) |
| `nearest_rank` | `s[max(1, ceil(q*n)) - 1]` |
| `higher` | `s[ceil((n-1)*q)]` |

Compute the indices with exact arithmetic, not binary floating point. With
1000 samples, `ceil(0.999 * 1000)` must be 999. Percentile 0 is the minimum and
percentile 100 is the maximum. The draft does not define the method; see
`docs/DECISIONS.md` D-01.

## `expected`

**Scores.** All four are required:

```json
{"qoo": 50, "latency": 50, "loss": 75, "throughput": 100}
```

Compare with an absolute tolerance of `1e-9`. `qoo` is the minimum of the other
three.

**Error.** The input must be rejected:

```json
{"error": {"kind": "spec_violation", "section": "3.2.1"}}
{"error": {"kind": "unspecified_input", "decision": "D-03"}}
```

| `kind` | Meaning |
|---|---|
| `spec_violation` | The draft text states a rule and the input breaks it. `section` is the draft section. An implementation must reject the input. |
| `unspecified_input` | The draft text does not say what to do. `decision` is the entry in `docs/DECISIONS.md` that records this implementation's choice. Another implementation may choose differently. A difference here is a finding, not a failure. |

The error text, the exception type and the name of the field are not part of
the vector. Only whether the input is rejected, and the `kind`, are compared.

## Stages

A `calculation` vector (the default) is run by scoring the input. A `report`
vector first checks that the input is a complete report, as described in
Section 3.1.2 and 3.2.1, and then scores it. In qoo-py this check is
`validate_report`. An implementation that only computes the score can skip
`report` vectors.

The worked example of Section 3.4 is vector `v01-draft-example`, as written,
with no direction, metadata or sample count. Vector
`v42-draft-example-full-report` is the same example as a complete report
(`docs/DECISIONS.md` D-15). Both score 50, 50, 75, 100.

## Warnings

`SampleSizeWarning` is raised when `sample_count < 1 / (1 - p_max)`, where
`p_max` is the highest requested percentile below 100 (D-08). The score is
still computed. This rule is a choice of this implementation, so the warning is
also a point where implementations may differ.
