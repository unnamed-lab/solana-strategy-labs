"""Independent verification of the synthetic market generator.

These tests exercise the construction contract only. They never import or call a
detector, and no expected label is derived from a detector's output. A failure
here means the generator's own promised geometry, calendar or determinism is
wrong, not that a detector scored badly.
"""

from __future__ import annotations

import ast
import math
from dataclasses import asdict
from pathlib import Path

import pytest
from pydantic import ValidationError

from strategy_lab.ingest.models import Candle, CandleFlag
from strategy_lab.synthetic import Dataset, GenerationConfig, TruthCase, generate_dataset
from strategy_lab.synthetic.models import ScenarioName, TimeframeName

_SCENARIOS: tuple[ScenarioName, ...] = (
    "clean",
    "noisy",
    "unconfirmed",
    "failed",
    "near_miss",
    "ambiguous",
    "insufficient",
)
_FORMATION_SCENARIOS: tuple[ScenarioName, ...] = (
    "clean",
    "noisy",
    "failed",
    "near_miss",
)
_FOCUSED_BARS = 256
_SECONDS_15M = 900
_SYNTHETIC_DIR = Path(__file__).resolve().parents[1] / "src" / "strategy_lab" / "synthetic"
_FORBIDDEN_IMPORT_FRAGMENTS = ("detector", "price_action")


@pytest.fixture(scope="module")
def comprehensive() -> Dataset:
    return generate_dataset(GenerationConfig())


@pytest.fixture(scope="module")
def gapped() -> Dataset:
    return generate_dataset(GenerationConfig(gaps=True))


def _hash(dataset: Dataset, key: str) -> str:
    value = dataset.manifest[key]
    assert isinstance(value, str)
    return value


def _calendar(dataset: Dataset) -> dict[str, object]:
    value = dataset.manifest["calendar"]
    assert isinstance(value, dict)
    return value


def _case_payloads(dataset: Dataset) -> list[dict[str, object]]:
    raw = dataset.manifest["cases"]
    assert isinstance(raw, list)
    payloads: list[dict[str, object]] = []
    for item in raw:
        assert isinstance(item, dict)
        payloads.append(item)
    return payloads


def _int_list(value: object) -> list[int]:
    assert isinstance(value, (list, tuple))
    items: list[int] = []
    for item in value:
        assert isinstance(item, int)
        items.append(item)
    return items


def _float_list(value: object) -> list[float]:
    assert isinstance(value, (list, tuple))
    items: list[float] = []
    for item in value:
        assert isinstance(item, (int, float))
        items.append(float(item))
    return items


def _projected(case: TruthCase, index: int) -> float:
    """The straight boundary through the case's two planned high anchors."""
    assert len(case.anchor_indices) == 2
    first_index, second_index = case.anchor_indices
    first_price, second_price = case.anchor_prices
    slope = (second_price - first_price) / (second_index - first_index)
    return first_price + slope * (index - first_index)


def _assert_anchor_is_a_planned_pivot(
    candles: tuple[Candle, ...], index: int, price: float
) -> None:
    assert 0 <= index < len(candles)
    assert candles[index].h == pytest.approx(price, abs=1e-6)
    for offset in (-2, -1, 1, 2):
        neighbour = index + offset
        assert 0 <= neighbour < len(candles), (index, offset)
        assert candles[index].h > candles[neighbour].h, (index, neighbour)


def test_identical_config_produces_identical_candles_and_hashes() -> None:
    # given
    config = GenerationConfig(seed=7, mode="focused", scenario="clean")
    # when
    first = generate_dataset(config)
    second = generate_dataset(config)
    # then
    assert first.candles == second.candles
    assert first.truth == second.truth
    assert asdict(first.truth[0]) == asdict(second.truth[0])
    for key in ("candle_hash", "truth_hash", "dataset_hash"):
        assert _hash(first, key) == _hash(second, key)
    assert len(_hash(first, "dataset_hash")) == 64


def test_changing_only_the_seed_changes_candles_and_every_hash(
    comprehensive: Dataset,
) -> None:
    # given
    other = generate_dataset(GenerationConfig(seed=43))
    # when / then
    assert other.candles != comprehensive.candles
    for key in ("candle_hash", "truth_hash", "dataset_hash"):
        assert _hash(other, key) != _hash(comprehensive, key), key


