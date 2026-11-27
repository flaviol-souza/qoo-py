# qoo-py

Independent Python implementation of the QoO calculation framework defined in
[draft-ietf-ippm-qoo-11](https://datatracker.ietf.org/doc/draft-ietf-ippm-qoo/).
It covers the data model, validation and calculation (Sections 3.2 and 3.3) and
the metadata rule of Section 3.1.2. It does not take measurements: it reads
values that another tool measured. It exists so other implementations can be
cross-checked.

Status: research prototype. Standard library only.

## Use

```python
from qoo_py import compute_qoo, load_case

req, meas = load_case("case.json")  # format: see vectors/README.md
score = compute_qoo(req, meas)
print(score.qoo, score.latency, score.loss, score.throughput)
```

A measurement must carry its direction, its sample count and the Section 3.1.2
metadata, and a requirement must state its direction. Without them,
`compute_qoo` raises `SpecViolation`. The metadata layout is described in
`vectors/README.md`. Units are in the field names: `latency_ms`, `loss_ratio` (0 to 1), `throughput_mbps`.
Requirements use percentiles from 0 to 100.

## Repository

| Path | Content |
|---|---|
| `src/qoo_py/` | The library |
| `vectors/` | Language-neutral JSON test vectors (format in `vectors/README.md`) |
| `docs/CONFORMANCE.md` | What the draft requires, and where the code, tests and vectors cover it |
| `docs/DECISIONS.md` | Every choice this implementation made, by type |
| `tests/conformance/` | Tests of the rules of the draft, including the `normative` and `invalid_input` vectors |
| `tests/implementation/` | Tests of what qoo-py adds: D-xx choices, percentile estimation, JSON parsing, docs |
| `experiments/` | `percentile_sensitivity.py` and its results in `experiments/results/` (how much the percentile method changes the score, by sample size) |

The vectors can be run by any other implementation.

## Develop

```
python -m pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

## Implementation report (RFC 7942 format)

Report on this implementation in the format of RFC 7942. It is meant for this
README and for a message to the IPPM working group list, not for the draft
itself. Placeholders in angle brackets are still open.

```
Implementation: qoo-py
Repository: https://github.com/flaviol-souza/qoo-py
Organization: ITA (Brazil) [/ IFSP, if applicable]
Language: Python
Description: Independent Python implementation of the QoO calculation
  framework, covering the mathematical components described in
  Sections 3.2 and 3.3 of draft-ietf-ippm-qoo-11, with input
  validation, percentile estimation and language-neutral test vectors.
  It is intended to support independent verification and experimental
  evaluation of the QoO framework. It does not take measurements.
Maturity: Research prototype
Coverage: QoO calculation (latency, loss and throughput components),
  input validation (Sections 3.1.2, 3.2.1 and 3.3) and percentile
  estimation. See docs/CONFORMANCE.md for the item-by-item map.
Version compatibility: draft-ietf-ippm-qoo-11
Licensing: MIT
Implementation experience: Independent implementation; cross-validation
  pending. Implemented from the draft text. Parts of the qoo-c source
  were reviewed beforehand to check coverage; qoo-c was otherwise used
  only as a black box. Reproduces the Section 3.4 example (QoO = 50);
  the example gives no direction, metadata or sample count, so the test
  vector adds them. Behaviour the text does not define: percentile
  estimation method; degenerate or inverted thresholds (ROP = CPUP,
  CPUP < ROP); empty sample sets. [cross-check results against qoo-c]
Contact: <institutional email>
Last updated: <date>
```

## License

MIT. See `LICENSE`.
