"""Bounded reversal morphology over already-confirmed production pivots.

No labels, seed, probability, synthetic construction metadata or final-chart
fitting enters this detector. Doubles have a scalar, single-pivot neckline, not
a fabricated two-point line. H&S necklines join real opposing pivots.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from itertools import pairwise
from typing import TYPE_CHECKING, Literal

from strategy_lab.ingest.models import Candle
from strategy_lab.price_action.detector import _validate
from strategy_lab.price_action.models import Pivot

if TYPE_CHECKING:
    from strategy_lab.price_action.formations import (
        FormationBoundary,
        FormationConfig,
        FormationEvent,
        FormationState,
    )

REVERSAL_VERSION = "candle-reversals/1.0.0"


@dataclass(slots=True)
class _Atr:
    period: int
    count: int = 0
    total: float = 0.0
    close: float | None = None
    value: float | None = None

    def update(self, candle: Candle) -> float | None:
        spread = candle.h - candle.l
        if self.close is not None:
            spread = max(spread, abs(candle.h - self.close), abs(candle.l - self.close))
        self.close = candle.c
        self.count += 1
        if self.count <= self.period:
            self.total += spread
            if self.count == self.period:
                self.value = self.total / self.period
        elif self.value is not None:
            self.value = (self.value * (self.period - 1) + spread) / self.period
        return self.value


@dataclass(frozen=True, slots=True)
class _Reversal:
    pattern_id: str
    kind: str
    pivots: tuple[Pivot, ...]
    atr: float
    confirmed_at_ts: int
    direction: int
    extreme: float
    residual: float
    reaction: float
    prominence: float | None
    balance: float
    neckline: tuple[Pivot, ...]

    def neck_at(self, index: int) -> float:
        first = self.neckline[0]
        if len(self.neckline) == 1:
            return first.price
        second = self.neckline[1]
        slope = (second.price - first.price) / (second.index - first.index)
        return first.price + slope * (index - first.index)


def _reached_pivots(
    candles: Sequence[Candle],
    timeframe_seconds: int,
    pivots: Sequence[Pivot],
    config: FormationConfig,
) -> dict[int, list[Pivot]]:
    result: dict[int, list[Pivot]] = {}
    previous = (-1, "")
    for pivot in pivots:
        if pivot.confirmed_index >= len(candles):
            continue
        if (
            pivot.kind not in {"high", "low"}
            or isinstance(pivot.index, bool)
            or not isinstance(pivot.index, int)
            or isinstance(pivot.confirmed_index, bool)
            or not isinstance(pivot.confirmed_index, int)
            or pivot.index < config.pivot_span
            or pivot.confirmed_index != pivot.index + config.pivot_span
            or pivot.timestamp != candles[pivot.index].ts
            or pivot.known_at_ts != candles[pivot.confirmed_index].ts + timeframe_seconds
            or not math.isfinite(pivot.price)
            or pivot.price <= 0
            or pivot.price
            != (candles[pivot.index].h if pivot.kind == "high" else candles[pivot.index].l)
        ):
            raise ValueError("reversal pivots must match reached production candle anchors")
        key = (pivot.confirmed_index, pivot.kind)
        if key <= previous:
            raise ValueError("reversal pivots must be unique and in production confirmation order")
        previous = key
        result.setdefault(pivot.confirmed_index, []).append(pivot)
    return result


def _make_candidate(
    points: tuple[Pivot, ...],
    candles: Sequence[Candle],
    index: int,
    scale: float,
    timeframe_seconds: int,
    config: FormationConfig,
    fingerprint: str,
) -> _Reversal | None:
    if any(a.kind == b.kind for a, b in pairwise(points)):
        return None
    separation = max(config.min_touch_separation_bars, config.pivot_span + 1)
    if any(b.index - a.index < separation for a, b in pairwise(points)):
        return None
    duration = points[-1].index - points[0].index
    if duration < config.min_duration_bars or index - points[0].index >= config.max_age_bars:
        return None
    top = points[0].kind == "high"
    sign = 1 if top else -1
    extremes = points[::2]
    neck = points[1::2]
    residual = abs(extremes[0].price - extremes[-1].price) / scale
    if residual > min(config.touch_tolerance_atr, config.fit_tolerance_atr):
        return None
    reaction = min(abs(a.price - b.price) / scale for a, b in pairwise(points))
    if reaction < max(config.min_reaction_atr, config.min_width_atr):
        return None
    if any(sign * (extreme.price - trough.price) <= 0 for extreme in extremes for trough in neck):
        return None
    prominence: float | None = None
    if len(points) == 5:
        prominence = min(
            sign * (extremes[1].price - shoulder.price) / scale
            for shoulder in (extremes[0], extremes[2])
        )
        if prominence < config.min_reaction_atr:
            return None
        left = points[2].index - points[0].index
        right = points[4].index - points[2].index
        kind = "head_and_shoulders" if top else "inverse_head_and_shoulders"
    else:
        left = points[1].index - points[0].index
        right = points[2].index - points[1].index
        kind = "double_top" if top else "double_bottom"
    balance = min(left, right) / max(left, right)
    if balance < config.min_overlap_fraction:
        return None
    identity = json.dumps(
        [fingerprint, kind, [asdict(pivot) for pivot in points]],
        sort_keys=True,
        separators=(",", ":"),
    )
    candidate = _Reversal(
        hashlib.sha256(identity.encode()).hexdigest(),
        kind,
        points,
        scale,
        candles[index].ts + timeframe_seconds,
        -sign,
        max(pivot.price for pivot in extremes) if top else min(pivot.price for pivot in extremes),
        residual,
        reaction,
        prominence,
        balance,
        neck,
    )
    # Evidence known only now cannot authorise a crossing that already happened.
    buffer = config.breakout_buffer_atr * scale
    tolerance = config.containment_tolerance_atr * scale
    for bar_index in range(points[0].index, index + 1):
        candle = candles[bar_index]
        wick = candle.h if top else candle.l
        if sign * (wick - candidate.extreme) > tolerance:
            return None
        neckline = candidate.neck_at(bar_index)
        if neckline <= 0:
            return None
        if bar_index >= neck[0].index:
            if candidate.direction * (candle.c - neckline) > buffer:
                return None
            neck_wick = candle.l if top else candle.h
            if candidate.direction * (neck_wick - neckline) > tolerance:
                return None
    return candidate


def _terminal(
    candidate: _Reversal,
    candles: Sequence[Candle],
    index: int,
    config: FormationConfig,
) -> tuple[FormationState, str] | None:
    if index - candidate.pivots[0].index >= config.max_age_bars:
        return "expired", "maximumAge"
    price = candidate.neck_at(index)
    if price <= 0:
        return "invalidated", "nonPositiveNeckline"
    buffer = candidate.atr * config.breakout_buffer_atr
    candle = candles[index]
    if -candidate.direction * (candle.c - candidate.extreme) > buffer:
        return "invalidated", "closeExceededStructureExtreme"
    if candidate.direction * (candle.c - price) > buffer:
        previous = candles[index - 1].c - candidate.neck_at(index - 1)
        if candidate.direction * previous <= buffer:
            return "breakout", "closeCrossedNeckline"
        return "invalidated", "necklineAlreadyBroken"
    return None


def _snapshot(
    candidate: _Reversal,
    candles: Sequence[Candle],
    index: int,
    timeframe_seconds: int,
    state: FormationState,
    reason: str,
    config: FormationConfig,
) -> FormationEvent:
    fit = max(0.0, 1 - candidate.residual / config.fit_tolerance_atr)
    depth = min(1.0, candidate.reaction / (2 * config.min_reaction_atr))
    score = round(100 * (0.5 * fit + 0.3 * depth + 0.2 * candidate.balance), 2)
    quality: Literal["low", "medium", "high"] = (
        "high" if score >= 85 else "medium" if score >= 65 else "low"
    )
    boundaries: list[FormationBoundary]
    if len(candidate.neckline) == 2:
        boundaries = [
            {
                "role": "neckline",
                "first": asdict(candidate.neckline[0]),
                "second": asdict(candidate.neckline[1]),
            }
        ]
    else:
        boundaries = [
            {
                "role": "resistance" if candidate.direction == -1 else "support",
                "first": asdict(candidate.pivots[0]),
                "second": asdict(candidate.pivots[-1]),
            }
        ]
    return {
        "id": f"{candidate.pattern_id}:{state}",
        "pattern_id": candidate.pattern_id,
        "kind": candidate.kind,
        "family": "reversals",
        "state": state,
        "candle_index": index,
        "candle_ts": candles[index].ts,
        "known_at_ts": candles[index].ts + timeframe_seconds,
        "confirmed_at_ts": candidate.confirmed_at_ts,
        "reason": reason,
        "quality": quality,
        "score": score,
        "boundaries": boundaries,
        "evidence": {
            "reversal_version": REVERSAL_VERSION,
            "config": config.model_dump(mode="json"),
            "atr_at_confirmation": candidate.atr,
            "tolerance_price": candidate.atr * config.touch_tolerance_atr,
            "start_index": candidate.pivots[0].index,
            "duration_bars": candidate.pivots[-1].index - candidate.pivots[0].index,
            "defining_pivots": [asdict(pivot) for pivot in candidate.pivots],
            "structural_extremes": [asdict(pivot) for pivot in candidate.pivots[::2]],
            "neckline_pivots": [asdict(pivot) for pivot in candidate.neckline],
            "neckline_mode": "singlePivotLevel" if len(candidate.neckline) == 1 else "twoPivotLine",
            "trigger_price": candidate.neck_at(index),
            "breakout_buffer_price": config.breakout_buffer_atr * candidate.atr,
            "structure_extreme_price": candidate.extreme,
            "shoulder_residual_atr": candidate.residual,
            "head_prominence_atr": candidate.prominence,
            "minimum_reaction_atr": candidate.reaction,
            "temporal_balance": candidate.balance,
            "direction": "up" if candidate.direction == 1 else "down",
            "close": candles[index].c,
            "prior_trend_required": False,
        },
    }


def detect_reversals(
    candles: Sequence[Candle],
    timeframe_seconds: int,
    pivots: Sequence[Pivot],
    config: FormationConfig,
) -> list[FormationEvent]:
    return walk_reversals(candles, timeframe_seconds, pivots, config, None)


def walk_reversals(
    candles: Sequence[Candle],
    timeframe_seconds: int,
    pivots: Sequence[Pivot],
    config: FormationConfig,
    rejections: list[tuple[int, str, int]] | None,
) -> list[FormationEvent]:
    """Recognise doubles and H&S, confirming only on the final pivot's known close.

    Pivots must come from the production strict detector with config.pivot_span.
    Future/unreached pivots are never consumed, even if supplied by a batch caller.
    Configuration is the lead detector's validated FormationConfig, not a label.
    """
    _validate(candles, timeframe_seconds)
    reached = _reached_pivots(candles, timeframe_seconds, pivots, config)
    fingerprint = hashlib.sha256(
        json.dumps(
            [REVERSAL_VERSION, timeframe_seconds, config.model_dump(mode="json")],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    events: list[FormationEvent] = []
    history: list[Pivot] = []
    active: dict[str, _Reversal] = {}
    atr = _Atr(config.atr_period)
    segment_start = 0
    for index, candle in enumerate(candles):
        if index and candle.ts != candles[index - 1].ts + timeframe_seconds:
            for candidate in active.values():
                events.append(
                    _snapshot(
                        candidate, candles, index, timeframe_seconds, "expired", "dataGap", config
                    )
                )
            active.clear()
            history.clear()
            atr = _Atr(config.atr_period)
            segment_start = index
        scale = atr.update(candle)
        for kind, candidate in list(active.items()):
            terminal = _terminal(candidate, candles, index, config)
            if terminal is not None:
                events.append(
                    _snapshot(candidate, candles, index, timeframe_seconds, *terminal, config)
                )
                del active[kind]
        new = reached.get(index, [])
        if not new:
            continue
        if len(new) != 1:
            history.clear()
            continue
        if new[0].index - config.pivot_span < segment_start:
            continue
        history.append(new[0])
        history = [pivot for pivot in history if index - pivot.index < config.max_age_bars]
        history = history[-min(2 * config.history_pivots_per_side, 48) :]
        if scale is None or not math.isfinite(scale) or scale <= 0:
            continue
        for count in (3, 5):
            if len(history) < count or len(active) >= config.max_active_candidates:
                continue
            discovered = _make_candidate(
                tuple(history[-count:]),
                candles,
                index,
                scale,
                timeframe_seconds,
                config,
                fingerprint,
            )
            if discovered is None or discovered.kind in active:
                if rejections is not None:
                    reason = (
                        "reversal geometry" if discovered is None else "duplicate or active kind"
                    )
                    rejections.append((index, reason, 1))
                continue
            active[discovered.kind] = discovered
            events.append(
                _snapshot(
                    discovered,
                    candles,
                    index,
                    timeframe_seconds,
                    "confirmed",
                    "definingPivotsConfirmed",
                    config,
                )
            )
    return events
