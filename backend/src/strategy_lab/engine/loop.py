"""The bar loop: one strategy, one pool, no lookahead.

Event order inside a bar follows `docs/risk-rulebook.md` section 6.5, because a
different order produces different numbers:

1. a pending signal exits at this bar's open, before anything else;
2. a pending entry fills at this bar's open, sized by the risk engine;
3. the stop is checked (gap first, then intrabar), then the target;
4. the trailing stop is updated from the completed bar, effective next bar;
5. the time exit is armed;
6. the strategy's own exit and entry are evaluated at the close;
7. equity is marked at the close.

A signal is decided on a closed bar and filled on the next open. Nothing reads a
bar that has not closed.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from strategy_lab.engine.costs import CostModel, OrderRejected
from strategy_lab.engine.decisions import (
    FillLedger,
    IntentKind,
    IntentRecord,
    LedgerError,
    TerminalReason,
)
from strategy_lab.engine.metrics import Metrics, compute_metrics
from strategy_lab.engine.types import EquityPoint, ExitReason, Position, Trade
from strategy_lab.ingest.models import Candle
from strategy_lab.risk.config import AmbiguousBarPolicy, RiskConfig
from strategy_lab.risk.sizing import (
    SizingDecision,
    SizingRejection,
    affordable_quantity,
    size_entry,
)
from strategy_lab.strategy.compile import CompiledStrategy, compile_strategy
from strategy_lab.strategy.indicators import Series
from strategy_lab.strategy.schema import (
    AtrStop,
    PercentStop,
    RMultipleTarget,
    Strategy,
)
from strategy_lab.timeframes import Timeframe

__all__ = [
    "ENGINE_VERSION",
    "BacktestConfig",
    "BacktestResult",
    "EntryDecision",
    "run_backtest",
    "run_compiled",
]

ENGINE_VERSION = "0.5.0"


@dataclass(frozen=True, slots=True)
class BacktestConfig:
    initial_equity_usd: float = 10_000.0
    costs: CostModel = field(default_factory=CostModel)
    risk: RiskConfig = field(default_factory=RiskConfig)

    def __post_init__(self) -> None:
        if self.initial_equity_usd <= 0:
            raise ValueError("initial equity must be positive")


@dataclass(frozen=True, slots=True)
class EntryDecision:
    """A sizing decision as it was made, approved or refused, with its bar."""

    ts: int
    index: int
    decision: SizingDecision


@dataclass(frozen=True, slots=True)
class BacktestResult:
    pool_id: str
    strategy_hash: str
    risk_hash: str
    engine_version: str
    base_timeframe: Timeframe
    initial_equity_usd: float
    trades: tuple[Trade, ...]
    equity: tuple[EquityPoint, ...]
    metrics: Metrics
    decisions: tuple[EntryDecision, ...]
    intents: tuple[IntentRecord, ...]
    ambiguous_bars: int
    bars: int
    bars_in_market: int
    warmup_bars: int
    start_ts: int | None
    end_ts: int | None

    def result_hash(self) -> str:
        payload: dict[str, Any] = {
            "engine": self.engine_version,
            "strategy": self.strategy_hash,
            "risk": self.risk_hash,
            "pool": self.pool_id,
            "trades": [asdict(trade) for trade in self.trades],
            "equity": [asdict(point) for point in self.equity],
            "decisions": [asdict(decision) for decision in self.decisions],
            "intents": [asdict(intent) for intent in self.intents],
        }
        text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class _State:
    cash: float
    position: Position | None = None
    stop_loss_price: float | None = None
    target_price: float | None = None
    trailing_stop: float | None = None
    peak_high: float = 0.0
    pending_exit: ExitReason | None = None
    pending_exit_intent: str | None = None
    pending_entry: bool = False
    bars_in_market: int = 0
    ambiguous_bars: int = 0


def _stop_distance(
    stop: AtrStop | PercentStop | None,
    fill_price: float,
    atr_values: Series | None,
    index: int,
) -> float | None:
    """Price distance from a fill to a stop, using only data known at the signal."""
    if stop is None:
        return None
    if isinstance(stop, PercentStop):
        return fill_price * stop.pct / 100
    if atr_values is None:
        return None
    value = atr_values[index]
    if value is None:
        return None
    return stop.mult * value


def _effective_stop(state: _State) -> float | None:
    levels = [level for level in (state.stop_loss_price, state.trailing_stop) if level is not None]
    if not levels:
        return None
    return max(levels)


def _close(
    position: Position,
    *,
    pool_id: str,
    bar: Candle,
    index: int,
    reference_price: float,
    reason: ExitReason,
    costs: CostModel,
    stop_price: float | None,
    gap_loss_usd: float = 0.0,
    forced: bool = False,
) -> tuple[Trade, float]:
    """Close a position and return the trade plus the net cash it released."""
    notional = position.quantity * reference_price
    fill = (
        costs.forced_exit_price(reference_price, notional, bar.v)
        if forced
        else costs.sell_price(reference_price, notional, bar.v)
    )
    exit_notional = position.quantity * fill
    fee = costs.fee_usd(exit_notional)
    entry_cost = position.entry_notional_usd + position.entry_fees_usd
    participation_excess = (
        max(0.0, notional - costs.max_participation * bar.v) if bar.v > 0 else notional
    )
    planned = position.planned_notional_usd
    trade = Trade(
        pool_id=pool_id,
        entry_ts=position.entry_ts,
        exit_ts=bar.ts,
        entry_price=position.entry_price,
        exit_price=fill,
        quantity=position.quantity,
        entry_notional_usd=position.entry_notional_usd,
        exit_notional_usd=exit_notional,
        fees_usd=position.entry_fees_usd + fee,
        slippage_usd=position.entry_slippage_usd + (reference_price - fill) * position.quantity,
        pnl_usd=exit_notional - fee - entry_cost,
        exit_reason=reason,
        bars_held=index - position.entry_index,
        entry_index=position.entry_index,
        exit_index=index,
        stop_price=stop_price,
        planned_risk_usd=position.planned_risk_usd,
        planned_notional_usd=planned,
        filled_fraction=position.entry_notional_usd / planned if planned else 1.0,
        participation_exceeded_usd=participation_excess,
        gap_loss_usd=gap_loss_usd,
    )
    return trade, exit_notional - fee


def _clear(state: _State) -> None:
    state.position = None
    state.stop_loss_price = None
    state.target_price = None
    state.trailing_stop = None
    state.peak_high = 0.0
    state.pending_exit_intent = None


def _record_exit(
    ledger: FillLedger,
    intent_id: str,
    position: Position,
    trade: Trade,
    *,
    detail: str,
) -> None:
    """Approve an exit by construction, then record what it filled at.

    Exits never pass through a risk refusal (rulebook 4.2), and the ledger says
    so in a row rather than leaving it to prose: the decision row is always
    approved, and the fill row carries the exit costs alone, without the entry
    leg the trade already paid.
    """
    ledger.decide(
        intent_id,
        approved_notional_usd=trade.exit_notional_usd,
        detail="exits are never refused",
    )
    ledger.fill(
        intent_id,
        fill_price=trade.exit_price,
        fill_notional_usd=trade.exit_notional_usd,
        fees_usd=trade.fees_usd - position.entry_fees_usd,
        slippage_usd=trade.slippage_usd - position.entry_slippage_usd,
        filled_fraction=1.0,
        detail=detail,
    )


_ENTRY_REJECTIONS = {
    SizingRejection.NO_VOLUME: TerminalReason.REJECTED_NO_VOLUME,
    SizingRejection.BELOW_MIN_NOTIONAL: TerminalReason.REJECTED_NOTIONAL,
}


def _entry_rejection(reason: SizingRejection | None) -> TerminalReason:
    if reason is None:
        return TerminalReason.REJECTED_RISK
    return _ENTRY_REJECTIONS.get(reason, TerminalReason.REJECTED_RISK)


def _entry(
    state: _State,
    *,
    pool_id: str,
    bar: Candle,
    index: int,
    compiled: CompiledStrategy,
    config: BacktestConfig,
    stop_loss_atr: Series | None,
    take_profit_atr: Series | None,
    high_water: float,
    decisions: list[EntryDecision],
    ledger: FillLedger,
) -> None:
    """Size and open one position at `bar`'s open."""
    strategy = compiled.strategy
    costs = config.costs
    if index == 0:
        # No signal can precede the first bar, so there is nothing to read.
        return
    signal_index = index - 1
    equity_usd = state.cash
    drawdown_pct = (high_water - equity_usd) / high_water * 100 if high_water > 0 else 0.0
    stop_loss = strategy.stops.stop_loss

    def stop_distance(fill_price: float) -> float | None:
        return _stop_distance(stop_loss, fill_price, stop_loss_atr, signal_index)

    decision = size_entry(
        strategy.sizing,
        equity_usd=equity_usd,
        cash_usd=state.cash,
        open_price=bar.o,
        bar_volume_usd=bar.v,
        stop_distance=stop_distance,
        costs=costs,
        config=config.risk,
        drawdown_pct=drawdown_pct,
    )
    # One row per entry attempt. A clamp that refuses below the minimum replaces
    # the sizing answer, so the report never shows an approval that did not fill.
    decisions.append(EntryDecision(ts=bar.ts, index=index, decision=decision))
    intent_id = ledger.propose(
        kind=IntentKind.ENTRY,
        ts=bar.ts,
        index=index,
        desired_notional_usd=decision.notional_usd if decision.approved else None,
        detail="entry signal at the previous close",
    )
    if not decision.approved:
        ledger.decide(
            intent_id,
            reason=_entry_rejection(decision.reason),
            detail=decision.detail,
        )
        return

    desired = decision.notional_usd
    try:
        fillable = costs.entry_fill_notional(desired, bar.v)
        fill = costs.buy_price(bar.o, fillable, bar.v)
    except OrderRejected as exc:
        no_volume = bar.v <= 0
        ledger.decide(
            intent_id,
            reason=(
                TerminalReason.REJECTED_NO_VOLUME if no_volume else TerminalReason.REJECTED_NOTIONAL
            ),
            detail=str(exc),
        )
        decisions[-1] = EntryDecision(
            ts=bar.ts,
            index=index,
            decision=SizingDecision(
                approved=False,
                reason=(SizingRejection.NO_VOLUME if no_volume else SizingRejection.PARTICIPATION),
                detail=str(exc),
            ),
        )
        return

    quantity = affordable_quantity(
        decision.quantity * (fillable / desired),
        cash_usd=state.cash,
        fill_price=fill,
        costs=costs,
        config=config.risk,
    )
    if quantity <= 0 or quantity * fill < config.risk.min_notional_usd:
        ledger.decide(
            intent_id,
            reason=TerminalReason.REJECTED_NOTIONAL,
            detail="the clamped entry is below the minimum notional",
        )
        decisions[-1] = EntryDecision(
            ts=bar.ts,
            index=index,
            decision=SizingDecision(
                approved=False,
                reason=SizingRejection.BELOW_MIN_NOTIONAL,
                detail="the clamped entry is below the minimum notional",
            ),
        )
        return

    distance = _stop_distance(stop_loss, fill, stop_loss_atr, signal_index)
    stop_price = fill - distance if distance is not None and distance > 0 else None

    target_price: float | None = None
    take_profit = strategy.stops.take_profit
    if take_profit is not None:
        if isinstance(take_profit, RMultipleTarget):
            if stop_price is not None:
                target_price = fill + take_profit.r * (fill - stop_price)
        else:
            target_distance = _stop_distance(take_profit, fill, take_profit_atr, signal_index)
            if target_distance is not None:
                target_price = fill + target_distance

    executed = quantity * fill
    fee = costs.fee_usd(executed)
    planned_risk = (fill - stop_price) * quantity if stop_price is not None else None
    filled_fraction = executed / desired if desired > 0 else 1.0

    ledger.decide(
        intent_id,
        approved_notional_usd=desired,
        detail=f"approved after {decision.passes} sizing pass(es)",
    )
    ledger.fill(
        intent_id,
        fill_price=fill,
        fill_notional_usd=executed,
        fees_usd=fee,
        slippage_usd=(fill - bar.o) * quantity,
        filled_fraction=filled_fraction,
        detail=(
            "filled at the open"
            if filled_fraction == 1.0
            else f"clamped to {fillable:.2f} USD of the {desired:.2f} USD planned"
        ),
    )

    state.cash -= executed + fee
    state.position = Position(
        pool_id=pool_id,
        entry_ts=bar.ts,
        entry_index=index,
        entry_price=fill,
        quantity=quantity,
        entry_notional_usd=executed,
        entry_fees_usd=fee,
        entry_slippage_usd=(fill - bar.o) * quantity,
        stop_price=stop_price,
        target_price=target_price,
        peak_high=bar.h,
        risk_per_unit=(fill - stop_price) if stop_price is not None else None,
        planned_risk_usd=planned_risk,
        planned_notional_usd=desired,
    )
    state.stop_loss_price = stop_price
    state.target_price = target_price
    state.trailing_stop = None
    state.peak_high = bar.h


