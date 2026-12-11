"""Synthetic fixtures only. No fixture is a claim about market performance."""

from __future__ import annotations

from dataclasses import replace

import pytest
from pydantic import ValidationError

from strategy_lab.ingest.models import Candle
from strategy_lab.price_action import DetectorConfig, detect_trendline_breakouts
from strategy_lab.price_action.geometry import breakout_threshold, project_line


def synthetic_bars() -> list[Candle]:
    highs = [10.0, 12.0, 10.0, 11.0, 9.0, 10.0, 12.0, 11.0]
    return [
        Candle(ts=index * 900, o=high - 1, h=high, l=high - 2, c=high - 1, v=10_000)
        for index, high in enumerate(highs)
    ]


def test_line_projection_uses_relative_epoch_time() -> None:
    # given
    start = 1_800_000_000
    # when
    value = project_line(start, 12, start + 1800, 11, start + 4500)
    # then
    assert value == 9.5


@pytest.mark.parametrize("prices", [(0, 1), (-1, 2), (float("nan"), 2), (1, float("inf"))])
def test_invalid_line_anchor_prices_are_refused(prices: tuple[float, float]) -> None:
    # given / when / then
    with pytest.raises(ValueError, match="finite positive"):
        project_line(0, prices[0], 900, prices[1], 1800)


@pytest.mark.parametrize("second", [0, -900])
def test_coincident_or_reversed_line_times_are_refused(second: int) -> None:
    # given / when / then
    with pytest.raises(ValueError, match="strictly increasing"):
        project_line(0, 1, second, 2, 1800)


def test_breakout_tolerance_scales_with_price() -> None:
    # given / when / then
    assert breakout_threshold(0.00001, 1) * 1_000_000 == pytest.approx(breakout_threshold(10, 1))


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf")])
def test_invalid_breakout_boundaries_are_refused(value: float) -> None:
    # given / when / then
    with pytest.raises(ValueError, match="finite and positive"):
        breakout_threshold(value, 1)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"pivot_span": 0},
        {"pivot_span": 21},
        {"pivot_span": True},
        {"max_age_bars": 1},
        {"breakout_pct": 0},
        {"breakout_pct": float("nan")},
        {"breakout_pct": float("inf")},
        {"future_window": 1},
    ],
)
def test_detector_configuration_refuses_invalid_inputs(kwargs: dict[str, object]) -> None:
    # given / when / then
    with pytest.raises(ValidationError):
        DetectorConfig.model_validate(kwargs)


def test_pivot_is_published_at_confirmation_close_not_at_its_anchor() -> None:
    # given
    bars = synthetic_bars()
    config = DetectorConfig(pivot_span=1)
    # when
    result = detect_trendline_breakouts(bars, 900, config)
    high = next(pivot for pivot in result.pivots if pivot.kind == "high")
    # then
    assert (high.timestamp, high.confirmed_index, high.known_at_ts) == (900, 2, 2700)


def test_no_pivot_is_visible_before_its_confirmation_candle() -> None:
    # given / when
    result = detect_trendline_breakouts(synthetic_bars()[:2], 900, DetectorConfig(pivot_span=1))
    # then
    assert result.pivots == ()


def test_flat_tops_do_not_count_as_strict_pivots() -> None:
    # given
    bars = [replace(bar, h=12) for bar in synthetic_bars()]
    # when
    result = detect_trendline_breakouts(bars, 900, DetectorConfig(pivot_span=1))
    # then
    assert [pivot for pivot in result.pivots if pivot.kind == "high"] == []


def test_two_confirmed_highs_create_a_fixed_resistance_boundary() -> None:
    # given / when
    result = detect_trendline_breakouts(synthetic_bars(), 900, DetectorConfig(pivot_span=1))
    event = result.events[0]
    # then
    assert (event.state, event.candle_index, event.known_at_ts, event.boundary_price) == (
        "confirmed",
        4,
        4500,
        10.5,
    )


