"""Synthetic, hand-built reversal geometry. No real-market accuracy is implied."""

from __future__ import annotations

import inspect
import json
import random
from dataclasses import asdict, replace
from itertools import pairwise

import pytest

from strategy_lab.ingest.models import Candle
from strategy_lab.price_action.detector import detect_trendline_breakouts
from strategy_lab.price_action.formations import FormationConfig, FormationEvent, detect_formations
from strategy_lab.price_action.models import DetectorConfig, Pivot
from strategy_lab.price_action.reversals import detect_reversals

SETTINGS = FormationConfig(atr_period=4)


def synthetic_shape(
    *,
    shoulders: bool = False,
    inverse: bool = False,
    right_price: float = 120,
    head_price: float = 132,
    neck_price: float = 105,
) -> list[Candle]:
    points = (
        [
            (0, 100.0),
            (8, 120.0),
            (16, 105.0),
            (24, head_price),
            (32, neck_price),
            (40, right_price),
            (48, 110.0),
        ]
        if shoulders
        else [(0, 100.0), (8, 120.0), (16, neck_price), (24, right_price), (32, 110.0)]
    )
    length = 44 if shoulders else 28
    return synthetic_points(points, length, inverse=inverse)


def synthetic_points(
    points: list[tuple[int, float]],
    length: int,
    *,
    inverse: bool = False,
) -> list[Candle]:
    bars: list[Candle] = []
    for index in range(length):
        left, right = next((a, b) for a, b in pairwise(points) if a[0] <= index <= b[0])
        price = left[1] + (right[1] - left[1]) * (index - left[0]) / (right[0] - left[0])
        if inverse:
            price = 240 - price
        bars.append(Candle(index * 900, price, price + 0.1, price - 0.1, price, 1000))
    return bars


def production_pivots(bars: list[Candle], config: FormationConfig = SETTINGS) -> tuple[Pivot, ...]:
    return detect_trendline_breakouts(
        bars,
        900,
        DetectorConfig(
            pivot_span=config.pivot_span,
            max_age_bars=config.max_age_bars,
        ),
    ).pivots


def detect(bars: list[Candle], config: FormationConfig = SETTINGS) -> list[FormationEvent]:
    return detect_reversals(bars, 900, production_pivots(bars, config), config)


def kind_events(bars: list[Candle], kind: str) -> list[FormationEvent]:
    return [event for event in detect(bars) if event["kind"] == kind]


@pytest.mark.parametrize(
    "shoulders,inverse", [(False, False), (False, True), (True, False), (True, True)]
)
def test_public_formation_adapter_preserves_reversals_and_prefix_order(
    shoulders: bool, inverse: bool
) -> None:
    # #given
    bars = synthetic_shape(shoulders=shoulders, inverse=inverse)
    expected = detect(bars)
    # #when
    combined = detect_formations(bars, 900, SETTINGS)["events"]
    # #then
    assert [event for event in combined if event["family"] == "reversals"] == expected
    for index in range(len(bars)):
        prefix = detect_formations(bars[: index + 1], 900, SETTINGS)["events"]
        assert prefix == [event for event in combined if event["candle_index"] <= index]


@pytest.mark.parametrize(
    "shoulders,inverse,kind",
    [
        (False, False, "double_top"),
        (False, True, "double_bottom"),
        (True, False, "head_and_shoulders"),
        (True, True, "inverse_head_and_shoulders"),
    ],
)
def test_hand_built_alternating_geometry_confirms_when_final_pivot_is_available(
    shoulders: bool,
    inverse: bool,
    kind: str,
) -> None:
    # given
    bars = synthetic_shape(shoulders=shoulders, inverse=inverse)
    # when
    events = kind_events(bars, kind)
    # then
    assert [
        (event["state"], event["candle_index"], event["confirmed_at_ts"]) for event in events
    ] == [("confirmed", 42 if shoulders else 26, (43 if shoulders else 27) * 900)]


@pytest.mark.parametrize(
    "shoulders,inverse,kind",
    [
        (False, False, "double_top"),
        (False, True, "double_bottom"),
        (True, False, "head_and_shoulders"),
        (True, True, "inverse_head_and_shoulders"),
    ],
)
def test_neckline_breaks_strictly_later_and_freezes_confirmation(
    shoulders: bool,
    inverse: bool,
    kind: str,
) -> None:
    # given
    bars = synthetic_shape(shoulders=shoulders, inverse=inverse)
    price = 140.0 if inverse else 100.0
    bars.append(Candle(len(bars) * 900, price, price + 1, price - 1, price, 1000))
    # when
    events = kind_events(bars, kind)
    # then
    assert [
        (event["state"], event["confirmed_at_ts"], event["boundaries"]) for event in events
    ] == [
        ("confirmed", events[0]["confirmed_at_ts"], events[0]["boundaries"]),
        ("breakout", events[0]["confirmed_at_ts"], events[0]["boundaries"]),
    ]


