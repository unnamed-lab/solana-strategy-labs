from __future__ import annotations

from collections.abc import Sequence

import pytest

from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.baselines import (
    BASELINE_NAMES,
    BaselineSummary,
    baseline_strategies,
    evaluate_baselines,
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


def _rising() -> list[float]:
    return [100.0 + index for index in range(60)]


def _rise_then_fall() -> list[float]:
    return [100.0 + index for index in range(40)] + [140.0 - index for index in range(40)]


def _v_shape() -> list[float]:
    # Rise first so RSI has a valid previous value, then fall through 30,
    # then recover: the cross, not the level, is what arms the entry.
    rising = [100.0 + index for index in range(25)]
    falling = [rising[-1] - index * 6 for index in range(1, 16)]
    recovering = [falling[-1] + index * 3 for index in range(1, 41)]
    return rising + falling + recovering


def _by_name(summaries: Sequence[BaselineSummary]) -> dict[str, BaselineSummary]:
    return {summary.name: summary for summary in summaries}


def test_every_baseline_is_a_valid_strategy_document() -> None:
    # given / when
    strategies = baseline_strategies(Timeframe.M15)

    # then
    assert set(strategies) == {"buyAndHold", "trendEma", "meanReversionRsi"}
    for strategy in strategies.values():
        assert strategy.strategy_hash()
        assert strategy.canonical()


def test_buy_and_hold_marks_open_inventory_on_a_rising_series() -> None:
    # given / when
    summaries = evaluate_baselines(
        _series(_rising()),
        pool_id="synthetic-rising",
        timeframe=Timeframe.M15,
    )
    by_name = _by_name(summaries)

    # then
    assert [summary.name for summary in summaries] == list(BASELINE_NAMES)
    buy_hold = by_name["buyAndHold"]
    assert buy_hold.final_equity_usd > 10_000.0
    assert buy_hold.total_return > 0
    assert buy_hold.open_position_count == 1
    assert buy_hold.trade_count == 0
    assert buy_hold.fees_usd > 0


def test_the_trend_baseline_takes_a_closed_trade_through_rise_and_fall() -> None:
    # given / when
    summaries = evaluate_baselines(
        _series(_rise_then_fall()),
        pool_id="synthetic-rise-fall",
        timeframe=Timeframe.M15,
    )
    trend = _by_name(summaries)["trendEma"]

    # then
    assert trend.trade_count >= 1
    assert trend.fees_usd > 0


def test_the_mean_reversion_baseline_trades_the_recovery() -> None:
    # given / when
    summaries = evaluate_baselines(
        _series(_v_shape()),
        pool_id="synthetic-v",
        timeframe=Timeframe.M15,
    )
    mean_reversion = _by_name(summaries)["meanReversionRsi"]

    # then
    assert mean_reversion.trade_count >= 1


def test_no_trade_is_the_zero_activity_reference() -> None:
    # given / when
    summaries = evaluate_baselines(
        _series(_rising()),
        pool_id="synthetic-rising",
        timeframe=Timeframe.M15,
    )
    no_trade = _by_name(summaries)["noTrade"]

    # then
    assert no_trade.total_return == 0.0
    assert no_trade.final_equity_usd == 10_000.0
    assert no_trade.trade_count == 0
    assert no_trade.strategy_hash is None
    assert no_trade.low_confidence is True


def test_baseline_evaluation_is_deterministic() -> None:
    # given / when
    first = evaluate_baselines(_series(_rise_then_fall()), pool_id="p", timeframe=Timeframe.M15)
    second = evaluate_baselines(_series(_rise_then_fall()), pool_id="p", timeframe=Timeframe.M15)

    # then
    assert [summary.document() for summary in first] == [summary.document() for summary in second]


def test_an_empty_series_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="at least one bar"):
        evaluate_baselines([], pool_id="p", timeframe=Timeframe.M15)
