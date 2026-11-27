"""Vectors for choices of qoo-py (categories implementation_policy and statistical)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ..helpers import IMPLEMENTATION, run_vector, vectors


@pytest.mark.parametrize("path", vectors(IMPLEMENTATION), ids=lambda p: p.stem)
def test_vector(path: Path) -> None:
    run_vector(path)
