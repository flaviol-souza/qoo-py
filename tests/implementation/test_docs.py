"""Checks that the code and docs/DECISIONS.md agree."""

from __future__ import annotations

import re

from ..helpers import ROOT

DECISIONS = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
TYPES = (
    "Conformance",
    "Behaviour not specified",
    "Validation policy",
    "Extension",
    "Representation choice",
    "Test data",
)


def test_every_decision_in_code_is_documented() -> None:
    used: set[str] = set()
    for src in (ROOT / "src" / "qoo_py").glob("*.py"):
        used |= set(re.findall(r"D-\d\d", src.read_text(encoding="utf-8")))
    documented = set(re.findall(r"^## (D-\d\d)\b", DECISIONS, flags=re.MULTILINE))
    assert used <= documented, sorted(used - documented)


def test_every_decision_is_complete() -> None:
    blocks = re.split(r"^## ", DECISIONS, flags=re.MULTILINE)[1:]
    assert blocks
    for block in blocks:
        title = block.splitlines()[0]
        for label in (
            "Section:",
            "Type:",
            "Choice:",
            "Alternatives:",
            "Reason:",
            "Date:",
        ):
            assert label in block, f"{title}: missing {label}"
        kind = re.search(r"^- Type: (.*)$", block, flags=re.MULTILINE)
        assert kind and kind.group(1).startswith(TYPES), title