@pytest.mark.parametrize(
    "shoulders,inverse", [(False, False), (False, True), (True, False), (True, True)]
)
def test_every_prefix_equals_reached_full_snapshots_even_with_full_pivots_supplied(
    shoulders: bool,
    inverse: bool,
) -> None:
    # given
    bars = synthetic_shape(shoulders=shoulders, inverse=inverse)
    price = 140.0 if inverse else 100.0
    bars.append(Candle(len(bars) * 900, price, price + 1, price - 1, price, 1000))
    pivots = production_pivots(bars)
    full = detect_reversals(bars, 900, pivots, SETTINGS)
    # when / then
    for length in range(len(bars) + 1):
        assert detect_reversals(bars[:length], 900, pivots, SETTINGS) == [
            event for event in full if event["candle_index"] < length
        ]


def test_double_uses_real_extreme_boundary_and_scalar_single_pivot_neckline() -> None:
    # given
    bars = synthetic_shape()
    # when
    event = kind_events(bars, "double_top")[0]
    # then
    assert (
        event["boundaries"],
        event["evidence"]["neckline_pivots"],
        event["evidence"]["trigger_price"],
        event["evidence"]["neckline_mode"],
    ) == (
        [
            {
                "role": "resistance",
                "first": asdict(production_pivots(bars)[0]),
                "second": asdict(production_pivots(bars)[2]),
            }
        ],
        [asdict(production_pivots(bars)[1])],
        104.9,
        "singlePivotLevel",
    )


def test_shoulders_neckline_joins_two_distinct_real_troughs() -> None:
    # given
    bars = synthetic_shape(shoulders=True, neck_price=106)
    points = production_pivots(bars)
    # when
    event = kind_events(bars, "head_and_shoulders")[0]
    # then
    assert event["boundaries"] == [
        {"role": "neckline", "first": asdict(points[1]), "second": asdict(points[3])}
    ]


def test_reached_structural_evidence_keeps_full_extreme_pivot_metadata() -> None:
    # given
    bars = synthetic_shape(shoulders=True)
    # when
    event = kind_events(bars, "head_and_shoulders")[0]
    # then
    assert event["evidence"]["structural_extremes"] == [
        asdict(pivot) for pivot in production_pivots(bars)[::2]
    ]


def test_sloped_neckline_trigger_uses_its_projection_not_the_second_anchor_price() -> None:
    # given
    bars = synthetic_shape(shoulders=True, neck_price=106)
    event = kind_events(bars, "head_and_shoulders")[0]
    pivot = production_pivots(bars)[3]
    # when
    trigger = event["evidence"]["trigger_price"]
    # then
    assert trigger == pytest.approx(pivot.price + (42 - 32) / 16)


@pytest.mark.parametrize("tail", ["gap", "invalidated"])
def test_prefix_equality_also_holds_for_terminal_invalidation_and_gap_expiry(tail: str) -> None:
    # given
    bars = synthetic_shape()
    offset = 1 if tail == "gap" else 0
    bars.append(Candle((len(bars) + offset) * 900, 150, 151, 149, 150, 1000))
    pivots = production_pivots(bars)
    full = detect_reversals(bars, 900, pivots, SETTINGS)
    # when / then
    for length in range(len(bars) + 1):
        assert detect_reversals(bars[:length], 900, pivots, SETTINGS) == [
            event for event in full if event["candle_index"] < length
        ]


@pytest.mark.parametrize(
    "shoulders,inverse,kind",
    [
        (False, False, "double_top"),
        (False, True, "double_bottom"),
        (True, False, "head_and_shoulders"),
        (True, True, "inverse_head_and_shoulders"),
    ],
)
def test_close_beyond_structural_extreme_invalidates(
    shoulders: bool,
    inverse: bool,
    kind: str,
) -> None:
    # given
    bars = synthetic_shape(shoulders=shoulders, inverse=inverse)
    price = 90.0 if inverse else 150.0
    bars.append(Candle(len(bars) * 900, price, price + 1, price - 1, price, 1000))
    # when
    events = kind_events(bars, kind)
    # then
    assert (events[-1]["state"], events[-1]["reason"]) == (
        "invalidated",
        "closeExceededStructureExtreme",
    )


def test_gap_expires_before_a_false_cross_can_be_observed() -> None:
    # given
    bars = synthetic_shape()
    bars.append(Candle((len(bars) + 1) * 900, 100, 101, 99, 100, 1000))
    # when
    events = kind_events(bars, "double_top")
    # then
    assert (events[-1]["state"], events[-1]["reason"]) == ("expired", "dataGap")


