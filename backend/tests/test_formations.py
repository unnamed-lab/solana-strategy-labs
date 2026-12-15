"""Hand-built synthetic geometry only, not evidence of an edge on market data."""

from __future__ import annotations

import inspect
import json
import random
from dataclasses import replace
from itertools import pairwise

import pytest
from pydantic import ValidationError

from strategy_lab.ingest.models import Candle
from strategy_lab.price_action.detector import detect_trendline_breakouts
from strategy_lab.price_action.formations import (
    FormationConfig,
    FormationEvent,
    detect_formations,
)
from strategy_lab.price_action.models import DetectorConfig

SETTINGS = FormationConfig(atr_period=4)


def synthetic_geometry(
    upper_slope: float = -0.25,
    lower_slope: float = 0.25,
    *,
    length: int = 44,
) -> list[Candle]:
    """Alternating reactions every five bars, joined by ordinary small candles."""
    points = [(0, 100.0)] + [
        (
            index,
            (120 + upper_slope * index - 0.1)
            if index % 10 == 5
            else (80 + lower_slope * index + 0.1),
        )
        for index in range(5, length + 5, 5)
    ]
    bars: list[Candle] = []
    for index in range(length):
        left, right = next((a, b) for a, b in pairwise(points) if a[0] <= index <= b[0])
        price = left[1] + (right[1] - left[1]) * (index - left[0]) / (right[0] - left[0])
        bars.append(Candle(index * 900, price, price + 0.1, price - 0.1, price, 10_000))
    return bars


def confirmed(bars: list[Candle], kind: str) -> list[FormationEvent]:
    return [
        event
        for event in detect_formations(bars, 900, SETTINGS)["events"]
        if event["kind"] == kind and event["state"] == "confirmed"
    ]


@pytest.mark.parametrize(
    "upper,lower,kind",
    [
        (-0.25, 0.25, "symmetrical_triangle"),
        (0.0, 0.3, "ascending_triangle"),
        (-0.3, 0.0, "descending_triangle"),
        (0.2, 0.5, "rising_wedge"),
        (-0.5, -0.2, "falling_wedge"),
        (0.3, 0.3, "ascending_channel"),
        (-0.3, -0.3, "descending_channel"),
        (0.0, 0.0, "horizontal_resistance"),
        (0.0, 0.0, "horizontal_support"),
        (0.3, 0.3, "support_trendline"),
        (-0.3, -0.3, "resistance_trendline"),
    ],
)
def test_hand_built_boundaries_classify_with_corroborating_reactions(
    upper: float,
    lower: float,
    kind: str,
) -> None:
    # given
    bars = synthetic_geometry(upper, lower)
    # when
    events = confirmed(bars, kind)
    # then
    assert events, f"No confirmed {kind} in {detect_formations(bars, 900, SETTINGS)}"


@pytest.mark.parametrize(
    "upper,lower,wrong_kind",
    [
        (0.25, -0.25, "symmetrical_triangle"),
        (0.0, -0.3, "ascending_triangle"),
        (0.3, 0.0, "descending_triangle"),
        (0.3, 0.3, "rising_wedge"),
        (-0.3, -0.3, "falling_wedge"),
        (0.2, 0.5, "ascending_channel"),
        (-0.5, -0.2, "descending_channel"),
        (0.3, 0.3, "horizontal_resistance"),
    ],
)
def test_diverging_parallel_and_directional_near_misses_are_not_mislabelled(
    upper: float,
    lower: float,
    wrong_kind: str,
) -> None:
    # given / when
    events = confirmed(synthetic_geometry(upper, lower), wrong_kind)
    # then
    assert events == []


def test_every_prefix_has_exactly_the_full_runs_reached_snapshots() -> None:
    # given
    bars = synthetic_geometry(0, 0.3)
    bars.append(Candle(len(bars) * 900, 121, 122, 120.5, 121.5, 10_000))
    full = detect_formations(bars, 900, SETTINGS)
    # when / then
    for length in range(len(bars) + 1):
        prefix = detect_formations(bars[:length], 900, SETTINGS)
        assert prefix["events"] == [
            event for event in full["events"] if event["candle_index"] < length
        ]


def test_confirmation_requires_a_third_independent_touch_on_both_sides() -> None:
    # given
    bars = synthetic_geometry()
    # when
    events = detect_formations(bars, 900, SETTINGS)["events"]
    # then
    assert [
        (event["state"], event["candle_index"])
        for event in events
        if event["kind"] == "symmetrical_triangle"
    ][:2] == [("forming", 22), ("confirmed", 32)]


