from __future__ import annotations

from typing import Any

import pytest

from strategy_lab.ingest.models import Candle
from strategy_lab.strategy.compile import compile_strategy
from strategy_lab.strategy.schema import IndicatorRef, Strategy
from strategy_lab.timeframes import Timeframe


def strategy(entry: dict[str, Any], *, exit_: dict[str, Any] | None = None) -> Strategy:
    payload: dict[str, Any] = {
        "name": "compile test",
        "baseTimeframe": "15m",
        "entry": entry,
        "sizing": {"type": "pctEquity", "pct": 10},
    }
    if exit_ is not None:
        payload["exit"] = exit_
    return Strategy.model_validate(payload)


def bars_from_closes(closes: list[float], *, start: int = 0, step: int = 900) -> list[Candle]:
    return [
        Candle(ts=start + index * step, o=close, h=close, l=close, c=close, v=1_000.0)
        for index, close in enumerate(closes)
    ]


def test_a_coarser_operand_changes_only_after_its_bucket_closes() -> None:
    # given: eight 15-minute bars, so two hourly buckets
    candles = bars_from_closes([10, 11, 12, 13, 20, 21, 22, 23])
    compiled = compile_strategy(
        strategy({"left": {"ind": "ema", "tf": "1h", "period": 1}, "op": ">", "right": 0}),
        candles,
    )

    # when
    series = compiled.indicator_series(IndicatorRef(ind="ema", tf=Timeframe.H1, period=1))

    # then: nothing until the first hour closes, then a constant value for four bars
    assert series == [None, None, None, 13.0, 13.0, 13.0, 13.0, 23.0]


def test_warmup_is_the_first_bar_where_a_signal_could_be_evaluated() -> None:
    # given
    compiled = compile_strategy(
        strategy({"left": {"ind": "sma", "period": 3}, "op": ">", "right": 0}),
        bars_from_closes([1, 2, 3, 4, 5]),
    )

    # then
    assert compiled.warmup_bars == 2


def test_a_cross_reads_the_previous_bar() -> None:
    # given: a fall then a rise, so the short average crosses above the long one
    compiled = compile_strategy(
        strategy(
            {
                "left": {"ind": "sma", "period": 2},
                "op": "crossesAbove",
                "right": {"ind": "sma", "period": 3},
            }
        ),
        bars_from_closes([3, 2, 1, 2, 3]),
    )

    # when / then: the cross needs a previous reading of both averages
    assert compiled.entry_at(2) is None
    assert compiled.entry_at(3) is False
    assert compiled.entry_at(4) is True


def test_a_cross_on_the_first_defined_bar_is_unknown_not_true() -> None:
    # given
    compiled = compile_strategy(
        strategy(
            {
                "left": {"ind": "sma", "period": 2},
                "op": "crossesAbove",
                "right": 0,
            }
        ),
        bars_from_closes([1, 2]),
    )

    # then
    assert compiled.entry_at(1) is None


def test_a_negated_condition_over_warmup_is_unknown_not_true() -> None:
    # given: sma is undefined for the first two bars
    compiled = compile_strategy(
        strategy({"not": {"left": {"ind": "sma", "period": 3}, "op": ">", "right": 0}}),
        bars_from_closes([1, 2]),
    )

    # then
    assert compiled.entry_at(0) is None
    assert compiled.entry_at(1) is None


def test_an_all_group_with_an_unknown_member_is_unknown() -> None:
    # given
    compiled = compile_strategy(
        strategy(
            {
                "all": [
                    {"left": {"price": "close"}, "op": ">", "right": 0},
                    {"left": {"ind": "sma", "period": 3}, "op": ">", "right": 0},
                ]
            }
        ),
        bars_from_closes([1, 2, 3]),
    )

    # then
    assert compiled.entry_at(0) is None
    assert compiled.entry_at(2) is True


def test_an_any_group_is_true_as_soon_as_one_member_is_true() -> None:
    # given
    compiled = compile_strategy(
        strategy(
            {
                "any": [
                    {"left": {"price": "close"}, "op": ">", "right": 100},
                    {"left": {"ind": "sma", "period": 3}, "op": ">", "right": 0},
                ]
            }
        ),
        bars_from_closes([1, 2, 3]),
    )

    # then
    assert compiled.entry_at(0) is None
    assert compiled.entry_at(2) is True


def test_identical_operands_are_computed_once() -> None:
    # given
    compiled = compile_strategy(
        strategy(
            {
                "all": [
                    {"left": {"ind": "ema", "period": 5}, "op": ">", "right": 0},
                    {"left": {"ind": "ema", "period": 5}, "op": "<", "right": 1_000},
                ]
            }
        ),
        bars_from_closes([1, 2, 3, 4, 5, 6]),
    )

    # then
    assert compiled.series_count == 1


def test_a_between_comparison_needs_both_bounds() -> None:
    # given
    compiled = compile_strategy(
        strategy({"left": {"price": "close"}, "op": "between", "right": 2, "upper": 4}),
        bars_from_closes([1, 3, 5]),
    )

    # then
    assert compiled.entry_at(0) is False
    assert compiled.entry_at(1) is True
    assert compiled.entry_at(2) is False


def test_lag_compares_against_an_earlier_bar() -> None:
    # given: close > 2 held at bar 1, read one bar late
    compiled = compile_strategy(
        strategy({"left": {"price": "close"}, "op": ">", "right": 2, "lag": 1}),
        bars_from_closes([1, 3, 1]),
    )

    # then
    assert compiled.entry_at(0) is None
    assert compiled.entry_at(1) is False  # reads bar 0, close 1
    assert compiled.entry_at(2) is True  # reads bar 1, close 3


def test_an_unsorted_series_is_refused() -> None:
    # given
    candles = [
        Candle(ts=900, o=1, h=1, l=1, c=1, v=1),
        Candle(ts=0, o=1, h=1, l=1, c=1, v=1),
    ]

    # when / then
    with pytest.raises(ValueError, match="strictly increasing"):
        compile_strategy(strategy({"left": {"price": "close"}, "op": ">", "right": 0}), candles)


def test_a_bar_off_the_base_grid_is_refused() -> None:
    # given
    candles = [Candle(ts=1, o=1, h=1, l=1, c=1, v=1)]

    # when / then
    with pytest.raises(ValueError, match="not aligned"):
        compile_strategy(strategy({"left": {"price": "close"}, "op": ">", "right": 0}), candles)


def test_a_strategy_with_no_exit_reports_none() -> None:
    # given
    compiled = compile_strategy(
        strategy({"left": {"price": "close"}, "op": ">", "right": 0}),
        bars_from_closes([1, 2]),
    )

    # then
    assert compiled.exit_at(0) is None


def test_a_registry_indicator_with_several_parameters_compiles() -> None:
    # given: the composed EMA state, which has no component and two parameters
    compiled = compile_strategy(
        strategy({"left": {"ind": "ema_cross", "fast": 2, "slow": 4}, "op": ">", "right": 0}),
        bars_from_closes([1, 2, 3, 4, 5, 6]),
    )

    # when
    series = compiled.indicator_series(IndicatorRef(ind="ema_cross", fast=2, slow=4))

    # then
    assert series == [None, None, None, 1.0, 1.0, 1.0]
