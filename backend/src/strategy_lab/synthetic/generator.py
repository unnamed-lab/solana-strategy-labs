"""Deterministic synthetic OHLCV with independent construction truth.

Design constraints, all deliberate:

* Pure. No clock, filesystem, database or provider is touched. Every value is a
  function of `GenerationConfig` and the documented SplitMix64 stream.
* Truth is drawn, never derived. Motif anchors are placed mathematically and the
  breakout is a designed close crossing. No detector is imported here, so truth
  cannot be a renamed prediction.
* Backgrounds are varied (drift, correlated shocks, volatility clustering, mean
  reversion) and each motif is wrapped in quiet guard bars, so a scored region is
  not accidentally surrounded by another pattern.
* Planned labels may fail a later benchmark. Nothing is tuned to make a detector
  look good, and there are no confidence scores.
"""

from __future__ import annotations

import calendar
import hashlib
import json
import math
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, time
from typing import Literal

from strategy_lab.ingest.models import Candle, CandleFlag
from strategy_lab.synthetic.models import (
    Dataset,
    GenerationConfig,
    Polarity,
    ScenarioName,
    TruthCase,
)
from strategy_lab.timeframes import Timeframe

GENERATOR_VERSION = "synthetic-market/1.0.0"
TRUTH_DEFINITION_VERSION = "resistance-breakout-truth/1.0.0"
MAX_BARS = 40_000

_CALENDAR_MONTHS = 6
_FOCUSED_BARS = 256
_MIN_LEAD_BARS = 24
_QUIET_HALF = 3
_DETECTOR_PIVOT_SPAN = 2
_FORMATION_ANCHOR_ONE = 12
_FORMATION_ANCHOR_TWO = 30
_FORMATION_BREAKOUT = 40
_FORMATION_LENGTH = 46
_CANDLE_PRECISION = 8

_SCENARIOS: tuple[ScenarioName, ...] = (
    "clean",
    "noisy",
    "unconfirmed",
    "failed",
    "near_miss",
    "ambiguous",
    "insufficient",
)
_MOTIF_LENGTH: dict[ScenarioName, int] = {
    "clean": _FORMATION_LENGTH,
    "noisy": _FORMATION_LENGTH,
    "unconfirmed": 36,
    "failed": _FORMATION_LENGTH,
    "near_miss": _FORMATION_LENGTH,
    "ambiguous": 36,
    "insufficient": 10,
}
RegimeName = Literal["drift", "correlated_shocks", "volatility_clustering", "mean_reversion"]
_REGIMES: tuple[RegimeName, ...] = (
    "drift",
    "correlated_shocks",
    "volatility_clustering",
    "mean_reversion",
)

_MASK64 = (1 << 64) - 1


class _SplitMix64:
    """SplitMix64, fixed here so a Python upgrade cannot move a synthetic bar."""

    __slots__ = ("_state",)

    def __init__(self, seed: int) -> None:
        self._state = seed & _MASK64

    def next_u64(self) -> int:
        self._state = (self._state + 0x9E3779B97F4A7C15) & _MASK64
        value = self._state
        value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
        value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & _MASK64
        return value ^ (value >> 31)

    def unit(self) -> float:
        return (self.next_u64() >> 11) * (1.0 / (1 << 53))

    def normal(self) -> float:
        # Box-Muller, cosine branch. Guard zero so log() stays finite.
        first = self.unit()
        while first <= 0.0:
            first = self.unit()
        second = self.unit()
        return math.sqrt(-2.0 * math.log(first)) * math.cos(2.0 * math.pi * second)


@dataclass(frozen=True, slots=True)
class _PlannedBar:
    close: float
    high: float | None = None
    up_wick: float = 0.0025
    down_wick: float = 0.0025


