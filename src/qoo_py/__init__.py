"""qoo-py: an independent implementation of QoO (draft-ietf-ippm-qoo-11)."""

from .errors import (
    MalformedInput,
    QooInputError,
    SampleSizeWarning,
    SpecViolation,
    UnspecifiedInput,
)
from .io import load_case, parse_case, score_to_dict
from .model import (
    LatencyPoint,
    Measurement,
    MeasurementMetadata,
    Requirement,
    Score,
    Thresholds,
)
from .percentile import METHODS, percentile, quantile
from .score import compute_qoo
from .validate import validate_report

__all__ = [
    "METHODS",
    "LatencyPoint",
    "MalformedInput",
    "Measurement",
    "MeasurementMetadata",
    "QooInputError",
    "Requirement",
    "SampleSizeWarning",
    "Score",
    "SpecViolation",
    "Thresholds",
    "UnspecifiedInput",
    "compute_qoo",
    "load_case",
    "parse_case",
    "percentile",
    "quantile",
    "score_to_dict",
    "validate_report",
]
