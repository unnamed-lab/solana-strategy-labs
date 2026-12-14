import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from create_chart import Candle, render_chart, render_panel_svg, validate_candles


def test_chart_contains_one_true_candle_per_complete_bar() -> None:
    #given a small explicitly synthetic fixture for unit tests only
    candles = [Candle(1, 10, 11, 9, 10.5), Candle(14_401, 10.5, 12, 10, 11.5)]

    #when the labelled graphic is rendered
    svg = render_chart(candles, "synthetic unit-test fixture", "synthetic")

    #then its true open, high, low and close become two real SVG candle glyphs
    assert svg.count('class="candle"') == 2


def test_history_refuses_a_missing_four_hour_interval() -> None:
    #given a synthetic test pair with a missing native market bar
    candles = [Candle(1, 10, 11, 9, 10.5), Candle(28_801, 10.5, 12, 10, 11.5)]

    #when incomplete market data is rejected
    #then the user sees an honest cause, never a plotted bridge
    with pytest.raises(ValueError, match="consecutive 4-hour bars"):
        validate_candles(candles)


def test_history_refuses_an_impossible_synthetic_ohlc_candle() -> None:
    #given a synthetic unit-test candle whose high excludes its open
    candles = [Candle(1, 10, 9, 8, 9.5)]

    #when impossible OHLCV is rejected
    #then the user sees the source-integrity refusal
    with pytest.raises(ValueError, match="OHLC bounds"):
        validate_candles(candles)


def test_real_history_graphic_credits_its_data_and_disclaims_backtest_results() -> None:
    #given a bounded synthetic test input, not a recorded market result
    candles = [Candle(1, 10, 11, 9, 10.5)]

    #when its informational chart is rendered
    svg = render_chart(candles, "synthetic test fixture", "synthetic")

    #then the invented data stays visibly separate from real CoinGecko data
    assert "Data by CoinGecko" not in svg
    assert "Synthetic unit-test data · not market history" in svg


def _consecutive_panel_candles(count: int) -> list[Candle]:
    return [
        Candle(1 + i * 14_400, 100 + i, 101 + i, 99 + i, 100.5 + i)
        for i in range(count)
    ]


def test_panel_prints_one_seekable_group_per_bar() -> None:
    #given 48 consecutive synthetic 4-hour candles for the unit test only
    candles = _consecutive_panel_candles(48)

    #when the live-drawn opening panel is rendered
    svg = render_panel_svg(candles)

    #then every bar and last-price tag starts hidden, with four crosshair states
    assert svg.count('class="bar"') == 48
    assert svg.count('class="tag"') == 48
    assert svg.count('class="cross"') == 4
    assert svg.count('opacity="0"') == 48 + 48 + 4 + 1
    assert 'aria-label="Last 48 closed four-hour SOL/USDC candles' in svg


def test_panel_refuses_a_single_candle() -> None:
    #given one candle, which cannot draw a print sequence
    candles = _consecutive_panel_candles(1)

    #when the panel is requested
    #then the refusal names the minimum rather than drawing a broken chart
    with pytest.raises(ValueError, match="at least two candles"):
        render_panel_svg(candles)
