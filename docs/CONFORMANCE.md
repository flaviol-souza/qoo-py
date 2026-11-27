# Conformance map

Maps what draft-ietf-ippm-qoo-11 requires to the code, the tests and the vectors.
"Code" names a function in `src/qoo_py/`. Vectors are in `vectors/`. Entries
named D-xx are in `docs/DECISIONS.md`.

Tests are split the same way. `tests/conformance/` checks only rules of the
draft: the vectors of category `normative` and `invalid_input`, the Section
3.1.2 metadata and the properties of the Section 3.3 score. `tests/implementation/`
checks what qoo-py does beyond the draft: the D-xx choices, percentile
estimation, JSON parsing and the documentation. Run `pytest tests/conformance`
to check conformance alone.

Scope: the data model, the validation and the calculation (Sections 3.2 and
3.3), plus the Section 3.1.2 rule that a measurement carries its metadata.
Taking measurements (Section 3.1) is out of scope: the library reads values
that another tool measured.

## Section 3.1.2: metadata that accompanies a measurement

The metadata is context for a result and does not enter the calculation.
`validate_report` checks that a report carries it (D-09). The vectors below
have `stage: report`.

| Draft item | Rule | Code | Test or vector |
|---|---|---|---|
| Standard name or reference | If applicable. Optional. | `MeasurementMetadata.method_name` | `conformance/test_metadata::test_if_applicable_items_may_be_absent`, v36 |
| Measurement class | Required. Active, Passive or Hybrid, compared without regard to case. | `validate_metadata` | v31, v41, `conformance/test_metadata` |
| Protocol layer | Required | `validate_metadata` | `conformance/test_metadata` |
| Probe packet size | If applicable. Optional. | `MeasurementMetadata.probe_packet_size_bytes` | `conformance/test_metadata::test_if_applicable_items_may_be_absent`, v36 |
| Traffic class | Required | `validate_metadata` | v30, `conformance/test_metadata` |
| Sampling method | Required | `validate_metadata` | `conformance/test_metadata` |
| Endpoints (source, destination) | Required | `validate_metadata` | `conformance/test_metadata` |
| Network segments traversed | Required | `validate_metadata` | `conformance/test_metadata` |
| Measurement points | If applicable. Optional. | `MeasurementMetadata.measurement_points` | v36 |
| Direction | Required | `validate_report` | v34 |
| Timestamp of first sample | Required | `validate_metadata` | `conformance/test_metadata` |
| Duration of the sampling period | Required, non-negative | `validate_metadata` | v40, `conformance/test_metadata` |
| Number of samples | Required | `validate_report` | v32 |
| Metadata absent | Rejected | `validate_report` | v29 |

The content of the fields is not interpreted (D-09). The draft gives no format.

Not implemented: the precision assessment that implementers "should" consider
(repeatability, sampling frequency, timing jitter, confidence intervals).

## Section 3.2 and 3.2.1: requirements

| Draft rule | Code | Test or vector |
|---|---|---|
| Latency is a set of percentile-latency tuples. Loss is one ratio. Throughput is a minimum. | `Requirement`, `Thresholds`, `LatencyPoint` | v01 |
| ROP and CPUP use the same percentiles | `validate_requirement` | v08 |
| Requirement percentiles are present in the measurement | `validate_pair` | v09 |
| Latency, loss and throughput values are non-negative | `_check_points`, `_check_loss`, `_check_throughput` | v25, v26, v27 |
| The requirement states one-way or two-way, and the direction if one-way | `validate_report` | v33 |

Not implemented: the optional split of a two-way requirement into its two
one-way parts. Section 3.2.2 (how to create requirements) is guidance, not a
rule, and is out of scope.

## Section 3.3: calculation

| Draft rule | Code | Test or vector |
|---|---|---|
| Requirement and measurement use the same direction, when both state it | `validate_pair` | v21, v35 |
| All ROP met: 100 | `compute_qoo` | v02 |
| A CPUP or the throughput requirement failed: 0 | `compute_qoo` | v03, v04, v06 |
| Between: the worst of latency and loss | `compute_qoo` | v01 |
| 3.3.1 QoO is the minimum of the three scores | `compute_qoo` | v01, `conformance/test_score_properties` |
| 3.3.2 Latency: interpolate per percentile, clamp to 0..1, take the minimum | `_interpolate`, `compute_qoo` | v01, v03, `conformance/test_score_properties` |
| 3.3.3 Loss: same interpolation on the mean loss ratio | `_interpolate`, `compute_qoo` | v06, v07 |
| 3.3.4 Throughput: 100 if measured is at least the minimum, else 0 | `compute_qoo` | v04, v05 |
| 3.4 Worked example gives QoO 50 | `compute_qoo` | v01 as written, v42 as a complete report (D-15) |

## Not covered

| Part of the draft | Reason |
|---|---|
| 3.1 and 3.1.1: how to measure | Out of scope. The library reads measured values. |
| 3.2.2: creating requirements | Guidance, not a rule. |
| 4.5 multipath, 4.6 adaptive applications, 4.7 continuous measurement | Operational guidance. Not implemented. |
| 5 and 6: weaknesses, security | Not code. |

## Behaviour that is not in the draft

The code also does things the draft does not describe. Each is a `D-xx` entry
with its type: how a percentile is estimated from samples (D-01), rejecting
ROP equal to CPUP or CPUP below ROP (D-03, D-04), rejecting zero samples
(D-05), the sample-size warning (D-08), and the input checks D-06, D-07, D-11
to D-14. None of them is a rule of the draft.
