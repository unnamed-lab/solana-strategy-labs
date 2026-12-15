"""Independent causal candle geometry. Scores describe fit, never probability.

The production detector supplies strict, delayed pivots once. Frozen two-anchor
lines are tested against the intervening candles, not a final-chart zigzag.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from itertools import pairwise
from typing import Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field, model_validator

from strategy_lab.ingest.models import Candle
from strategy_lab.price_action.detector import detect_trendline_breakouts
from strategy_lab.price_action.models import Boundary, DetectorConfig, Pivot
from strategy_lab.price_action.reversals import walk_reversals

FORMATION_VERSION = "candle-formations/1.1.0"
FormationState = Literal["forming", "confirmed", "breakout", "retest", "invalidated", "expired"]
BoundaryRole = Literal["support", "resistance", "neckline"]


class FormationConfig(BaseModel):
    """Visible, bounded engineering hypotheses, not textbook constants."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False, strict=True)

    pivot_span: int = Field(default=2, ge=1, le=20)
    atr_period: int = Field(default=14, ge=2, le=100)
    min_duration_bars: int = Field(default=8, ge=4, le=200)
    max_age_bars: int = Field(default=160, ge=12, le=500)
    min_touch_separation_bars: int = Field(default=3, ge=2, le=50)
    confirmation_touches: int = Field(default=3, ge=3, le=6)
    history_pivots_per_side: int = Field(default=12, ge=6, le=24)
    anchor_trials: int = Field(default=5, ge=1, le=5)
    lines_per_side: int = Field(default=3, ge=1, le=3)
    max_active_candidates: int = Field(default=9, ge=1, le=9)
    touch_tolerance_atr: float = Field(default=0.2, gt=0, le=1)
    fit_tolerance_atr: float = Field(default=0.25, gt=0, le=1)
    containment_tolerance_atr: float = Field(default=0.25, gt=0, le=1)
    breakout_buffer_atr: float = Field(default=0.15, gt=0, le=1)
    min_reaction_atr: float = Field(default=0.5, gt=0, le=5)
    min_width_atr: float = Field(default=0.75, gt=0, le=10)
    flat_slope_atr_per_bar: float = Field(default=0.01, gt=0, le=0.1)
    directional_slope_atr_per_bar: float = Field(default=0.02, gt=0, le=0.5)
    parallel_slope_atr_per_bar: float = Field(default=0.01, gt=0, le=0.1)
    min_overlap_fraction: float = Field(default=0.5, ge=0.25, le=1)
    min_contraction_fraction: float = Field(default=0.1, gt=0, le=0.5)
    max_contraction_fraction: float = Field(default=0.8, gt=0, lt=1)
    channel_width_change_fraction: float = Field(default=0.15, gt=0, le=0.3)

    @model_validator(mode="after")
    def require_consistent_limits(self) -> FormationConfig:
        if self.max_age_bars <= max(self.min_duration_bars, 2 * self.pivot_span + 1):
            raise ValueError("maximum age must exceed duration and pivot confirmation window")
        if self.flat_slope_atr_per_bar >= self.directional_slope_atr_per_bar:
            raise ValueError("directional slope must exceed flat slope")
        if self.min_contraction_fraction >= self.max_contraction_fraction:
            raise ValueError("contraction limits must be increasing")
        if self.touch_tolerance_atr > self.fit_tolerance_atr:
            raise ValueError("touch tolerance must not exceed fit tolerance")
        return self


class FormationBoundary(TypedDict):
    role: BoundaryRole
    first: dict[str, object]
    second: dict[str, object]


class FormationEvent(TypedDict):
    id: str
    pattern_id: str
    kind: str
    family: str
    state: FormationState
    candle_index: int
    candle_ts: int
    known_at_ts: int
    confirmed_at_ts: int | None
    reason: str
    quality: Literal["low", "medium", "high"]
    score: float
    evidence: dict[str, object]
    boundaries: list[FormationBoundary]


class FormationResult(TypedDict):
    version: str
    config: dict[str, object]
    events: list[FormationEvent]
    processed: int
    pivots: list[dict[str, int | float | str]]
    rejections: list[list[int | str]]