def test_every_candle_is_finite_positive_and_ohlc_consistent(
    comprehensive: Dataset, gapped: Dataset
) -> None:
    # given
    datasets = (comprehensive, gapped)
    # when / then
    for dataset in datasets:
        for candle in dataset.candles:
            prices = (candle.o, candle.h, candle.l, candle.c)
            assert all(math.isfinite(price) for price in prices)
            assert all(price > 0.0 for price in prices)
            assert math.isfinite(candle.v)
            assert candle.v >= 0.0
            assert candle.h >= max(candle.o, candle.c)
            assert candle.l <= min(candle.o, candle.c)
            assert candle.h >= candle.l


def test_comprehensive_timestamps_are_sorted_unique_and_aligned(
    comprehensive: Dataset,
) -> None:
    # given
    candles = comprehensive.candles
    # when / then
    assert comprehensive.manifest["bars"] == len(candles)
    assert comprehensive.manifest["nominal_bars"] == len(candles)
    assert len({candle.ts for candle in candles}) == len(candles)
    for index in range(1, len(candles)):
        assert candles[index].ts == candles[index - 1].ts + _SECONDS_15M
    calendar = _calendar(comprehensive)
    first_ts = calendar["start_ts"]
    assert isinstance(first_ts, int)
    assert candles[0].ts == first_ts
    assert first_ts % _SECONDS_15M == 0


@pytest.mark.parametrize(
    ("start", "end_iso", "expected_bars"),
    [
        ("2026-06-01", "2026-12-01T00:00:00+00:00", 17_568),
        ("2026-09-01", "2027-03-01T00:00:00+00:00", 17_376),
        ("2026-08-31", "2027-02-28T00:00:00+00:00", 17_376),
        ("2027-08-31", "2028-02-29T00:00:00+00:00", 17_472),
    ],
)
def test_calendar_window_is_six_months_with_leap_and_day_clamp(
    start: str, end_iso: str, expected_bars: int
) -> None:
    # given
    config = GenerationConfig(start=start)
    # when
    dataset = generate_dataset(config)
    # then
    calendar = _calendar(dataset)
    assert calendar["end_iso"] == end_iso
    assert calendar["basis"] == "six-calendar-months"
    assert calendar["day_clamp"] is True
    start_ts = calendar["start_ts"]
    end_ts = calendar["end_ts"]
    assert isinstance(start_ts, int)
    assert isinstance(end_ts, int)
    assert dataset.manifest["bars"] == expected_bars
    assert dataset.manifest["nominal_bars"] == expected_bars
    assert len(dataset.candles) == expected_bars
    assert end_ts - start_ts == expected_bars * _SECONDS_15M


@pytest.mark.parametrize(
    ("timeframe", "seconds", "expected_bars"),
    [
        ("15m", 900, 17_568),
        ("1h", 3_600, 4_392),
        ("4h", 14_400, 1_098),
        ("1d", 86_400, 183),
    ],
)
def test_calendar_window_counts_one_bar_per_interval(
    timeframe: TimeframeName, seconds: int, expected_bars: int
) -> None:
    # given
    config = GenerationConfig(timeframe=timeframe)
    # when
    dataset = generate_dataset(config)
    # then
    calendar = _calendar(dataset)
    assert calendar["timeframe_seconds"] == seconds
    assert len(dataset.candles) == expected_bars
    assert dataset.manifest["bars"] == expected_bars
    assert dataset.manifest["nominal_bars"] == expected_bars
    start_ts = calendar["start_ts"]
    end_ts = calendar["end_ts"]
    assert isinstance(start_ts, int)
    assert isinstance(end_ts, int)
    assert end_ts - start_ts == expected_bars * seconds


@pytest.mark.parametrize("scenario", _SCENARIOS)
def test_focused_mode_is_two_hundred_and_fifty_six_bars(
    scenario: ScenarioName,
) -> None:
    # given
    config = GenerationConfig(mode="focused", scenario=scenario)
    # when
    dataset = generate_dataset(config)
    # then
    calendar = _calendar(dataset)
    assert len(dataset.candles) == _FOCUSED_BARS
    assert dataset.manifest["bars"] == _FOCUSED_BARS
    assert dataset.manifest["case_count"] == 1
    assert calendar["basis"] == "focused-fixed-bars"
    assert calendar["day_clamp"] is False
    assert dataset.truth[0].scenario == scenario


