"""Compiling a validated strategy into per-bar series and predicates.

The compiler is where the no-lookahead rule becomes real. Each indicator is
computed once on the timeframe it names, and a coarser indicator is mapped onto a
base bar only through `ResampledSeries.index_closed_at`, which refuses a bucket
whose last base bar has not closed.

Conditions evaluate to three values, not two: `True`, `False`, or `None` while an
operand is still undefined. A `not` over `None` is `None`, never `True`, so a warm-up
period can never fire a signal by negation.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from strategy_lab.ingest.models import Candle
from strategy_lab.resample import ResampledSeries, resample
from strategy_lab.strategy import registry
from strategy_lab.strategy.indicators import Series
from strategy_lab.strategy.schema import (
    AtrStop,
    Condition,
    IndicatorRef,
    Operand,
    PriceRef,
    Strategy,
)
from strategy_lab.timeframes import Timeframe

__all__ = ["CompiledStrategy", "compile_strategy"]

PRICE_ATTRIBUTES: dict[str, str] = {
    "open": "o",
    "high": "h",
    "low": "l",
    "close": "c",
    "volume": "v",
}


def _supplied(ref: IndicatorRef) -> dict[str, int | float]:
    return {name: value for name, value in ref.param_map().items() if value is not None}


def _output_name(spec: registry.IndicatorSpec, component: str | None) -> str:
    components = spec.component_outputs
    if not components:
        return spec.outputs[0]
    if component is None or component not in components:
        raise ValueError(f"{spec.name} needs one of: {', '.join(sorted(components))}")
    return component


def _compute(
    spec: registry.IndicatorSpec,
    params: dict[str, registry.ParamValue],
    component: str | None,
    candles: Sequence[Candle],
) -> Series:
    """The one place an indicator spec becomes maths."""
    implementation = registry.implementation_for(spec)
    outputs = implementation.batch(candles, params)
    return outputs[_output_name(spec, component)]


class Evaluator:
    """Computes indicator series on demand and evaluates condition trees."""

    def __init__(self, base: Timeframe, candles: Sequence[Candle]) -> None:
        self.base = base
        self.candles = tuple(candles)
        self._resampled: dict[Timeframe, ResampledSeries] = {}
        self._series: dict[tuple[object, ...], Series] = {}
        self._prices: dict[str, list[float]] = {}

    @property
    def series_count(self) -> int:
        return len(self._series)

    def price(self, field: str) -> list[float]:
        cached = self._prices.get(field)
        if cached is not None:
            return cached
        attribute = PRICE_ATTRIBUTES[field]
        values = [float(getattr(candle, attribute)) for candle in self.candles]
        self._prices[field] = values
        return values

    def series(self, ref: IndicatorRef) -> Series:
        spec = registry.get(ref.ind)
        params = registry.resolve_params(spec, _supplied(ref))
        frame = ref.tf or self.base
        key = (
            spec.name,
            spec.version,
            frame.value,
            ref.component,
            tuple(sorted(params.items())),
        )
        cached = self._series.get(key)
        if cached is not None:
            return cached

        if frame is self.base:
            computed = _compute(spec, params, ref.component, self.candles)
        else:
            resampled = self._resampled.get(frame)
            if resampled is None:
                resampled = resample(self.candles, self.base, frame)
                self._resampled[frame] = resampled
            coarse = _compute(spec, params, ref.component, resampled.candles)
            computed = [None] * len(self.candles)
            for index, candle in enumerate(self.candles):
                position = resampled.index_closed_at(candle.ts)
                if position is not None:
                    computed[index] = coarse[position]

        self._series[key] = computed
        return computed

    def value(self, operand: Operand, index: int) -> float | None:
        if isinstance(operand, IndicatorRef):
            return self.series(operand)[index]
        if isinstance(operand, PriceRef):
            return self.price(operand.price)[index]
        return float(operand)

    def evaluate(self, condition: Condition, index: int) -> bool | None:
        if condition.all is not None:
            unknown = False
            for member in condition.all:
                outcome = self.evaluate(member, index)
                if outcome is False:
                    return False
                if outcome is None:
                    unknown = True
            return None if unknown else True

        if condition.any is not None:
            unknown = False
            for member in condition.any:
                outcome = self.evaluate(member, index)
                if outcome is True:
                    return True
                if outcome is None:
                    unknown = True
            return None if unknown else False

        if condition.not_ is not None:
            outcome = self.evaluate(condition.not_, index)
            return None if outcome is None else not outcome

        return self._compare(condition, index)

    def _compare(self, condition: Condition, index: int) -> bool | None:
        if condition.left is None or condition.op is None:
            raise ValueError("a comparison needs a left operand and an operator")

        position = index - condition.lag
        if position < 0:
            return None

        left = self.value(condition.left, position)
        if left is None:
            return None

        if condition.op == "between":
            if condition.right is None or condition.upper is None:
                raise ValueError("between needs both a lower and an upper bound")
            lower = self.value(condition.right, position)
            upper = self.value(condition.upper, position)
            if lower is None or upper is None:
                return None
            return lower <= left <= upper

        if condition.right is None:
            raise ValueError(f"{condition.op} needs a right operand")
        right = self.value(condition.right, position)
        if right is None:
            return None

        if condition.op == ">":
            return left > right
        if condition.op == "<":
            return left < right
        if condition.op == ">=":
            return left >= right
        if condition.op == "<=":
            return left <= right
        return self._cross(condition, position, left, right)

    def _cross(self, condition: Condition, position: int, left: float, right: float) -> bool | None:
        if condition.left is None:
            raise ValueError("a cross needs a left operand")
        if position == 0:
            return None
        previous_left = self.value(condition.left, position - 1)
        if condition.right is None:
            return None
        previous_right = self.value(condition.right, position - 1)
        if previous_left is None or previous_right is None:
            return None
        if condition.op == "crossesAbove":
            return previous_left <= previous_right and left > right
        if condition.op == "crossesBelow":
            return previous_left >= previous_right and left < right
        raise ValueError(f"unknown operator {condition.op!r}")


@dataclass(frozen=True, slots=True)
class CompiledStrategy:
    """A strategy bound to one bar series, ready for the engine loop."""

    strategy: Strategy
    base_timeframe: Timeframe
    bars: tuple[Candle, ...]
    evaluator: Evaluator
    warmup_bars: int
    series_count: int

    def entry_at(self, index: int) -> bool | None:
        return self.evaluator.evaluate(self.strategy.entry, index)

    def short_entry_at(self, index: int) -> bool | None:
        if self.strategy.short_entry is None:
            return None
        return self.evaluator.evaluate(self.strategy.short_entry, index)

    def exit_at(self, index: int) -> bool | None:
        if self.strategy.exit is None:
            return None
        return self.evaluator.evaluate(self.strategy.exit, index)

    def indicator_series(self, ref: IndicatorRef) -> Series:
        return self.evaluator.series(ref)

    def atr_series(self, stop: AtrStop | None) -> Series | None:
        if stop is None:
            return None
        return self.evaluator.series(IndicatorRef(ind="atr", tf=stop.tf, period=stop.period))


def compile_strategy(strategy: Strategy, candles: Sequence[Candle]) -> CompiledStrategy:
    """Bind a strategy to base bars, refusing bars the engine cannot trust."""
    bars = tuple(candles)
    base = strategy.base_timeframe
    for previous, current in pairwise(bars):
        if current.ts <= previous.ts:
            raise ValueError(
                f"bars must be strictly increasing in time: {current.ts} follows {previous.ts}"
            )
    for candle in bars:
        if candle.ts % base.seconds != 0:
            raise ValueError(f"bar at {candle.ts} is not aligned to {base.value} boundaries")

    evaluator = Evaluator(base, bars)
    warmup = len(bars)
    for index in range(len(bars)):
        if evaluator.evaluate(strategy.entry, index) is not None:
            warmup = index
            break
        if (
            strategy.short_entry is not None
            and evaluator.evaluate(strategy.short_entry, index) is not None
        ):
            warmup = index
            break
        if strategy.exit is not None and evaluator.evaluate(strategy.exit, index) is not None:
            warmup = index
            break

    return CompiledStrategy(
        strategy=strategy,
        base_timeframe=base,
        bars=bars,
        evaluator=evaluator,
        warmup_bars=warmup,
        series_count=evaluator.series_count,
    )
