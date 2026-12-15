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

import json
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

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
    *,
    timeframe: Timeframe,
) -> Series:
    """The one place an indicator spec becomes maths."""
    implementation = registry.implementation_for(spec)
    outputs = implementation.batch(candles, params, timeframe=timeframe)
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
            computed = _compute(spec, params, ref.component, self.candles, timeframe=frame)
        else:
            resampled = self._resampled.get(frame)
            if resampled is None:
                resampled = resample(self.candles, self.base, frame)
                self._resampled[frame] = resampled
            coarse = _compute(spec, params, ref.component, resampled.candles, timeframe=frame)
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

    def evaluate(
        self,
        condition: Condition,
        index: int,
        *,
        evidence: list[dict[str, Any]] | None = None,
        path: str = "",
    ) -> bool | None:
        node = self._node(condition, path) if evidence is not None else None
        if evidence is not None and node is not None:
            evidence.append(node)
        if condition.all is not None:
            unknown = False
            for child, member in enumerate(condition.all):
                outcome = self.evaluate(
                    member, index, evidence=evidence, path=f"{path}.all[{child}]"
                )
                if outcome is False:
                    if evidence is not None:
                        for skipped in range(child + 1, len(condition.all)):
                            self.not_evaluated(
                                condition.all[skipped],
                                path=f"{path}.all[{skipped}]",
                                evidence=evidence,
                                reason="an earlier all member was false",
                            )
                    return self._outcome(node, False)
                if outcome is None:
                    unknown = True
            return self._outcome(node, None if unknown else True)

        if condition.any is not None:
            unknown = False
            for child, member in enumerate(condition.any):
                outcome = self.evaluate(
                    member, index, evidence=evidence, path=f"{path}.any[{child}]"
                )
                if outcome is True:
                    if evidence is not None:
                        for skipped in range(child + 1, len(condition.any)):
                            self.not_evaluated(
                                condition.any[skipped],
                                path=f"{path}.any[{skipped}]",
                                evidence=evidence,
                                reason="an earlier any member was true",
                            )
                    return self._outcome(node, True)
                if outcome is None:
                    unknown = True
            return self._outcome(node, None if unknown else False)

        if condition.not_ is not None:
            outcome = self.evaluate(condition.not_, index, evidence=evidence, path=f"{path}.not")
            return self._outcome(node, None if outcome is None else not outcome)

        return self._outcome(node, self._compare(condition, index, node=node))

    @staticmethod
    def _outcome(node: dict[str, Any] | None, outcome: bool | None) -> bool | None:
        if node is not None:
            node["status"] = "undefined" if outcome is None else ("true" if outcome else "false")
            node["reason"] = (
                (node["reason"] or "an operand is undefined") if outcome is None else None
            )
        return outcome

    @staticmethod
    def _node(condition: Condition, path: str) -> dict[str, Any]:
        group = (
            "all"
            if condition.all is not None
            else "any"
            if condition.any is not None
            else "not"
            if condition.not_ is not None
            else condition.op
        )
        operands = []
        for phase in ("current", "previous"):
            if phase == "previous" and condition.op not in {"crossesAbove", "crossesBelow"}:
                continue
            for role, operand in (
                ("left", condition.left),
                ("right", condition.right),
                ("upper", condition.upper),
            ):
                if operand is not None:
                    operands.append(
                        {
                            "role": role,
                            "phase": phase,
                            "definition": (
                                operand.model_dump(mode="json", by_alias=True, exclude_none=True)
                                if isinstance(operand, (IndicatorRef, PriceRef))
                                else operand
                            ),
                            "value": None,
                            "status": "notEvaluated",
                            "index": None,
                            "source": None,
                        }
                    )
        return {
            "path": path,
            "op": group,
            "lag": condition.lag,
            "status": "notEvaluated",
            "reason": None,
            "operands": operands,
        }

    @classmethod
    def not_evaluated(
        cls,
        condition: Condition,
        *,
        path: str,
        evidence: list[dict[str, Any]],
        reason: str,
    ) -> None:
        """Describe an unvisited branch without reading any of its operands."""
        node = cls._node(condition, path)
        node["reason"] = reason
        evidence.append(node)
        for name, members in (("all", condition.all), ("any", condition.any)):
            for child, member in enumerate(members or []):
                cls.not_evaluated(
                    member, path=f"{path}.{name}[{child}]", evidence=evidence, reason=reason
                )
        if condition.not_ is not None:
            cls.not_evaluated(condition.not_, path=f"{path}.not", evidence=evidence, reason=reason)

    def _source(self, operand: Operand, index: int) -> dict[str, Any] | None:
        if not isinstance(operand, (IndicatorRef, PriceRef)):
            return None
        frame = (operand.tf or self.base) if isinstance(operand, IndicatorRef) else self.base
        position: int | None
        if frame is self.base:
            position, candles = index, self.candles
        else:
            resampled = self._resampled[frame]
            position = resampled.index_closed_at(self.candles[index].ts)
            candles = resampled.candles
        if position is None:
            return None
        ts = candles[position].ts
        return {"tf": frame.value, "index": position, "ts": ts, "known_at_ts": ts + frame.seconds}

    def _read(
        self,
        operand: Operand,
        index: int,
        *,
        node: dict[str, Any] | None,
        role: str,
        phase: str = "current",
    ) -> float | None:
        value = self.value(operand, index)
        if node is not None:
            for item in node["operands"]:
                if item["role"] == role and item["phase"] == phase:
                    item.update(
                        value=value,
                        status="undefined" if value is None else "defined",
                        index=index,
                        source=self._source(operand, index),
                    )
                    break
        return value

    def _compare(
        self, condition: Condition, index: int, *, node: dict[str, Any] | None = None
    ) -> bool | None:
        if condition.left is None or condition.op is None:
            raise ValueError("a comparison needs a left operand and an operator")

        position = index - condition.lag
        if position < 0:
            if node is not None:
                node["reason"] = "lag precedes the first supplied candle"
            return None

        left = self._read(condition.left, position, node=node, role="left")
        if left is None:
            return None

        if condition.op == "between":
            if condition.right is None or condition.upper is None:
                raise ValueError("between needs both a lower and an upper bound")
            lower = self._read(condition.right, position, node=node, role="right")
            upper = self._read(condition.upper, position, node=node, role="upper")
            if lower is None or upper is None:
                return None
            return lower <= left <= upper

        if condition.right is None:
            raise ValueError(f"{condition.op} needs a right operand")
        right = self._read(condition.right, position, node=node, role="right")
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
        return self._cross(condition, position, left, right, node=node)

    def _cross(
        self,
        condition: Condition,
        position: int,
        left: float,
        right: float,
        *,
        node: dict[str, Any] | None = None,
    ) -> bool | None:
        if condition.left is None:
            raise ValueError("a cross needs a left operand")
        if position == 0:
            if node is not None:
                node["reason"] = "a cross needs a previous supplied candle"
            return None
        previous_left = self._read(
            condition.left, position - 1, node=node, role="left", phase="previous"
        )
        if condition.right is None:
            return None
        previous_right = self._read(
            condition.right, position - 1, node=node, role="right", phase="previous"
        )
        if previous_left is None or previous_right is None:
            return None
        if condition.op == "crossesAbove":
            return previous_left <= previous_right and left > right
        if condition.op == "crossesBelow":
            return previous_left >= previous_right and left < right
        raise ValueError(f"unknown operator {condition.op!r}")

    def indicator_sample(self, ref: IndicatorRef, index: int) -> dict[str, Any]:
        """Publish the same completed-bucket value used by rule evaluation."""
        value = self.series(ref)[index]
        spec = registry.get(ref.ind)
        definition = {
            "name": spec.name,
            "tf": (ref.tf or self.base).value,
            "parameters": registry.resolve_params(spec, _supplied(ref)),
            "component": _output_name(spec, ref.component),
        }
        key = json.dumps(
            {**definition, "version": spec.version}, sort_keys=True, separators=(",", ":")
        )
        source = self._source(ref, index)
        return {
            "key": key,
            **definition,
            "value": value,
            "known_at_ts": (
                source["known_at_ts"]
                if source is not None
                else self.candles[index].ts + self.base.seconds
            ),
        }