@dataclass(frozen=True, slots=True)
class _Line:
    role: BoundaryRole
    boundary: Boundary
    touches: tuple[Pivot, ...]
    residual_atr: float

    @property
    def slope(self) -> float:
        first, second = self.boundary.first, self.boundary.second
        return (second.price - first.price) / (second.index - first.index)

    def at(self, index: int) -> float:
        first = self.boundary.first
        return first.price + self.slope * (index - first.index)


@dataclass(slots=True)
class _Candidate:
    pattern_id: str
    kind: str
    lines: tuple[_Line, ...]
    atr: float
    start: int
    created: int
    contraction: float
    overlap: float
    state: FormationState = "forming"
    confirmed_at_ts: int | None = None
    touches: list[list[Pivot]] = field(default_factory=list)


@dataclass(slots=True)
class _Atr:
    period: int
    count: int = 0
    total: float = 0.0
    previous_close: float | None = None
    value: float | None = None

    def update(self, bar: Candle) -> float | None:
        true_range = bar.h - bar.l
        if self.previous_close is not None:
            true_range = max(true_range, abs(bar.h - self.previous_close))
            true_range = max(true_range, abs(bar.l - self.previous_close))
        self.previous_close = bar.c
        self.count += 1
        if self.count <= self.period:
            self.total += true_range
            if self.count == self.period:
                self.value = self.total / self.period
        elif self.value is not None:
            self.value = (self.value * (self.period - 1) + true_range) / self.period
        return self.value


def _independent(
    previous: Pivot,
    current: Pivot,
    line: _Line,
    pivots: Sequence[Pivot],
    scale: float,
    settings: FormationConfig,
) -> bool:
    separation = max(settings.min_touch_separation_bars, settings.pivot_span + 1)
    if current.index - previous.index < separation:
        return False
    return any(
        pivot.kind != current.kind
        and previous.index < pivot.index < current.index
        and abs(pivot.price - line.at(pivot.index)) >= scale * settings.min_reaction_atr
        for pivot in pivots
    )


def _contained(
    lines: tuple[_Line, ...],
    bars: Sequence[Candle],
    start: int,
    end: int,
    scale: float,
    settings: FormationConfig,
) -> bool:
    tolerance = settings.containment_tolerance_atr * scale
    return all(
        line.at(index) > 0
        and (
            bars[index].h <= line.at(index) + tolerance
            if line.role == "resistance"
            else bars[index].l >= line.at(index) - tolerance
        )
        for line in lines
        for index in range(start, end + 1)
    )


def _lines(
    role: BoundaryRole,
    pivots: Sequence[Pivot],
    bars: Sequence[Candle],
    index: int,
    scale: float,
    settings: FormationConfig,
    rejected: Counter[str],
) -> list[_Line]:
    kind = "high" if role == "resistance" else "low"
    side = [pivot for pivot in pivots if pivot.kind == kind]
    result: list[_Line] = []
    # Only trailing suffixes, never a combinatorial best-looking subset.
    for count in range(2, min(len(side), settings.anchor_trials + 1) + 1):
        touches = tuple(side[-count:])
        first, second = touches[0], touches[-1]
        if index - first.index >= settings.max_age_bars:
            continue
        line = _Line(role, Boundary(first, second), touches, 0.0)
        residual = max(abs(pivot.price - line.at(pivot.index)) / scale for pivot in touches)
        if residual > settings.fit_tolerance_atr:
            rejected["anchor fit"] += 1
            continue
        if any(
            abs(pivot.price - line.at(pivot.index)) > scale * settings.touch_tolerance_atr
            for pivot in touches
        ):
            rejected["touch tolerance"] += 1
            continue
        if not all(_independent(a, b, line, pivots, scale, settings) for a, b in pairwise(touches)):
            rejected["swing separation or reaction"] += 1
            continue
        if not _contained((line,), bars, first.index, index, scale, settings):
            rejected["boundary violation"] += 1
            continue
        result.append(_Line(role, line.boundary, touches, residual))
    return sorted(
        result, key=lambda item: (-len(item.touches), item.residual_atr, item.boundary.first.index)
    )[: settings.lines_per_side]


