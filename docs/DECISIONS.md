# Decisions

Each entry records a choice of this implementation, or a requirement of the
draft that the code enforces. `Section` is the draft section the entry relates
to. The code cites these IDs in its error messages. A choice recorded here is
not a rule of the draft, and another implementation may choose differently.

`Type` tells which kind of entry it is:

| Type | Meaning |
|---|---|
| Conformance | The draft requires it. The code enforces it. Listed so the reader can see how. |
| Behaviour not specified | The draft does not say what to do. The code picks one behaviour. |
| Validation policy | The code rejects an input that the draft does not forbid in so many words. It is a sensible check, not a rule of the draft. |
| Extension | Behaviour the draft does not describe at all. It does not change the score. |
| Representation choice | How a value is written in this code. |
| Test data | Values added to a test input. |

A rule the draft states is reported as `SpecViolation` and cites the section. Everything else is `UnspecifiedInput` and cites the entry here.

## D-01 Percentile estimation method
- Section: 3.1.1, 3.3.2
- Type: Behaviour not specified
- Choice: the draft does not define how a percentile is estimated from samples. The default is `linear` (interpolation between the two nearest ranks, NumPy's default). Two more methods are available: `nearest_rank` and `higher`.
- Alternatives: t-digest (what qoo-c uses). Not implemented here, so that a later comparison with qoo-c treats it as a black box. `statistics.quantiles` was not used: its default method is `exclusive`, not `linear`.
- Reason: for a metric where a high percentile means worse, a method that underestimates the tail makes the score optimistic. `higher` never underestimates it, so it gives the lowest score of the three. The three methods are kept so the gap can be measured (vectors v17, v18, v19).
- Date: 2026-11-18

## D-02 Units of percentile and quantile
- Section: 3.2
- Type: Representation choice
- Choice: a requirement uses a percentile in 0..100. The internal function uses a quantile in 0..1. Percentile 0 is the minimum sample and percentile 100 is the maximum.
- Alternatives: percentile in 0..1 everywhere.
- Reason: the draft writes percentiles as 99 and 99.9. Keeping that avoids a conversion at the boundary.
- Date: 2026-11-18

## D-03 ROP equal to CPUP is rejected
- Section: 3.3.2, 3.3.3
- Type: Behaviour not specified
- Choice: if ROP equals CPUP for a latency percentile or for loss, the input is rejected with `UnspecifiedInput`. The formula divides by zero and the text does not say what to do.
- Alternatives: treat it as a step function (score 100 if the measurement is at or below the threshold, otherwise 0). Not adopted: it adds a rule the text does not state.
- Reason: reject rather than invent a rule.
- Date: 2026-11-18

## D-04 CPUP below ROP is rejected
- Section: 3.3.2, 3.3.3
- Type: Validation policy
- Choice: if CPUP is lower than ROP the input is rejected.
- Alternatives: accept and let the clamp decide. The formula then gives a score that grows as conditions get worse.
- Reason: the draft defines ROP as the better threshold. An inverted pair is most likely an input mistake.
- Date: 2026-11-18

## D-05 Zero samples are rejected
- Section: 3.1.1
- Type: Behaviour not specified
- Choice: a sample set of size zero, or `sample_count` of 0, is rejected (vectors v13, v39).
- Alternatives: score 0. Not adopted: no percentile exists, so any score would be invented.
- Reason: the text discusses small sample counts but does not cover zero.
- Date: 2026-11-18

## D-06 Invalid measured latency is rejected
- Section: 3.1.2
- Type: Validation policy (measured values). For requirements the draft states the rule, see below
- Choice: a negative or non-finite latency in a *measurement* (a percentile value or a raw sample) is rejected with `UnspecifiedInput`. Non-finite latency in a requirement is rejected the same way. A *negative latency in a requirement* is not a decision: Section 3.2.1 says requirements are "non-negative percentile-latency tuples", so it is a `SpecViolation` (vector v25). A negative raw sample is rejected the same way as a negative measured value (vector v37).
- Alternatives: clamp negative measurements to 0.
- Reason: the draft states the non-negative rule for requirements only. A negative measured latency points to a clock error. Hiding it would hide the error.
- Date: 2026-11-18

## D-07 Loss is a ratio from 0 to 1
- Section: 3.2.1, 3.3.3
- Type: Validation policy (the upper limit and measured values). For requirements the draft states the lower limit, see below
- Choice: `loss_ratio` must be in 0..1, in requirements and in measurements. Negative loss in a requirement is a `SpecViolation` (3.2.1 says loss requirements are non-negative; vector v26). The upper limit of 1 is **this implementation's choice**: the text only requires non-negative, so a requirement above 1 (vector v28) and a measurement outside 0..1 (vector v15) are `UnspecifiedInput`. The draft example writes loss in percent (2%), so a value like 2 is a likely mistake.
- Alternatives: accept values above 1 (for example percent values).
- Reason: the unit in the field name and the range check avoid mixing ratio and percent.
- Date: 2026-11-18

## D-08 Sample-size warning
- Section: 3.1.1
- Type: Extension (not part of the draft)
- Choice: a `SampleSizeWarning` is issued if `sample_count < 1 / (1 - p_max)`. `p_max` is the highest requested percentile below 100. For p = 99.9 the limit is 1000 samples. Percentile 100 is the maximum and does not count. The warning does not change the score.
- Alternatives: a fixed number, such as 10. The draft gives 10 only as an example of "insufficient".
- Reason: with fewer than `1 / (1 - p)` samples, the estimate at p is the maximum sample.
- Date: 2026-11-18

## D-09 Section 3.1.2 metadata is required, its content is not interpreted
- Section: 3.1.2
- Type: Conformance (the draft requires it)
- Choice: the draft says each measurement "must be accompanied" by metadata, so a measurement without it is rejected with `SpecViolation` (vectors v29, v30, v31, v32, v34). The library requires these items: method class (active, passive or hybrid) and protocol layer; traffic class and sampling method; source, destination and network segments; first-sample timestamp and duration in ms; direction; number of samples. The items the draft marks "if applicable" stay optional: standard name or reference, probe packet size, measurement points. Direction and number of samples are attributes of the measurement itself, not fields of the metadata object: the draft prescribes no serialization, and this layout avoids nesting and a second source for the same value. The draft would also be met by putting them under `metadata.path.direction` and `metadata.duration.sample_count`. The measurement class is checked against the three values the draft lists ("Active, Passive, or Hybrid"), compared without regard to case, and stored in lower case (vector v41). Beyond presence and basic type, the content is not interpreted. The sampling method is free text although the draft also lists its kinds ("Cyclic, Burst, or Passive"): the field must carry their parameters ("cyclic, N = 10 ms"), and the draft gives no grammar for them. The timestamp is free text too, the segment list may be empty, and nothing checks that the duration fits the sample count. Extra keys are kept and returned.
- Alternatives: (1) Accept metadata without requiring it. Not done: not requiring a *format* is not the same as not requiring the *information*. (2) Validate the content (timestamp format, sampling method grammar). Not done: the draft defines no format. (3) Let a caller skip the check because another component already validated it. Not offered: it would make the requirement optional again.
- Reason: the JSON layout under `metadata` is this project's own, not a serialization defined by the draft. It exists so the information can be carried. Another implementation may use a different layout and still conform.
- Date: 2026-11-23

## D-10 Direction is required
- Section: 3.2.1, 3.3
- Type: Conformance (the draft requires it)
- Choice: the requirement and the measurement must both state their direction (`two-way`, `source-to-destination` or `destination-to-source`). A missing direction in the requirement is a `SpecViolation` of 3.2.1 (vector v33). A missing direction in the measurement is a `SpecViolation` of 3.1.2, where the path description includes it (vector v34). A direction that differs between the two is a `SpecViolation` of 3.3 (vectors v21, v35). One-way against two-way counts as different.
- Alternatives: leave direction optional. Not done: it would deviate from the "must" of 3.2.1, and an exception for one example should not make a required field optional. The example is handled in D-15.
- Reason: 3.2.1 says the requirement must specify direction, and 3.3 says requirement and measurement must use the same one.
- Date: 2026-11-23

## D-11 A requirement with no latency percentile is rejected
- Section: 3.2
- Type: Behaviour not specified
- Choice: a requirement must have at least one latency percentile.
- Alternatives: score from loss and throughput only.
- Reason: 3.2 describes three dimensions. The minimum over an empty set is not defined.
- Date: 2026-11-18

## D-12 Invalid throughput is rejected
- Section: 3.2.1, 3.3.4
- Type: Validation policy (measured values). For requirements the draft states the rule, see below
- Choice: a non-finite throughput, or a negative *measured* throughput, is rejected with `UnspecifiedInput`. A negative *required* throughput is a `SpecViolation` (3.2.1: throughput requirements are non-negative; vector v27). The comparison is `>=` as in 3.3.4.
- Alternatives: treat a negative measurement as 0.
- Reason: same as D-06.
- Date: 2026-11-18

## D-13 Repeated percentiles are rejected
- Section: 3.2.1
- Type: Validation policy
- Choice: the same percentile listed twice in one list is rejected.
- Alternatives: keep the last one, or the worst one.
- Reason: either would be a hidden rule.
- Date: 2026-11-18

## D-14 Percentile outside 0..100 is rejected
- Section: 3.2
- Type: Validation policy
- Choice: a percentile below 0 or above 100 is rejected (vector v38).
- Alternatives: clamp.
- Reason: a percentile outside the range has no meaning.
- Date: 2026-11-18

## D-15 The draft example is completed to be a valid input
- Section: 3.4
- Type: Test data
- Choice: the worked example of 3.4 gives no direction, no metadata and no sample count. Vector v01 uses the example's requirements and measurements as written and adds `two-way`, placeholder metadata and 10000 samples. The score is the one in the draft (QoO = 50). The added values are listed in the description of the vector and in `vectors/README.md`.
- Alternatives: make direction and metadata optional so the example runs unchanged (see D-09 and D-10).
- Reason: the added fields do not change the score. Placeholder metadata in one vector is cheaper than a weaker rule for every input. The gap between the example and the rules of 3.1.2 and 3.2.1 is a point to raise with the authors.
- Date: 2026-11-23
