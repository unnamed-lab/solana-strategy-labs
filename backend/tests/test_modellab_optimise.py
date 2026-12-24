from __future__ import annotations

import math

import pytest

from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.optimise import (
    SearchConfig,
    candidate_parameters,
    optimise_trend,
    trend_candidate,
    validation_score,
)
from strategy_lab.timeframes import Timeframe


def _series(closes: list[float]) -> list[Candle]:
    bars: list[Candle] = []
    previous = closes[0]
    for index, close in enumerate(closes):
        bars.append(
            Candle(
                ts=index * 900,
                o=previous,
                h=max(previous, close) + 0.5,
                l=min(previous, close) - 0.5,
                c=close,
                v=1_000_000.0,
            )
        )
        previous = close
    return bars


def _wave(count: int = 400) -> list[float]:
    # Period ~31 bars, so EMA trades exit inside the validation fifth too;
    # a period longer than the validation window would leave it tradeless.
    return [100.0 + 12.0 * math.sin(index / 5.0) + index * 0.05 for index in range(count)]


def test_candidate_parameters_are_seeded_unique_and_bounded() -> None:
    # given / when
    config = SearchConfig(max_candidates=12)
    first = candidate_parameters(config, seed=42)
    second = candidate_parameters(config, seed=42)

    # then
    assert first == second
    assert first[0] == (10, 30)
    assert len(first) == 12
    assert len(set(first)) == 12
    assert all(fast < slow for fast, slow in first)


def test_the_score_reads_only_the_validation_segment() -> None:
    # given: identical validation, wildly different holdout
    config = SearchConfig()
    base = [
        {"name": "train", "total_return": 0.1, "max_drawdown_fraction": 0.05, "trade_count": 9},
        {"name": "validation", "total_return": 0.2, "max_drawdown_fraction": 0.1, "trade_count": 5},
        {
            "name": "outOfSample",
            "total_return": -0.9,
            "max_drawdown_fraction": 0.9,
            "trade_count": 3,
        },
    ]
    changed = [dict(segment) for segment in base]
    changed[2]["total_return"] = 5.0
    changed[2]["max_drawdown_fraction"] = 0.0

    # when / then
    assert (
        validation_score(base, config)
        == validation_score(changed, config)
        == (0.2 - 0.5 * 0.1, None)
    )


def test_optimisation_selects_on_validation_and_reports_the_holdout() -> None:
    # given / when
    result = optimise_trend(
        _series(_wave()),
        pool_id="synthetic-wave",
        timeframe=Timeframe.M15,
        config=SearchConfig(max_candidates=16),
        seed=7,
    )

    # then
    assert result.attempts == 16
    assert result.winner is not None
    assert result.winner.eligible
    document = result.document()
    assert document["selectionSegment"] == "validation"
    assert document["holdoutUsedForSelection"] is False
    winner_segments = {segment["name"]: segment for segment in result.winner.segments}
    assert winner_segments["outOfSample"]["tradeCount"] is not None


def test_optimisation_is_deterministic_for_a_fixed_seed() -> None:
    # given / when
    config = SearchConfig(max_candidates=8)
    first = optimise_trend(
        _series(_wave()), pool_id="p", timeframe=Timeframe.M15, config=config, seed=3
    )
    second = optimise_trend(
        _series(_wave()), pool_id="p", timeframe=Timeframe.M15, config=config, seed=3
    )

    # then
    assert first.document() == second.document()


def test_no_eligible_candidate_is_reported_not_hidden() -> None:
    # given: an impossible trade minimum makes every candidate ineligible
    result = optimise_trend(
        _series(_wave()),
        pool_id="p",
        timeframe=Timeframe.M15,
        config=SearchConfig(max_candidates=4, min_validation_trades=999),
        seed=1,
    )

    # then
    assert result.winner is None
    assert all(not evaluation.eligible for evaluation in result.evaluations)
    assert all(evaluation.refusal for evaluation in result.evaluations)


def test_an_invalid_candidate_shape_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="slow period greater"):
        trend_candidate(Timeframe.M15, fast=30, slow=10)
    with pytest.raises(ValueError, match="max_candidates"):
        SearchConfig(max_candidates=0)