def _classify(
    upper: _Line,
    lower: _Line,
    index: int,
    scale: float,
    settings: FormationConfig,
) -> tuple[str, float, float] | None:
    u0, u1 = upper.boundary.first.index, upper.boundary.second.index
    l0, l1 = lower.boundary.first.index, lower.boundary.second.index
    overlap_bars = min(u1, l1) - max(u0, l0)
    overlap = overlap_bars / min(u1 - u0, l1 - l0)
    start = min(u0, l0)
    if overlap < settings.min_overlap_fraction or min(u1, l1) - start < settings.min_duration_bars:
        return None
    start_width = upper.at(start) - lower.at(start)
    end_width = upper.at(index) - lower.at(index)
    if min(start_width, end_width) < scale * settings.min_width_atr:
        return None
    contraction = (start_width - end_width) / start_width
    up, down = upper.slope / scale, lower.slope / scale
    flat, moving = settings.flat_slope_atr_per_bar, settings.directional_slope_atr_per_bar
    parallel = settings.parallel_slope_atr_per_bar
    converges = (
        settings.min_contraction_fraction <= contraction <= settings.max_contraction_fraction
    )
    if converges:
        if up < -moving and down > moving:
            return "symmetrical_triangle", contraction, overlap
        if abs(up) <= flat and down > moving:
            return "ascending_triangle", contraction, overlap
        if up < -moving and abs(down) <= flat:
            return "descending_triangle", contraction, overlap
        if up > moving and down > up + parallel:
            return "rising_wedge", contraction, overlap
        if down < -moving and up < down - parallel:
            return "falling_wedge", contraction, overlap
    if abs(up - down) <= parallel and abs(contraction) <= settings.channel_width_change_fraction:
        if min(up, down) > moving:
            return "ascending_channel", contraction, overlap
        if max(up, down) < -moving:
            return "descending_channel", contraction, overlap
    return None


def _flag(
    kind: str, bars: Sequence[Candle], start: int, index: int, scale: float, seconds: int
) -> str | None:
    """An eight-close impulse ending at the first counter-channel swing."""
    if not kind.endswith("_channel") or start < 8 or index - start > 40:
        return None
    pole = bars[start - 8 : start + 1]
    if pole[-1].ts - pole[0].ts != 8 * seconds:
        return None
    sign = 1 if kind == "descending_channel" else -1
    impulse = sign * (pole[-1].c - pole[0].c)
    travel = sum(abs(b.c - a.c) for a, b in pairwise(pole))
    if impulse < max(4 * scale, 0.75 * travel):
        return None
    retracement = max(sign * (pole[-1].c - bar.c) for bar in bars[start : index + 1])
    if retracement > impulse * 0.5:
        return None
    return "bull_flag" if sign == 1 else "bear_flag"


def _new_candidates(
    pivots: Sequence[Pivot],
    bars: Sequence[Candle],
    index: int,
    scale: float,
    settings: FormationConfig,
    fingerprint: str,
    seconds: int,
    rejected: Counter[str],
) -> list[_Candidate]:
    upper = _lines("resistance", pivots, bars, index, scale, settings, rejected)
    lower = _lines("support", pivots, bars, index, scale, settings, rejected)
    shapes: list[tuple[str, tuple[_Line, ...], float, float]] = []
    for high in upper:
        for low in lower:
            classified = _classify(high, low, index, scale, settings)
            if classified is not None:
                kind, contraction, overlap = classified
                start = min(high.boundary.first.index, low.boundary.first.index)
                flag = _flag(kind, bars, start, index, scale, seconds)
                if flag:
                    shapes.append((flag, (high, low), contraction, overlap))
                shapes.append((kind, (high, low), contraction, overlap))
            else:
                rejected["paired geometry or overlap"] += 1
    for line in (*upper, *lower):
        if (
            abs(line.slope / scale) <= settings.flat_slope_atr_per_bar
            and line.boundary.second.index - line.boundary.first.index >= settings.min_duration_bars
        ):
            shapes.append((f"horizontal_{line.role}", (line,), 0.0, 1.0))
        elif (
            abs(line.slope / scale) >= settings.directional_slope_atr_per_bar
            and line.boundary.second.index - line.boundary.first.index >= settings.min_duration_bars
        ):
            shapes.append((f"{line.role}_trendline", (line,), 0.0, 1.0))
        else:
            rejected["duration or slope"] += 1
    candidates: list[_Candidate] = []
    for kind, lines, contraction, overlap in shapes:
        start = min(line.boundary.first.index for line in lines)
        if not _contained(lines, bars, start, index, scale, settings):
            rejected["boundary violation"] += 1
            continue
        buffer = settings.breakout_buffer_atr * scale
        if any(
            (bars[index].c - line.at(index)) * (1 if line.role == "resistance" else -1) > buffer
            for line in lines
        ):
            rejected["already crossed"] += 1
            continue
        identity = json.dumps(
            [fingerprint, kind, [asdict(line.boundary) for line in lines]],
            sort_keys=True,
            separators=(",", ":"),
        )
        candidates.append(
            _Candidate(
                hashlib.sha256(identity.encode()).hexdigest(),
                kind,
                lines,
                scale,
                start,
                index,
                contraction,
                overlap,
                touches=[list(line.touches) for line in lines],
            )
        )
    return candidates