@pytest.mark.parametrize("timeframe", ["1m", "5m"])
def test_comprehensive_mode_refuses_a_window_above_the_bar_cap(
    timeframe: TimeframeName,
) -> None:
    # given
    config = GenerationConfig(timeframe=timeframe)
    # when / then
    with pytest.raises(ValueError, match="bar cap"):
        generate_dataset(config)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"seed": -1},
        {"seed": 2**32},
        {"seed": "42"},
        {"starting_price": 0},
        {"starting_price": 1_000_001},
        {"noise": -0.01},
        {"noise": 1.01},
        {"name": ""},
        {"start": "2026-13-01"},
        {"start": "2026-6-1"},
        {"start": "1969-12-31"},
        {"start": "9999-01-01"},
        {"timeframe": "2h"},
        {"mode": "quick"},
        {"scenario": "perfect"},
        {"unknown": 1},
    ],
)
def test_generation_config_refuses_invalid_bounds_and_unknown_fields(
    kwargs: dict[str, object],
) -> None:
    # given / when / then
    with pytest.raises(ValidationError):
        GenerationConfig.model_validate(kwargs)


def test_comprehensive_plan_covers_each_scenario_four_times(
    comprehensive: Dataset,
) -> None:
    # given
    plan = comprehensive.manifest["scenario_plan"]
    counts = comprehensive.manifest["scenario_counts"]
    # when / then
    assert isinstance(plan, list)
    assert plan == list(_SCENARIOS) * 4
    assert counts == {scenario: 4 for scenario in _SCENARIOS}
    assert comprehensive.manifest["case_count"] == 28
    assert len(comprehensive.truth) == 28
    assert len({case.id for case in comprehensive.truth}) == 28
    for case in comprehensive.truth:
        assert 0 <= case.start_index <= case.end_index < len(comprehensive.candles)


def test_gaps_drop_only_background_and_keep_truth_windows_contiguous(
    comprehensive: Dataset, gapped: Dataset
) -> None:
    # given
    removed = gapped.manifest["gap_bars_removed"]
    assert isinstance(removed, int)
    candles = gapped.candles
    # when / then
    assert removed > 0
    assert len(candles) == len(comprehensive.candles) - removed
    assert gapped.manifest["bars"] == len(candles)
    assert gapped.manifest["nominal_bars"] == len(comprehensive.candles)

    gap_positions = [
        index
        for index in range(1, len(candles))
        if candles[index].ts != candles[index - 1].ts + _SECONDS_15M
    ]
    assert len(gap_positions) == removed
    for index in gap_positions:
        assert candles[index].flags & int(CandleFlag.GAP_BEFORE)

    for case in gapped.truth:
        lower = max(0, case.start_index - 8)
        upper = min(len(candles) - 1, case.end_index + 8)
        for index in range(lower + 1, upper + 1):
            assert candles[index].ts == candles[index - 1].ts + _SECONDS_15M, (
                case.id,
                index,
            )
            assert not candles[index].flags & int(CandleFlag.GAP_BEFORE), (
                case.id,
                index,
            )


def test_gaps_remap_keeps_manifest_anchors_truthful(gapped: Dataset) -> None:
    # given
    payloads = _case_payloads(gapped)
    candles = gapped.candles
    # when / then
    assert len(payloads) == len(gapped.truth)
    for payload, truth in zip(payloads, gapped.truth, strict=True):
        assert payload["id"] == truth.id
        anchor_indices = _int_list(payload["anchor_indices"])
        anchor_prices = _float_list(payload["anchor_prices"])
        assert anchor_indices == list(truth.anchor_indices)
        assert anchor_prices == pytest.approx(list(truth.anchor_prices))
        assert payload["start_index"] == truth.start_index
        assert payload["end_index"] == truth.end_index
        assert 0 <= truth.start_index <= truth.end_index < len(candles)

        for anchor_index, anchor_price in zip(anchor_indices, anchor_prices, strict=True):
            _assert_anchor_is_a_planned_pivot(candles, anchor_index, anchor_price)

        if truth.identifiable_index is not None:
            assert truth.identifiable_index == anchor_indices[1]
            assert truth.confirmation_index == truth.identifiable_index + 2

        if truth.breakout_index is not None:
            assert candles[truth.breakout_index].c > _projected(truth, truth.breakout_index)
        if truth.invalidation_index is not None:
            assert candles[truth.invalidation_index].c < _projected(truth, truth.invalidation_index)