def test_maximum_age_expires_at_exact_threshold() -> None:
    # given
    bars = synthetic_shape()
    bars.extend(Candle(index * 900, 112, 113, 111, 112, 1000) for index in range(28, 42))
    config = SETTINGS.model_copy(update={"max_age_bars": 32})
    # when
    events = [event for event in detect(bars, config) if event["kind"] == "double_top"]
    # then
    assert (events[-1]["state"], events[-1]["reason"], events[-1]["candle_index"]) == (
        "expired",
        "maximumAge",
        40,
    )


@pytest.mark.parametrize("shoulders,kind", [(False, "double_top"), (True, "head_and_shoulders")])
def test_unequal_peaks_or_shoulders_are_not_confirmed(shoulders: bool, kind: str) -> None:
    # given
    bars = synthetic_shape(shoulders=shoulders, right_price=125)
    # when
    events = kind_events(bars, kind)
    # then
    assert events == []


def test_three_similar_peaks_do_not_become_head_and_shoulders() -> None:
    # given
    bars = synthetic_shape(shoulders=True, head_price=120.1)
    # when
    events = kind_events(bars, "head_and_shoulders")
    # then
    assert events == []


def test_shallow_intervening_reaction_is_rejected() -> None:
    # given
    bars = synthetic_shape(neck_price=119.8)
    settings = SETTINGS.model_copy(update={"min_reaction_atr": 5.0})
    # when
    events = detect(bars, settings)
    # then
    assert events == []


def test_nearby_extrema_do_not_count_as_independent() -> None:
    # given
    bars = synthetic_shape()
    settings = SETTINGS.model_copy(update={"min_touch_separation_bars": 10})
    # when
    events = detect(bars, settings)
    # then
    assert events == []


def test_asymmetric_shoulders_timing_is_rejected() -> None:
    # given
    bars = synthetic_points(
        [(0, 100), (8, 120), (12, 105), (16, 132), (32, 105), (40, 120), (48, 110)], 44
    )
    # when
    events = kind_events(bars, "head_and_shoulders")
    # then
    assert events == []


def test_asymmetric_double_reaction_timing_is_rejected() -> None:
    # given
    bars = synthetic_points([(0, 100), (8, 120), (12, 105), (28, 120), (36, 110)], 32)
    # when
    events = kind_events(bars, "double_top")
    # then
    assert events == []


def test_buffer_equality_does_not_count_as_a_breakout() -> None:
    # given
    bars = synthetic_shape()
    event = kind_events(bars, "double_top")[0]
    trigger = event["evidence"]["trigger_price"]
    buffer = event["evidence"]["breakout_buffer_price"]
    assert isinstance(trigger, float) and isinstance(buffer, float)
    price = trigger - buffer
    bars.append(Candle(len(bars) * 900, price, price + 1, price - 1, price, 1000))
    # when
    events = kind_events(bars, "double_top")
    # then
    assert [event["state"] for event in events] == ["confirmed"]


def test_an_unrelated_same_side_pivot_is_not_skipped_for_shoulders() -> None:
    # given
    bars = synthetic_points(
        [
            (0, 100),
            (8, 120),
            (16, 105),
            (24, 132),
            (28, 126),
            (30, 129),
            (32, 105),
            (40, 120),
            (48, 110),
        ],
        44,
    )
    # when
    events = kind_events(bars, "head_and_shoulders")
    # then
    assert events == []


def test_events_have_unique_ids_after_repeated_shapes() -> None:
    # given
    sample = synthetic_shape()
    bars = [replace(sample[index % len(sample)], ts=index * 900) for index in range(500)]
    # when
    events = detect(bars)
    # then
    assert len(events) == len({event["id"] for event in events})


def test_supplied_simultaneous_outside_pivots_reset_sequence_evidence() -> None:
    # given
    bars = synthetic_shape()
    bars[16] = replace(bars[16], h=125)
    # when
    events = kind_events(bars, "double_top")
    # then
    assert events == []


def test_a_wick_across_neckline_does_not_trigger_a_close_breakout() -> None:
    # given
    bars = synthetic_shape()
    bars.append(Candle(len(bars) * 900, 110, 111, 100, 110, 1000))
    # when
    events = kind_events(bars, "double_top")
    # then
    assert [event["state"] for event in events] == ["confirmed"]


def test_no_event_is_backdated_if_confirmation_candle_has_already_broken_neckline() -> None:
    # given
    bars = synthetic_shape()
    bars[26] = Candle(26 * 900, 100, 101, 99, 100, 1000)
    # when
    events = kind_events(bars, "double_top")
    # then
    assert events == []


def test_no_event_is_backdated_if_neckline_was_broken_before_second_extreme() -> None:
    # given
    bars = synthetic_shape()
    bars[19] = Candle(19 * 900, 100, 110, 99, 100, 1000)
    # when
    events = kind_events(bars, "double_top")
    # then
    assert events == []