def test_breakout_fires_only_on_the_later_crossing_close() -> None:
    # given / when
    result = detect_trendline_breakouts(synthetic_bars(), 900, DetectorConfig(pivot_span=1))
    # then
    assert result.breakout == (None, None, 0, 0, 0, 0, 1, 0)


def test_breakout_evidence_keeps_the_contemporaneous_boundary_and_threshold() -> None:
    # given / when
    result = detect_trendline_breakouts(synthetic_bars(), 900, DetectorConfig(pivot_span=1))
    event = next(event for event in result.events if event.state == "breakout")
    # then
    assert {
        "previous_state": event.previous_state,
        "boundary_price": event.boundary_price,
        "threshold_price": event.threshold_price,
    } == {
        "previous_state": "confirmed",
        "boundary_price": 9.5,
        "threshold_price": pytest.approx(9.5095),
    }


def test_an_already_broken_line_does_not_activate_retrospectively() -> None:
    # given
    bars = synthetic_bars()[:4]
    bars.append(Candle(ts=3600, o=10.8, h=10.9, l=10.7, c=10.8, v=10_000))
    # when
    result = detect_trendline_breakouts(bars, 900, DetectorConfig(pivot_span=1))
    # then
    assert result.events == ()


def test_maximum_age_expires_a_line_before_it_can_signal() -> None:
    # given / when
    result = detect_trendline_breakouts(
        synthetic_bars(),
        900,
        DetectorConfig(pivot_span=1, max_age_bars=4),
    )
    # then
    assert [(event.state, event.reason) for event in result.events] == [
        ("confirmed", "twoConfirmedSwingHighs"),
        ("expired", "maximumAge"),
    ]


def test_maximum_age_expires_at_the_exact_threshold() -> None:
    # given
    bars = synthetic_bars()
    # when
    result = detect_trendline_breakouts(
        bars,
        900,
        DetectorConfig(pivot_span=1, max_age_bars=4),
    )
    # then
    assert result.events[-1].candle_index == 5


@pytest.mark.parametrize("span,age", [(1, 3), (2, 5), (20, 41)])
def test_impossible_formation_age_is_refused(span: int, age: int) -> None:
    # given / when / then
    with pytest.raises(ValidationError, match="maximum age must exceed"):
        DetectorConfig(pivot_span=span, max_age_bars=age)


def test_confirmed_low_pivot_has_delayed_availability() -> None:
    # given / when
    result = detect_trendline_breakouts(synthetic_bars(), 900, DetectorConfig(pivot_span=1))
    # then
    assert [(pivot.index, pivot.known_at_ts) for pivot in result.pivots if pivot.kind == "low"] == [
        (2, 3600),
        (4, 5400),
    ]


def test_event_ids_are_unique_within_the_single_series_namespace() -> None:
    # given / when
    result = detect_trendline_breakouts(synthetic_bars(), 900, DetectorConfig(pivot_span=1))
    # then
    assert len({event.id for event in result.events}) == len(result.events)


def test_non_positive_projection_invalidates_without_a_fake_threshold() -> None:
    # given
    bars = [
        Candle(index * 900, opening, high, low, close, 100)
        for index, (opening, high, low, close) in enumerate(
            [
                (9, 10, 8, 9),
                (11, 12, 10, 11),
                (4, 5, 3, 4),
                (5, 6, 4, 5),
                (2.5, 5, 2, 2.5),
                (2, 3, 1, 2),
            ]
        )
    ]
    # when
    result = detect_trendline_breakouts(bars, 900, DetectorConfig(pivot_span=1))
    # then
    assert (result.events[-1].reason, result.events[-1].threshold_price) == (
        "nonPositiveProjection",
        None,
    )


