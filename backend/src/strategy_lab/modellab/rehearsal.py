"""Bounded IID synthetic controls for the expectancy research protocol.

This rehearsal checks fitting, validation-only policy selection, explicit
no-trade fallback, power and hard gates. Its IID interval is deliberately
limited to synthetic fixtures; market decisions still require joint-time
calendar-block inference and the registered engine event pipeline.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist

from strategy_lab.modellab.verdict import filter_value, random_veto_percentile

__all__ = [
    "NetPolicySelection",
    "PolicyJudgement",
    "RehearsalReport",
    "RidgeNetArtifact",
    "evaluate_locked_policy",
    "fit_ridge_net",
    "run_synthetic_rehearsal",
    "select_net_policy",
]

POLICY_THRESHOLDS = (0.0, 0.001, 0.0025)
MAX_SYNTHETIC_EVENTS = 10_000
MIN_KEPT_EVENTS = 30
_MDE_Z = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(0.8)
_LOWER_BOUND_Z = NormalDist().inv_cdf(0.975)


@dataclass(frozen=True, slots=True)
class RidgeNetArtifact:
    feature_names: tuple[str, ...]
    means: tuple[float, ...]
    scales: tuple[float, ...]
    coefficients: tuple[float, ...]
    intercept: float
    penalty: float

    def predict(self, row: Sequence[float]) -> float:
        if len(row) != len(self.feature_names):
            raise ValueError("prediction row width does not match fitted features")
        if not all(math.isfinite(value) for value in row):
            raise ValueError("prediction row values must be finite")
        return self.intercept + sum(
            coefficient * ((value - mean) / scale)
            for value, mean, scale, coefficient in zip(
                row, self.means, self.scales, self.coefficients, strict=True
            )
        )

    def document(self) -> dict[str, object]:
        return {
            "schema": "ml-ridge-net/v1",
            "features": list(self.feature_names),
            "means": list(self.means),
            "scales": list(self.scales),
            "coefficients": list(self.coefficients),
            "intercept": self.intercept,
            "penalty": self.penalty,
        }

    @property
    def artifact_hash(self) -> str:
        return _hash(self.document())


@dataclass(frozen=True, slots=True)
class NetPolicySelection:
    threshold: float | None
    validation_value: float | None
    baseline_value: float
    reason: str | None


@dataclass(frozen=True, slots=True)
class PolicyJudgement:
    candidate: bool
    reasons: tuple[str, ...]
    kept_events: int
    detectable_effect_bps: float
    filter_value: float
    random_veto_percentile: float
    no_trade_lower_bps: float
    unfiltered_lift_lower_bps: float


@dataclass(frozen=True, slots=True)
class RehearsalReport:
    seed: int
    noise_trials: int
    noise_false_candidates: int
    edge_trials: int
    edge_recoveries: int
    maximum_detectable_effect_bps: float
    result_hash: str


def _hash(document: object) -> str:
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def _validate_rows(rows: Sequence[Sequence[float]], targets: Sequence[float]) -> tuple[int, int]:
    if not rows or len(rows) != len(targets):
        raise ValueError("ridge fitting needs aligned non-empty rows and returns")
    width = len(rows[0])
    if width < 1 or any(len(row) != width for row in rows):
        raise ValueError("ridge rows must share a non-empty width")
    if not all(math.isfinite(value) for row in rows for value in row) or not all(
        math.isfinite(value) for value in targets
    ):
        raise ValueError("ridge fitting rows and returns must be finite")
    return len(rows), width


def _solve(matrix: list[list[float]], values: list[float]) -> list[float]:
    size = len(values)
    augmented = [[*matrix[row][:], values[row]] for row in range(size)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-14:
            raise ValueError("ridge normal equations are singular")
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [value / divisor for value in augmented[column]]
        for row in range(size):
            if row == column:
                continue
            factor = augmented[row][column]
            if factor == 0.0:
                continue
            augmented[row] = [
                current - factor * pivot_value
                for current, pivot_value in zip(augmented[row], augmented[column], strict=True)
            ]
    return [augmented[row][-1] for row in range(size)]


def fit_ridge_net(
    rows: Sequence[Sequence[float]],
    net_returns: Sequence[float],
    *,
    feature_names: Sequence[str] | None = None,
    penalty: float = 1.0,
) -> RidgeNetArtifact:
    """Fit standardised ridge regression with an unpenalised intercept."""
    n, width = _validate_rows(rows, net_returns)
    if not math.isfinite(penalty) or penalty <= 0:
        raise ValueError("ridge penalty must be finite and above zero")
    names = tuple(
        (f"feature_{index}" for index in range(width)) if feature_names is None else feature_names
    )
    if len(names) != width or len(set(names)) != width:
        raise ValueError("feature names must be unique and align with row width")
    means = tuple(sum(row[index] for row in rows) / n for index in range(width))
    scales = tuple(
        math.sqrt(sum((row[index] - means[index]) ** 2 for row in rows) / n) or 1.0
        for index in range(width)
    )
    standardised = [
        tuple((row[index] - means[index]) / scales[index] for index in range(width)) for row in rows
    ]
    dimension = width + 1
    gram = [[0.0] * dimension for _ in range(dimension)]
    rhs = [0.0] * dimension
    for row, target in zip(standardised, net_returns, strict=True):
        vector = (1.0, *row)
        for left in range(dimension):
            rhs[left] += vector[left] * target
            for right in range(dimension):
                gram[left][right] += vector[left] * vector[right]
    for index in range(1, dimension):
        gram[index][index] += penalty
    solution = _solve(gram, rhs)
    return RidgeNetArtifact(
        feature_names=names,
        means=means,
        scales=scales,
        coefficients=tuple(solution[1:]),
        intercept=solution[0],
        penalty=penalty,
    )


def select_net_policy(
    forecasts: Sequence[float],
    net_returns: Sequence[float],
    *,
    min_kept: int = MIN_KEPT_EVENTS,
) -> NetPolicySelection:
    """Choose from the fixed 0/10/25 bps grid on validation evidence only."""
    if len(forecasts) != len(net_returns) or not forecasts:
        raise ValueError("policy selection needs aligned non-empty validation arrays")
    if min_kept < 1:
        raise ValueError("min_kept must be at least one")
    if not all(math.isfinite(value) for value in (*forecasts, *net_returns)):
        raise ValueError("policy selection inputs must be finite")
    baseline = max(0.0, sum(net_returns) / len(net_returns))
    best: tuple[float, float] | None = None
    for threshold in POLICY_THRESHOLDS:
        kept = [
            result
            for forecast, result in zip(forecasts, net_returns, strict=True)
            if forecast >= threshold
        ]
        if len(kept) < min_kept:
            continue
        value = sum(kept) / len(net_returns)
        if best is None or value > best[0] or (value == best[0] and threshold > best[1]):
            best = (value, threshold)
    if best is None or best[0] <= baseline:
        return NetPolicySelection(None, None, baseline, "no positive validation improvement")
    return NetPolicySelection(best[1], best[0], baseline, None)


def _sample_sd(values: Sequence[float]) -> float:
    if len(values) < 2:
        return math.inf
    mean = sum(values) / len(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / (len(values) - 1))


def evaluate_locked_policy(
    forecasts: Sequence[float],
    net_returns: Sequence[float],
    selection: NetPolicySelection,
    *,
    fresh: bool,
    risk_ok: bool,
    seed: int,
) -> PolicyJudgement:
    """Evaluate a frozen validation policy against one untouched IID window."""
    if len(forecasts) != len(net_returns) or not forecasts:
        raise ValueError("holdout evaluation needs aligned non-empty arrays")
    if len(net_returns) < 2:
        raise ValueError("holdout evaluation needs at least two events")
    if not all(math.isfinite(value) for value in (*forecasts, *net_returns)):
        raise ValueError("holdout evidence must be finite")
    if selection.threshold is None:
        return PolicyJudgement(
            False,
            (selection.reason or "no-trade policy",),
            0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        )

    keep = [forecast >= selection.threshold for forecast in forecasts]
    kept = [result for result, accepted in zip(net_returns, keep, strict=True) if accepted]
    no_trade_differences = [
        result if accepted else 0.0 for result, accepted in zip(net_returns, keep, strict=True)
    ]
    lift_differences = [
        (result if accepted else 0.0) - result
        for result, accepted in zip(net_returns, keep, strict=True)
    ]
    sd_no_trade = _sample_sd(no_trade_differences)
    sd_lift = _sample_sd(lift_differences)
    n = len(net_returns)
    no_trade_mean = sum(no_trade_differences) / n
    lift_mean = sum(lift_differences) / n
    no_trade_lower = no_trade_mean - _LOWER_BOUND_Z * sd_no_trade / math.sqrt(n)
    lift_lower = lift_mean - _LOWER_BOUND_Z * sd_lift / math.sqrt(n)
    mde = max(sd_no_trade, sd_lift) * _MDE_Z / math.sqrt(n) * 10_000
    value = filter_value(net_returns, keep)
    veto_percentile = random_veto_percentile(net_returns, keep, seed=seed, draws=100)
    reasons: list[str] = []
    if not fresh:
        reasons.append("stale inputs")
    if not risk_ok:
        reasons.append("risk cap broken")
    if len(kept) < MIN_KEPT_EVENTS:
        reasons.append("insufficient kept events")
    if not kept or sum(kept) / len(kept) <= 0:
        reasons.append("kept net expectancy is not positive")
    if value <= 0:
        reasons.append("filter value is not positive")
    if no_trade_lower <= 0:
        reasons.append("kept policy does not beat no-trade")
    if lift_lower <= 0:
        reasons.append("kept policy does not beat unfiltered")
    if veto_percentile < 0.95:
        reasons.append("random-veto percentile below 95")
    if mde > 10.0:
        reasons.append("detectable effect exceeds 10 bps")
    return PolicyJudgement(
        candidate=not reasons,
        reasons=tuple(reasons),
        kept_events=len(kept),
        detectable_effect_bps=mde,
        filter_value=value,
        random_veto_percentile=veto_percentile,
        no_trade_lower_bps=no_trade_lower * 10_000,
        unfiltered_lift_lower_bps=lift_lower * 10_000,
    )


def _synthetic_trial(seed: int, *, planted: bool, event_count: int) -> PolicyJudgement:
    rng = random.Random(seed)  # noqa: S311 - seeded synthetic controls, not security
    rows: list[tuple[float, ...]] = []
    returns: list[float] = []
    for _ in range(event_count):
        signal = rng.uniform(-1.0, 1.0)
        row = (signal, *(rng.gauss(0.0, 1.0) for _ in range(5)))
        gross_edge = 0.012 * signal if planted else 0.0
        returns.append(gross_edge + rng.gauss(0.0, 0.01) - 0.001)
        rows.append(row)
    train_end = event_count * 60 // 100
    validation_end = event_count * 80 // 100
    model = fit_ridge_net(
        rows[:train_end],
        returns[:train_end],
        feature_names=("signal", "noise_1", "noise_2", "noise_3", "noise_4", "noise_5"),
    )
    validation_forecasts = [model.predict(row) for row in rows[train_end:validation_end]]
    selection = select_net_policy(validation_forecasts, returns[train_end:validation_end])
    holdout_forecasts = [model.predict(row) for row in rows[validation_end:]]
    return evaluate_locked_policy(
        holdout_forecasts,
        returns[validation_end:],
        selection,
        fresh=True,
        risk_ok=True,
        seed=seed,
    )


def _judgement_document(item: PolicyJudgement) -> dict[str, object]:
    return {
        "candidate": item.candidate,
        "reasons": list(item.reasons),
        "keptEvents": item.kept_events,
        "detectableEffectBps": item.detectable_effect_bps,
        "filterValue": item.filter_value,
        "randomVetoPercentile": item.random_veto_percentile,
        "noTradeLowerBps": item.no_trade_lower_bps,
        "unfilteredLiftLowerBps": item.unfiltered_lift_lower_bps,
    }


def run_synthetic_rehearsal(
    *,
    seed: int = 20261227,
    noise_trials: int = 200,
    edge_trials: int = 100,
    events_per_trial: int = MAX_SYNTHETIC_EVENTS,
) -> RehearsalReport:
    """Run deterministic noise and strong-edge controls without network I/O."""
    if noise_trials < 1 or edge_trials < 1:
        raise ValueError("rehearsal needs at least one noise and one edge trial")
    if events_per_trial < 500 or events_per_trial > MAX_SYNTHETIC_EVENTS:
        raise ValueError("synthetic trial size must be between 500 and 10,000 events")
    noise = [
        _synthetic_trial(seed * 1_000_003 + index, planted=False, event_count=events_per_trial)
        for index in range(noise_trials)
    ]
    edges = [
        _synthetic_trial(
            seed * 1_000_003 + noise_trials + index,
            planted=True,
            event_count=events_per_trial,
        )
        for index in range(edge_trials)
    ]
    noise_false_candidates = sum(item.candidate for item in noise)
    edge_recoveries = sum(item.candidate for item in edges)
    maximum_detectable_effect_bps = max(item.detectable_effect_bps for item in (*noise, *edges))
    payload = {
        "seed": seed,
        "noiseTrials": noise_trials,
        "noiseFalseCandidates": noise_false_candidates,
        "edgeTrials": edge_trials,
        "edgeRecoveries": edge_recoveries,
        "maximumDetectableEffectBps": maximum_detectable_effect_bps,
        "noiseJudgements": [_judgement_document(item) for item in noise],
        "edgeJudgements": [_judgement_document(item) for item in edges],
    }
    return RehearsalReport(
        seed=seed,
        noise_trials=noise_trials,
        noise_false_candidates=noise_false_candidates,
        edge_trials=edge_trials,
        edge_recoveries=edge_recoveries,
        maximum_detectable_effect_bps=maximum_detectable_effect_bps,
        result_hash=_hash(payload),
    )
