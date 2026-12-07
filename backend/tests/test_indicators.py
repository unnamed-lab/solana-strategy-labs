from __future__ import annotations

import pytest

from strategy_lab.strategy.indicators import (
    adx,
    atr,
    bollinger,
    donchian,
    ema,
    macd,
    returns,
    rsi,
    sma,
    stochastic,
    true_range,
    volume_sma,
    vwap,
)


def test_sma_matches_hand_calculation() -> None:
    # given
    values = [1.0, 2.0, 3.0, 4.0]

    # when
    result = sma(values, 2)

    # then
    assert result == [None, 1.5, 2.5, 3.5]


def test_sma_is_none_before_the_window_is_full() -> None:
    # given
    values = [1.0, 2.0]

    # when
    result = sma(values, 3)

    # then
    assert result == [None, None]


def test_ema_is_seeded_with_a_simple_average() -> None:
    # given
    values = [1.0, 2.0, 3.0, 4.0, 5.0]

    # when
    result = ema(values, 3)

    # then
    # seed = (1+2+3)/3 = 2, multiplier = 0.5
    assert result == [None, None, 2.0, 3.0, 4.0]


def test_ema_keeps_the_input_length() -> None:
    # given
    values = [float(value) for value in range(10)]

    # when
    result = ema(values, 4)

    # then
    assert len(result) == 10
    assert result[:3] == [None, None, None]
    assert result[3] is not None


def test_rsi_matches_hand_calculation_with_wilder_smoothing() -> None:
    # given
    values = [10.0, 12.0, 11.0, 13.0, 12.0, 14.0]

    # when
    result = rsi(values, 3)

    # then
    assert result[:3] == [None, None, None]
    assert result[3] == pytest.approx(80.0)
    assert result[4] == pytest.approx(61.53846153846154)
    assert result[5] == pytest.approx(77.27272727272728)


def test_rsi_is_one_hundred_when_every_change_is_a_gain() -> None:
    # given
    values = [10.0, 11.0, 12.0, 13.0, 14.0]

    # when
    result = rsi(values, 3)

    # then
    assert result[3] == pytest.approx(100.0)
    assert result[4] == pytest.approx(100.0)


def test_rsi_of_a_flat_series_is_neutral() -> None:
    # given
    values = [5.0, 5.0, 5.0, 5.0, 5.0]

    # when
    result = rsi(values, 3)

    # then
    assert result[3] == pytest.approx(50.0)


def test_true_range_uses_the_previous_close() -> None:
    # given
    highs = [10.0, 11.0, 12.0]
    lows = [9.0, 10.0, 11.0]
    closes = [9.5, 10.5, 11.5]

    # when
    result = true_range(highs, lows, closes)

    # then
    assert result == [1.0, 1.5, 1.5]


def test_atr_matches_hand_calculation() -> None:
    # given
    highs = [10.0, 11.0, 12.0]
    lows = [9.0, 10.0, 11.0]
    closes = [9.5, 10.5, 11.5]

    # when
    result = atr(highs, lows, closes, period=2)

    # then
    # seed = (1.0 + 1.5) / 2 = 1.25, then (1.25 * 1 + 1.5) / 2 = 1.375
    assert result == [None, 1.25, 1.375]


def test_macd_line_is_fast_ema_minus_slow_ema() -> None:
    # given
    values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]

    # when
    result = macd(values, fast=2, slow=3, signal=2)

    # then
    assert result.line[:2] == [None, None]
    assert result.line[2] == pytest.approx(0.5)
    # The signal line needs `signal` further defined points before it exists.
    assert result.signal[2] is None
    assert result.signal[3] == pytest.approx(0.5)
    assert result.histogram[3] == pytest.approx(0.0)


def test_macd_rejects_a_fast_period_that_is_not_shorter() -> None:
    # given / when / then
    with pytest.raises(ValueError):
        macd([1.0, 2.0, 3.0], fast=26, slow=12)


def test_bollinger_uses_the_population_deviation() -> None:
    # given
    values = [1.0, 2.0, 3.0, 4.0, 5.0]

    # when
    result = bollinger(values, period=3, deviations=2.0)

    # then
    assert result.middle[2] == pytest.approx(2.0)
    assert result.upper[2] == pytest.approx(3.632993161855452)
    assert result.lower[2] == pytest.approx(0.36700683814454793)
    assert result.width[2] == pytest.approx(1.6329931618554521)
    assert result.upper[3] == pytest.approx(4.632993161855452)


def test_bollinger_rejects_a_non_positive_deviation() -> None:
    # given / when / then
    with pytest.raises(ValueError):
        bollinger([1.0, 2.0], period=2, deviations=0.0)


def test_stochastic_matches_hand_calculation() -> None:
    # given
    highs = [10.0, 12.0, 14.0, 16.0]
    lows = [8.0, 9.0, 10.0, 11.0]
    closes = [9.0, 11.0, 13.0, 15.0]

    # when
    result = stochastic(highs, lows, closes, period=3, smoothing=2)

    # then
    assert result.k[:2] == [None, None]
    assert result.k[2] == pytest.approx(83.33333333333334)
    assert result.k[3] == pytest.approx(85.71428571428571)
    assert result.d[3] == pytest.approx(84.52380952380953)