@dataclass(frozen=True, slots=True)
class _MotifPlan:
    bars: tuple[_PlannedBar, ...]
    start_offset: int
    end_offset: int
    anchor_offsets: tuple[int, ...]
    anchor_prices: tuple[float, ...]
    identifiable_offset: int | None
    confirmation_offset: int | None
    breakout_offset: int | None
    invalidation_offset: int | None
    expected_rejection: str | None
    polarity: Polarity
    params: dict[str, object]


@dataclass(frozen=True, slots=True)
class _CaseRecord:
    truth: TruthCase
    case_seed: int
    params: dict[str, object]


def generate_dataset(config: GenerationConfig) -> Dataset:
    """Build one immutable dataset. Raises ValueError when the request cannot fit."""
    timeframe = Timeframe(config.timeframe)
    seconds = timeframe.seconds
    start_ts, end_ts, nominal_bars = _calendar_window(config, seconds)
    if config.mode == "comprehensive" and nominal_bars > MAX_BARS:
        raise ValueError(
            f"comprehensive mode at {config.timeframe} needs {nominal_bars} bars for "
            f"six calendar months, above the {MAX_BARS}-bar cap; "
            "request focused mode or a coarser timeframe"
        )

    scenarios = _plan_scenarios(config, nominal_bars)
    rng = _SplitMix64(config.seed)
    rows: list[Candle] = []
    backgrounds: list[dict[str, object]] = []
    price = config.starting_price

    fixed = sum(_MOTIF_LENGTH[scenario] + 2 * _QUIET_HALF for scenario in scenarios)
    remaining = nominal_bars - fixed
    segments = len(scenarios) + 1
    lead = max(_MIN_LEAD_BARS, remaining // segments)
    rest = remaining - lead
    after_share, extra = divmod(rest, len(scenarios))

    price = _append_background(
        rows,
        price=price,
        bars=lead,
        config=config,
        rng=rng,
        records=backgrounds,
        seconds=seconds,
        start_ts=start_ts,
    )

    records: list[_CaseRecord] = []
    seen: dict[ScenarioName, int] = {}
    for index, scenario in enumerate(scenarios):
        seen[scenario] = seen.get(scenario, 0) + 1
        case_id = f"{scenario}-{seen[scenario]:02d}"
        case_seed = _case_seed(config.seed, case_id)
        case_rng = _SplitMix64(case_seed)

        price = _append_quiet(
            rows,
            price=price,
            bars=_QUIET_HALF,
            config=config,
            rng=rng,
            seconds=seconds,
            start_ts=start_ts,
        )
        motif_start = len(rows)
        plan = _build_motif(scenario, price, case_rng, config)
        price = _append_planned(
            rows,
            price=price,
            planned=plan.bars,
            config=config,
            rng=rng,
            seconds=seconds,
            start_ts=start_ts,
        )
        case_truth = _truth_from_plan(case_id, scenario, motif_start, plan)
        records.append(_CaseRecord(truth=case_truth, case_seed=case_seed, params=plan.params))
        price = _append_quiet(
            rows,
            price=price,
            bars=_QUIET_HALF,
            config=config,
            rng=rng,
            seconds=seconds,
            start_ts=start_ts,
        )
        share = after_share + (1 if index < extra else 0)
        price = _append_background(
            rows,
            price=price,
            bars=share,
            config=config,
            rng=rng,
            records=backgrounds,
            seconds=seconds,
            start_ts=start_ts,
        )

    if len(rows) != nominal_bars:
        raise RuntimeError(f"generator layout produced {len(rows)} bars, expected {nominal_bars}")

    truth = tuple(record.truth for record in records)
    candles: tuple[Candle, ...]
    removed = 0
    if config.gaps:
        candles, truth, removed = _apply_gaps(rows, truth, seconds)
    else:
        candles = tuple(rows)

    manifest = _manifest(
        config=config,
        candles=candles,
        truth=truth,
        records=records,
        backgrounds=backgrounds,
        nominal_bars=nominal_bars,
        removed=removed,
        start_ts=start_ts,
        end_ts=end_ts,
        scenario_plan=scenarios,
    )
    return Dataset(config=config, candles=candles, truth=truth, manifest=manifest)


def _calendar_window(config: GenerationConfig, seconds: int) -> tuple[int, int, int]:
    start_day = date.fromisoformat(config.start)
    start_ts = int(datetime.combine(start_day, time.min, tzinfo=UTC).timestamp())
    if config.mode == "focused":
        end_ts = start_ts + _FOCUSED_BARS * seconds
        return start_ts, end_ts, _FOCUSED_BARS
    end_day = _add_calendar_months(start_day, _CALENDAR_MONTHS)
    end_ts = int(datetime.combine(end_day, time.min, tzinfo=UTC).timestamp())
    span = end_ts - start_ts
    if span % seconds:
        raise ValueError("calendar window is not aligned to the requested timeframe")
    return start_ts, end_ts, span // seconds


def _add_calendar_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last_day))


