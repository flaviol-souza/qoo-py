"""Vectors for rules the draft states (categories normative and invalid_input)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ..helpers import CONFORMANCE, run_vector, vectors


@pytest.mark.parametrize("path", vectors(CONFORMANCE), ids=lambda p: p.stem)
def test_vector(path: Path) -> None:
    run_vector(path)