def test_unconfirmed_right_shoulder_is_not_published() -> None:
    # given
    bars = synthetic_shape(shoulders=True)[:42]
    # when
    events = kind_events(bars, "head_and_shoulders")
    # then
    assert events == []


def test_missing_opposing_pivot_cannot_be_replaced_with_an_arbitrary_zigzag() -> None:
    # given
    bars = synthetic_shape(shoulders=True)
    pivots = production_pivots(bars)
    # when
    events = detect_reversals(bars, 900, [pivot for pivot in pivots if pivot.index != 32], SETTINGS)
    # then
    assert not any(event["kind"] == "head_and_shoulders" for event in events)


def test_snapshot_dictionaries_do_not_alias_later_snapshots() -> None:
    # given
    bars = synthetic_shape()
    bars.append(Candle(len(bars) * 900, 100, 101, 99, 100, 1000))
    events = kind_events(bars, "double_top")
    before = json.dumps(events[1], sort_keys=True)
    # when
    events[0]["boundaries"][0]["first"]["price"] = -1
    events[0]["evidence"]["structural_extremes"] = []
    # then
    assert json.dumps(events[1], sort_keys=True) == before


def test_no_time_gap_is_joined_into_a_reversal() -> None:
    # given
    bars = [
        replace(bar, ts=bar.ts + (900 if index >= 18 else 0))
        for index, bar in enumerate(synthetic_shape())
    ]
    # when
    events = kind_events(bars, "double_top")
    # then
    assert events == []


def test_atr_warm_up_prevents_unseeded_confirmation() -> None:
    # given
    bars = synthetic_shape()
    config = SETTINGS.model_copy(update={"atr_period": 40})
    # when
    events = detect(bars, config)
    # then
    assert events == []


def test_tampered_anchor_is_refused_not_repaired() -> None:
    # given
    bars = synthetic_shape()
    pivots = production_pivots(bars)
    pivots = (replace(pivots[0], price=500), *pivots[1:])
    # when / then
    with pytest.raises(ValueError, match="production candle anchors"):
        detect_reversals(bars, 900, pivots, SETTINGS)


def test_pivots_from_another_confirmation_span_are_refused() -> None:
    # given
    bars = synthetic_shape()
    pivots = detect_trendline_breakouts(bars, 900, DetectorConfig(pivot_span=1)).pivots
    # when / then
    with pytest.raises(ValueError, match="production candle anchors"):
        detect_reversals(bars, 900, pivots, SETTINGS)


def test_duplicate_pivots_are_refused() -> None:
    # given
    bars = synthetic_shape()
    pivots = production_pivots(bars)
    # when / then
    with pytest.raises(ValueError, match="unique"):
        detect_reversals(bars, 900, [pivots[0], *pivots], SETTINGS)


def test_output_is_json_safe_and_independent_of_process_seed() -> None:
    # given
    bars = synthetic_shape(shoulders=True)
    previous = random.getstate()
    # when
    try:
        random.seed(2)
        first = json.dumps(detect(bars), sort_keys=True, allow_nan=False)
        random.seed(19)
        second = json.dumps(detect(bars), sort_keys=True, allow_nan=False)
    finally:
        random.setstate(previous)
    # then
    assert first == second


def test_price_rescaling_preserves_classification_timing_and_quality() -> None:
    # given
    bars = synthetic_shape(shoulders=True)
    scaled = [
        replace(bar, o=bar.o * 10_000, h=bar.h * 10_000, l=bar.l * 10_000, c=bar.c * 10_000)
        for bar in bars
    ]

    # when
    def summary(rows: list[Candle]) -> list[tuple[str, int, float]]:
        return [(event["kind"], event["candle_index"], event["score"]) for event in detect(rows)]

    # then
    assert summary(bars) == summary(scaled)


def test_public_signature_has_no_truth_seed_or_label_parameter() -> None:
    # given / when
    parameters = inspect.signature(detect_reversals).parameters
    # then
    assert list(parameters) == ["candles", "timeframe_seconds", "pivots", "config"]


def test_pivot_dense_forty_thousand_bars_keep_bounded_active_candidates() -> None:
    # given
    sample = synthetic_shape(shoulders=True)
    bars = [replace(sample[index % len(sample)], ts=index * 900) for index in range(40_000)]
    # when
    events = detect(bars)
    active: set[str] = set()
    peak = 0
    for event in events:
        if event["state"] == "confirmed":
            active.add(event["pattern_id"])
        else:
            active.remove(event["pattern_id"])
        peak = max(peak, len(active))
    # then
    assert 0 < peak <= min(4, SETTINGS.max_active_candidates)