def test_breakout_is_after_confirmation_and_keeps_frozen_anchors_and_timestamp() -> None:
    # given
    bars = synthetic_geometry(0, 0.3)
    bars.append(Candle(len(bars) * 900, 121, 122, 120.5, 121.5, 10_000))
    # when
    events = [
        event
        for event in detect_formations(bars, 900, SETTINGS)["events"]
        if event["kind"] == "ascending_triangle"
    ]
    # then
    assert [
        (event["state"], event["confirmed_at_ts"], event["boundaries"]) for event in events
    ] == [
        ("forming", None, events[0]["boundaries"]),
        ("confirmed", 33 * 900, events[0]["boundaries"]),
        ("breakout", 33 * 900, events[0]["boundaries"]),
    ]


def test_contrary_triangle_breakout_is_observed_not_suppressed() -> None:
    # given
    bars = synthetic_geometry(0, 0.3)
    bars.append(Candle(len(bars) * 900, 80, 81, 79, 80, 10_000))
    # when
    events = detect_formations(bars, 900, SETTINGS)["events"]
    # then
    assert any(
        event["kind"] == "ascending_triangle"
        and event["state"] == "breakout"
        and event["reason"] == "closeCrossedSupport"
        for event in events
    )


def test_boundary_broken_before_corroboration_is_invalidated_not_a_breakout() -> None:
    # given
    bars = synthetic_geometry(0, 0.3, length=25)
    bars.append(Candle(len(bars) * 900, 121, 122, 120.5, 121.5, 10_000))
    # when
    events = detect_formations(bars, 900, SETTINGS)["events"]
    # then
    assert [
        (event["state"], event["reason"])
        for event in events
        if event["kind"] == "ascending_triangle"
    ] == [
        ("forming", "independentBoundaryReactions"),
        ("invalidated", "unconfirmedBoundaryBreak"),
    ]


def test_a_wick_outside_the_frozen_fit_invalidates_instead_of_refitting() -> None:
    # given
    bars = synthetic_geometry(0, 0.3)
    last = len(bars)
    bars.append(Candle(last * 900, 110, 125, 109, 110, 10_000))
    # when
    events = detect_formations(bars, 900, SETTINGS)["events"]
    # then
    assert any(
        event["kind"] == "ascending_triangle"
        and event["state"] == "invalidated"
        and event["reason"] == "candleOutsideBoundary"
        for event in events
    )


def test_gap_expires_active_geometry_and_resets_evidence() -> None:
    # given
    bars = synthetic_geometry(0.3, 0.3)
    bars = bars[:34] + [replace(bar, ts=bar.ts + 900) for bar in bars[34:]]
    # when
    events = detect_formations(bars, 900, SETTINGS)["events"]
    # then
    assert [
        (event["state"], event["reason"], event["candle_index"])
        for event in events
        if event["kind"] == "ascending_channel"
    ][-1] == (
        "expired",
        "dataGap",
        34,
    )


def test_maximum_age_expires_at_exact_threshold() -> None:
    # given
    settings = SETTINGS.model_copy(update={"max_age_bars": 34})
    # when
    events = detect_formations(synthetic_geometry(0.3, 0.3), 900, settings)["events"]
    # then
    assert any(
        event["kind"] == "ascending_channel"
        and event["state"] == "expired"
        and event["reason"] == "maximumAge"
        and event["candle_index"] == 39
        for event in events
    )


def test_returned_snapshots_share_no_mutable_boundary_or_evidence_objects() -> None:
    # given
    events = [
        event
        for event in detect_formations(synthetic_geometry(), 900, SETTINGS)["events"]
        if event["kind"] == "symmetrical_triangle"
    ]
    original = json.dumps(events[1], sort_keys=True)
    # when
    events[0]["boundaries"][0]["first"]["price"] = -1
    events[0]["evidence"]["config"] = {}
    # then
    assert json.dumps(events[1], sort_keys=True) == original


def test_boundary_anchors_are_exact_production_pivots() -> None:
    # given
    bars = synthetic_geometry()
    pivots = detect_trendline_breakouts(bars, 900, DetectorConfig()).pivots
    # when
    event = confirmed(bars, "symmetrical_triangle")[0]
    # then
    assert all(
        any(
            anchor["index"] == pivot.index
            and anchor["price"] == pivot.price
            and anchor["known_at_ts"] == pivot.known_at_ts
            for pivot in pivots
        )
        for boundary in event["boundaries"]
        for anchor in (boundary["first"], boundary["second"])
    )


def test_a_too_short_unrelated_zigzag_has_no_formation() -> None:
    # given
    bars = synthetic_geometry(length=23)
    settings = SETTINGS.model_copy(update={"min_duration_bars": 25})
    # when
    events = detect_formations(bars, 900, settings)["events"]
    # then
    assert events == []


def test_extrema_without_opposite_reaction_are_not_independent_touches() -> None:
    # given
    bars = [
        Candle(index * 900, 100, 101 if index % 4 == 2 else 100.5, 99, 100, 10_000)
        for index in range(60)
    ]
    # when
    events = detect_formations(bars, 900, SETTINGS)["events"]
    # then
    assert events == []