def _plan_scenarios(config: GenerationConfig, bars: int) -> tuple[ScenarioName, ...]:
    if config.mode == "focused":
        return (config.scenario,)

    for per_scenario in (4, 3, 2, 1):
        plan = tuple(scenario for _ in range(per_scenario) for scenario in _SCENARIOS)
        if _required_bars(plan) <= bars:
            return plan

    fitted: list[ScenarioName] = []
    for scenario in _SCENARIOS:
        candidate = (*fitted, scenario)
        if _required_bars(candidate) <= bars:
            fitted.append(scenario)
    if not fitted:
        raise ValueError(
            "the requested calendar window is too short for a comprehensive motif; "
            "request focused mode or a longer window"
        )
    return tuple(fitted)


def _required_bars(plan: tuple[ScenarioName, ...]) -> int:
    return _MIN_LEAD_BARS + sum(_MOTIF_LENGTH[scenario] + 2 * _QUIET_HALF for scenario in plan)


def _case_seed(master_seed: int, case_id: str) -> int:
    digest = hashlib.sha256(f"{master_seed}:{case_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def _price(value: float) -> float:
    return round(value, _CANDLE_PRECISION)


def _append_planned(
    rows: list[Candle],
    *,
    price: float,
    planned: tuple[_PlannedBar, ...],
    config: GenerationConfig,
    rng: _SplitMix64,
    seconds: int,
    start_ts: int,
) -> float:
    for bar in planned:
        open_price = price
        high = (
            bar.high if bar.high is not None else max(open_price, bar.close) * (1.0 + bar.up_wick)
        )
        low = min(open_price, bar.close) * (1.0 - bar.down_wick)
        high = max(high, open_price, bar.close)
        low = min(low, open_price, bar.close)
        if low <= 0.0:
            low = min(open_price, bar.close) * 0.5
        rows.append(
            Candle(
                ts=start_ts + len(rows) * seconds,
                o=_price(open_price),
                h=_price(high),
                l=_price(low),
                c=_price(bar.close),
                v=_volume(
                    config,
                    rng,
                    abs(bar.close - open_price) / max(open_price, 1e-9),
                ),
            )
        )
        price = bar.close
    return price


def _append_background(
    rows: list[Candle],
    *,
    price: float,
    bars: int,
    config: GenerationConfig,
    rng: _SplitMix64,
    records: list[dict[str, object]],
    seconds: int,
    start_ts: int,
) -> float:
    if bars <= 0:
        return price
    regime = _REGIMES[len(records) % len(_REGIMES)]
    sigma = max(1e-6, config.noise * 0.003) * (0.6 + 0.8 * rng.unit())
    drift = (rng.unit() - 0.5) * 0.0009
    anchor = math.log(max(config.starting_price, 1e-9))
    shock = 0.0
    previous_return = 0.0
    first_ts = start_ts + len(rows) * seconds
    start_price = price

    for _ in range(bars):
        if regime == "drift":
            change = drift + sigma * rng.normal()
        elif regime == "correlated_shocks":
            if rng.unit() < 0.05:
                shock += sigma * 4.0 * rng.normal()
            shock *= 0.9
            change = drift * 0.3 + shock + sigma * 0.6 * rng.normal()
        elif regime == "volatility_clustering":
            scale = 1.0 + 1.8 * min(abs(previous_return) / max(sigma, 1e-9), 3.0)
            change = drift * 0.4 + sigma * scale * rng.normal()
        else:
            pull = -0.025 * (math.log(max(price, 1e-9)) - anchor)
            change = drift * 0.2 + pull + sigma * 0.7 * rng.normal()

        change = max(-0.15, min(0.15, change))
        previous_return = change
        price = price * math.exp(change)
        floor = config.starting_price * 0.2
        ceiling = config.starting_price * 5.0
        price = max(floor, min(ceiling, price))
        _emit_bar(
            rows,
            ts=start_ts + len(rows) * seconds,
            open_price=rows[-1].c if rows else price,
            close=price,
            config=config,
            rng=rng,
            up_wick=0.0004 + 0.0025 * config.noise * rng.unit(),
            down_wick=0.0004 + 0.0025 * config.noise * rng.unit(),
            activity=abs(change),
        )

    records.append(
        {
            "regime": regime,
            "first_ts": first_ts,
            "bar_count": bars,
            "start_price": _price(start_price),
            "end_price": _price(price),
            "sigma_per_bar": _price(sigma),
            "drift_per_bar": _price(drift),
        }
    )
    return price


def _append_quiet(
    rows: list[Candle],
    *,
    price: float,
    bars: int,
    config: GenerationConfig,
    rng: _SplitMix64,
    seconds: int,
    start_ts: int,
) -> float:
    sigma = max(1e-7, config.noise * 0.00015)
    for _ in range(bars):
        change = sigma * 0.5 * rng.normal()
        price = price * math.exp(change)
        _emit_bar(
            rows,
            ts=start_ts + len(rows) * seconds,
            open_price=rows[-1].c if rows else price,
            close=price,
            config=config,
            rng=rng,
            up_wick=0.0003 + 0.0008 * config.noise,
            down_wick=0.0003 + 0.0008 * config.noise,
            activity=abs(change),
        )
    return price


def _emit_bar(
    rows: list[Candle],
    *,
    ts: int,
    open_price: float,
    close: float,
    config: GenerationConfig,
    rng: _SplitMix64,
    up_wick: float,
    down_wick: float,
    activity: float,
) -> None:
    high = max(open_price, close) * (1.0 + up_wick)
    low = min(open_price, close) * (1.0 - down_wick)
    if low <= 0.0:
        low = min(open_price, close) * 0.5
    rows.append(
        Candle(
            ts=ts,
            o=_price(open_price),
            h=_price(high),
            l=_price(low),
            c=_price(close),
            v=_volume(config, rng, activity),
        )
    )


def _volume(config: GenerationConfig, rng: _SplitMix64, activity: float) -> float:
    base = 4_000.0 + config.starting_price * 20.0
    return round(base * (0.35 + 1.3 * rng.unit()) * (1.0 + 8.0 * activity), 2)


def _build_motif(
    scenario: ScenarioName,
    start_price: float,
    rng: _SplitMix64,
    config: GenerationConfig,
) -> _MotifPlan:
    if scenario == "insufficient":
        return _insufficient_plan(start_price)
    if scenario in ("unconfirmed", "ambiguous"):
        return _two_anchor_plan(scenario, start_price, rng, config)
    return _formation_plan(scenario, start_price, rng, config)


def _formation_plan(
    scenario: ScenarioName,
    start_price: float,
    rng: _SplitMix64,
    config: GenerationConfig,
) -> _MotifPlan:
    anchor_one = _FORMATION_ANCHOR_ONE
    anchor_two = _FORMATION_ANCHOR_TWO
    breakout = _FORMATION_BREAKOUT
    length = _FORMATION_LENGTH
    first_peak = start_price * (1.05 + 0.02 * rng.unit())
    drop = 0.06 + 0.04 * rng.unit()
    second_peak = first_peak * (1.0 - drop)
    trough = second_peak * 0.965
    amplitude = _jitter_amplitude(scenario, config.noise)

    closes = [0.0] * length
    closes[0] = start_price
    for index in range(1, anchor_one):
        closes[index] = start_price + (first_peak * 0.985 - start_price) * (
            index / (anchor_one - 1)
        )
    closes[anchor_one] = first_peak * 0.995
    for index in range(anchor_one + 1, 23):
        weight = (index - anchor_one) / 10.0
        closes[index] = first_peak * 0.985 + (trough - first_peak * 0.985) * weight
    for index in range(23, anchor_two):
        weight = (index - 23) / (anchor_two - 23)
        closes[index] = trough + (second_peak * 0.99 - trough) * weight
    closes[anchor_two] = second_peak * 0.995
    closes[31] = second_peak * 0.97
    closes[32] = second_peak * 0.955
    closes[33] = second_peak * 0.94

    def projected(index: int) -> float:
        slope = (second_peak - first_peak) / (anchor_two - anchor_one)
        return first_peak + slope * (index - anchor_one)

    previous_close = projected(breakout - 1) * 0.996
    rise_start = closes[33]
    for index in range(34, breakout):
        weight = (index - 33) / (breakout - 33)
        closes[index] = rise_start + (previous_close - rise_start) * weight

    boundary = projected(breakout)
    if scenario == "near_miss":
        closes[breakout] = boundary * 0.997
    else:
        closes[breakout] = boundary * 1.004

    if scenario == "failed":
        closes[41] = projected(41) * 0.994
        for index in range(42, length):
            closes[index] = closes[41] * (1.0 - 0.002 * (index - 41))
    elif scenario == "near_miss":
        for index in range(41, length):
            closes[index] = closes[breakout] * (1.0 - 0.008 * (index - breakout))
    else:
        for index in range(41, length):
            closes[index] = closes[breakout] * (1.0 + 0.0015 * (index - breakout))

    protected = {anchor_one, anchor_two, breakout - 1, breakout}
    _apply_jitter(closes, protected, rng, amplitude)

    bars = [
        _PlannedBar(close=closes[index], up_wick=0.0025, down_wick=0.0025)
        for index in range(length)
    ]
    bars[anchor_one] = _PlannedBar(
        close=closes[anchor_one], high=first_peak, up_wick=0.0, down_wick=0.0025
    )
    bars[anchor_two] = _PlannedBar(
        close=closes[anchor_two], high=second_peak, up_wick=0.0, down_wick=0.0025
    )
    if scenario == "near_miss":
        bars[breakout] = _PlannedBar(
            close=closes[breakout],
            high=boundary * 1.006,
            up_wick=0.0,
            down_wick=0.0025,
        )

    if scenario == "clean":
        polarity: Polarity = "positive"
        expected: str | None = None
        breakout_offset: int | None = breakout
        invalidation_offset: int | None = None
    elif scenario == "noisy":
        polarity = "positive"
        expected = None
        breakout_offset = breakout
        invalidation_offset = None
    elif scenario == "failed":
        polarity = "positive"
        expected = None
        breakout_offset = breakout
        invalidation_offset = 41
    else:
        polarity = "negative"
        expected = "wickOnlyNoCloseBreakout"
        breakout_offset = None
        invalidation_offset = None

    params: dict[str, object] = {
        "template": "two-descending-highs-close-breakout",
        "anchor_span": anchor_two - anchor_one,
        "first_anchor_offset": anchor_one,
        "second_anchor_offset": anchor_two,
        "breakout_offset": breakout,
        "first_peak_price": _price(first_peak),
        "second_peak_price": _price(second_peak),
        "drop_fraction": _price(drop),
        "jitter_amplitude": _price(amplitude),
        "breakout_buffer_fraction": 0.001,
    }
    return _MotifPlan(
        bars=tuple(bars),
        start_offset=anchor_one - 3,
        end_offset=length - 1,
        anchor_offsets=(anchor_one, anchor_two),
        anchor_prices=(_price(first_peak), _price(second_peak)),
        identifiable_offset=anchor_two,
        confirmation_offset=anchor_two + _DETECTOR_PIVOT_SPAN,
        breakout_offset=breakout_offset,
        invalidation_offset=invalidation_offset,
        expected_rejection=expected,
        polarity=polarity,
        params=params,
    )


def _two_anchor_plan(
    scenario: ScenarioName,
    start_price: float,
    rng: _SplitMix64,
    config: GenerationConfig,
) -> _MotifPlan:
    anchor_one = 10
    anchor_two = 24
    length = 36
    first_peak = start_price * (1.03 + 0.02 * rng.unit())
    if scenario == "ambiguous":
        second_peak = first_peak * (1.02 + 0.02 * rng.unit())
    else:
        second_peak = first_peak * (1.0 - 0.02 - 0.02 * rng.unit())
    amplitude = _jitter_amplitude(scenario, config.noise)

    closes = [0.0] * length
    closes[0] = start_price
    for index in range(1, anchor_one):
        closes[index] = start_price + (first_peak * 0.985 - start_price) * (
            index / (anchor_one - 1)
        )
    closes[anchor_one] = first_peak * 0.995
    trough = first_peak * 0.94
    for index in range(anchor_one + 1, 19):
        weight = (index - anchor_one) / 9.0
        closes[index] = first_peak * 0.985 + (trough - first_peak * 0.985) * weight
    for index in range(19, anchor_two):
        weight = (index - 19) / (anchor_two - 19)
        closes[index] = trough + (second_peak * 0.99 - trough) * weight
    closes[anchor_two] = second_peak * 0.995
    closes[25] = second_peak * 0.99
    for index in range(26, length):
        closes[index] = second_peak * 0.99 * (1.0 - 0.004 * (index - 25))

    protected = {anchor_one, anchor_two, 25}
    _apply_jitter(closes, protected, rng, amplitude)

    bars = [
        _PlannedBar(close=closes[index], up_wick=0.0025, down_wick=0.0025)
        for index in range(length)
    ]
    bars[anchor_one] = _PlannedBar(
        close=closes[anchor_one], high=first_peak, up_wick=0.0, down_wick=0.0025
    )
    bars[anchor_two] = _PlannedBar(
        close=closes[anchor_two], high=second_peak, up_wick=0.0, down_wick=0.0025
    )
    if scenario == "unconfirmed":
        expected: str | None = "validResistanceWithoutCloseBreakout"
        polarity: Polarity = "negative"
    else:
        expected = "ascendingHighsNoDescendingResistance"
        polarity = "ambiguous"

    params: dict[str, object] = {
        "template": (
            "valid-untriggered-resistance" if scenario == "unconfirmed" else "ascending-highs"
        ),
        "first_anchor_offset": anchor_one,
        "second_anchor_offset": anchor_two,
        "first_peak_price": _price(first_peak),
        "second_peak_price": _price(second_peak),
        "jitter_amplitude": _price(amplitude),
    }
    return _MotifPlan(
        bars=tuple(bars),
        start_offset=anchor_one - 3,
        end_offset=length - 1,
        anchor_offsets=(anchor_one, anchor_two),
        anchor_prices=(_price(first_peak), _price(second_peak)),
        identifiable_offset=anchor_two if scenario == "unconfirmed" else None,
        confirmation_offset=anchor_two + _DETECTOR_PIVOT_SPAN
        if scenario == "unconfirmed"
        else None,
        breakout_offset=None,
        invalidation_offset=None,
        expected_rejection=expected,
        polarity=polarity,
        params=params,
    )


def _insufficient_plan(start_price: float) -> _MotifPlan:
    length = 10
    closes = [start_price * (1.0 - 0.0015 * index) for index in range(length)]
    bars = tuple(_PlannedBar(close=close, up_wick=0.001, down_wick=0.001) for close in closes)
    return _MotifPlan(
        bars=bars,
        start_offset=0,
        end_offset=length - 1,
        anchor_offsets=(),
        anchor_prices=(),
        identifiable_offset=None,
        confirmation_offset=None,
        breakout_offset=None,
        invalidation_offset=None,
        expected_rejection="insufficientFormationBars",
        polarity="ambiguous",
        params={
            "template": "short-monotonic-segment",
            "available_bars": length,
            "required_high_anchors": 2,
        },
    )


def _jitter_amplitude(scenario: ScenarioName, noise: float) -> float:
    if scenario == "noisy":
        return min(0.0045, 0.012 * noise)
    if scenario in ("clean", "unconfirmed", "ambiguous"):
        return min(0.0015, 0.004 * noise)
    return min(0.0025, 0.006 * noise)


def _apply_jitter(
    closes: list[float], protected: set[int], rng: _SplitMix64, amplitude: float
) -> None:
    if amplitude <= 0.0:
        return
    for index in range(len(closes)):
        if index in protected:
            continue
        closes[index] *= 1.0 + (2.0 * rng.unit() - 1.0) * amplitude


def _truth_from_plan(
    case_id: str, scenario: ScenarioName, motif_start: int, plan: _MotifPlan
) -> TruthCase:
    def mapped(offset: int | None) -> int | None:
        return None if offset is None else motif_start + offset

    return TruthCase(
        id=case_id,
        scenario=scenario,
        polarity=plan.polarity,
        start_index=motif_start + plan.start_offset,
        end_index=motif_start + plan.end_offset,
        anchor_indices=tuple(motif_start + offset for offset in plan.anchor_offsets),
        anchor_prices=plan.anchor_prices,
        identifiable_index=mapped(plan.identifiable_offset),
        confirmation_index=mapped(plan.confirmation_offset),
        breakout_index=mapped(plan.breakout_offset),
        invalidation_index=mapped(plan.invalidation_offset),
        expected_rejection=plan.expected_rejection,
    )


def _apply_gaps(
    rows: list[Candle], truth: tuple[TruthCase, ...], seconds: int
) -> tuple[tuple[Candle, ...], tuple[TruthCase, ...], int]:
    protected: set[int] = set()
    for case in truth:
        protected.update(range(case.start_index - 8, case.end_index + 9))

    step = max(29, len(rows) // 12)
    dropped = {
        index for index in range(2, len(rows) - 2) if index not in protected and index % step == 0
    }
    if not dropped:
        for index in range(2, len(rows) - 2):
            if index not in protected:
                dropped.add(index)
                break
    if not dropped:
        return tuple(rows), truth, 0

    mapping: dict[int, int] = {}
    candles: list[Candle] = []
    previous_ts: int | None = None
    for index, candle in enumerate(rows):
        if index in dropped:
            continue
        flags = candle.flags
        if previous_ts is not None and candle.ts != previous_ts + seconds:
            flags |= int(CandleFlag.GAP_BEFORE)
        mapping[index] = len(candles)
        candles.append(replace(candle, flags=flags))
        previous_ts = candle.ts

    def remapped(case: TruthCase) -> TruthCase:
        return replace(
            case,
            start_index=mapping[case.start_index],
            end_index=mapping[case.end_index],
            anchor_indices=tuple(mapping[index] for index in case.anchor_indices),
            identifiable_index=(
                None if case.identifiable_index is None else mapping[case.identifiable_index]
            ),
            confirmation_index=(
                None if case.confirmation_index is None else mapping[case.confirmation_index]
            ),
            breakout_index=(None if case.breakout_index is None else mapping[case.breakout_index]),
            invalidation_index=(
                None if case.invalidation_index is None else mapping[case.invalidation_index]
            ),
        )

    return tuple(candles), tuple(remapped(case) for case in truth), len(dropped)


def _manifest(
    *,
    config: GenerationConfig,
    candles: tuple[Candle, ...],
    truth: tuple[TruthCase, ...],
    records: list[_CaseRecord],
    backgrounds: list[dict[str, object]],
    nominal_bars: int,
    removed: int,
    start_ts: int,
    end_ts: int,
    scenario_plan: tuple[ScenarioName, ...],
) -> dict[str, object]:
    candle_payload = [
        [candle.ts, candle.o, candle.h, candle.l, candle.c, candle.v, candle.flags]
        for candle in candles
    ]
    truth_payload = [asdict(case) for case in truth]
    candle_hash = _hash_document(candle_payload)
    truth_hash = _hash_document(truth_payload)
    config_payload = config.model_dump(mode="json")
    dataset_hash = _hash_document(
        {
            "generator": GENERATOR_VERSION,
            "config": config_payload,
            "candles": candle_hash,
            "truth": truth_hash,
        }
    )

    cases_payload: list[dict[str, object]] = []
    for record, case in zip(records, truth, strict=True):
        payload = asdict(case)
        payload["case_seed"] = record.case_seed
        payload["definition_version"] = TRUTH_DEFINITION_VERSION
        payload["params"] = record.params
        payload["truth_hash"] = _hash_document(asdict(case))
        cases_payload.append(payload)

    scenario_counts = {scenario: scenario_plan.count(scenario) for scenario in _SCENARIOS}
    end_moment = datetime.fromtimestamp(end_ts, tz=UTC)
    return {
        "name": config.name,
        "generator_version": GENERATOR_VERSION,
        "truth_definition_version": TRUTH_DEFINITION_VERSION,
        "prng": {
            "algorithm": "splitmix64",
            "stream_version": "1",
            "normal": "box-muller-cosine",
        },
        "config": config_payload,
        "calendar": {
            "basis": "focused-fixed-bars" if config.mode == "focused" else "six-calendar-months",
            "start_date": config.start,
            "start_ts": start_ts,
            "end_ts": end_ts,
            "end_iso": end_moment.isoformat(),
            "timeframe_seconds": Timeframe(config.timeframe).seconds,
            "day_clamp": config.mode != "focused",
            "session": "24/7, one bar per timeframe interval",
        },
        "bars": len(candles),
        "nominal_bars": nominal_bars,
        "bar_cap": MAX_BARS,
        "gap_bars_removed": removed,
        "gap_policy": (
            "deterministic background-only removal, never inside a truth region or its "
            "8-bar guard; the bar after a gap carries CandleFlag.GAP_BEFORE"
            if config.gaps
            else "no gaps requested"
        ),
        "quiet_guard_bars_each_side": _QUIET_HALF,
        "background_segments": backgrounds,
        "scenario_plan": list(scenario_plan),
        "scenario_counts": scenario_counts,
        "case_count": len(records),
        "cases": cases_payload,
        "candle_hash": candle_hash,
        "truth_hash": truth_hash,
        "dataset_hash": dataset_hash,
        "truth_semantics": {
            "identifiable_index": "second designed high anchor bar",
            "confirmation_index": "close that first proves the second anchor",
            "breakout_index": "designed close crossing for the breakout scenarios",
            "invalidation_index": "designed failed-follow-through close, when present",
            "anchors": "planned high pivots; strict above two neighbours in the motif",
            "note": "construction labels only; they are not calibrated probabilities",
        },
        "notes": [
            "Synthetic data for tests and research. It is not market data.",
            "No detector is imported or consulted; truth is independent of predictions.",
            "Unlabelled background structures are incidental, not labelled negatives.",
            "Planned labels may fail a detector benchmark and must not be repaired.",
            "No confidence score exists because no classifier has been calibrated.",
        ],
    }


def _hash_document(document: object) -> str:
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()