def _observe(
    candidate: _Candidate, new: Sequence[Pivot], history: Sequence[Pivot], settings: FormationConfig
) -> None:
    for line, touches in zip(candidate.lines, candidate.touches, strict=True):
        for pivot in new:
            if pivot.kind != touches[-1].kind or pivot.index <= touches[-1].index:
                continue
            tolerance = candidate.atr * settings.touch_tolerance_atr
            if abs(pivot.price - line.at(pivot.index)) > tolerance:
                continue
            if _independent(touches[-1], pivot, line, history, candidate.atr, settings):
                touches.append(pivot)


def _terminal(
    candidate: _Candidate,
    bars: Sequence[Candle],
    index: int,
    settings: FormationConfig,
) -> tuple[FormationState, str] | None:
    if index - candidate.start >= settings.max_age_bars:
        return "expired", "maximumAge"
    if any(line.at(index) <= 0 for line in candidate.lines):
        return "invalidated", "nonPositiveProjection"
    if len(candidate.lines) == 2:
        upper, lower = candidate.lines
        if upper.at(index) - lower.at(index) < candidate.atr * settings.min_width_atr:
            return "expired", "convergenceExhausted"
    buffer = candidate.atr * settings.breakout_buffer_atr
    for line in candidate.lines:
        direction = 1 if line.role == "resistance" else -1
        crossed = direction * (bars[index].c - line.at(index)) > buffer
        previously_inside = direction * (bars[index - 1].c - line.at(index - 1)) <= buffer
        if crossed:
            if candidate.state == "confirmed" and previously_inside:
                reason = "closeCrossedResistance" if direction == 1 else "closeCrossedSupport"
                return "breakout", reason
            return "invalidated", "unconfirmedBoundaryBreak"
    if not _contained(candidate.lines, bars, index, index, candidate.atr, settings):
        return "invalidated", "candleOutsideBoundary"
    return None


def _snapshot(
    candidate: _Candidate,
    index: int,
    candle: Candle,
    timeframe_seconds: int,
    state: FormationState,
    reason: str,
    settings: FormationConfig,
) -> FormationEvent:
    residual = max(
        abs(pivot.price - line.at(pivot.index)) / candidate.atr
        for line, touches in zip(candidate.lines, candidate.touches, strict=True)
        for pivot in touches
    )
    touch_count = min(len(touches) for touches in candidate.touches)
    fit = max(0.0, 1 - residual / settings.fit_tolerance_atr)
    score = round(100 * (0.5 * fit + 0.3 * min(1, touch_count / 4) + 0.2 * candidate.overlap), 2)
    quality: Literal["low", "medium", "high"] = (
        "high"
        if score >= 85 and touch_count >= settings.confirmation_touches
        else "medium"
        if score >= 65
        else "low"
    )
    return FormationEvent(
        id=f"{candidate.pattern_id}:{state}",
        pattern_id=candidate.pattern_id,
        kind=candidate.kind,
        family=(
            "trendlines"
            if candidate.kind.endswith("_trendline")
            else "support_resistance"
            if len(candidate.lines) == 1
            else "triangles"
            if "triangle" in candidate.kind
            else "wedges"
            if "wedge" in candidate.kind
            else "flags"
            if candidate.kind.endswith("_flag")
            else "channels"
        ),
        state=state,
        candle_index=index,
        candle_ts=candle.ts,
        known_at_ts=candle.ts + timeframe_seconds,
        confirmed_at_ts=candidate.confirmed_at_ts,
        reason=reason,
        quality=quality,
        score=score,
        evidence={
            "atr_at_formation": candidate.atr,
            "tolerance_price": candidate.atr * settings.touch_tolerance_atr,
            "start_index": candidate.start,
            **(
                {"pole_start_index": candidate.start - 8}
                if candidate.kind.endswith("_flag")
                else {}
            ),
            "detected_index": candidate.created,
            "duration_bars": index - candidate.start,
            "max_residual_atr": residual,
            "overlap_fraction": candidate.overlap,
            "contraction_fraction_at_formation": candidate.contraction,
            "touch_counts": [len(touches) for touches in candidate.touches],
            "touch_indices": [[pivot.index for pivot in touches] for touches in candidate.touches],
            "slopes_atr_per_bar": [line.slope / candidate.atr for line in candidate.lines],
            "boundary_prices": [line.at(index) for line in candidate.lines],
            "breakout_buffer_price": settings.breakout_buffer_atr * candidate.atr,
            "close": candle.c,
            "config": settings.model_dump(mode="json"),
        },
        boundaries=[
            FormationBoundary(
                role=line.role,
                first=asdict(line.boundary.first),
                second=asdict(line.boundary.second),
            )
            for line in candidate.lines
        ],
    )