def test_non_overlapping_high_and_low_anchor_intervals_do_not_make_a_triangle() -> None:
    # given
    bars = synthetic_geometry(0, 0.3)
    bars = [
        replace(bar, l=79) if index < 23 else replace(bar, h=121) for index, bar in enumerate(bars)
    ]
    # when
    events = confirmed(bars, "ascending_triangle")
    # then
    assert events == []


def test_bad_middle_touch_is_not_skipped_to_force_a_good_fit() -> None:
    # given
    bars = synthetic_geometry(0, 0.3)
    bars[15] = replace(bars[15], h=125)
    # when
    events = confirmed(bars, "ascending_triangle")
    # then
    assert events == []


def test_price_rescaling_preserves_classification_and_score() -> None:
    # given
    bars = synthetic_geometry()
    scaled = [
        replace(bar, o=bar.o * 1000, h=bar.h * 1000, l=bar.l * 1000, c=bar.c * 1000) for bar in bars
    ]
    # when
    first = confirmed(bars, "symmetrical_triangle")
    second = confirmed(scaled, "symmetrical_triangle")
    # then
    assert [(event["candle_index"], event["score"]) for event in first] == [
        (event["candle_index"], event["score"]) for event in second
    ]


def test_output_is_json_serialisable_and_deterministic() -> None:
    # given
    bars = synthetic_geometry()
    # when
    first = json.dumps(detect_formations(bars, 900, SETTINGS), allow_nan=False, sort_keys=True)
    second = json.dumps(detect_formations(tuple(bars), 900, SETTINGS.model_dump()), sort_keys=True)
    # then
    assert first == second


def test_public_detector_has_no_truth_seed_or_label_input() -> None:
    # given / when
    parameters = inspect.signature(detect_formations).parameters
    # then
    assert list(parameters) == ["candles", "timeframe_seconds", "config"]


def test_process_random_seed_cannot_change_candle_only_results() -> None:
    # given
    bars = synthetic_geometry()
    original = random.getstate()
    # when
    try:
        random.seed(12)
        first = detect_formations(bars, 900, SETTINGS)
        random.seed(91)
        second = detect_formations(bars, 900, SETTINGS)
    finally:
        random.setstate(original)
    # then
    assert first == second


def test_quality_is_the_documented_fit_score_not_a_probability() -> None:
    # given
    events = [
        event
        for event in detect_formations(synthetic_geometry(), 900, SETTINGS)["events"]
        if event["kind"] == "symmetrical_triangle"
    ]
    # when
    summary = [(event["state"], event["score"], event["quality"]) for event in events]
    # then
    assert summary == [("forming", 75.0, "medium"), ("confirmed", 82.5, "medium")]


def test_atr_warm_up_does_not_pad_missing_values() -> None:
    # given
    config = SETTINGS.model_copy(update={"atr_period": 50})
    # when
    events = detect_formations(synthetic_geometry(), 900, config)["events"]
    # then
    assert events == []


def test_a_gap_requires_a_new_atr_seed_even_with_new_confirmed_pivots() -> None:
    # given
    before = synthetic_geometry(0.3, 0.3, length=44)
    after = [replace(bar, ts=bar.ts + 46 * 900) for bar in synthetic_geometry(0.3, 0.3, length=25)]
    settings = SETTINGS.model_copy(update={"atr_period": 30})
    # when
    events = detect_formations(before + after, 900, settings)["events"]
    # then
    assert not any(
        event["state"] == "forming" and event["candle_index"] >= len(before) for event in events
    )


def test_simultaneous_high_low_pivots_do_not_create_artificial_reactions() -> None:
    # given
    bars = [
        Candle(
            index * 900,
            100,
            120 if index % 5 == 2 else 101,
            80 if index % 5 == 2 else 99,
            100,
            10_000,
        )
        for index in range(60)
    ]
    # when
    events = detect_formations(bars, 900, SETTINGS)["events"]
    # then
    assert events == []


def test_terminal_candidates_never_reconfirm_under_the_same_identity() -> None:
    # given
    sample = synthetic_geometry(0.3, 0.3, length=40)
    bars = [replace(sample[index % len(sample)], ts=index * 900) for index in range(400)]
    # when
    events = detect_formations(bars, 900, SETTINGS)["events"]
    ids = [event["id"] for event in events]
    # then
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize(
    "config",
    [
        {"seed": 42},
        {"truth": []},
        {"pivot_span": True},
        {"atr_period": 1},
        {"max_active_candidates": 10},
        {"touch_tolerance_atr": float("nan")},
        {"fit_tolerance_atr": float("inf")},
        {"flat_slope_atr_per_bar": 0.03},
        {"min_contraction_fraction": 0.4, "max_contraction_fraction": 0.2},
        {"touch_tolerance_atr": 0.4},
        {"min_duration_bars": 160},
    ],
)
def test_invalid_configuration_is_refused(config: dict[str, object]) -> None:
    # given / when / then
    with pytest.raises(ValidationError):
        detect_formations([], 900, config)