def test_donchian_tracks_the_rolling_extremes() -> None:
    # given
    highs = [1.0, 3.0, 2.0]
    lows = [0.0, 1.0, 0.0]

    # when
    result = donchian(highs, lows, period=2)

    # then
    assert result.upper == [None, 3.0, 3.0]
    assert result.lower == [None, 0.0, 0.0]


def test_volume_sma_is_a_plain_average_of_volume() -> None:
    # given
    volumes = [10.0, 20.0, 30.0]

    # when
    result = volume_sma(volumes, 2)

    # then
    assert result == [None, 15.0, 25.0]


def test_returns_are_simple_percentage_changes() -> None:
    # given
    values = [100.0, 110.0, 121.0]

    # when
    one_bar = returns(values, 1)
    two_bar = returns(values, 2)

    # then
    assert one_bar[0] is None
    assert one_bar[1] == pytest.approx(0.1)
    assert one_bar[2] == pytest.approx(0.1)
    assert two_bar[2] == pytest.approx(0.21)


def test_returns_are_none_when_the_base_price_is_zero() -> None:
    # given
    values = [0.0, 5.0]

    # when
    result = returns(values, 1)

    # then
    assert result[1] is None


@pytest.mark.parametrize("period", [0, -3])
def test_invalid_periods_are_rejected(period: int) -> None:
    # given / when / then
    with pytest.raises(ValueError):
        sma([1.0, 2.0], period)
    with pytest.raises(ValueError):
        rsi([1.0, 2.0], period)


def test_mismatched_series_lengths_are_rejected() -> None:
    # given / when / then
    with pytest.raises(ValueError):
        true_range([1.0, 2.0], [1.0], [1.0, 2.0])
    with pytest.raises(ValueError):
        donchian([1.0, 2.0], [1.0])


def test_adx_pins_the_wilder_seed_and_smoothing() -> None:
    # given: two quiet rises, then a fall with a wide range
    highs = [10.0, 11.0, 12.0, 11.0, 9.0]
    lows = [9.0, 10.0, 11.0, 10.0, 7.0]
    closes = [9.5, 10.5, 11.5, 10.5, 7.5]

    # when
    result = adx(highs, lows, closes, 2)

    # then: the DI pair starts at bar 2 and ADX at bar 3.
    # Bars 1 and 2 each add one unit of +DM against 1.5 of true range, so the
    # seed is 2 / 3; bar 3 adds -DM instead, so the pair meets at 1 / 3 each.
    assert result.plus_di[:2] == [None, None]
    assert result.plus_di[2] == pytest.approx(200.0 / 3.0)
    assert result.plus_di[3] == pytest.approx(100.0 / 3.0)
    assert result.minus_di[3] == pytest.approx(100.0 / 3.0)
    assert result.plus_di[4] == pytest.approx(10.0)
    assert result.minus_di[4] == pytest.approx(70.0)

    # ADX averages DX: 100, then 0 (DI pair level), then 75
    assert result.adx[2] is None
    assert result.adx[3] == pytest.approx(50.0)
    assert result.adx[4] == pytest.approx(62.5)


def test_adx_is_one_hundred_in_a_clean_uptrend() -> None:
    # given: closes at the high, so every true range equals the step and no bar gaps
    highs = [10.0, 11.0, 12.0, 13.0, 14.0, 15.0]
    lows = [9.0, 10.0, 11.0, 12.0, 13.0, 14.0]
    closes = [10.0, 11.0, 12.0, 13.0, 14.0, 15.0]

    # when
    result = adx(highs, lows, closes, 3)

    # then
    assert result.adx[:5] == [None, None, None, None, None]
    assert result.adx[5] == pytest.approx(100.0)
    assert result.plus_di[3] == pytest.approx(100.0)
    assert result.minus_di[3] == pytest.approx(0.0)


def test_adx_is_zero_when_nothing_moves() -> None:
    # given
    flat = [10.0] * 7

    # when
    result = adx(flat, flat, flat, 3)

    # then
    assert result.adx[5] == pytest.approx(0.0)
    assert result.plus_di[3] == pytest.approx(0.0)
    assert result.minus_di[3] == pytest.approx(0.0)


def test_adx_keeps_the_input_length_when_the_history_is_short() -> None:
    # given
    highs = [10.0, 11.0]
    lows = [9.0, 10.0]
    closes = [9.5, 10.5]

    # when
    result = adx(highs, lows, closes, 14)

    # then
    assert result.adx == [None, None]
    assert result.plus_di == [None, None]
    assert result.minus_di == [None, None]


def test_vwap_matches_hand_calculation_and_handles_zero_volume() -> None:
    # typical prices: 10.0, 20.0, 30.0, 40.0
    highs = [11.0, 21.0, 31.0, 41.0]
    lows = [9.0, 19.0, 29.0, 39.0]
    closes = [10.0, 20.0, 30.0, 40.0]
    volumes = [100.0, 300.0, 0.0, 0.0]

    result = vwap(highs, lows, closes, volumes, period=2)

    assert result[0] is None
    # (10*100 + 20*300) / 400 = 7000 / 400 = 17.5
    assert result[1] == pytest.approx(17.5)
    # (20*300 + 30*0) / 300 = 20.0
    assert result[2] == pytest.approx(20.0)
    # window volume is 0 -> None
    assert result[3] is None


def test_vwap_short_series_returns_all_none() -> None:
    assert vwap([10.0], [9.0], [9.5], [100.0], period=5) == [None]
