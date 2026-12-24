"""Bounded seeded search over EMA-trend parameters (ML-04, Stage D).

Search space is deliberately small and inspectable: EMA fast/slow periods
inside a validated `strategy/v1` template, evaluated by the shared engine.
Selection uses the validation segment only; the out-of-sample segment is
reported for the winner afterwards and never enters the score, so the
holdout stays a holdout. Every evaluation is recorded with the attempt
count, because a search that tried 24 candidates and reports the best one
owes the reader that number.

The RNG is seeded and the seed is part of the result document: the same
seed over the same bars proposes the same candidates in the same order.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.loop import BacktestConfig, run_backtest
from strategy_lab.engine.splits import split_report
from strategy_lab.ingest.models import Candle
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.schema import Strategy
from strategy_lab.timeframes import Timeframe

__all__ = [
    "CandidateEvaluation",
    "OptimisationResult",
    "SearchConfig",
    "candidate_parameters",
    "optimise_trend",
    "trend_candidate",
    "validation_score",
]

BASELINE_FAST = 10
BASELINE_SLOW = 30


@dataclass(frozen=True, slots=True)
class SearchConfig:
    max_candidates: int = 24
    min_validation_trades: int = 1
    max_validation_drawdown: float = 0.35
    drawdown_penalty: float = 0.5
    fast_min: int = 3
    fast_max: int = 30
    slow_gap_min: int = 5
    slow_max: int = 90

    def __post_init__(self) -> None:
        if not 1 <= self.max_candidates <= 200:
            raise ValueError("max_candidates must be between 1 and 200")
        if self.min_validation_trades < 0:
            raise ValueError("min_validation_trades must not be negative")
        if (
            not math.isfinite(self.max_validation_drawdown)
            or not 0 < self.max_validation_drawdown <= 1
        ):
            raise ValueError("max_validation_drawdown must be above 0 and at most 1")
        if not math.isfinite(self.drawdown_penalty) or self.drawdown_penalty < 0:
            raise ValueError("drawdown_penalty must be finite and not negative")
        if self.fast_min < 1 or self.fast_max < self.fast_min:
            raise ValueError("fast period range is invalid")
        if self.slow_gap_min < 1 or self.slow_max <= self.fast_min:
            raise ValueError("slow period range is invalid")

    def document(self) -> dict[str, object]:
        return {
            "maxCandidates": self.max_candidates,
            "minValidationTrades": self.min_validation_trades,
            "maxValidationDrawdown": self.max_validation_drawdown,
            "drawdownPenalty": self.drawdown_penalty,
            "fastRange": [self.fast_min, self.fast_max],
            "slowGapMin": self.slow_gap_min,
            "slowMax": self.slow_max,
        }


def trend_candidate(timeframe: Timeframe, fast: int, slow: int) -> Strategy:
    """One EMA-trend candidate as a validated strategy document."""
    if fast < 1 or slow <= fast:
        raise ValueError("EMA trend needs slow period greater than fast period, both positive")
    fast_ref = {"ind": "ema", "period": fast}
    slow_ref = {"ind": "ema", "period": slow}
    return Strategy.model_validate(
        {
            "name": f"optimise ema {fast}/{slow}",
            "version": "1.0.0",
            "baseTimeframe": timeframe.value,
            "entry": {"left": fast_ref, "op": ">", "right": slow_ref},
            "exit": {"left": fast_ref, "op": "crossesBelow", "right": slow_ref},
            "stops": {"maxHoldBars": 100_000},
            "sizing": {"type": "pctEquity", "pct": 10.0},
        }
    )


def candidate_parameters(config: SearchConfig, *, seed: int) -> tuple[tuple[int, int], ...]:
    """Deterministic candidate list: baseline first, then seeded unique draws."""
    if not math.isfinite(seed):
        raise ValueError("seed must be finite")
    chosen: list[tuple[int, int]] = [(BASELINE_FAST, BASELINE_SLOW)]
    rng = random.Random(seed)  # noqa: S311 - seeded search sampling, seed recorded in the result
    attempts = 0
    while len(chosen) < config.max_candidates and attempts < 10_000:
        attempts += 1
        fast = rng.randint(config.fast_min, config.fast_max)
        slow = min(config.slow_max, fast + rng.randint(config.slow_gap_min, 40))
        if slow <= fast:
            continue
        pair = (fast, slow)
        if pair not in chosen:
            chosen.append(pair)
    return tuple(chosen[: config.max_candidates])


def _segment_named(segments: Sequence[Mapping[str, object]], name: str) -> Mapping[str, object]:
    for segment in segments:
        if segment.get("name") == name:
            return segment
    raise ValueError(f"Split report has no {name} segment")


def _number(segment: Mapping[str, object], key: str) -> float:
    value = segment.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"split segment is missing a numeric {key}")
    return float(value)


def validation_score(
    segments: Sequence[Mapping[str, object]], config: SearchConfig
) -> tuple[float | None, str | None]:
    """Score from the validation segment only. Returns (score, refusal)."""
    validation = _segment_named(segments, "validation")
    total_return = _number(validation, "total_return")
    drawdown = _number(validation, "max_drawdown_fraction")
    trades = int(_number(validation, "trade_count"))
    if not math.isfinite(total_return) or not math.isfinite(drawdown):
        return None, "validation metrics are not finite"
    if trades < config.min_validation_trades:
        return (
            None,
            f"only {trades} validation trade(s), below the minimum {config.min_validation_trades}",
        )
    if drawdown > config.max_validation_drawdown:
        cap = config.max_validation_drawdown
        return None, f"validation drawdown {drawdown:.3f} exceeds the {cap:.3f} cap"
    return total_return - config.drawdown_penalty * drawdown, None


@dataclass(frozen=True, slots=True)
class CandidateEvaluation:
    fast: int
    slow: int
    strategy_hash: str
    score: float | None
    refusal: str | None
    segments: tuple[dict[str, object], ...]

    @property
    def eligible(self) -> bool:
        return self.refusal is None

    def document(self) -> dict[str, object]:
        return {
            "fast": self.fast,
            "slow": self.slow,
            "strategyHash": self.strategy_hash,
            "score": self.score,
            "refusal": self.refusal,
            "segments": list(self.segments),
        }


@dataclass(frozen=True, slots=True)
class OptimisationResult:
    evaluations: tuple[CandidateEvaluation, ...]
    winner: CandidateEvaluation | None
    seed: int
    config: SearchConfig

    @property
    def attempts(self) -> int:
        return len(self.evaluations)

    def document(self) -> dict[str, object]:
        return {
            "family": "ema-trend-random-search-v1",
            "seed": self.seed,
            "config": self.config.document(),
            "attempts": self.attempts,
            "selectionSegment": "validation",
            "holdoutUsedForSelection": False,
            "winner": None if self.winner is None else self.winner.document(),
            "evaluations": [evaluation.document() for evaluation in self.evaluations],
        }


def _trimmed_segments(report: Mapping[str, object]) -> tuple[dict[str, object], ...]:
    raw = report["segments"]
    if not isinstance(raw, list):
        raise ValueError("Split report segments are missing")
    trimmed: list[dict[str, object]] = []
    for segment in raw:
        if not isinstance(segment, Mapping):
            continue
        trimmed.append(
            {
                "name": segment.get("name"),
                "totalReturn": segment.get("total_return"),
                "maxDrawdownFraction": segment.get("max_drawdown_fraction"),
                "tradeCount": segment.get("trade_count"),
                "feesUsd": segment.get("fees_usd"),
                "lowConfidence": segment.get("low_confidence"),
            }
        )
    return tuple(trimmed)


def optimise_trend(
    candles: Sequence[Candle],
    *,
    pool_id: str,
    timeframe: Timeframe,
    config: SearchConfig,
    seed: int,
    initial_equity_usd: float = 10_000.0,
    costs: CostModel | None = None,
    risk: RiskConfig | None = None,
) -> OptimisationResult:
    """Evaluate seeded EMA candidates; select on validation, report holdout."""
    if not candles:
        raise ValueError("Optimisation needs at least one bar")
    backtest_config = BacktestConfig(
        initial_equity_usd=initial_equity_usd,
        costs=costs if costs is not None else CostModel(),
        risk=risk if risk is not None else RiskConfig(),
    )
    evaluations: list[CandidateEvaluation] = []
    for fast, slow in candidate_parameters(config, seed=seed):
        strategy = trend_candidate(timeframe, fast, slow)
        result = run_backtest(strategy, list(candles), pool_id=pool_id, config=backtest_config)
        report = split_report(result)
        score, refusal = validation_score(report["segments"], config)  # type: ignore[arg-type]
        evaluations.append(
            CandidateEvaluation(
                fast=fast,
                slow=slow,
                strategy_hash=strategy.strategy_hash(),
                score=score,
                refusal=refusal,
                segments=_trimmed_segments(report),
            )
        )
    eligible = [evaluation for evaluation in evaluations if evaluation.eligible]
    winner = max(eligible, key=lambda item: float(item.score or 0.0)) if eligible else None
    if eligible and winner is not None:
        # max() keeps the first maximal element, and candidate order is seeded
        # and fixed, so ties resolve deterministically to the earliest candidate.
        best_score = float(winner.score or 0.0)
        winner = next(item for item in eligible if float(item.score or 0.0) == best_score)
    return OptimisationResult(
        evaluations=tuple(evaluations),
        winner=winner,
        seed=seed,
        config=config,
    )
