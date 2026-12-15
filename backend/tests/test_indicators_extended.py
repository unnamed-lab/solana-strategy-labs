"""Known-answer tests for the six indicators added after the launch set.

Every expected value below is hand arithmetic written from the formula in the
function's docstring, not captured from a previous run of the code under test.
The registry-level tests then prove the same maths is reachable through the one
batch evaluator, with the declared warm-up and no future reads.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import pytest

from strategy_lab.ingest.models import Candle
from strategy_lab.strategy.indicators import cmf, mfi, obv, realised_vol, roc, wma
from strategy_lab.strategy.registry import (
    ParamValue,
    get,
    implementation_for,
    names,
    resolve_params,
    warmup_bars,
)
from strategy_lab.strategy.registry.probe import causality_mismatches, probe_params
from strategy_lab.timeframes import Timeframe

EXTENDED_SET = ("cmf", "mfi", "obv", "realised_vol", "roc", "wma")


def bars_from_ohlcv(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    volumes: Sequence[float],
) -> list[Candle]:
    bars: list[Candle] = []
    for index in range(len(closes)):
        bars.append(
            Candle(
                ts=index * 900,
                o=closes[index],
                h=highs[index],
                l=lows[index],
                c=closes[index],
                v=volumes[index],
            )
        )
    return bars


def probe_bars(count: int = 30) -> list[Candle]:
    """A deterministic series with movement in both directions and in volume."""
    bars: list[Candle] = []
    for index in range(count):
        close = 100.0 + 5.0 * math.sin(index / 2.0) + index * 0.3
        opening = close - 0.2
        high = max(opening, close) + 0.6
        low = min(opening, close) - 0.6
        volume = 1_000.0 + 50.0 * ((index * 7) % 11)
        bars.append(Candle(ts=index * 900, o=opening, h=high, l=low, c=close, v=volume))
    return bars


def batch(
    name: str, bars: Sequence[Candle], *, timeframe: Timeframe, **params: ParamValue
) -> dict[str, list[float | None]]:
    spec = get(name)
    return implementation_for(spec).batch(bars, resolve_params(spec, params), timeframe=timeframe)


# WMA ---------------------------------------------------------------------


def test_wma_weights_the_recent_bar_heaviest() -> None:
    # given: four closes and a three-bar window
    values = [1.0, 2.0, 3.0, 4.0]

    # when
    result = wma(values, 3)

    # then: window 1,2,3 with weights 1,2,3 = 14 / 6, then 2,3,4 = 20 / 6
    assert result == [None, None, pytest.approx(14.0 / 6.0), pytest.approx(20.0 / 6.0)]


def test_wma_is_none_before_the_window_is_full() -> None:
    # given: two closes, a three-bar window
    # when
    result = wma([1.0, 2.0], 3)

    # then
    assert result == [None, None]


def test_wma_of_a_flat_series_is_the_flat_value() -> None:
    # given
    values = [5.0, 5.0, 5.0]

    # when
    result = wma(values, 3)

    # then
    assert result[2] == pytest.approx(5.0)


@pytest.mark.parametrize("period", [0, -1])
def test_wma_rejects_a_non_positive_period(period: int) -> None:
    # given / when / then
    with pytest.raises(ValueError, match="period must be at least 1"):
        wma([1.0, 2.0, 3.0], period)


# ROC ---------------------------------------------------------------------


def test_roc_is_percent_change_over_the_lookback() -> None:
    # given: a series that rises 10 percent twice
    values = [100.0, 110.0, 121.0]

    # when
    one_bar = roc(values, 1)
    two_bar = roc(values, 2)

    # then
    assert one_bar[0] is None
    assert one_bar[1] == pytest.approx(10.0)
    assert one_bar[2] == pytest.approx(10.0)
    assert two_bar[0] is None
    assert two_bar[1] is None
    assert two_bar[2] == pytest.approx(21.0)


def test_roc_is_none_when_the_base_price_is_zero() -> None:
    # given
    values = [0.0, 5.0]

    # when
    result = roc(values, 1)

    # then: a change from zero has no defined percentage
    assert result[1] is None


def test_roc_of_a_flat_series_is_zero() -> None:
    # given
    values = [7.0, 7.0, 7.0]

    # when
    result = roc(values, 1)

    # then
    assert result[1:] == [pytest.approx(0.0), pytest.approx(0.0)]


def test_roc_is_all_none_when_the_history_is_short() -> None:
    # given
    values = [10.0, 11.0, 12.0]

    # when
    result = roc(values, 3)

    # then
    assert result == [None, None, None]


# OBV ---------------------------------------------------------------------


def test_obv_adds_up_volume_and_pushes_volume_down() -> None:
    # given
    closes = [10.0, 11.0, 11.0, 10.0, 12.0]
    volumes = [5.0, 2.0, 3.0, 4.0, 6.0]

    # when
    result = obv(closes, volumes)

    # then: anchor at bar 1 = +2; flat = +2; down = +2 - 4; up = -2 + 6
    assert result == [
        None,
        pytest.approx(2.0),
        pytest.approx(2.0),
        pytest.approx(-2.0),
        pytest.approx(4.0),
    ]


def test_obv_stays_flat_on_a_flat_zero_volume_pool() -> None:
    # given: a pool that never trades
    closes = [5.0] * 4
    volumes = [0.0] * 4

    # when
    result = obv(closes, volumes)

    # then: the line exists from bar 1 and never moves
    assert result == [None, pytest.approx(0.0), pytest.approx(0.0), pytest.approx(0.0)]


def test_obv_adds_nothing_on_a_zero_volume_up_bar() -> None:
    # given: price rises on a bar that recorded no volume
    closes = [10.0, 11.0]
    volumes = [50.0, 0.0]

    # when
    result = obv(closes, volumes)

    # then
    assert result == [None, pytest.approx(0.0)]


def test_obv_returns_all_none_for_a_single_bar() -> None:
    # given / when
    result = obv([10.0], [100.0])

    # then: there is no previous close, so there is no signed volume yet
    assert result == [None]


def test_obv_rejects_mismatched_input_lengths() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="share a length"):
        obv([1.0, 2.0], [10.0])


# MFI ---------------------------------------------------------------------


def test_mfi_matches_hand_calculation_with_a_simple_window_sum() -> None:
    # given: typical prices 9, 10, 11, 10 on equal volume of 100
    highs = [10.0, 11.0, 12.0, 11.0]
    lows = [8.0, 9.0, 10.0, 9.0]
    closes = [9.0, 10.0, 11.0, 10.0]
    volumes = [100.0, 100.0, 100.0, 100.0]

    # when
    result = mfi(highs, lows, closes, volumes, 2)

    # then: bar 2 has only positive flow (1000 + 1100), so it reads 100.
    # Bar 3 adds a negative flow of 1000: 100 - 100 / (1 + 1100/1000).
    assert result[:2] == [None, None]
    assert result[2] == pytest.approx(100.0)
    assert result[3] == pytest.approx(52.38095238095238)


def test_mfi_reads_zero_when_every_flow_is_negative() -> None:
    # given: typical price falls on every bar
    highs = [12.0, 11.0, 10.0]
    lows = [10.0, 9.0, 8.0]
    closes = [11.0, 10.0, 9.0]
    volumes = [100.0, 100.0, 100.0]

    # when
    result = mfi(highs, lows, closes, volumes, 2)

    # then: no positive flow, so the ratio is zero
    assert result[2] == pytest.approx(0.0)


def test_mfi_of_a_flat_zero_volume_pool_is_neutral() -> None:
    # given: no price movement and no volume
    flat = [5.0] * 4

    # when
    result = mfi(flat, flat, flat, [0.0] * 4, 2)

    # then: both sides are zero, which is neutral rather than a division
    assert result[2] == pytest.approx(50.0)
    assert result[3] == pytest.approx(50.0)


def test_mfi_is_all_none_when_the_history_is_short() -> None:
    # given
    highs = [11.0, 12.0, 13.0]
    lows = [9.0, 10.0, 11.0]
    closes = [10.0, 11.0, 12.0]

    # when
    result = mfi(highs, lows, closes, [100.0, 100.0, 100.0], 5)

    # then
    assert result == [None, None, None]


def test_mfi_rejects_mismatched_input_lengths() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="share a length"):
        mfi([1.0, 2.0], [1.0, 2.0], [1.0, 2.0], [10.0])


# CMF ---------------------------------------------------------------------


def test_cmf_is_window_money_flow_over_window_volume() -> None:
    # given: closes at the high, then at the low, then at the midpoint
    highs = [10.0, 11.0, 12.0]
    lows = [8.0, 9.0, 10.0]
    closes = [10.0, 9.0, 11.0]
    volumes = [100.0, 100.0, 100.0]

    # when
    result = cmf(highs, lows, closes, volumes, 2)

    # then: flows are +100, -100, 0.
    # bar 1: (100 - 100) / 200 = 0. bar 2: (-100 + 0) / 200 = -0.5
    assert result[0] is None
    assert result[1] == pytest.approx(0.0)
    assert result[2] == pytest.approx(-0.5)


def test_cmf_counts_volume_but_adds_no_flow_on_a_zero_range_bar() -> None:
    # given: a bar that opened, traded and closed at one price
    highs = [10.0, 10.0]
    lows = [10.0, 10.0]
    closes = [10.0, 10.0]
    volumes = [50.0, 50.0]

    # when
    result = cmf(highs, lows, closes, volumes, 1)

    # then: zero pressure, not None, because volume is defined
    assert result == [pytest.approx(0.0), pytest.approx(0.0)]


def test_cmf_is_none_when_the_window_has_no_volume() -> None:
    # given
    highs = [10.0, 11.0, 12.0]
    lows = [8.0, 9.0, 10.0]
    closes = [9.0, 10.0, 11.0]
    volumes = [0.0, 0.0, 0.0]

    # when
    result = cmf(highs, lows, closes, volumes, 2)

    # then: no volume means no defined pressure
    assert result == [None, None, None]


def test_cmf_is_all_none_when_the_history_is_short() -> None:
    # given / when
    result = cmf([11.0, 12.0], [9.0, 10.0], [10.0, 11.0], [100.0, 100.0], 5)

    # then
    assert result == [None, None]


def test_cmf_rejects_mismatched_input_lengths() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="share a length"):
        cmf([1.0, 2.0], [1.0, 2.0], [1.0, 2.0], [10.0])


# Realised volatility -----------------------------------------------------


def test_realised_volatility_is_the_population_deviation_of_returns() -> None:
    # given: closes 100 -> 110 -> 100, so the two returns are 1/10 and -1/11
    values = [100.0, 110.0, 100.0]

    # when
    result = realised_vol(values, 2)

    # then: mean = 1/220 and both deviations are +/- 21/220, so the deviation
    # of the two returns is 21/220 with no square root left to take.
    assert result[0] is None
    assert result[1] is None
    assert result[2] == pytest.approx(21.0 / 220.0)


def test_realised_volatility_of_a_flat_series_is_zero() -> None:
    # given
    values = [5.0, 5.0, 5.0, 5.0]

    # when
    result = realised_vol(values, 3)

    # then
    assert result[3] == pytest.approx(0.0)


def test_realised_volatility_is_none_when_the_window_contains_a_zero_price() -> None:
    # given: a bar with no price makes its return undefined
    values = [100.0, 0.0, 50.0]

    # when
    result = realised_vol(values, 2)

    # then: the whole window is None rather than silently shortened
    assert result[2] is None


def test_realised_volatility_is_all_none_when_the_history_is_short() -> None:
    # given
    values = [100.0, 101.0, 102.0]

    # when
    result = realised_vol(values, 3)

    # then
    assert result == [None, None, None]


@pytest.mark.parametrize("period", [0, -2])
def test_realised_volatility_rejects_a_non_positive_period(period: int) -> None:
    # given / when / then
    with pytest.raises(ValueError, match="period must be at least 1"):
        realised_vol([1.0, 2.0], period)


# Registry extension ------------------------------------------------------


def test_the_extended_set_is_registered_with_its_metadata() -> None:
    # given / when
    registered = set(names())

    # then
    assert registered >= set(EXTENDED_SET)
    assert get("wma").category.value == "trend"
    assert get("roc").category.value == "oscillator"
    assert get("obv").category.value == "volume"
    assert get("mfi").category.value == "volume"
    assert get("cmf").category.value == "volume"
    assert get("realised_vol").category.value == "volatility"


@pytest.mark.parametrize("name", EXTENDED_SET)
def test_each_extended_spec_declares_its_inputs_outputs_and_warmup(name: str) -> None:
    # given
    spec = get(name)
    params = probe_params(spec)

    # when
    implementation = implementation_for(spec)
    outputs = implementation.batch(probe_bars(), params, timeframe=Timeframe.M15)

    # then
    assert spec.outputs == ("value",)
    assert set(outputs) == set(spec.outputs)
    for series in outputs.values():
        assert len(series) == len(probe_bars())
        first = next(index for index, value in enumerate(series) if value is not None)
        assert 1 <= first <= warmup_bars(spec, params)


def test_obv_declares_close_and_volume_and_takes_no_parameters() -> None:
    # given
    spec = get("obv")

    # when
    resolved = resolve_params(spec, {})

    # then
    assert tuple(field.value for field in spec.inputs) == ("close", "volume")
    assert spec.params == ()
    assert resolved == {}
    assert warmup_bars(spec, resolved) == 1


@pytest.mark.parametrize("name", EXTENDED_SET)
def test_each_extended_spec_survives_the_causality_probe(name: str) -> None:
    # given
    spec = get(name)

    # when
    problems = causality_mismatches(spec, probe_bars(), timeframe=Timeframe.M15)

    # then: a prefix recomputation must reproduce every earlier value exactly
    assert problems == []


@pytest.mark.parametrize("name", EXTENDED_SET)
def test_each_extended_spec_publishes_no_non_finite_number_on_a_flat_pool(name: str) -> None:
    # given: a dead pool with zero volume, which the universe keeps on purpose
    spec = get(name)
    dead = bars_from_ohlcv([5.0] * 30, [5.0] * 30, [5.0] * 30, [0.0] * 30)

    # when
    outputs = implementation_for(spec).batch(dead, probe_params(spec), timeframe=Timeframe.M15)

    # then
    for series in outputs.values():
        for value in series:
            assert value is None or math.isfinite(value)


@pytest.mark.parametrize("name", ("wma", "roc", "mfi", "cmf", "realised_vol"))
def test_each_period_extension_refuses_a_zero_period_through_the_registry(name: str) -> None:
    # given
    spec = get(name)

    # when
    with pytest.raises(ValueError, match="at least 1"):
        resolve_params(spec, {"period": 0})

    # then: the refusal is the shared registry bound, not a special case


def test_obv_refuses_a_parameter_through_the_registry() -> None:
    # given
    spec = get("obv")

    # when
    with pytest.raises(ValueError, match="does not take period"):
        resolve_params(spec, {"period": 5})

    # then: silence would hide a rule that believes it set a window


@pytest.mark.parametrize("name", EXTENDED_SET)
def test_an_extended_batch_returns_the_same_value_as_the_direct_function(name: str) -> None:
    # given: a rising series so every indicator has a defined value
    closes = [100.0 + index for index in range(12)]
    highs = [value + 1.0 for value in closes]
    lows = [value - 1.0 for value in closes]
    volumes = [1_000.0 + 10.0 * index for index in range(12)]
    bars = bars_from_ohlcv(highs, lows, closes, volumes)

    # when
    params: dict[str, ParamValue] = {} if name == "obv" else {"period": 3}
    outputs = batch(name, bars, timeframe=Timeframe.M15, **params)
    direct = {
        "cmf": cmf(highs, lows, closes, volumes, 3),
        "mfi": mfi(highs, lows, closes, volumes, 3),
        "obv": obv(closes, volumes),
        "realised_vol": realised_vol(closes, 3),
        "roc": roc(closes, 3),
        "wma": wma(closes, 3),
    }[name]

    # then: one evaluator, no second code path in the registry
    assert outputs["value"] == direct
