"""Stage 1 predictive-intelligence evaluation, reported per group.

Pure reporting over caller-supplied binary outcomes and probabilities. It
fits nothing and passes nothing: acceptance thresholds belong to the frozen
experiment design, while this module makes discrimination, proper scoring,
calibration, threshold metrics and thin groups visible side by side so a
pooled result cannot hide a failed asset, regime or period. Undefined
metrics (for example AUC inside a single-class group) are reported as None,
never as invented values. Groups are caller labels, so the same report
serves same-market, cross-asset and cross-regime evaluation.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

__all__ = [
    "CalibrationBin",
    "EvaluationReport",
    "GroupEvaluation",
    "evaluate_probabilities",
]

_EPSILON = 1e-15
_THRESHOLD = 0.5


@dataclass(frozen=True, slots=True)
class CalibrationBin:
    """Observed frequencies inside one equal-width probability band."""

    bin_index: int
    low: float
    high: float
    n: int
    mean_predicted: float
    observed_rate: float

    def document(self) -> dict[str, object]:
        return {
            "bin": self.bin_index,
            "low": self.low,
            "high": self.high,
            "n": self.n,
            "meanPredicted": self.mean_predicted,
            "observedRate": self.observed_rate,
        }


@dataclass(frozen=True, slots=True)
class GroupEvaluation:
    """Proper scoring and threshold metrics for one caller-labelled group."""

    group: str
    n: int
    prevalence: float
    auc: float | None
    brier: float
    prevalence_brier: float
    log_loss: float
    prevalence_log_loss: float
    precision: float | None
    recall: float | None
    accuracy: float
    expected_calibration_error: float
    meets_minimum_n: bool
    calibration: tuple[CalibrationBin, ...]

    def document(self) -> dict[str, object]:
        return {
            "group": self.group,
            "n": self.n,
            "prevalence": self.prevalence,
            "auc": self.auc,
            "brier": self.brier,
            "prevalenceBrier": self.prevalence_brier,
            "logLoss": self.log_loss,
            "prevalenceLogLoss": self.prevalence_log_loss,
            "precision": self.precision,
            "recall": self.recall,
            "accuracy": self.accuracy,
            "expectedCalibrationError": self.expected_calibration_error,
            "meetsMinimumN": self.meets_minimum_n,
            "calibration": [item.document() for item in self.calibration],
        }


@dataclass(frozen=True, slots=True)
class EvaluationReport:
    """Pooled metrics plus the per-group rows that must not be hidden."""

    overall: GroupEvaluation
    groups: tuple[GroupEvaluation, ...]
    minimum_group_n: int

    def document(self) -> dict[str, object]:
        return {
            "overall": self.overall.document(),
            "groups": [group.document() for group in self.groups],
            "minimumGroupN": self.minimum_group_n,
        }


def _validate(
    outcomes: Sequence[int],
    probabilities: Sequence[float],
    groups: Sequence[str],
    *,
    minimum_group_n: int,
    bins: int,
) -> tuple[list[int], list[float], list[str]]:
    if type(minimum_group_n) is not int or minimum_group_n < 1:
        raise ValueError("minimum_group_n must be a positive integer")
    if type(bins) is not int or bins < 1:
        raise ValueError("bins must be a positive integer")
    if not (len(outcomes) == len(probabilities) == len(groups)):
        raise ValueError("outcomes, probabilities and groups must have equal lengths")
    if not outcomes:
        raise ValueError("Evaluation needs at least one outcome")

    checked_outcomes: list[int] = []
    checked_probabilities: list[float] = []
    checked_groups: list[str] = []
    for outcome, probability, group in zip(outcomes, probabilities, groups, strict=True):
        if type(outcome) is not int or outcome not in (0, 1):
            raise ValueError("Every outcome must be the integer 0 or 1")
        if type(probability) not in (int, float):
            raise ValueError("Every probability must be a number")
        value = float(probability)
        if not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError("Every probability must be finite and between 0 and 1")
        if type(group) is not str or not group.strip():
            raise ValueError("Every group label must be a non-empty string")
        checked_outcomes.append(outcome)
        checked_probabilities.append(value)
        checked_groups.append(group)
    return checked_outcomes, checked_probabilities, checked_groups


def _log_loss(outcomes: Sequence[int], probabilities: Sequence[float]) -> float:
    total = 0.0
    for outcome, probability in zip(outcomes, probabilities, strict=True):
        clipped = min(max(probability, _EPSILON), 1.0 - _EPSILON)
        total += -(outcome * math.log(clipped) + (1 - outcome) * math.log(1.0 - clipped))
    return total / len(outcomes)


def _auc(outcomes: Sequence[int], probabilities: Sequence[float]) -> float | None:
    positives = sum(outcomes)
    negatives = len(outcomes) - positives
    if positives == 0 or negatives == 0:
        return None
    ranked = sorted(zip(probabilities, outcomes, strict=True), key=lambda item: item[0])
    rank_sum_positives = 0.0
    index = 0
    while index < len(ranked):
        end = index + 1
        while end < len(ranked) and ranked[end][0] == ranked[index][0]:
            end += 1
        average_rank = (index + 1 + end) / 2.0
        for position in range(index, end):
            if ranked[position][1] == 1:
                rank_sum_positives += average_rank
        index = end
    return (rank_sum_positives - positives * (positives + 1) / 2.0) / (positives * negatives)


def _group_metrics(
    label: str,
    outcomes: list[int],
    probabilities: list[float],
    *,
    minimum_group_n: int,
    bins: int,
) -> GroupEvaluation:
    n = len(outcomes)
    prevalence = sum(outcomes) / n
    brier = sum((p - y) ** 2 for y, p in zip(outcomes, probabilities, strict=True)) / n
    prevalence_brier = sum((prevalence - y) ** 2 for y in outcomes) / n

    true_positive = sum(
        1 for y, p in zip(outcomes, probabilities, strict=True) if y == 1 and p >= _THRESHOLD
    )
    false_positive = sum(
        1 for y, p in zip(outcomes, probabilities, strict=True) if y == 0 and p >= _THRESHOLD
    )
    false_negative = sum(
        1 for y, p in zip(outcomes, probabilities, strict=True) if y == 1 and p < _THRESHOLD
    )
    correct = sum(
        1 for y, p in zip(outcomes, probabilities, strict=True) if (p >= _THRESHOLD) == (y == 1)
    )

    calibration: list[CalibrationBin] = []
    expected_calibration_error = 0.0
    for bin_index in range(bins):
        low = bin_index / bins
        high = (bin_index + 1) / bins
        members = [
            (y, p)
            for y, p in zip(outcomes, probabilities, strict=True)
            if low <= p < high or (bin_index == bins - 1 and p == 1.0)
        ]
        if not members:
            continue
        mean_predicted = sum(p for _, p in members) / len(members)
        observed_rate = sum(y for y, _ in members) / len(members)
        calibration.append(
            CalibrationBin(
                bin_index=bin_index,
                low=low,
                high=high,
                n=len(members),
                mean_predicted=mean_predicted,
                observed_rate=observed_rate,
            )
        )
        expected_calibration_error += (len(members) / n) * abs(mean_predicted - observed_rate)

    return GroupEvaluation(
        group=label,
        n=n,
        prevalence=prevalence,
        auc=_auc(outcomes, probabilities),
        brier=brier,
        prevalence_brier=prevalence_brier,
        log_loss=_log_loss(outcomes, probabilities),
        prevalence_log_loss=_log_loss(outcomes, [prevalence] * n),
        precision=(
            true_positive / (true_positive + false_positive)
            if true_positive + false_positive
            else None
        ),
        recall=(
            true_positive / (true_positive + false_negative)
            if true_positive + false_negative
            else None
        ),
        accuracy=correct / n,
        expected_calibration_error=expected_calibration_error,
        meets_minimum_n=n >= minimum_group_n,
        calibration=tuple(calibration),
    )


def evaluate_probabilities(
    outcomes: Sequence[int],
    probabilities: Sequence[float],
    groups: Sequence[str],
    *,
    minimum_group_n: int = 30,
    bins: int = 10,
) -> EvaluationReport:
    """Report pooled and per-group probability quality without fitting anything."""
    checked_outcomes, checked_probabilities, checked_groups = _validate(
        outcomes,
        probabilities,
        groups,
        minimum_group_n=minimum_group_n,
        bins=bins,
    )
    overall = _group_metrics(
        "overall",
        checked_outcomes,
        checked_probabilities,
        minimum_group_n=minimum_group_n,
        bins=bins,
    )
    rows: list[GroupEvaluation] = []
    for label in sorted(set(checked_groups)):
        members = [
            (y, p)
            for y, p, group in zip(
                checked_outcomes, checked_probabilities, checked_groups, strict=True
            )
            if group == label
        ]
        rows.append(
            _group_metrics(
                label,
                [y for y, _ in members],
                [p for _, p in members],
                minimum_group_n=minimum_group_n,
                bins=bins,
            )
        )
    return EvaluationReport(
        overall=overall,
        groups=tuple(rows),
        minimum_group_n=minimum_group_n,
    )
