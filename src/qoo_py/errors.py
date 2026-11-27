"""Exceptions and warnings.

Input errors come in two kinds, kept apart on purpose:

* ``SpecViolation``: the draft text requires something and the input breaks
  it. The message cites the draft section.
* ``UnspecifiedInput``: the draft text does not define the behaviour. This
  implementation rejects the input and cites the entry in
  ``docs/DECISIONS.md`` that records the choice. It is a choice or a
  validation policy of this implementation, not a rule of the draft.
"""

from __future__ import annotations


class QooInputError(ValueError):
    """Base class for rejected input."""

    kind = "input_error"

    def __init__(
        self,
        message: str,
        *,
        section: str | None = None,
        decision: str | None = None,
    ) -> None:
        self.section = section
        self.decision = decision
        ref = ""
        if section is not None:
            ref = f" [draft-ietf-ippm-qoo-11 Section {section}]"
        elif decision is not None:
            ref = f" [not defined by the draft; see docs/DECISIONS.md {decision}]"
        super().__init__(f"{message}{ref}")


class SpecViolation(QooInputError):
    """The input breaks a rule that the draft text states."""

    kind = "spec_violation"


class UnspecifiedInput(QooInputError):
    """The draft text does not define the behaviour for this input."""

    kind = "unspecified_input"


class MalformedInput(QooInputError):
    """The input document does not have the expected shape."""

    kind = "malformed_input"


class SampleSizeWarning(UserWarning):
    """Too few samples to estimate the highest requested percentile."""