@pytest.mark.parametrize("scenario", _FORMATION_SCENARIOS)
def test_formation_scenarios_draw_two_descending_planned_pivots(
    scenario: ScenarioName,
) -> None:
    # given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario=scenario))
    case = dataset.truth[0]
    candles = dataset.candles
    # when / then
    assert len(case.anchor_indices) == 2
    assert case.anchor_indices == (case.start_index + 3, case.start_index + 21)
    assert case.anchor_prices[1] < case.anchor_prices[0]
    for anchor_index, anchor_price in zip(case.anchor_indices, case.anchor_prices, strict=True):
        _assert_anchor_is_a_planned_pivot(candles, anchor_index, anchor_price)
    assert case.identifiable_index == case.anchor_indices[1]
    assert case.confirmation_index == case.identifiable_index + 2
    assert case.end_index - case.start_index == 36


@pytest.mark.parametrize("scenario", ["clean", "noisy"])
def test_clean_and_noisy_close_above_the_boundary_only_at_the_breakout(
    scenario: ScenarioName,
) -> None:
    # given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario=scenario))
    case = dataset.truth[0]
    candles = dataset.candles
    breakout = case.breakout_index
    assert breakout is not None
    # when / then
    assert case.polarity == "positive"
    assert case.invalidation_index is None
    assert case.expected_rejection is None
    for index in range(case.start_index, breakout):
        assert candles[index].c <= _projected(case, index)
    assert candles[breakout].c > _projected(case, breakout)
    assert candles[breakout].h > candles[breakout].c


def test_failed_follow_through_is_a_positive_breakout_that_loses_the_boundary() -> None:
    # given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario="failed"))
    case = dataset.truth[0]
    candles = dataset.candles
    breakout = case.breakout_index
    invalidation = case.invalidation_index
    # when / then
    assert case.polarity == "positive"
    assert breakout is not None
    assert invalidation == breakout + 1
    assert candles[breakout].c > _projected(case, breakout)
    assert candles[invalidation].c < _projected(case, invalidation)
    assert candles[invalidation].c < candles[breakout].c


def test_near_miss_pierces_on_the_wick_without_a_close_breakout() -> None:
    # given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario="near_miss"))
    case = dataset.truth[0]
    candles = dataset.candles
    region = range(case.start_index, case.end_index + 1)
    # when / then
    assert case.polarity == "negative"
    assert case.breakout_index is None
    assert case.expected_rejection == "wickOnlyNoCloseBreakout"
    for index in region:
        assert candles[index].c <= _projected(case, index)
    assert any(
        candles[index].h > _projected(case, index) and candles[index].c < _projected(case, index)
        for index in region
    )


def test_unconfirmed_is_valid_resistance_that_never_closes_through() -> None:
    # given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario="unconfirmed"))
    case = dataset.truth[0]
    candles = dataset.candles
    first_index, second_index = case.anchor_indices
    # when / then
    assert case.polarity == "negative"
    assert case.anchor_prices[1] < case.anchor_prices[0]
    assert case.identifiable_index == second_index
    assert case.confirmation_index == second_index + 2
    assert case.breakout_index is None
    assert case.expected_rejection == "validResistanceWithoutCloseBreakout"
    for index in range(second_index, case.end_index + 1):
        assert candles[index].c <= _projected(case, index)
    assert candles[first_index].h > candles[second_index].h


def test_ambiguous_draws_ascending_highs_and_no_descending_resistance() -> None:
    # given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario="ambiguous"))
    case = dataset.truth[0]
    # when / then
    assert case.polarity == "ambiguous"
    assert case.anchor_prices[1] > case.anchor_prices[0]
    assert case.identifiable_index is None
    assert case.confirmation_index is None
    assert case.breakout_index is None
    assert case.invalidation_index is None
    assert case.expected_rejection == "ascendingHighsNoDescendingResistance"


def test_insufficient_has_no_anchors_and_no_indices() -> None:
    # given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario="insufficient"))
    case = dataset.truth[0]
    # when / then
    assert case.polarity == "ambiguous"
    assert case.anchor_indices == ()
    assert case.anchor_prices == ()
    assert case.identifiable_index is None
    assert case.confirmation_index is None
    assert case.breakout_index is None
    assert case.invalidation_index is None
    assert case.expected_rejection == "insufficientFormationBars"
    assert case.end_index - case.start_index + 1 == 10


@pytest.mark.parametrize("filename", ["generator.py", "models.py", "__init__.py"])
def test_generator_package_never_imports_a_detector(filename: str) -> None:
    # given
    source = (_SYNTHETIC_DIR / filename).read_text(encoding="utf-8")
    # when
    tree = ast.parse(source)
    imported: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported.extend(f"{node.module}.{alias.name}" for alias in node.names)
    # then
    assert imported
    for module in imported:
        assert not any(fragment in module for fragment in _FORBIDDEN_IMPORT_FRAGMENTS), module
