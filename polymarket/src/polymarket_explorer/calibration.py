from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True, slots=True)
class CalibrationSample:
    probability: float
    outcome: bool

    def __post_init__(self) -> None:
        if not 0 <= self.probability <= 1:
            raise ValueError("probability must be between 0 and 1")


@dataclass(frozen=True, slots=True)
class CalibrationReport:
    sample_count: int
    brier_score: float
    mean_prediction: float
    observed_frequency: float
    calibration_gap: float
    meets_minimum_sample: bool


def assess(samples: Sequence[CalibrationSample], *, minimum_samples: int = 30) -> CalibrationReport:
    if minimum_samples < 1:
        raise ValueError("minimum_samples must be positive")
    if not samples:
        raise ValueError("at least one calibration sample is required")
    probabilities = [sample.probability for sample in samples]
    outcomes = [float(sample.outcome) for sample in samples]
    mean_prediction = sum(probabilities) / len(samples)
    observed_frequency = sum(outcomes) / len(samples)
    brier = sum((probability - outcome) ** 2 for probability, outcome in zip(probabilities, outcomes)) / len(samples)
    return CalibrationReport(len(samples), brier, mean_prediction, observed_frequency, mean_prediction - observed_frequency, len(samples) >= minimum_samples)