def _after_break(
    event: FormationEvent, bars: Sequence[Candle], seconds: int
) -> FormationEvent | None:
    """First contiguous return to the broken boundary within twelve closes."""
    evidence = event["evidence"]
    downward = event["reason"] == "closeCrossedSupport" or evidence.get("direction") == "down"
    sign = -1 if downward else 1
    line = event["boundaries"][-1 if downward else 0]
    a, b = line["first"], line["second"]
    slope = (float(str(b["price"])) - float(str(a["price"]))) / (
        int(str(b["index"])) - int(str(a["index"]))
    )
    at = event["candle_index"]
    level = float(str(a["price"])) + (at - int(str(a["index"]))) * slope
    if "trigger_price" in evidence:
        level = float(str(evidence["trigger_price"]))
        if evidence.get("neckline_mode") == "singlePivotLevel":
            slope = 0
    tolerance = float(str(evidence["tolerance_price"]))
    buffer = float(str(evidence["breakout_buffer_price"]))
    for index in range(at + 1, min(at + 13, len(bars))):
        bar = bars[index]
        price = level + (index - at) * slope
        if bar.ts != bars[index - 1].ts + seconds or price <= 0:
            break
        distance = sign * (bar.c - price)
        state: FormationState
        if distance < -buffer:
            state, reason = "invalidated", "closeBackInsideAfterBreak"
        elif bar.l <= price + tolerance and bar.h >= price - tolerance and distance > buffer:
            state, reason = "retest", "brokenBoundaryHeldAtClose"
        else:
            continue
        return FormationEvent(
            **{
                **event,
                "id": f"{event['pattern_id']}:{state}",
                "state": state,
                "reason": reason,
                "candle_index": index,
                "candle_ts": bar.ts,
                "known_at_ts": bar.ts + seconds,
                "evidence": {
                    **evidence,
                    "close": bar.c,
                    "return_price": price,
                    "break_index": at,
                    "direction": "down" if downward else "up",
                },
            }
        )
    return None


