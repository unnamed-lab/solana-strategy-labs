"""Independent per-signal events for Model Lab (ML-NEXT, R1).

An event is every bar close where an entry rule fires, whatever any
portfolio is doing. Each event is simulated independently at a fixed
notional with the strategy's own stop, target, trailing, hold-limit and
exit rules, entered at the next bar open under a stated cost profile.
This differs deliberately from the backtest engine, which only evaluates
entries while flat: training on executed trades and then filtering would
never see the signals a veto makes reachable.

Semantics mirror the engine where it matters (`engine/loop.py`): stop
distance from signal-bar ATR or percent, stop-first ambiguity with the
engine's open-relative resolution, gap-aware stop fills at
min(open, stop) for a long, trailing candidates from completed bars
effective for later bars, and cost-model entry/exit pricing. Two profile
choices are explicit in every event's cost hash: base fills (target fills
at the target on a wick touch, as the engine does) versus pessimistic
fills (target needs a close beyond it, filled at the close, plus a stated
per-side bps add-on). Participation uses the signal bar's completed
volume for entry pricing, the engine's prior-bar basis.

Terminal evidence: an event still open when the series ends is
`open_at_end` (no outcome, excluded from training) unless the caller
declares the pool died (`terminal_haircut`), in which case it closes at
the last close adjusted by the haircut with status `died`. The engine's
mark-last-close policy is unchanged; censoring lives here, where labels
are made.

Pure over its inputs: candles and a validated strategy in, events out.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Literal, Protocol, cast

from strategy_lab.engine.costs import CostModel, OrderRejected
from strategy_lab.ingest.models import Candle
from strategy_lab.strategy.compile import CompiledStrategy, compile_strategy
from strategy_lab.strategy.indicators import Series
from strategy_lab.strategy.schema import (
    AtrStop,
    PercentStop,
    RMultipleTarget,
    Stops,
    Strategy,
    parse_strategy,
)
from strategy_lab.timeframes import Timeframe

__all__ = [
    "EVENT_SCHEMA",
    "CostProfile",
    "Event",
    "average_uniqueness",
    "haircut_grid_returns",
    "label_events",
]

EVENT_SCHEMA = "ml-events/v1"
EventStatus = Literal["closed", "died", "unfilled", "open_at_end"]


@dataclass(frozen=True, slots=True)
class CostProfile:
    """One stated fill assumption set; hashed into every event batch."""

    costs: CostModel
    pessimistic_bps: float = 0.0
    trade_through_targets: bool = False

    def __post_init__(self) -> None:
        if not math.isfinite(self.pessimistic_bps) or self.pessimistic_bps < 0:
            raise ValueError("pessimistic_bps must be finite and not negative")

    def document(self) -> dict[str, object]:
        return {
            "feeBps": self.costs.fee_bps,
            "networkFeeUsd": self.costs.network_fee_usd,
            "slippageModel": self.costs.slippage_model.value,
            "baseSlippageBps": self.costs.base_slippage_bps,
            "impactBps": self.costs.impact_bps,
            "maxParticipation": self.costs.max_participation,
            "pessimisticBpsPerSide": self.pessimistic_bps,
            "tradeThroughTargets": self.trade_through_targets,
        }

    def profile_hash(self) -> str:
        canonical = json.dumps(self.document(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class Event:
    """One independently simulated signal outcome."""

    event_id: str
    instrument_id: str
    strategy_hash: str
    side: str
    t0_index: int
    t0_ts: int
    entry_index: int
    entry_ts: int
    t1_index: int | None
    t1_ts: int | None
    status: EventStatus
    exit_reason: str | None
    entry_price: float | None
    exit_price: float | None
    terminal_close_price: float | None
    terminal_prior_volume_usd: float | None
    terminal_haircut: float | None
    notional_usd: float
    net_return: float | None
    r_multiple: float | None
    fees_usd: float
    cost_profile_hash: str

    @property
    def labelled(self) -> bool:
        return self.net_return is not None and self.t1_ts is not None

    def document(self) -> dict[str, object]:
        return {
            "eventId": self.event_id,
            "instrumentId": self.instrument_id,
            "strategyHash": self.strategy_hash,
            "side": self.side,
            "t0Index": self.t0_index,
            "t0Ts": self.t0_ts,
            "entryIndex": self.entry_index,
            "entryTs": self.entry_ts,
            "t1Index": self.t1_index,
            "t1Ts": self.t1_ts,
            "status": self.status,
            "exitReason": self.exit_reason,
            "entryPrice": self.entry_price,
            "exitPrice": self.exit_price,
            "terminalClosePrice": self.terminal_close_price,
            "terminalPriorVolumeUsd": self.terminal_prior_volume_usd,
            "terminalHaircut": self.terminal_haircut,
            "notionalUsd": self.notional_usd,
            "netReturn": self.net_return,
            "rMultiple": self.r_multiple,
            "feesUsd": self.fees_usd,
            "costProfileHash": self.cost_profile_hash,
        }


def _distance(
    stop: AtrStop | PercentStop | None,
    fill: float,
    atr: Series | None,
    index: int,
) -> float | None:
    """Mirror of `engine.loop._stop_distance` at the signal index."""
    if stop is None:
        return None
    if isinstance(stop, PercentStop):
        return fill * stop.pct / 100.0
    if atr is None:
        return None
    value = atr[index]
    return None if value is None else stop.mult * value


class _StrategyDocument(Protocol):
    def strategy_hash(self) -> str: ...


class _DirectionalCompiler(Protocol):
    def active_sides(self) -> tuple[str, ...]: ...
    def stops_for(self, side: str) -> Stops: ...
    def exit_at(self, index: int, *, side: str) -> bool | None: ...


def _side_rules(
    strategy: _StrategyDocument, compiled: CompiledStrategy
) -> Iterator[tuple[str, Stops, Callable[[int], bool | None]]]:
    # V1 shares stops and the exit condition between both entries. Its compiler
    # predates the side-aware interface, so bind the rules once before simulation.
    if isinstance(strategy, Strategy):
        yield "long", strategy.stops, compiled.exit_at
        if strategy.short_entry is not None:
            yield "short", strategy.stops, compiled.exit_at
        return

    directional = cast(_DirectionalCompiler, compiled)
    for side in directional.active_sides():
        yield side, directional.stops_for(side), partial(directional.exit_at, side=side)


def _levels(
    compiled: CompiledStrategy,
    *,
    stops: Stops,
    side: str,
    fill: float,
    signal_index: int,
) -> tuple[float | None, float | None, float | None, Series | None, Series | None]:
    """(stop, target, trailing distance source series...) computed at entry."""
    long_side = side == "long"
    stop_dist = _distance(
        stops.stop_loss if isinstance(stops.stop_loss, (AtrStop, PercentStop)) else None,
        fill,
        compiled.atr_series(stops.stop_loss) if isinstance(stops.stop_loss, AtrStop) else None,
        signal_index,
    )
    stop_price = None
    if stop_dist is not None and stop_dist > 0:
        stop_price = fill - stop_dist if long_side else fill + stop_dist
    target_price: float | None = None
    take_profit = stops.take_profit
    if isinstance(take_profit, RMultipleTarget):
        if stop_price is not None:
            reward = take_profit.r * abs(fill - stop_price)
            target_price = fill + reward if long_side else fill - reward
    elif take_profit is not None:
        target_dist = _distance(
            take_profit,
            fill,
            compiled.atr_series(take_profit) if isinstance(take_profit, AtrStop) else None,
            signal_index,
        )
        if target_dist is not None:
            target_price = fill + target_dist if long_side else fill - target_dist
    trailing_atr = (
        compiled.atr_series(stops.trailing) if isinstance(stops.trailing, AtrStop) else None
    )
    return stop_price, target_price, None, trailing_atr, None


def _apply_pessimism(price: float, *, is_buy: bool, bps: float) -> float:
    factor = bps / 10_000.0
    return price * (1.0 + factor) if is_buy else price * (1.0 - factor)


def label_events(
    strategy: _StrategyDocument,
    candles: Sequence[Candle],
    *,
    instrument_id: str,
    profile: CostProfile,
    notional_usd: float = 1_000.0,
    terminal_haircut: float | None = None,
    timeframe: Timeframe | None = None,
) -> tuple[Event, ...]:
    """Simulate every entry signal independently at a fixed notional.

    `terminal_haircut` (0 to under 1) declares the pool died at the last
    supplied bar: still-open events close there, haircut-adjusted.
    """
    if not candles:
        raise ValueError("Events need at least one bar")
    if not math.isfinite(notional_usd) or notional_usd <= 0:
        raise ValueError("Event notional must be positive and finite")
    if terminal_haircut is not None and not 0.0 <= terminal_haircut <= 1.0:
        raise ValueError("terminal_haircut must be between 0 and 1 inclusive")
    costs = profile.costs
    compiled = compile_strategy(parse_strategy(strategy), candles)
    bars = compiled.bars
    profile_hash = profile.profile_hash()
    strategy_hash = compiled.strategy.strategy_hash()
    events: list[Event] = []

    for side, stops, exit_at in _side_rules(compiled.strategy, compiled):
        long_side = side == "long"
        for index in range(len(bars) - 1):
            fired = compiled.entry_at(index) if long_side else compiled.short_entry_at(index)
            if fired is not True:
                continue
            entry_index = index + 1
            entry_bar = bars[entry_index]
            prior_volume = _prior_volume(bars, entry_index, compiled.base_timeframe.seconds)
            try:
                if long_side:
                    fill = costs.buy_price(entry_bar.o, notional_usd, prior_volume)
                else:
                    fill = costs.sell_price(entry_bar.o, notional_usd, prior_volume)
                fill = _apply_pessimism(fill, is_buy=long_side, bps=profile.pessimistic_bps)
                if not math.isfinite(fill) or fill <= 0:
                    raise OrderRejected("entry price is outside the executable price domain")
                entry_fee = costs.fee_usd(notional_usd)
            except OrderRejected:
                events.append(
                    Event(
                        event_id=f"{instrument_id}:{side}:{index}:{strategy_hash[:8]}",
                        instrument_id=instrument_id,
                        strategy_hash=strategy_hash,
                        side=side,
                        t0_index=index,
                        t0_ts=bars[index].ts,
                        entry_index=entry_index,
                        entry_ts=entry_bar.ts,
                        t1_index=None,
                        t1_ts=None,
                        status="unfilled",
                        exit_reason="entryUnfilled",
                        entry_price=None,
                        exit_price=None,
                        terminal_close_price=None,
                        terminal_prior_volume_usd=None,
                        terminal_haircut=None,
                        notional_usd=notional_usd,
                        net_return=None,
                        r_multiple=None,
                        fees_usd=0.0,
                        cost_profile_hash=profile_hash,
                    )
                )
                continue
            quantity = notional_usd / fill
            stop_price, target_price, _, trailing_atr, _ = _levels(
                compiled, stops=stops, side=side, fill=fill, signal_index=index
            )
            trailing_stop: float | None = None
            peak_high = fill
            peak_low = fill
            planned_risk: float | None = (
                abs(fill - stop_price) * quantity if stop_price is not None else None
            )

            status: EventStatus = "open_at_end"
            exit_reason: str | None = None
            exit_price: float | None = None
            t1_index: int | None = None
            outcome_known_ts: int | None = None
            exit_fee = 0.0
            scheduled: str | None = None
            written_off = False

            for j in range(entry_index, len(bars)):
                bar = bars[j]
                if scheduled is not None:
                    # Exit rule or hold limit fired at the previous close;
                    # fills at this bar's open.
                    exit_volume = _prior_volume(bars, j, compiled.base_timeframe.seconds)
                    closed = _try_event_close(costs, profile, side, bar.o, quantity, exit_volume)
                    if closed is not None:
                        exit_price, exit_fee = closed
                        exit_reason = scheduled
                        status = "closed"
                        t1_index = j
                        outcome_known_ts = bar.ts
                        break
                    scheduled = None
                effective_stop = stop_price
                if trailing_stop is not None:
                    if effective_stop is None:
                        effective_stop = trailing_stop
                    elif long_side:
                        effective_stop = max(effective_stop, trailing_stop)
                    else:
                        effective_stop = min(effective_stop, trailing_stop)
                if long_side:
                    stop_hit = effective_stop is not None and bar.l <= effective_stop
                    if profile.trade_through_targets:
                        target_hit = target_price is not None and bar.c >= target_price
                    else:
                        target_hit = target_price is not None and bar.h >= target_price
                else:
                    stop_hit = effective_stop is not None and bar.h >= effective_stop
                    if profile.trade_through_targets:
                        target_hit = target_price is not None and bar.c <= target_price
                    else:
                        target_hit = target_price is not None and bar.l <= target_price
                if (
                    stop_hit
                    and target_hit
                    and effective_stop is not None
                    and target_price is not None
                    and j > entry_index
                ):
                    sign = 1.0 if long_side else -1.0
                    if (bar.o - effective_stop) * sign <= 0:
                        target_hit = False
                    elif (bar.o - target_price) * sign >= 0:
                        stop_hit = False
                if stop_hit and effective_stop is not None:
                    ref = min(bar.o, effective_stop) if long_side else max(bar.o, effective_stop)
                    exit_volume = _prior_volume(bars, j, compiled.base_timeframe.seconds)
                    closed = _try_event_close(costs, profile, side, ref, quantity, exit_volume)
                    target_hit = False
                    if closed is not None:
                        exit_price, exit_fee = closed
                        exit_reason = "stopLoss"
                        status = "closed"
                        t1_index = j
                        outcome_known_ts = bar.ts + compiled.base_timeframe.seconds
                        break
                if target_hit and target_price is not None:
                    if profile.trade_through_targets:
                        ref = bar.c
                    else:
                        ref = max(bar.o, target_price) if long_side else min(bar.o, target_price)
                    exit_volume = _prior_volume(bars, j, compiled.base_timeframe.seconds)
                    closed = _try_event_close(costs, profile, side, ref, quantity, exit_volume)
                    if closed is not None:
                        exit_price, exit_fee = closed
                        exit_reason = "takeProfit"
                        status = "closed"
                        t1_index = j
                        outcome_known_ts = bar.ts + compiled.base_timeframe.seconds
                        break
                # Trailing candidate from this completed bar, effective next bar.
                trailing_stop = _trail(
                    stops.trailing,
                    side=side,
                    bar=bar,
                    index=j,
                    peak_high=peak_high,
                    peak_low=peak_low,
                    trailing_atr=trailing_atr,
                    previous=trailing_stop,
                )
                if long_side:
                    peak_high = max(peak_high, bar.h)
                else:
                    peak_low = min(peak_low, bar.l)
                held = j - entry_index + 1
                exit_now = exit_at(j) is True
                hold_done = stops.max_hold_bars is not None and held >= stops.max_hold_bars
                if exit_now or hold_done:
                    scheduled = "exitRule" if exit_now else "maxHold"
                    if j + 1 >= len(bars):
                        status = "open_at_end"
                        exit_reason = scheduled
                        break

            if status == "open_at_end" and terminal_haircut is not None and exit_price is None:
                last = bars[-1]
                if terminal_haircut == 1.0 and long_side:
                    exit_reason = "poolWrittenOff"
                    status = "died"
                    t1_index = len(bars) - 1
                    outcome_known_ts = last.ts + compiled.base_timeframe.seconds
                    written_off = True
                else:
                    raw = last.c
                    adjusted = (
                        raw * (1.0 - terminal_haircut)
                        if long_side
                        else raw * (1.0 + terminal_haircut)
                    )
                    exit_volume = _prior_volume(
                        bars, len(bars) - 1, compiled.base_timeframe.seconds
                    )
                    exit_reason = "poolEnded"
                    status = "died"
                    t1_index = len(bars) - 1
                    outcome_known_ts = last.ts + compiled.base_timeframe.seconds
                    closed = _try_event_close(costs, profile, side, adjusted, quantity, exit_volume)
                    if closed is None:
                        exit_reason = "poolEndedUnfilled"
                    else:
                        exit_price, exit_fee = closed

            net_return: float | None = None
            r_multiple: float | None = None
            if written_off:
                net_return = -1.0 - entry_fee / notional_usd
                if planned_risk is not None and planned_risk > 0:
                    r_multiple = (-notional_usd - entry_fee) / planned_risk
            elif exit_price is not None and t1_index is not None:
                gross = (exit_price - fill) * quantity * (1.0 if long_side else -1.0)
                net = gross - entry_fee - exit_fee
                net_return = net / notional_usd
                if planned_risk is not None and planned_risk > 0:
                    r_multiple = net / planned_risk
            events.append(
                Event(
                    event_id=f"{instrument_id}:{side}:{index}:{strategy_hash[:8]}",
                    instrument_id=instrument_id,
                    strategy_hash=strategy_hash,
                    side=side,
                    t0_index=index,
                    t0_ts=bars[index].ts,
                    entry_index=entry_index,
                    entry_ts=entry_bar.ts,
                    t1_index=t1_index,
                    t1_ts=outcome_known_ts,
                    status=status,
                    exit_reason=exit_reason,
                    entry_price=fill,
                    exit_price=exit_price,
                    terminal_close_price=bars[-1].c if status == "died" else None,
                    terminal_prior_volume_usd=(
                        _prior_volume(bars, len(bars) - 1, compiled.base_timeframe.seconds)
                        if status == "died"
                        else None
                    ),
                    terminal_haircut=(terminal_haircut if status == "died" else None),
                    notional_usd=notional_usd,
                    net_return=net_return,
                    r_multiple=r_multiple,
                    fees_usd=entry_fee + exit_fee,
                    cost_profile_hash=profile_hash,
                )
            )
    events.sort(key=lambda e: (e.t0_ts, e.side))
    del timeframe  # timeframe is carried by the strategy's base timeframe
    return tuple(events)


def _close_price(
    costs: CostModel,
    profile: CostProfile,
    side: str,
    reference: float,
    quantity: float,
    bar_volume: float,
) -> float:
    notional_ref = quantity * reference
    if side == "long":
        price = costs.sell_price(reference, notional_ref, bar_volume)
    else:
        price = costs.cover_price(reference, notional_ref, bar_volume)
    return _apply_pessimism(price, is_buy=side == "short", bps=profile.pessimistic_bps)


def _try_event_close(
    costs: CostModel,
    profile: CostProfile,
    side: str,
    reference: float,
    quantity: float,
    bar_volume: float,
) -> tuple[float, float] | None:
    try:
        price = _close_price(costs, profile, side, reference, quantity, bar_volume)
        fee = costs.fee_usd(quantity * price)
    except OrderRejected:
        return None
    return price, fee


def _prior_volume(bars: Sequence[Candle], index: int, timeframe_seconds: int) -> float:
    if index < 1:
        return 0.0
    previous = bars[index - 1]
    if previous.ts + timeframe_seconds != bars[index].ts:
        return 0.0
    return previous.v


def _trail(
    trailing: object,
    *,
    side: str,
    bar: Candle,
    index: int,
    peak_high: float,
    peak_low: float,
    trailing_atr: Series | None,
    previous: float | None,
) -> float | None:
    if trailing is None:
        return previous
    long_side = side == "long"
    peak = max(peak_high, bar.h) if long_side else min(peak_low, bar.l)
    candidate: float | None = None
    if isinstance(trailing, PercentStop):
        candidate = (
            peak * (1 - trailing.pct / 100) if long_side else peak * (1 + trailing.pct / 100)
        )
    elif isinstance(trailing, AtrStop) and trailing_atr is not None:
        value = trailing_atr[index]
        if value is not None:
            candidate = peak - trailing.mult * value if long_side else peak + trailing.mult * value
    if candidate is None:
        return previous
    if previous is None:
        return candidate
    return max(previous, candidate) if long_side else min(previous, candidate)


def haircut_grid_returns(
    events: Sequence[Event],
    *,
    base_haircut: float,
    profile: CostProfile | None = None,
    grid: Sequence[float] = (0.0, 0.25, 0.5, 0.75, 1.0),
) -> dict[float, tuple[float | None, ...]]:
    """Net returns of `died` events repriced over a declared haircut grid.

    Closed events keep their labelled return at every grid point;
    unlabelled events (`open_at_end`, `unfilled`) stay censored (`None`)
    at every point and are never converted into outcomes. Repricing requires
    the original cost profile and stored terminal close/volume, then computes
    slippage and fees again for each haircut. A full long-side write-off has
    no executable exit price and remains a total loss.
    """
    if not 0.0 <= base_haircut <= 1.0:
        raise ValueError("base_haircut must be between 0 and 1 inclusive")
    if not grid or any(not 0.0 <= h <= 1.0 for h in grid):
        raise ValueError("haircut grid values must lie between 0 and 1 inclusive")
    if (
        any(event.status == "died" and event.exit_reason == "poolWrittenOff" for event in events)
        and base_haircut != 1.0
    ):
        raise ValueError("pool write-off events require base_haircut 1.0")
    if profile is None and any(event.status == "died" for event in events):
        raise ValueError("haircut repricing requires the original cost profile")
    if profile is not None and any(
        event.status == "died" and event.cost_profile_hash != profile.profile_hash()
        for event in events
    ):
        raise ValueError("haircut cost profile does not match the recorded event profile")
    if any(event.status == "died" and event.terminal_haircut != base_haircut for event in events):
        raise ValueError("base_haircut must match the stored terminal event haircut")
    output: dict[float, tuple[float | None, ...]] = {}
    for haircut in grid:
        values: list[float | None] = []
        for event in events:
            if (
                event.status == "died"
                and event.entry_price is not None
                and event.terminal_close_price is not None
                and event.terminal_prior_volume_usd is not None
                and profile is not None
            ):
                if haircut == 1.0 and event.side == "long":
                    entry_fee = profile.costs.fee_usd(event.notional_usd)
                    values.append(-1.0 - entry_fee / event.notional_usd)
                    continue
                reference = event.terminal_close_price * (
                    1.0 - haircut if event.side == "long" else 1.0 + haircut
                )
                quantity = event.notional_usd / event.entry_price
                closed = _try_event_close(
                    profile.costs,
                    profile,
                    event.side,
                    reference,
                    quantity,
                    event.terminal_prior_volume_usd,
                )
                if closed is None:
                    values.append(None)
                    continue
                exit_price, exit_fee = closed
                side_sign = 1.0 if event.side == "long" else -1.0
                entry_fee = profile.costs.fee_usd(event.notional_usd)
                gross = (exit_price - event.entry_price) * quantity * side_sign
                values.append((gross - entry_fee - exit_fee) / event.notional_usd)
            elif event.status == "died" and event.exit_reason == "poolWrittenOff":
                values.append(event.net_return if haircut == 1.0 else None)
            elif event.status == "closed":
                values.append(event.net_return)
            else:
                values.append(None)
        output[float(haircut)] = tuple(values)
    return output


def average_uniqueness(events: Sequence[Event]) -> tuple[float, ...]:
    """López de Prado average uniqueness weights over entry-to-exit spans."""
    labelled = [e for e in events if e.labelled and e.t1_ts is not None]
    if not labelled:
        return ()
    counts: dict[tuple[str, int], int] = {}
    spans: list[list[int]] = []
    for event in labelled:
        assert event.t1_index is not None
        bars = list(range(event.entry_index, event.t1_index + 1))
        spans.append(bars)
        for bar_index in bars:
            key = (event.instrument_id, bar_index)
            counts[key] = counts.get(key, 0) + 1
    weights: dict[str, float] = {}
    for event, bars in zip(labelled, spans, strict=True):
        weights[event.event_id] = sum(
            1.0 / counts[(event.instrument_id, bar_index)] for bar_index in bars
        ) / len(bars)
    return tuple(weights.get(e.event_id, 0.0) for e in events)