@dataclass(frozen=True, slots=True)
class CompiledStrategy:
    """A strategy bound to one bar series, ready for the engine loop."""

    strategy: Strategy
    base_timeframe: Timeframe
    bars: tuple[Candle, ...]
    evaluator: Evaluator
    warmup_bars: int
    series_count: int

    def entry_at(self, index: int, *, evidence: list[dict[str, Any]] | None = None) -> bool | None:
        return self.evaluator.evaluate(self.strategy.entry, index, evidence=evidence, path="entry")

    def short_entry_at(
        self, index: int, *, evidence: list[dict[str, Any]] | None = None
    ) -> bool | None:
        if self.strategy.short_entry is None:
            return None
        return self.evaluator.evaluate(
            self.strategy.short_entry, index, evidence=evidence, path="shortEntry"
        )

    def exit_at(self, index: int, *, evidence: list[dict[str, Any]] | None = None) -> bool | None:
        if self.strategy.exit is None:
            return None
        return self.evaluator.evaluate(self.strategy.exit, index, evidence=evidence, path="exit")

    def replay_indicators(self, index: int) -> list[dict[str, Any]]:
        """Configured requests, deduplicated without evaluating a condition tree."""
        references: list[IndicatorRef] = []

        def visit(condition: Condition | None) -> None:
            if condition is None:
                return
            for operand in (condition.left, condition.right, condition.upper):
                if isinstance(operand, IndicatorRef):
                    references.append(operand)
            for member in (condition.all or ()) + (condition.any or ()):
                visit(member)
            visit(condition.not_)

        for root in (self.strategy.entry, self.strategy.short_entry, self.strategy.exit):
            visit(root)
        stops = self.strategy.stops
        for stop in (stops.stop_loss, stops.take_profit, stops.trailing):
            if isinstance(stop, AtrStop):
                references.append(IndicatorRef(ind="atr", tf=stop.tf, period=stop.period))
        samples = [self.evaluator.indicator_sample(ref, index) for ref in references]
        return list({sample["key"]: sample for sample in samples}.values())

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