def test_new_confirmed_high_retires_old_line_with_a_new_pattern_identity() -> None:
    # given
    highs = [10.0, 12.0, 10.0, 11.0, 9.0, 10.0, 9.0]
    bars = [
        Candle(index * 900, high - 1, high, high - 2, high - 1, 100)
        for index, high in enumerate(highs)
    ]
    # when
    result = detect_trendline_breakouts(bars, 900, DetectorConfig(pivot_span=1))
    # then
    assert (
        [event.reason for event in result.events],
        result.events[0].pattern_id != result.events[-1].pattern_id,
    ) == (["twoConfirmedSwingHighs", "supersededByConfirmedPivot", "twoConfirmedSwingHighs"], True)


def test_a_data_gap_expires_the_line_instead_of_fabricating_a_cross() -> None:
    # given
    bars = synthetic_bars()
    bars[6:] = [replace(bar, ts=bar.ts + 900) for bar in bars[6:]]
    # when
    result = detect_trendline_breakouts(bars, 900, DetectorConfig(pivot_span=1))
    # then
    assert result.events[-1].reason == "dataGap"


def test_gap_resets_pivot_warmup() -> None:
    # given
    bars = synthetic_bars()
    bars[6:] = [replace(bar, ts=bar.ts + 900) for bar in bars[6:]]
    # when
    result = detect_trendline_breakouts(bars, 900, DetectorConfig(pivot_span=1))
    # then
    assert result.breakout[6:] == (None, None)


def test_appending_candles_cannot_change_any_published_event_or_value() -> None:
    # given
    bars = synthetic_bars()
    config = DetectorConfig(pivot_span=1)
    full = detect_trendline_breakouts(bars, 900, config)
    # when
    prefixes = [detect_trendline_breakouts(bars[:end], 900, config) for end in range(1, 9)]
    # then
    assert all(
        result.breakout == full.breakout[:end]
        and result.resistance == full.resistance[:end]
        and result.events == tuple(event for event in full.events if event.candle_index < end)
        and result.pivots == tuple(pivot for pivot in full.pivots if pivot.confirmed_index < end)
        for end, result in enumerate(prefixes, 1)
    )


def test_detector_run_is_deterministic() -> None:
    # given
    bars = synthetic_bars()
    # when / then
    assert detect_trendline_breakouts(bars, 900) == detect_trendline_breakouts(bars, 900)


def test_configuration_changes_have_distinct_fingerprints() -> None:
    # given / when / then
    assert DetectorConfig().fingerprint(900) != DetectorConfig(breakout_pct=1).fingerprint(900)


def test_timeframe_is_part_of_configuration_identity() -> None:
    # given / when / then
    assert DetectorConfig().fingerprint(900) != DetectorConfig().fingerprint(3600)


@pytest.mark.parametrize(
    "mutation",
    [
        {"ts": 1},
        {"ts": -900},
        {"h": 1},
        {"l": 100},
        {"c": float("nan")},
        {"o": 0},
        {"v": -1},
        {"v": float("inf")},
    ],
)
def test_invalid_candles_are_refused_without_repair(mutation: dict[str, int | float]) -> None:
    # given
    bars = synthetic_bars()
    original = bars[0]
    bars[0] = Candle(
        ts=int(mutation.get("ts", original.ts)),
        o=mutation.get("o", original.o),
        h=mutation.get("h", original.h),
        l=mutation.get("l", original.l),
        c=mutation.get("c", original.c),
        v=mutation.get("v", original.v),
    )
    # when / then
    with pytest.raises(ValueError):
        detect_trendline_breakouts(bars, 900)


def test_duplicate_candles_are_refused() -> None:
    # given
    bars = synthetic_bars()
    # when / then
    with pytest.raises(ValueError, match="unique ascending"):
        detect_trendline_breakouts([bars[0], bars[0]], 900)


def test_empty_history_is_a_valid_empty_result() -> None:
    # given / when
    result = detect_trendline_breakouts([], 900)
    # then
    assert (result.pivots, result.events, result.resistance, result.breakout) == ((), (), (), ())