def run_compiled(
    compiled: CompiledStrategy,
    *,
    pool_id: str,
    config: BacktestConfig | None = None,
) -> BacktestResult:
    """Fold a compiled strategy over its bars."""
    settings = config or BacktestConfig()
    strategy = compiled.strategy
    stops = strategy.stops
    costs = settings.costs
    bars = compiled.bars

    if settings.risk.require_defined_risk and (
        stops.stop_loss is None
        and stops.take_profit is None
        and stops.trailing is None
        and stops.max_hold_bars is None
    ):
        raise ValueError(
            "the strategy has no stop, target, trailing stop or holding limit, so its risk "
            "is undefined. The profile requires defined risk."
        )

    stop_loss_atr = compiled.atr_series(
        stops.stop_loss if isinstance(stops.stop_loss, AtrStop) else None
    )
    take_profit_atr = compiled.atr_series(
        stops.take_profit if isinstance(stops.take_profit, AtrStop) else None
    )
    trailing_atr = compiled.atr_series(
        stops.trailing if isinstance(stops.trailing, AtrStop) else None
    )

    state = _State(cash=settings.initial_equity_usd)
    trades: list[Trade] = []
    equity: list[EquityPoint] = []
    decisions: list[EntryDecision] = []
    ledger = FillLedger(pool_id=pool_id)
    high_water = settings.initial_equity_usd

    for index, bar in enumerate(bars):
        held_at_open = state.position is not None

        if state.pending_exit is not None and state.position is not None:
            pending_intent = state.pending_exit_intent
            if pending_intent is None:
                raise LedgerError("a pending exit has no proposal to fill")
            position = state.position
            trade, proceeds = _close(
                position,
                pool_id=pool_id,
                bar=bar,
                index=index,
                reference_price=bar.o,
                reason=state.pending_exit,
                costs=costs,
                stop_price=_effective_stop(state),
            )
            state.cash += proceeds
            trades.append(trade)
            _record_exit(
                ledger,
                pending_intent,
                position,
                trade,
                detail="decided at the previous close, filled at this open",
            )
            _clear(state)
        state.pending_exit = None

        if state.pending_entry and state.position is None:
            _entry(
                state,
                pool_id=pool_id,
                bar=bar,
                index=index,
                compiled=compiled,
                config=settings,
                stop_loss_atr=stop_loss_atr,
                take_profit_atr=take_profit_atr,
                high_water=high_water,
                decisions=decisions,
                ledger=ledger,
            )
        state.pending_entry = False

        if state.position is not None:
            stop_level = _effective_stop(state)
            target = state.target_price
            stop_hit = stop_level is not None and bar.l <= stop_level
            target_hit = target is not None and bar.h >= target

            if stop_hit and target_hit:
                state.ambiguous_bars += 1

            stop_first = settings.risk.ambiguous_bar_policy is AmbiguousBarPolicy.STOP_FIRST
            if stop_hit and (stop_first or not target_hit):
                assert stop_level is not None
                reference = min(bar.o, stop_level)
                trailing_binding = state.trailing_stop is not None and (
                    state.stop_loss_price is None or state.trailing_stop >= state.stop_loss_price
                )
                exit_reason = ExitReason.TRAILING_STOP if trailing_binding else ExitReason.STOP_LOSS
                position = state.position
                intent_id = ledger.propose(
                    kind=IntentKind.EXIT,
                    ts=bar.ts,
                    index=index,
                    desired_notional_usd=position.quantity * reference,
                    detail=f"{exit_reason} touched inside the bar",
                )
                trade, proceeds = _close(
                    position,
                    pool_id=pool_id,
                    bar=bar,
                    index=index,
                    reference_price=reference,
                    reason=exit_reason,
                    costs=costs,
                    stop_price=stop_level,
                    gap_loss_usd=max(0.0, stop_level - reference) * position.quantity,
                )
                state.cash += proceeds
                trades.append(trade)
                _record_exit(ledger, intent_id, position, trade, detail="stop filled in this bar")
                _clear(state)
            elif target_hit and target is not None:
                reference = max(bar.o, target)
                position = state.position
                intent_id = ledger.propose(
                    kind=IntentKind.EXIT,
                    ts=bar.ts,
                    index=index,
                    desired_notional_usd=position.quantity * reference,
                    detail="target touched inside the bar",
                )
                trade, proceeds = _close(
                    position,
                    pool_id=pool_id,
                    bar=bar,
                    index=index,
                    reference_price=reference,
                    reason=ExitReason.TAKE_PROFIT,
                    costs=costs,
                    stop_price=stop_level,
                )
                state.cash += proceeds
                trades.append(trade)
                _record_exit(ledger, intent_id, position, trade, detail="target filled in this bar")
                _clear(state)

        if state.position is not None:
            state.peak_high = max(state.peak_high, bar.h)
            trailing = stops.trailing
            if trailing is not None:
                if isinstance(trailing, PercentStop):
                    candidate: float | None = state.peak_high * (1 - trailing.pct / 100)
                else:
                    value = trailing_atr[index] if trailing_atr is not None else None
                    candidate = (
                        state.peak_high - trailing.mult * value if value is not None else None
                    )
                if candidate is not None:
                    state.trailing_stop = (
                        candidate
                        if state.trailing_stop is None
                        else max(state.trailing_stop, candidate)
                    )

        if state.position is not None:
            if compiled.exit_at(index) is True:
                state.pending_exit = ExitReason.SIGNAL
                state.pending_exit_intent = ledger.propose(
                    kind=IntentKind.EXIT,
                    ts=bar.ts,
                    index=index,
                    desired_notional_usd=state.position.quantity * bar.c,
                    detail="exit signal at the close",
                )
            elif (
                stops.max_hold_bars is not None
                and index - state.position.entry_index >= stops.max_hold_bars
            ):
                state.pending_exit = ExitReason.MAX_HOLD
                state.pending_exit_intent = ledger.propose(
                    kind=IntentKind.EXIT,
                    ts=bar.ts,
                    index=index,
                    desired_notional_usd=state.position.quantity * bar.c,
                    detail="holding limit reached at the close",
                )
        elif compiled.entry_at(index) is True:
            state.pending_entry = True

        position_value = state.position.quantity * bar.c if state.position is not None else 0.0
        marked = state.cash + position_value
        high_water = max(high_water, marked)
        equity.append(
            EquityPoint(
                ts=bar.ts,
                cash_usd=state.cash,
                position_usd=position_value,
                equity_usd=marked,
            )
        )

        if held_at_open or state.position is not None:
            state.bars_in_market += 1

    if state.position is not None and bars:
        last_index = len(bars) - 1
        last = bars[last_index]
        if state.pending_exit_intent is not None:
            ledger.unfilled(
                state.pending_exit_intent,
                reason=TerminalReason.UNFILLED_NO_BAR,
                detail="the data ended before the next open",
            )
        position = state.position
        intent_id = ledger.propose(
            kind=IntentKind.EXIT,
            ts=last.ts,
            index=last_index,
            desired_notional_usd=position.quantity * last.c,
            detail="the pool ended with a position open",
        )
        trade, proceeds = _close(
            position,
            pool_id=pool_id,
            bar=last,
            index=last_index,
            reference_price=last.c,
            reason=ExitReason.POOL_ENDED,
            costs=costs,
            stop_price=_effective_stop(state),
            forced=True,
        )
        state.cash += proceeds
        trades.append(trade)
        _record_exit(ledger, intent_id, position, trade, detail="forced close at the last close")
        _clear(state)
        equity[-1] = EquityPoint(
            ts=last.ts, cash_usd=state.cash, position_usd=0.0, equity_usd=state.cash
        )

    metrics = compute_metrics(
        trades,
        equity,
        initial_equity_usd=settings.initial_equity_usd,
        bars_in_market=state.bars_in_market,
        total_bars=len(bars),
        ambiguous_bars=state.ambiguous_bars,
    )

    return BacktestResult(
        pool_id=pool_id,
        strategy_hash=strategy.strategy_hash(),
        risk_hash=settings.risk.config_hash(),
        engine_version=ENGINE_VERSION,
        base_timeframe=strategy.base_timeframe,
        initial_equity_usd=settings.initial_equity_usd,
        trades=tuple(trades),
        equity=tuple(equity),
        metrics=metrics,
        decisions=tuple(decisions),
        intents=tuple(ledger.records),
        ambiguous_bars=state.ambiguous_bars,
        bars=len(bars),
        bars_in_market=state.bars_in_market,
        warmup_bars=compiled.warmup_bars,
        start_ts=bars[0].ts if bars else None,
        end_ts=bars[-1].ts if bars else None,
    )


def run_backtest(
    strategy: Strategy,
    candles: list[Candle],
    *,
    pool_id: str,
    config: BacktestConfig | None = None,
) -> BacktestResult:
    """Compile and run in one call, for the CLI and the API."""
    compiled = compile_strategy(strategy, candles)
    return run_compiled(compiled, pool_id=pool_id, config=config)