@pytest.mark.parametrize("timeframe", [0, -1, True])
def test_invalid_timeframe_uses_production_validation(timeframe: int) -> None:
    # given / when / then
    with pytest.raises(ValueError):
        detect_formations([], timeframe)


def test_invalid_ohlc_is_not_repaired() -> None:
    # given
    bars = [Candle(0, 100, 99, 98, 100, 10_000)]
    # when / then
    with pytest.raises(ValueError, match="contain"):
        detect_formations(bars, 900)


def test_unsupported_patterns_are_not_advertised() -> None:
    # given / when
    events = detect_formations(synthetic_geometry(), 900, SETTINGS)["events"]
    # then
    assert not {event["kind"] for event in events}.intersection(
        {
            "double_top",
            "double_bottom",
            "head_and_shoulders",
            "inverse_head_and_shoulders",
            "bull_flag",
            "bear_flag",
            "bull_pennant",
            "bear_pennant",
        }
    )


def test_flat_forty_thousand_bar_input_has_bounded_empty_history() -> None:
    # given
    bars = [Candle(index * 900, 100, 101, 99, 100, 10_000) for index in range(40_000)]
    # when
    events = detect_formations(bars, 900)["events"]
    # then
    assert events == []


def test_retest_needs_a_later_touch_and_close_on_broken_side() -> None:
    # given
    bars = synthetic_geometry(0, 0.3)
    bars.append(Candle(44 * 900, 121, 122, 120.5, 121.5, 10_000))
    before = detect_formations(bars, 900, SETTINGS)
    # when
    bars.append(Candle(45 * 900, 121, 123, 120, 122, 10_000))
    after = detect_formations(bars, 900, SETTINGS)
    # then
    assert (
        [e for e in after["events"] if e["candle_index"] < 45],
        [
            (e["state"], e["known_at_ts"])
            for e in after["events"]
            if e["kind"] == "ascending_triangle" and e["candle_index"] == 45
        ],
    ) == (before["events"], [("retest", 46 * 900)])


@pytest.mark.parametrize(("direction", "kind"), [(1, "bull_flag"), (-1, "bear_flag")])
def test_flags_require_an_impulse_before_the_counter_channel(direction: int, kind: str) -> None:
    # given a rising pole, then a compact descending channel, or its reflection
    prices: list[float] = [50 + 5 * i for i in range(11)]
    prices.extend(100 - i * 0.1 - min(i % 10, 10 - i % 10) * 0.8 for i in range(1, 34))
    bars = [
        Candle(i * 900, p, p + 0.1, p - 0.1, p, 1000)
        for i, p in enumerate(100 + direction * (v - 100) for v in prices)
    ]
    # when / then
    assert [bool(confirmed(sample, kind)) for sample in (bars, bars[8:])] == [True, False]


def test_diagnostics_and_delayed_pivots_are_prefix_stable() -> None:
    # given
    bars = synthetic_geometry()
    # when
    full = detect_formations(bars, 900, SETTINGS)
    prefix = detect_formations(bars[:24], 900, SETTINGS)
    # then
    assert (
        full["processed"],
        prefix["pivots"],
        prefix["rejections"],
        bool(full["rejections"]),
    ) == (
        44,
        [
            p
            for p in full["pivots"]
            if isinstance(p["confirmed_index"], int) and p["confirmed_index"] < 24
        ],
        [r for r in full["rejections"] if int(r[0]) < 24],
        True,
    )


def test_pivot_dense_forty_thousand_bars_keep_bounded_active_lifecycles() -> None:
    # given
    sample = synthetic_geometry(0.3, 0.3, length=40)
    bars = [replace(sample[index % len(sample)], ts=index * 900) for index in range(40_000)]
    # when
    events = detect_formations(bars, 900, SETTINGS)["events"]
    active: set[str] = set()
    broken: set[str] = set()
    peak = 0
    for event in events:
        if "break_index" in event["evidence"]:
            # A post-break observation references an already retired structure.
            assert event["pattern_id"] in broken and event["pattern_id"] not in active
            continue
        if event["state"] == "forming":
            active.add(event["pattern_id"])
        elif event["state"] in {"breakout", "invalidated", "expired"}:
            active.remove(event["pattern_id"])
            if event["state"] == "breakout":
                broken.add(event["pattern_id"])
        peak = max(peak, len(active))
    # then
    assert 0 < peak <= SETTINGS.max_active_candidates
