"""Promotion verdicts for Model Lab candidates (ML-NEXT R2).

Default is inconclusive. A candidate earns `candidate` only with a paired
confidence interval above zero, positive net expectancy on kept events,
positive filter value, a passed noise null, a random-veto percentile at or
above 95, passing pessimistic fills and explicit risk evidence. Missing
evidence is inconclusive. `confirmed` additionally requires positive
forward evidence on data that did not exist when the model was frozen, at
a predeclared size.
Detectable effect is computed before any holdout look so hopeless runs
stop before spending evidence.

All randomness is seeded and recorded; resampling operates on stored
returns, never inside the deterministic engine.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist

__all__ = [
    "MIN_EVENTS_FLOOR",
    "ForwardEvidence",
    "VerdictRecord",
    "block_bootstrap_ci",
    "detectable_effect",
    "evaluate_verdict",
    "filter_value",
    "random_veto_percentile",
    "select_threshold_by_filter_value",
]

MIN_EVENTS_FLOOR = 30

_NORM = NormalDist()


@dataclass(frozen=True, slots=True)
class ForwardEvidence:
    """Claimed forward evidence; persistence must be verified by the store."""

    experiment_id: str
    dataset_hash: str
    result_hash: str
    frozen_at: int
    window_start: int
    window_end: int
    observed_at: int
    event_count: int

    def __post_init__(self) -> None:
        if not self.experiment_id.strip():
            raise ValueError("forward evidence needs a persisted experiment id")
        for name, value in (("dataset_hash", self.dataset_hash), ("result_hash", self.result_hash)):
            if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
                raise ValueError(f"forward evidence {name} must be a lowercase SHA-256 hash")
        if self.window_start <= self.frozen_at:
            raise ValueError("forward evidence window must start after the model freeze")
        if self.window_end <= self.window_start or self.observed_at < self.window_end:
            raise ValueError("forward evidence must be complete before it is observed")
        if self.event_count < MIN_EVENTS_FLOOR:
            raise ValueError("forward evidence is below the minimum event count")

    def document(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "experimentId": self.experiment_id,
            "datasetHash": self.dataset_hash,
            "resultHash": self.result_hash,
            "frozenAt": self.frozen_at,
            "windowStart": self.window_start,
            "windowEnd": self.window_end,
            "observedAt": self.observed_at,
            "eventCount": self.event_count,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        payload["evidenceHash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return payload


@dataclass(frozen=True, slots=True)
class VerdictRecord:
    verdict: str
    n_events: int
    detectable_effect_sd: float
    filter_value: float | None
    ci_low: float | None
    ci_high: float | None
    random_veto_percentile: float | None
    detectable_effect_bps: float | None
    detectable_effect_limit_bps: float
    forward_evidence: ForwardEvidence | None
    reasons: tuple[str, ...]

    def document(self) -> dict[str, object]:
        return {
            "verdict": self.verdict,
            "nEvents": self.n_events,
            "detectableEffectSd": self.detectable_effect_sd,
            "filterValue": self.filter_value,
            "ciLow": self.ci_low,
            "ciHigh": self.ci_high,
            "randomVetoPercentile": self.random_veto_percentile,
            "detectableEffectBps": self.detectable_effect_bps,
            "detectableEffectLimitBps": self.detectable_effect_limit_bps,
            "forwardEvidence": (
                self.forward_evidence.document() if self.forward_evidence is not None else None
            ),
            "reasons": list(self.reasons),
        }


def detectable_effect(
    n_holdout: int,
    *,
    keep_fraction: float = 0.5,
    power: float = 0.8,
    alpha: float = 0.05,
) -> float:
    """Smallest kept-vs-overall lift (per-trade SDs) detectable at the power.

    For kept fraction f, Var(kept mean - overall mean) is
    sigma^2 (1-f)/(f n) under independence, from which the table in the
    reconciliation follows. Correlated events need a larger n; callers
    pass effective (uniqueness-weighted) counts.
    """
    if n_holdout < 1:
        raise ValueError("detectable effect needs at least one holdout event")
    if not 0.0 < keep_fraction < 1.0:
        raise ValueError("keep_fraction must be above 0 and below 1")
    z_alpha = _NORM.inv_cdf(1.0 - alpha)
    z_power = _NORM.inv_cdf(power)
    return (z_alpha + z_power) * math.sqrt((1.0 - keep_fraction) / (keep_fraction * n_holdout))


def filter_value(returns: Sequence[float], keep: Sequence[bool]) -> float:
    """Money value of the filter: minus vetoed returns per signal."""
    if len(returns) != len(keep) or not returns:
        raise ValueError("filter value needs aligned non-empty returns and keep flags")
    vetoed = [r for r, k in zip(returns, keep, strict=True) if not k]
    return -sum(vetoed) / len(returns)


def random_veto_percentile(
    returns: Sequence[float],
    keep: Sequence[bool],
    *,
    seed: int,
    draws: int = 2_000,
    groups: Sequence[object] | None = None,
) -> float:
    """Percentile of the observed filter value vs random vetoes at same rate.

    Veto counts are preserved overall, or within each group when `groups`
    is supplied (same-months random vetoes). Higher is more unusual.
    """
    if len(returns) != len(keep) or not returns:
        raise ValueError("random veto needs aligned non-empty inputs")
    if groups is not None and len(groups) != len(returns):
        raise ValueError("groups must align with returns")
    observed = filter_value(returns, keep)
    rng = random.Random(seed)  # noqa: S311 - seeded resampling, seed recorded in the result
    better = 0
    veto_total = sum(1 for k in keep if not k)
    for _ in range(draws):
        if groups is None:
            vetoed_idx = set(rng.sample(range(len(returns)), veto_total))
        else:
            vetoed_idx = set()
            for group in dict.fromkeys(groups):
                members = [i for i, g in enumerate(groups) if g == group]
                veto_here = sum(1 for i in members if not keep[i])
                vetoed_idx.update(rng.sample(members, veto_here))
        random_keep = [i not in vetoed_idx for i in range(len(returns))]
        if filter_value(returns, random_keep) >= observed:
            better += 1
    return 1.0 - better / draws


def block_bootstrap_ci(
    differences: Sequence[float],
    *,
    block_length: int = 8,
    draws: int = 2_000,
    seed: int = 0,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Moving-block bootstrap interval for the mean paired difference."""
    values = list(differences)
    if len(values) < 4:
        raise ValueError("bootstrap interval needs at least four differences")
    if block_length < 1:
        raise ValueError("block_length must be at least 1")
    rng = random.Random(seed)  # noqa: S311 - seeded resampling, seed recorded in the result
    n = len(values)
    blocks_needed = -(-n // block_length)
    means: list[float] = []
    for _ in range(draws):
        sample: list[float] = []
        for _ in range(blocks_needed):
            start = rng.randrange(n)
            for offset in range(block_length):
                sample.append(values[(start + offset) % n])
        means.append(sum(sample[:n]) / n)
    means.sort()
    low_idx = int(alpha / 2 * (draws - 1))
    high_idx = int((1 - alpha / 2) * (draws - 1))
    return means[low_idx], means[high_idx]


def select_threshold_by_filter_value(
    probabilities: Sequence[float],
    returns: Sequence[float],
    *,
    thresholds: Sequence[float] = (0.5, 0.55, 0.6, 0.65, 0.7),
    min_kept: int = MIN_EVENTS_FLOOR,
) -> tuple[float, float | None]:
    """Pick the threshold maximising filter value. Validation data only.

    Callers must pass validation-segment probabilities and returns; this
    function has no access to any holdout and cannot leak it. Returns
    `(0.5, None)` when no grid threshold keeps at least `min_kept` trades,
    so absence of an eligible operating point is explicit, never a
    silently chosen default.
    """
    if len(probabilities) != len(returns) or not probabilities:
        raise ValueError("threshold selection needs aligned non-empty probabilities and returns")
    if min_kept < 1:
        raise ValueError("min_kept must be at least 1")
    best_threshold: float | None = None
    best_value: float | None = None
    for threshold in thresholds:
        if not 0.0 < threshold < 1.0:
            raise ValueError("thresholds must lie above 0 and below 1")
        keep = [p >= threshold for p in probabilities]
        if sum(keep) < min_kept:
            continue
        value = filter_value(returns, keep)
        if best_value is None or value > best_value:
            best_threshold, best_value = float(threshold), value
    if best_threshold is None or best_value is None:
        return 0.5, None
    return best_threshold, best_value


def evaluate_verdict(
    *,
    paired_differences: Sequence[float],
    all_returns: Sequence[float] | None = None,
    keep: Sequence[bool] | None = None,
    random_veto_pct: float | None = None,
    noise_passed: bool | None = None,
    pessimistic_passed: bool | None = None,
    risk_ok: bool | None = None,
    forward_evidence: ForwardEvidence | None = None,
    detectable_effect_bps: float | None = None,
    detectable_effect_limit_bps: float = 10.0,
    keep_fraction: float = 0.5,
    min_events: int = MIN_EVENTS_FLOOR,
    ci: tuple[float, float] | None = None,
) -> VerdictRecord:
    """Apply the inconclusive-default ladder to one candidate evaluation."""
    diffs = list(paired_differences)
    if not diffs:
        raise ValueError("A verdict needs at least one paired difference")
    if not all(math.isfinite(value) for value in diffs):
        raise ValueError("paired differences must be finite")
    if min_events < 1:
        raise ValueError("min_events must be at least 1")
    if not math.isfinite(detectable_effect_limit_bps) or detectable_effect_limit_bps <= 0:
        raise ValueError("detectable-effect limit must be finite and above zero")
    if detectable_effect_bps is not None and (
        not math.isfinite(detectable_effect_bps) or detectable_effect_bps < 0
    ):
        raise ValueError("detectable effect must be finite and not negative")
    if (all_returns is None) != (keep is None):
        raise ValueError("economic returns and keep flags must be provided together")
    if all_returns is not None and keep is not None:
        if len(all_returns) != len(diffs) or len(keep) != len(diffs):
            raise ValueError("economic evidence must align with paired differences")
        if not all(math.isfinite(value) for value in all_returns):
            raise ValueError("economic returns must be finite")
        if not all(isinstance(value, bool) for value in keep):
            raise ValueError("keep flags must be boolean")
    if random_veto_pct is not None and (
        not math.isfinite(random_veto_pct) or not 0.0 <= random_veto_pct <= 1.0
    ):
        raise ValueError("random-veto percentile must be finite and between 0 and 1")
    if ci is not None and (
        len(ci) != 2 or not all(math.isfinite(value) for value in ci) or ci[0] > ci[1]
    ):
        raise ValueError("confidence interval must be finite and ordered")
    n = len(diffs)
    low, high = ci if ci is not None else (None, None)
    value: float | None = None
    kept_mean: float | None = None
    if all_returns is not None and keep is not None:
        value = filter_value(all_returns, keep)
        kept = [result for result, accepted in zip(all_returns, keep, strict=True) if accepted]
        if kept:
            kept_mean = sum(kept) / len(kept)
    detectable = detectable_effect(n, keep_fraction=keep_fraction)
    reasons: list[str] = []
    fatal = False
    if risk_ok is False:
        reasons.append("risk cap broken")
        fatal = True
    elif risk_ok is None:
        reasons.append("risk evidence missing")
    if pessimistic_passed is False:
        reasons.append("pessimistic fills not passed")
        fatal = True
    elif pessimistic_passed is None:
        reasons.append("pessimistic fill evidence missing")
    if high is not None and high < 0:
        reasons.append("interval below zero")
        fatal = True
    if ci is None:
        reasons.append("confidence interval missing")
    elif low is not None and low <= 0:
        reasons.append("interval includes zero")
    if value is None:
        reasons.append("economic evidence missing")
    else:
        if kept_mean is None:
            reasons.append("no trades kept")
        elif kept_mean <= 0:
            reasons.append("kept net expectancy is not positive")
            if kept_mean < 0:
                fatal = True
        if value <= 0:
            reasons.append("filter value is not positive")
    if detectable_effect_bps is None:
        reasons.append("detectable effect evidence missing")
    elif detectable_effect_bps > detectable_effect_limit_bps:
        reasons.append("detectable effect exceeds limit")
    if forward_evidence is not None:
        reasons.append("forward evidence requires persistent verification")
    if fatal:
        verdict = "worse"
    elif n < min_events:
        reasons.append(f"insufficient events: {n} < {min_events}")
        verdict = "inconclusive"
    elif (
        ci is not None
        and low is not None
        and low > 0
        and value is not None
        and value > 0
        and kept_mean is not None
        and kept_mean > 0
        and risk_ok is True
        and pessimistic_passed is True
        and noise_passed is True
        and random_veto_pct is not None
        and random_veto_pct >= 0.95
        and detectable_effect_bps is not None
        and detectable_effect_bps <= detectable_effect_limit_bps
    ):
        verdict = "candidate"
    else:
        if not noise_passed:
            reasons.append("noise null not passed")
        if random_veto_pct is None or random_veto_pct < 0.95:
            reasons.append("random-veto percentile below 95")
        verdict = "inconclusive"
    return VerdictRecord(
        verdict=verdict,
        n_events=n,
        detectable_effect_sd=detectable,
        filter_value=value,
        ci_low=low,
        ci_high=high,
        random_veto_percentile=random_veto_pct,
        detectable_effect_bps=detectable_effect_bps,
        detectable_effect_limit_bps=detectable_effect_limit_bps,
        forward_evidence=forward_evidence,
        reasons=tuple(reasons),
    )