def detect_formations(
    candles: Sequence[Candle],
    timeframe_seconds: int,
    config: FormationConfig | Mapping[str, object] | None = None,
) -> FormationResult:
    """Return JSON-safe append-only lifecycle snapshots using closed candles only.

    Callers supply closed bars. No wall clock, synthetic truth, seed, final-chart
    labels, randomness or production signal registration enters this function.
    """
    settings = (
        config
        if isinstance(config, FormationConfig)
        else FormationConfig.model_validate({} if config is None else config)
    )
    common = detect_trendline_breakouts(
        candles,
        timeframe_seconds,
        DetectorConfig(
            pivot_span=settings.pivot_span,
            max_age_bars=settings.max_age_bars,
        ),
    )
    fingerprint = hashlib.sha256(
        json.dumps(
            [FORMATION_VERSION, timeframe_seconds, settings.model_dump(mode="json")],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    by_close: dict[int, list[Pivot]] = {}
    for pivot in common.pivots:
        by_close.setdefault(pivot.confirmed_index, []).append(pivot)
    history: list[Pivot] = []
    active: dict[str, _Candidate] = {}
    seen: dict[str, int] = {}
    events: list[FormationEvent] = []
    rejected: Counter[str] = Counter()
    rejections: list[tuple[int, str, int]] = []
    atr = _Atr(settings.atr_period)

    def emit(candidate: _Candidate, index: int, state: FormationState, reason: str) -> None:
        candidate.state = state
        events.append(
            _snapshot(
                candidate,
                index,
                candles[index],
                timeframe_seconds,
                state,
                reason,
                settings,
            )
        )

    for index, candle in enumerate(candles):
        gap = index > 0 and candle.ts != candles[index - 1].ts + timeframe_seconds
        if gap:
            for candidate in active.values():
                emit(candidate, index, "expired", "dataGap")
            active.clear()
            history.clear()
            seen.clear()
            atr = _Atr(settings.atr_period)
        scale = atr.update(candle)
        for kind, candidate in list(active.items()):
            terminal = _terminal(candidate, candles, index, settings)
            if terminal is not None:
                emit(candidate, index, *terminal)
                del active[kind]
        # An outside candle can be both a high and low pivot. Its reactions are
        # temporally inseparable and cannot count as two independent touches.
        new = by_close.get(index, [])
        if len(new) != 1:
            continue
        history.extend(new)
        history = [pivot for pivot in history if index - pivot.index < settings.max_age_bars]
        high = [pivot for pivot in history if pivot.kind == "high"]
        low = [pivot for pivot in history if pivot.kind == "low"]
        history = sorted(
            high[-settings.history_pivots_per_side :] + low[-settings.history_pivots_per_side :],
            key=lambda pivot: (pivot.index, pivot.kind),
        )
        for candidate in active.values():
            _observe(candidate, new, history, settings)
            if candidate.state == "forming" and all(
                len(touches) >= settings.confirmation_touches for touches in candidate.touches
            ):
                if len(candidate.lines) == 2:
                    geometry = _classify(
                        candidate.lines[0],
                        candidate.lines[1],
                        index,
                        candidate.atr,
                        settings,
                    )
                    if geometry is None:
                        continue
                    classification = geometry[0]
                    if candidate.kind.endswith("_flag"):
                        if (
                            _flag(
                                classification,
                                candles,
                                candidate.start,
                                index,
                                candidate.atr,
                                timeframe_seconds,
                            )
                            != candidate.kind
                        ):
                            continue
                    elif classification != candidate.kind:
                        continue
                candidate.confirmed_at_ts = candle.ts + timeframe_seconds
                emit(candidate, index, "confirmed", "independentTouchesConfirmed")
        if scale is None or not math.isfinite(scale) or scale <= 0:
            continue
        seen = {key: start for key, start in seen.items() if index - start < settings.max_age_bars}
        rejected.clear()
        for candidate in _new_candidates(
            history, candles, index, scale, settings, fingerprint, timeframe_seconds, rejected
        ):
            if candidate.kind in active or candidate.pattern_id in seen:
                rejected["duplicate or active kind"] += 1
                continue
            if len(active) >= settings.max_active_candidates:
                rejected["active limit"] += 1
                continue
            seen[candidate.pattern_id] = candidate.start
            active[candidate.kind] = candidate
            emit(candidate, index, "forming", "independentBoundaryReactions")
            # Even if historical corroboration exists, confirmation is a later
            # close. A new shape can never create a retrospective breakout.
        rejections.extend((index, reason, count) for reason, count in rejected.items())
    events.extend(walk_reversals(candles, timeframe_seconds, common.pivots, settings, rejections))
    returns = [
        _after_break(e, candles, timeframe_seconds) for e in events if e["state"] == "breakout"
    ]
    events.extend(e for e in returns if e is not None)
    events.sort(key=lambda event: (event["candle_index"], event["pattern_id"], event["id"]))
    return FormationResult(
        version=FORMATION_VERSION,
        config=settings.model_dump(mode="json"),
        events=events,
        processed=len(candles),
        pivots=[asdict(pivot) for pivot in common.pivots],
        rejections=[[index, reason, count] for index, reason, count in sorted(rejections)],
    )
