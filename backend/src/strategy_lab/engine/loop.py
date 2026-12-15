"""The bar loop: one strategy, one pool or many, no lookahead.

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

`run_compiled` folds one pool. `run_portfolio` folds several on one merged
timeline and hands every entry due on the same bar to the allocator, so "which
pool gets the cash" is a declared policy rather than the order a dict happened to
iterate. Both drivers call the same per-pool bar functions, which is what makes a
single-pool run a portfolio of one rather than a second implementation.

Allocation happens at the open where the entries fill, not at the close where
they were signalled, because the fill price is what sizing reads. A pool that
gapped past the shared bar is allocated on its next open, alongside whatever else
is due then, and the gap count says how often that happened.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field, replace
from typing import TYPE_CHECKING, Any

from strategy_lab.engine.allocate import (
    AllocationConfig,
    AllocationRow,
    EntryCandidate,
    allocate,
    trailing_median_volume,
)
from strategy_lab.engine.costs import CostModel, OrderRejected
from strategy_lab.engine.decisions import (
    FillLedger,
    IntentKind,
    IntentRecord,
    LedgerError,
    TerminalReason,
)
from strategy_lab.engine.metrics import Metrics, compute_metrics
from strategy_lab.engine.types import (
    EquityPoint,
    ExitReason,
    OpenPosition,
    Position,
    PositionSide,
    TerminalEvidence,
    TerminalState,
    Trade,
)
from strategy_lab.ingest.models import Candle
from strategy_lab.risk.config import AmbiguousBarPolicy, MarketMode, RiskConfig, RiskState
from strategy_lab.risk.events import RiskEvent, RiskMonitor
from strategy_lab.risk.portfolio import PortfolioState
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
    "PoolSpec",
    "run_backtest",
    "run_compiled",
    "run_portfolio",
]

if TYPE_CHECKING:
    from strategy_lab.engine.replay import ReplayRecorder

ENGINE_VERSION = "0.9.0"


@dataclass(frozen=True, slots=True)
class BacktestConfig:
    initial_equity_usd: float = 10_000.0
    costs: CostModel = field(default_factory=CostModel)
    risk: RiskConfig = field(default_factory=RiskConfig)
    # The paper session's emergency stop. At the first bar at or after this
    # timestamp every open position closes at that bar's open with the normal
    # exit cost, the account becomes KILLED, and no entry is taken again. It is
    # an input to the fold and not to `result_hash`, so a stored run replayed
    # without it keeps its hash.
    kill_at_ts: int | None = None
    endings: tuple[TerminalEvidence, ...] = ()
    # Forward paper eligibility, also fold inputs rather than result identity:
    # entry signals on bars opening before `entries_from_ts` never arm, and
    # signals closing inside a blocked window (pause, suspension) are refused
    # on the ledger like a halt. Exits are never blocked by either input.
    entries_from_ts: int | None = None
    entry_blocked_windows: tuple[tuple[int, int], ...] = ()

    def __post_init__(self) -> None:
        if not math.isfinite(self.initial_equity_usd) or self.initial_equity_usd <= 0:
            raise ValueError("initial equity must be positive")
        if self.kill_at_ts is not None and self.kill_at_ts <= 0:
            raise ValueError("kill_at_ts must be a positive epoch second")
        if self.entries_from_ts is not None and self.entries_from_ts <= 0:
            raise ValueError("entries_from_ts must be a positive epoch second")
        previous_end = 0
        for start, end in self.entry_blocked_windows:
            if start <= 0 or end <= start:
                raise ValueError("entry blocked windows must be positive and forward")
            if start < previous_end:
                raise ValueError("entry blocked windows must be sorted and non-overlapping")
            previous_end = end


@dataclass(frozen=True, slots=True)
class PoolSpec:
    """One pool's bars and base token, as the caller supplies them.

    The engine never reads the pool catalogue: a portfolio run must be
    reproducible from the manifest alone, so the bars and the token travel with
    the request. A pool with no known symbol is its own correlated group, which
    is conservative in the sense that it never understates concentration across
    pools of the same token only when the token is known.
    """

    pool_id: str
    candles: tuple[Candle, ...]
    symbol: str | None = None

    def __post_init__(self) -> None:
        if not self.pool_id:
            raise ValueError("a pool spec needs a pool id")
        if self.symbol is not None and not self.symbol:
            raise ValueError(f"pool {self.pool_id} has an empty symbol")


@dataclass(frozen=True, slots=True)
class EntryDecision:
    """A sizing decision as it was made, approved or refused, with its bar."""

    pool_id: str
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
    pool_ids: tuple[str, ...] = ()
    allocation: tuple[AllocationRow, ...] = ()
    risk_events: tuple[RiskEvent, ...] = ()
    risk_state: RiskState = RiskState.ACTIVE
    open_positions: tuple[OpenPosition, ...] = ()
    terminal: tuple[TerminalState, ...] = ()

    def result_hash(self) -> str:
        payload: dict[str, Any] = {
            "engine": self.engine_version,
            "strategy": self.strategy_hash,
            "risk": self.risk_hash,
            "pool": self.pool_id,
            "pools": list(self.pool_ids),
            "trades": [asdict(trade) for trade in self.trades],
            "equity": [asdict(point) for point in self.equity],
            "decisions": [asdict(decision) for decision in self.decisions],
            "intents": [asdict(intent) for intent in self.intents],
            "allocation": [asdict(row) for row in self.allocation],
            "open_positions": [asdict(position) for position in self.open_positions],
            "terminal": [asdict(state) for state in self.terminal],
        }
        text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class _Account:
    """The one cash balance a run shares across its pools."""

    cash: float


@dataclass(slots=True)
class _State:
    position: Position | None = None
    stop_loss_price: float | None = None
    target_price: float | None = None
    trailing_stop: float | None = None
    peak_high: float = 0.0
    peak_low: float = 0.0
    pending_exit: ExitReason | None = None
    pending_exit_intent: str | None = None
    liquidation_due: bool = False
    pending_entry: PositionSide | None = None
    pending_entry_signal_ts: int | None = None
    bars_in_market: int = 0
    ambiguous_bars: int = 0


@dataclass(slots=True)
class _PoolRuntime:
    """One pool's compiled bars, state, ledger and indicator series."""

    pool_id: str
    symbol: str
    compiled: CompiledStrategy
    state: _State
    ledger: FillLedger
    stop_loss_atr: Series | None
    take_profit_atr: Series | None
    trailing_atr: Series | None
    last_close: float | None = None
    recorder: ReplayRecorder | None = None
    replay_mark_ts: int | None = None
    replay_position_id: str | None = None
    replay_entry_signal: dict[str, Any] | None = None
    replay_exit_signal: dict[str, Any] | None = None

    @property
    def bars(self) -> tuple[Candle, ...]:
        return self.compiled.bars


@dataclass(frozen=True, slots=True)
class _StagedEntry:
    """An approved sizing answer waiting for the allocator's yes or no."""

    pool_id: str
    intent_id: str
    decision_index: int
    decision: SizingDecision
    bar_ts: int
    index: int
    signal_index: int
    side: PositionSide = PositionSide.LONG


def _make_runtime(
    compiled: CompiledStrategy,
    *,
    pool_id: str,
    symbol: str,
    settings: BacktestConfig,
    recorder: ReplayRecorder | None = None,
) -> _PoolRuntime:
    stops = compiled.strategy.stops
    for candle in compiled.bars:
        if not all(math.isfinite(p) and p > 0 for p in (candle.o, candle.h, candle.l, candle.c)):
            raise ValueError("execution requires positive finite OHLC prices")
        if not math.isfinite(candle.v) or candle.v < 0:
            raise ValueError("execution requires finite non-negative volume")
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
    return _PoolRuntime(
        pool_id=pool_id,
        symbol=symbol,
        compiled=compiled,
        state=_State(),
        ledger=FillLedger(pool_id=pool_id),
        stop_loss_atr=compiled.atr_series(
            stops.stop_loss if isinstance(stops.stop_loss, AtrStop) else None
        ),
        take_profit_atr=compiled.atr_series(
            stops.take_profit if isinstance(stops.take_profit, AtrStop) else None
        ),
        trailing_atr=compiled.atr_series(
            stops.trailing if isinstance(stops.trailing, AtrStop) else None
        ),
        recorder=recorder,
    )


def _observe(
    runtime: _PoolRuntime,
    *,
    kind: str,
    phase: str,
    index: int,
    side: PositionSide | None = None,
    price: float | None = None,
    pnl_usd: float | None = None,
    intent_id: str | None = None,
    detail: str = "",
    evidence: dict[str, Any] | None = None,
) -> int | None:
    recorder = runtime.recorder
    if recorder is None or not recorder.collecting:
        return None
    position = runtime.state.position
    direction = side if side is not None else (position.side if position is not None else None)
    return recorder.emit(
        kind=kind,
        phase=phase,
        pool_id=runtime.pool_id,
        candle_index=index,
        side=direction.value if direction is not None else None,
        price=price,
        pnl_usd=pnl_usd,
        intent_id=intent_id,
        position_id=runtime.replay_position_id,
        detail=detail,
        evidence=evidence,
    )


def _rule_at(runtime: _PoolRuntime, name: str, index: int) -> bool | None:
    compiled = runtime.compiled
    evaluate: Callable[..., bool | None] = {
        "entry": compiled.entry_at,
        "shortEntry": compiled.short_entry_at,
        "exit": compiled.exit_at,
    }[name]
    if runtime.recorder is None or not runtime.recorder.collecting:
        return evaluate(index)
    evidence: list[dict[str, Any]] = []
    outcome = evaluate(index, evidence=evidence)
    seq = _observe(
        runtime,
        kind="signal",
        phase="close",
        index=index,
        side=PositionSide.LONG
        if name == "entry"
        else (PositionSide.SHORT if name == "shortEntry" else None),
        detail=f"{name} rule evaluated at the completed candle close",
        evidence={
            "rule": name,
            "status": (
                "notEvaluated"
                if not evidence
                else "undefined"
                if outcome is None
                else "true"
                if outcome
                else "false"
            ),
            "rules": evidence,
            "known_at_ts": compiled.bars[index].ts + compiled.base_timeframe.seconds,
            "reason": "no rule configured" if not evidence else None,
        },
    )
    if outcome is True:
        signal = {
            "seq": seq,
            "ts": compiled.bars[index].ts,
            "candle_index": index,
            "known_at_ts": compiled.bars[index].ts + compiled.base_timeframe.seconds,
        }
        if name == "exit":
            runtime.replay_exit_signal = signal
        else:
            runtime.replay_entry_signal = signal
    return outcome


def _observe_skipped_rules(runtime: _PoolRuntime, *, index: int, holding: bool) -> None:
    if runtime.recorder is None or not runtime.recorder.collecting:
        return
    strategy = runtime.compiled.strategy
    skipped = (
        (("entry", strategy.entry), ("shortEntry", strategy.short_entry))
        if holding
        else (("exit", strategy.exit),)
    )
    for name, condition in skipped:
        if condition is None:
            continue
        evidence: list[dict[str, Any]] = []
        reason = "a position is open" if holding else "there is no open position"
        runtime.compiled.evaluator.not_evaluated(
            condition, path=name, evidence=evidence, reason=reason
        )
        _observe(
            runtime,
            kind="signal",
            phase="close",
            index=index,
            detail=reason,
            evidence={"rule": name, "status": "notEvaluated", "reason": reason, "rules": evidence},
        )


def _observe_exit(
    runtime: _PoolRuntime,
    *,
    intent_id: str,
    trade: Trade,
    phase: str,
    reference_price: float,
    evidence: dict[str, Any] | None = None,
) -> None:
    if runtime.recorder is None or not runtime.recorder.collecting:
        return
    # The ledger deliberately repeats proposal coordinates on its fill row.
    # Keep those separate from the Trade's authoritative execution coordinates.
    ledger_fill = runtime.ledger.records[-1]
    _observe(
        runtime,
        kind="liquidation" if trade.exit_reason is ExitReason.LIQUIDATION else "exit",
        phase=phase,
        index=trade.exit_index,
        side=trade.side,
        price=trade.exit_price,
        pnl_usd=trade.pnl_usd,
        intent_id=intent_id,
        detail=trade.exit_reason.value,
        evidence={
            "trade": asdict(trade),
            "reference_price": reference_price,
            "stop_loss_price": runtime.state.stop_loss_price,
            "target_price": runtime.state.target_price,
            "trailing_stop": runtime.state.trailing_stop,
            "effective_stop": _effective_stop(runtime.state),
            "proposal": {"ts": ledger_fill.ts, "candle_index": ledger_fill.index},
            "execution": {"ts": trade.exit_ts, "candle_index": trade.exit_index},
            "signal": runtime.replay_exit_signal if phase == "openExit" else None,
            **(evidence or {}),
        },
    )
    runtime.replay_position_id = None
    runtime.replay_exit_signal = None


def _observe_frame(
    recorder: ReplayRecorder,
    runtimes: Sequence[_PoolRuntime],
    *,
    active: Sequence[tuple[_PoolRuntime, Candle, int]],
    point: EquityPoint,
    trades: Sequence[Trade],
    risk_state: RiskState,
) -> None:
    if not recorder.collecting:
        return
    positions: list[dict[str, Any]] = []
    samples: list[dict[str, Any]] = []
    pending_signals: list[dict[str, Any]] = []
    for runtime in runtimes:
        state = runtime.state
        if state.pending_entry is not None:
            pending_signals.append(
                {
                    "pool_id": runtime.pool_id,
                    "action": "entry",
                    "side": state.pending_entry.value,
                    "signal": runtime.replay_entry_signal,
                    "intent_id": None,
                }
            )
        if state.position is not None and state.pending_exit_intent is not None:
            pending_signals.append(
                {
                    "pool_id": runtime.pool_id,
                    "action": "exit",
                    "side": state.position.side.value,
                    "signal": runtime.replay_exit_signal,
                    "intent_id": state.pending_exit_intent,
                    "reason": state.pending_exit.value if state.pending_exit is not None else None,
                }
            )
        position = runtime.state.position
        if position is None:
            continue
        mark = runtime.last_close if runtime.last_close is not None else position.entry_price
        positions.append(
            {
                "position_id": runtime.replay_position_id,
                "pool_id": runtime.pool_id,
                "side": position.side.value,
                "quantity": position.quantity,
                "entry_ts": position.entry_ts,
                "entry_price": position.entry_price,
                "mark_price": mark,
                "mark_ts": runtime.replay_mark_ts,
                "stop_price": _effective_stop(state),
                "target_price": state.target_price,
                "trailing_stop": state.trailing_stop,
                "financing_usd": position.financing_usd,
                "unrealised_pnl_usd": (mark - position.entry_price)
                * position.quantity
                * position.side.sign,
                "entry_fees_usd": position.entry_fees_usd,
                "entry_slippage_usd": position.entry_slippage_usd,
                "borrowed_usd": position.borrowed_usd,
                "borrowed_quantity": position.borrowed_quantity,
                "stop_loss_price": state.stop_loss_price,
                "peak_high": state.peak_high,
                "peak_low": state.peak_low,
                "pending_exit": state.pending_exit,
                "pending_exit_intent": state.pending_exit_intent,
            }
        )
    for runtime, _bar, index in active:
        samples.extend(
            {"pool_id": runtime.pool_id, **sample}
            for sample in runtime.compiled.replay_indicators(index)
        )
    recorder.finish_frame(
        point=point,
        positions=positions,
        trades=trades,
        risk_state=risk_state.value,
        indicator_values=samples,
        pending_signals=pending_signals,
    )


def _observe_risk(
    recorder: ReplayRecorder | None,
    monitor: RiskMonitor,
    *,
    equity_usd: float,
    high_water_usd: float,
    settings: BacktestConfig,
    before: RiskState,
) -> None:
    if recorder is None or not recorder.collecting:
        return
    recorder.emit(
        kind="riskCheck",
        phase="risk",
        detail="account risk observed at the completed close",
        evidence={
            "operation": "postBar",
            "equity_usd": equity_usd,
            "high_water_usd": high_water_usd,
            "state_before": before.value,
            "state_after": monitor.state.value,
            "can_enter": monitor.can_enter(),
            "daily_loss_limit_pct": settings.risk.daily_loss_limit_pct,
            "weekly_loss_limit_pct": settings.risk.weekly_loss_limit_pct,
            "max_drawdown_pct": settings.risk.max_drawdown_pct,
            # The monitor exposes no snapshot API. Copy its actual anchors, not
            # a second implementation of UTC resets or loss-window arithmetic.
            "monitor": {
                "day_open_usd": vars(monitor)["_day_open"],
                "week_open_usd": vars(monitor)["_week_open"],
                "day_key": vars(monitor)["_day_key"],
                "week_key": vars(monitor)["_week_key"],
                "drawdown_multiplier": vars(monitor)["_multiplier"],
            },
        },
    )
    recorder.risk_events(monitor.events, phase="risk")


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
    """The tightest stop in force: the higher one for a long, the lower for a short."""
    levels = [level for level in (state.stop_loss_price, state.trailing_stop) if level is not None]
    if not levels:
        return None
    side = state.position.side if state.position is not None else PositionSide.LONG
    return max(levels) if side is PositionSide.LONG else min(levels)


def _risk_equity(cash_usd: float, runtime: _PoolRuntime, bar: Candle) -> float:
    """Equity at this bar's close, before the close phase decides anything.

    The risk controls and the equity curve use the same close mark.
    """
    position = runtime.state.position
    return cash_usd + (_position_value(position, bar.c) if position is not None else 0.0)


def _open_position(runtime: _PoolRuntime) -> OpenPosition | None:
    """A position still open at the end, marked at the last close it saw."""
    position = runtime.state.position
    if position is None:
        return None
    mark = runtime.last_close if runtime.last_close is not None else position.entry_price
    return OpenPosition(
        pool_id=runtime.pool_id,
        entry_ts=position.entry_ts,
        entry_price=position.entry_price,
        quantity=position.quantity,
        side=position.side,
        notional_usd=position.quantity * mark,
        mark_price=mark,
        mark_ts=runtime.bars[-1].ts,
        entry_fees_usd=position.entry_fees_usd,
        entry_slippage_usd=position.entry_slippage_usd,
        planned_notional_usd=position.planned_notional_usd,
        unrealised_pnl_usd=(mark - position.entry_price) * position.quantity * position.side.sign,
        stop_price=_effective_stop(runtime.state),
        target_price=runtime.state.target_price,
        borrowed_usd=position.borrowed_usd,
        financing_usd=position.financing_usd,
    )


def _single_open_position(runtime: _PoolRuntime) -> tuple[OpenPosition, ...]:
    position = _open_position(runtime)
    return () if position is None else (position,)


def _all_open_positions(runtimes: Sequence[_PoolRuntime]) -> tuple[OpenPosition, ...]:
    found = [_open_position(runtime) for runtime in sorted(runtimes, key=lambda item: item.pool_id)]
    return tuple(position for position in found if position is not None)


def _terminal_states(
    runtimes: Sequence[_PoolRuntime], settings: BacktestConfig
) -> tuple[TerminalState, ...]:
    evidence = {item.pool_id: item for item in settings.endings}
    if len(evidence) != len(settings.endings) or evidence.keys() - {r.pool_id for r in runtimes}:
        raise ValueError("duplicate or unknown pool in terminal evidence")
    last = max((r.bars[-1].ts for r in runtimes if r.bars), default=None)
    states = []
    for runtime in sorted(runtimes, key=lambda item: item.pool_id):
        bars = runtime.bars
        seconds = runtime.compiled.base_timeframe.seconds
        source = evidence.get(runtime.pool_id)
        reason = "windowEnd" if bars and bars[-1].ts == last else "coverageEnd"
        states.append(
            TerminalState(
                pool_id=runtime.pool_id,
                reason=source.reason if source else reason,
                source=source.source if source else None,
                missing_intervals=(bars[-1].ts - bars[0].ts) // seconds + 1 - len(bars)
                if bars
                else 0,
                zero_volume_bars=sum(b.v == 0 for b in bars),
                unfilled_exits=sum(
                    i.reason is TerminalReason.UNFILLED_LIQUIDITY for i in runtime.ledger.records
                ),
            )
        )
    return tuple(states)


def _position_value(position: Position, mark: float) -> float:
    """Signed mark-to-market value: a short is a liability, not an asset."""
    value = position.side.sign * position.quantity * mark
    if not math.isfinite(value):
        raise ValueError("non-finite inventory mark")
    return value


def _gap_loss(
    side: PositionSide, stop_price: float, reference_price: float, quantity: float
) -> float:
    """How far past the stop the open gapped, in the direction that hurts."""
    if side is PositionSide.LONG:
        return max(0.0, stop_price - reference_price) * quantity
    return max(0.0, reference_price - stop_price) * quantity


def _validate_market_mode(strategy: Strategy, settings: BacktestConfig) -> None:
    """Refuse a short strategy on a profile that cannot carry one, before any bar."""
    if strategy.short_entry is None:
        return
    if settings.risk.market_mode is not MarketMode.MARGIN:
        raise ValueError(
            "the strategy has a short entry, but this run is spot-only: set market_mode "
            "to margin to borrow and short"
        )
    if not settings.risk.allow_short:
        raise ValueError(
            "the strategy has a short entry, but this margin profile forbids shorts: "
            "set allow_short"
        )


def _prior_volume(runtime: _PoolRuntime, index: int) -> float:
    """Never use a forming candle or extrapolate through a missing interval."""
    if index == 0:
        return 0.0
    previous = runtime.bars[index - 1]
    if previous.ts + runtime.compiled.base_timeframe.seconds != runtime.bars[index].ts:
        return 0.0
    return previous.v


def _try_close(
    runtime: _PoolRuntime,
    position: Position,
    *,
    intent_id: str,
    phase: str,
    bar: Candle,
    index: int,
    reference_price: float,
    reason: ExitReason,
    costs: CostModel,
    stop_price: float | None,
    gap_loss_usd: float = 0.0,
    spot: bool,
) -> tuple[Trade, float] | None:
    """Close a position and return the trade plus the signed cash it released.

    A long sells to close and receives proceeds; a short buys to cover and pays
    them. Financing accrued while the position was open is charged to the trade,
    so a round trip's PnL is the price move less fees, slippage and carry.
    """
    side = position.side
    notional = position.quantity * reference_price
    volume = _prior_volume(runtime, index)
    try:
        capacity = costs.entry_capacity_usd(volume)
        used = position.entry_notional_usd if position.entry_index == index else 0.0
        if notional > capacity - used:
            raise OrderRejected("insufficient remaining participation for a full exit")
        fill = (
            costs.sell_price(reference_price, notional, volume)
            if side is PositionSide.LONG
            else costs.cover_price(reference_price, notional, volume)
        )
        exit_notional = position.quantity * fill
        fee = costs.fee_usd(exit_notional)
        if spot and exit_notional < fee:
            raise OrderRejected("sale proceeds cannot fund the exit fee")
    except OrderRejected as exc:
        detail = f"{reason.value} unfilled: {exc}"
        runtime.ledger.unfilled(intent_id, reason=TerminalReason.UNFILLED_LIQUIDITY, detail=detail)
        _observe(
            runtime,
            kind="unfilled",
            phase=phase,
            index=index,
            intent_id=intent_id,
            detail=detail,
            evidence={
                "reason": reason.value,
                "prior_volume_usd": volume,
                "reference_price": reference_price,
                "quantity": position.quantity,
            },
        )
        runtime.state.pending_exit = None
        runtime.state.pending_exit_intent = None
        runtime.replay_exit_signal = None
        return None
    fees = position.entry_fees_usd + fee
    financing = position.financing_usd
    exit_slippage = (reference_price - fill) * position.quantity * side.sign
    planned = position.planned_notional_usd
    trade = Trade(
        pool_id=runtime.pool_id,
        entry_ts=position.entry_ts,
        exit_ts=bar.ts,
        entry_price=position.entry_price,
        exit_price=fill,
        quantity=position.quantity,
        entry_notional_usd=position.entry_notional_usd,
        exit_notional_usd=exit_notional,
        fees_usd=fees,
        slippage_usd=position.entry_slippage_usd + exit_slippage,
        pnl_usd=(side.sign * (exit_notional - position.entry_notional_usd) - fees - financing),
        exit_reason=reason,
        bars_held=index - position.entry_index,
        entry_index=position.entry_index,
        exit_index=index,
        stop_price=stop_price,
        planned_risk_usd=position.planned_risk_usd,
        planned_notional_usd=planned,
        filled_fraction=position.entry_notional_usd / planned if planned else 1.0,
        gap_loss_usd=gap_loss_usd,
        side=side,
        financing_usd=financing,
    )
    cash_delta = exit_notional - fee if side is PositionSide.LONG else -(exit_notional + fee)
    if not all(math.isfinite(n) for n in (cash_delta, trade.pnl_usd, trade.slippage_usd, fees)):
        raise ValueError("non-finite execution accounting")
    return trade, cash_delta


def _clear(state: _State) -> None:
    state.position = None
    state.liquidation_due = False
    state.stop_loss_price = None
    state.target_price = None
    state.trailing_stop = None
    state.peak_high = 0.0
    state.peak_low = 0.0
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
        detail="full exit passed the execution checks",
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


def _fill_pending_exit(
    runtime: _PoolRuntime,
    *,
    bar: Candle,
    index: int,
    settings: BacktestConfig,
    trades: list[Trade],
) -> float:
    """Fill a signal decided at the previous close. Returns the cash released."""
    state = runtime.state
    if state.pending_exit is not None and state.position is not None:
        pending_intent = state.pending_exit_intent
        if pending_intent is None:
            raise LedgerError("a pending exit has no proposal to fill")
        position = state.position
        closed = _try_close(
            runtime,
            position,
            intent_id=pending_intent,
            phase="openExit",
            spot=settings.risk.market_mode is MarketMode.SPOT,
            bar=bar,
            index=index,
            reference_price=bar.o,
            reason=state.pending_exit,
            costs=settings.costs,
            stop_price=_effective_stop(state),
        )
        if closed is None:
            return 0.0
        trade, proceeds = closed
        trades.append(trade)
        _record_exit(
            runtime.ledger,
            pending_intent,
            position,
            trade,
            detail="decided at the previous close, filled at this open",
        )
        _observe_exit(
            runtime, intent_id=pending_intent, trade=trade, phase="openExit", reference_price=bar.o
        )
        _clear(state)
        state.pending_exit = None
        return proceeds
    state.pending_exit = None
    return 0.0


def _stage_entry(
    runtime: _PoolRuntime,
    *,
    bar: Candle,
    index: int,
    settings: BacktestConfig,
    cash_usd: float,
    equity_usd: float,
    high_water: float,
    decisions: list[EntryDecision],
) -> _StagedEntry | None:
    """Size the entry the previous close signalled, or record why it cannot be sized.

    Sizing is left approved here. Whether the portfolio can fund it is the
    allocator's question, answered after every pool on this bar has been staged,
    so the answer does not depend on which pool was sized first.
    """
    strategy = runtime.compiled.strategy
    if index == 0:
        # No signal can precede the first bar, so there is nothing to read.
        return None
    side = runtime.state.pending_entry
    if side is None:
        raise LedgerError("a staged entry has no side")
    signal_index = index - 1
    drawdown_pct = (high_water - equity_usd) / high_water * 100 if high_water > 0 else 0.0
    stop_loss = strategy.stops.stop_loss

    def stop_distance(fill_price: float) -> float | None:
        return _stop_distance(stop_loss, fill_price, runtime.stop_loss_atr, signal_index)

    if equity_usd <= 0:
        decision = SizingDecision(
            approved=False,
            reason=SizingRejection.BANKRUPT,
            detail="account equity is at or below zero, so no entry can be sized",
        )
        decisions.append(
            EntryDecision(pool_id=runtime.pool_id, ts=bar.ts, index=index, decision=decision)
        )
        intent_id = runtime.ledger.propose(
            kind=IntentKind.ENTRY,
            ts=bar.ts,
            index=index,
            desired_notional_usd=None,
            detail="entry signal at the previous close",
        )
        runtime.ledger.decide(
            intent_id, reason=TerminalReason.REJECTED_RISK, detail=decision.detail
        )
        _observe_sizing(
            runtime,
            intent_id=intent_id,
            decision=decision,
            bar=bar,
            index=index,
            cash_usd=cash_usd,
            equity_usd=equity_usd,
            drawdown_pct=drawdown_pct,
        )
        return None

    try:
        if settings.costs.fee_bps >= 10_000:
            raise OrderRejected("fee rate must be less than 100% of the trade")
        decision = size_entry(
            strategy.sizing,
            equity_usd=equity_usd,
            cash_usd=cash_usd,
            open_price=bar.o,
            bar_volume_usd=_prior_volume(runtime, index),
            stop_distance=stop_distance,
            costs=settings.costs,
            config=settings.risk,
            drawdown_pct=drawdown_pct,
            side=side,
        )
    except OrderRejected as exc:
        decision = SizingDecision(
            approved=False, reason=SizingRejection.PARTICIPATION, detail=str(exc)
        )
    # One row per entry attempt. A clamp that refuses below the minimum replaces
    # the sizing answer in `_apply_entry`, so the report never shows an approval
    # that did not fill.
    decision_index = len(decisions)
    decisions.append(
        EntryDecision(pool_id=runtime.pool_id, ts=bar.ts, index=index, decision=decision)
    )
    intent_id = runtime.ledger.propose(
        kind=IntentKind.ENTRY,
        ts=bar.ts,
        index=index,
        desired_notional_usd=decision.notional_usd if decision.approved else None,
        detail="entry signal at the previous close",
    )
    _observe_sizing(
        runtime,
        intent_id=intent_id,
        decision=decision,
        bar=bar,
        index=index,
        cash_usd=cash_usd,
        equity_usd=equity_usd,
        drawdown_pct=drawdown_pct,
    )
    if not decision.approved:
        runtime.ledger.decide(
            intent_id,
            reason=_entry_rejection(decision.reason),
            detail=decision.detail,
        )
        return None
    return _StagedEntry(
        pool_id=runtime.pool_id,
        intent_id=intent_id,
        decision_index=decision_index,
        decision=decision,
        bar_ts=bar.ts,
        index=index,
        signal_index=signal_index,
        side=side,
    )


def _observe_sizing(
    runtime: _PoolRuntime,
    *,
    intent_id: str,
    decision: SizingDecision,
    bar: Candle,
    index: int,
    cash_usd: float,
    equity_usd: float,
    drawdown_pct: float,
) -> None:
    if runtime.recorder is None or not runtime.recorder.collecting:
        return
    _observe(
        runtime,
        kind="riskCheck" if decision.approved else "riskRejected",
        phase="sizing",
        index=index,
        side=runtime.state.pending_entry,
        intent_id=intent_id,
        detail=decision.detail,
        evidence={
            "operation": "sizeEntry",
            "decision": asdict(decision),
            "cash_usd": cash_usd,
            "equity_usd": equity_usd,
            "drawdown_pct": drawdown_pct,
            "open_price": bar.o,
            "bar_volume_usd": _prior_volume(runtime, index),
            "volume_source_ts": runtime.bars[index - 1].ts,
            "signal": runtime.replay_entry_signal,
            "proposal": {"ts": bar.ts, "candle_index": index},
        },
    )


def _apply_entry(
    runtime: _PoolRuntime,
    staged: _StagedEntry,
    *,
    bar: Candle,
    settings: BacktestConfig,
    cash_usd: float,
    decisions: list[EntryDecision],
) -> float:
    """Fill a staged entry at this bar's open. Returns the signed cash it moved."""
    strategy = runtime.compiled.strategy
    costs = settings.costs
    decision = staged.decision
    side = staged.side
    desired = decision.notional_usd
    volume = _prior_volume(runtime, staged.index)
    try:
        fillable = costs.entry_fill_notional(desired, volume)
        fill = (
            costs.buy_price(bar.o, fillable, volume)
            if side is PositionSide.LONG
            else costs.sell_price(bar.o, fillable, volume)
        )
    except OrderRejected as exc:
        no_volume = volume <= 0
        runtime.ledger.decide(
            staged.intent_id,
            reason=(
                TerminalReason.REJECTED_NO_VOLUME if no_volume else TerminalReason.REJECTED_NOTIONAL
            ),
            detail=str(exc),
        )
        decisions[staged.decision_index] = EntryDecision(
            pool_id=runtime.pool_id,
            ts=bar.ts,
            index=staged.index,
            decision=SizingDecision(
                approved=False,
                reason=(SizingRejection.NO_VOLUME if no_volume else SizingRejection.PARTICIPATION),
                detail=str(exc),
            ),
        )
        if runtime.recorder is not None and runtime.recorder.collecting:
            _observe(
                runtime,
                kind="riskRejected",
                phase="entry",
                index=staged.index,
                side=side,
                intent_id=staged.intent_id,
                detail=str(exc),
                evidence={
                    "decision": asdict(decisions[staged.decision_index].decision),
                    "signal": runtime.replay_entry_signal,
                    "planned_notional_usd": desired,
                },
            )
        return 0.0

    quantity = affordable_quantity(
        min(decision.quantity * (fillable / desired), fillable / max(fill, bar.o)),
        cash_usd=cash_usd,
        fill_price=fill,
        costs=costs,
        config=settings.risk,
    )
    executed = quantity * fill
    fee = costs.fee_usd(executed) if executed > 0 else 0.0
    if (
        quantity <= 0
        or executed < settings.risk.min_notional_usd
        or (settings.risk.market_mode is MarketMode.SPOT and executed + fee > cash_usd)
    ):
        runtime.ledger.decide(
            staged.intent_id,
            reason=TerminalReason.REJECTED_NOTIONAL,
            detail="the clamped entry is below the minimum notional",
        )
        decisions[staged.decision_index] = EntryDecision(
            pool_id=runtime.pool_id,
            ts=bar.ts,
            index=staged.index,
            decision=SizingDecision(
                approved=False,
                reason=SizingRejection.BELOW_MIN_NOTIONAL,
                detail="the clamped entry is below the minimum notional",
            ),
        )
        if runtime.recorder is not None and runtime.recorder.collecting:
            _observe(
                runtime,
                kind="riskRejected",
                phase="entry",
                index=staged.index,
                side=side,
                intent_id=staged.intent_id,
                detail="the clamped entry is below the minimum notional",
                evidence={
                    "decision": asdict(decisions[staged.decision_index].decision),
                    "signal": runtime.replay_entry_signal,
                    "planned_notional_usd": desired,
                    "fillable_usd": fillable,
                    "quantity": quantity,
                    "fill_price": fill,
                },
            )
        return 0.0

    stop_loss = strategy.stops.stop_loss
    distance = _stop_distance(stop_loss, fill, runtime.stop_loss_atr, staged.signal_index)
    stop_price: float | None = None
    if distance is not None and distance > 0:
        stop_price = fill - distance if side is PositionSide.LONG else fill + distance

    target_price: float | None = None
    take_profit = strategy.stops.take_profit
    if take_profit is not None:
        if isinstance(take_profit, RMultipleTarget):
            if stop_price is not None:
                reward = take_profit.r * abs(fill - stop_price)
                target_price = fill + reward if side is PositionSide.LONG else fill - reward
        else:
            target_distance = _stop_distance(
                take_profit, fill, runtime.take_profit_atr, staged.signal_index
            )
            if target_distance is not None:
                target_price = (
                    fill + target_distance if side is PositionSide.LONG else fill - target_distance
                )

    entry_slippage = (fill - bar.o) * quantity * side.sign
    planned_risk = abs(fill - stop_price) * quantity if stop_price is not None else None
    filled_fraction = executed / desired if desired > 0 else 1.0
    # Only new borrowing is attributed to this entry. A negative cash balance is
    # already funded by an earlier position's borrow, so it is not borrowed twice.
    borrowed_usd = (
        max(0.0, executed + fee - max(0.0, cash_usd)) if side is PositionSide.LONG else 0.0
    )
    borrowed_quantity = quantity if side is PositionSide.SHORT else 0.0

    runtime.ledger.decide(
        staged.intent_id,
        approved_notional_usd=desired,
        detail=f"approved after {decision.passes} sizing pass(es)",
    )
    runtime.ledger.fill(
        staged.intent_id,
        fill_price=fill,
        fill_notional_usd=executed,
        fees_usd=fee,
        slippage_usd=entry_slippage,
        filled_fraction=filled_fraction,
        detail=(
            "filled at the open"
            if filled_fraction == 1.0
            else f"clamped to {fillable:.2f} USD of the {desired:.2f} USD planned"
        ),
    )

    runtime.state.position = Position(
        pool_id=runtime.pool_id,
        entry_ts=bar.ts,
        entry_index=staged.index,
        entry_price=fill,
        quantity=quantity,
        entry_notional_usd=executed,
        entry_fees_usd=fee,
        entry_slippage_usd=entry_slippage,
        stop_price=stop_price,
        target_price=target_price,
        peak_high=bar.o if side is PositionSide.LONG else 0.0,
        risk_per_unit=abs(fill - stop_price) if stop_price is not None else None,
        planned_risk_usd=planned_risk,
        planned_notional_usd=desired,
        side=side,
        peak_low=bar.o if side is PositionSide.SHORT else 0.0,
        borrowed_usd=borrowed_usd,
        borrowed_quantity=borrowed_quantity,
    )
    runtime.state.stop_loss_price = stop_price
    runtime.state.target_price = target_price
    runtime.state.trailing_stop = None
    runtime.state.peak_high = bar.o if side is PositionSide.LONG else 0.0
    runtime.state.peak_low = bar.o if side is PositionSide.SHORT else 0.0
    if runtime.recorder is not None and runtime.recorder.collecting:
        runtime.replay_position_id = f"{staged.intent_id}:position"
        _observe(
            runtime,
            kind="entry",
            phase="entry",
            index=staged.index,
            side=side,
            price=fill,
            intent_id=staged.intent_id,
            detail="entry filled at the open",
            evidence={
                "signal": runtime.replay_entry_signal,
                "proposal": {"ts": staged.bar_ts, "candle_index": staged.index},
                "execution": {"ts": bar.ts, "candle_index": staged.index},
                "quantity": quantity,
                "planned_notional_usd": desired,
                "fillable_usd": fillable,
                "fill_notional_usd": executed,
                "filled_fraction": filled_fraction,
                "reference_price": bar.o,
                "fees_usd": fee,
                "slippage_usd": entry_slippage,
                "borrowed_usd": borrowed_usd,
                "borrowed_quantity": borrowed_quantity,
            },
        )
        _observe(
            runtime,
            kind="stopUpdated",
            phase="entry",
            index=staged.index,
            intent_id=staged.intent_id,
            detail="initial protection set from the entry fill",
            evidence={
                "source": "initial",
                "stop_loss_price": stop_price,
                "target_price": target_price,
                "trailing_stop": None,
                "effective_stop": _effective_stop(runtime.state),
                "signal": runtime.replay_entry_signal,
                "stop_distance": distance,
            },
        )
    return -(executed + fee) if side is PositionSide.LONG else executed - fee


def _refuse_entry(runtime: _PoolRuntime, staged: _StagedEntry, row: AllocationRow) -> None:
    """Record the portfolio's no, without touching the sizing answer."""
    constraint = row.constraint.value if row.constraint is not None else "capital"
    runtime.ledger.decide(
        staged.intent_id,
        reason=TerminalReason.REJECTED_CAPITAL,
        detail=f"{constraint}: {row.detail}",
    )
    if runtime.recorder is not None and runtime.recorder.collecting:
        _observe(
            runtime,
            kind="riskRejected",
            phase="allocation",
            index=staged.index,
            side=staged.side,
            intent_id=staged.intent_id,
            detail=f"{constraint}: {row.detail}",
            evidence={
                "allocation": asdict(row),
                "signal": runtime.replay_entry_signal,
                "status": "notEvaluated" if row.detail.startswith("not asked:") else "refused",
            },
        )


def _check_stops(
    runtime: _PoolRuntime,
    *,
    bar: Candle,
    index: int,
    settings: BacktestConfig,
    trades: list[Trade],
) -> float:
    """Check the stop (gap first) then the target. Returns the signed cash moved."""
    state = runtime.state
    # A rejected opening signal consumed no budget. A subsequent stop is a
    # distinct attempt, unless maintenance has already taken over the position.
    if state.position is None or state.liquidation_due:
        return 0.0
    position = state.position
    side = position.side
    stop_level = _effective_stop(state)
    target = state.target_price
    if side is PositionSide.LONG:
        stop_hit = stop_level is not None and bar.l <= stop_level
        target_hit = target is not None and bar.h >= target
    else:
        stop_hit = stop_level is not None and bar.h >= stop_level
        target_hit = target is not None and bar.l <= target

    if stop_hit and target_hit and position.entry_index < index:
        assert stop_level is not None and target is not None
        if (bar.o - stop_level) * side.sign <= 0:
            target_hit = False
        elif (bar.o - target) * side.sign >= 0:
            stop_hit = False
    if stop_hit and target_hit:
        state.ambiguous_bars += 1

    stop_first = settings.risk.ambiguous_bar_policy is AmbiguousBarPolicy.STOP_FIRST
    if runtime.recorder is not None and runtime.recorder.collecting:
        _observe(
            runtime,
            kind="riskCheck",
            phase="stops",
            index=index,
            detail="stop and target tested on the supplied OHLC candle",
            evidence={
                "operation": "stopTarget",
                "stop_loss_price": state.stop_loss_price,
                "trailing_stop": state.trailing_stop,
                "effective_stop": stop_level,
                "target_price": target,
                "stop_hit": stop_hit,
                "target_hit": target_hit,
                "ambiguous": stop_hit and target_hit,
                "policy": settings.risk.ambiguous_bar_policy.value,
                "open": bar.o,
                "high": bar.h,
                "low": bar.l,
            },
        )
    if stop_hit and (stop_first or not target_hit):
        assert stop_level is not None
        reference = min(bar.o, stop_level) if side is PositionSide.LONG else max(bar.o, stop_level)
        if side is PositionSide.LONG:
            trailing_binding = state.trailing_stop is not None and (
                state.stop_loss_price is None or state.trailing_stop >= state.stop_loss_price
            )
        else:
            trailing_binding = state.trailing_stop is not None and (
                state.stop_loss_price is None or state.trailing_stop <= state.stop_loss_price
            )
        exit_reason = ExitReason.TRAILING_STOP if trailing_binding else ExitReason.STOP_LOSS
        intent_id = runtime.ledger.propose(
            kind=IntentKind.EXIT,
            ts=bar.ts,
            index=index,
            desired_notional_usd=position.quantity * reference,
            detail=f"{exit_reason} touched inside the bar",
        )
        closed = _try_close(
            runtime,
            position,
            intent_id=intent_id,
            phase="stops",
            spot=settings.risk.market_mode is MarketMode.SPOT,
            bar=bar,
            index=index,
            reference_price=reference,
            reason=exit_reason,
            costs=settings.costs,
            stop_price=stop_level,
            gap_loss_usd=_gap_loss(side, stop_level, reference, position.quantity),
        )
        if closed is None:
            return 0.0
        trade, proceeds = closed
        trades.append(trade)
        _record_exit(runtime.ledger, intent_id, position, trade, detail="stop filled in this bar")
        _observe_exit(
            runtime,
            intent_id=intent_id,
            trade=trade,
            phase="stops",
            reference_price=reference,
            evidence={
                "stop_hit": stop_hit,
                "target_hit": target_hit,
                "policy": settings.risk.ambiguous_bar_policy.value,
            },
        )
        _clear(state)
        return proceeds
    if target_hit and target is not None:
        reference = max(bar.o, target) if side is PositionSide.LONG else min(bar.o, target)
        intent_id = runtime.ledger.propose(
            kind=IntentKind.EXIT,
            ts=bar.ts,
            index=index,
            desired_notional_usd=position.quantity * reference,
            detail="target touched inside the bar",
        )
        closed = _try_close(
            runtime,
            position,
            intent_id=intent_id,
            phase="stops",
            spot=settings.risk.market_mode is MarketMode.SPOT,
            bar=bar,
            index=index,
            reference_price=reference,
            reason=ExitReason.TAKE_PROFIT,
            costs=settings.costs,
            stop_price=stop_level,
        )
        if closed is None:
            return 0.0
        trade, proceeds = closed
        trades.append(trade)
        _record_exit(runtime.ledger, intent_id, position, trade, detail="target filled in this bar")
        _observe_exit(
            runtime,
            intent_id=intent_id,
            trade=trade,
            phase="stops",
            reference_price=reference,
            evidence={
                "stop_hit": stop_hit,
                "target_hit": target_hit,
                "policy": settings.risk.ambiguous_bar_policy.value,
            },
        )
        _clear(state)
        return proceeds
    return 0.0


def _update_trailing(runtime: _PoolRuntime, *, bar: Candle, index: int) -> None:
    state = runtime.state
    if state.position is None:
        return
    trailing = runtime.compiled.strategy.stops.trailing
    previous = state.trailing_stop
    if state.position.side is PositionSide.LONG:
        state.peak_high = max(state.peak_high, bar.h)
        if trailing is None:
            return
        if isinstance(trailing, PercentStop):
            candidate: float | None = state.peak_high * (1 - trailing.pct / 100)
        else:
            value = runtime.trailing_atr[index] if runtime.trailing_atr is not None else None
            candidate = state.peak_high - trailing.mult * value if value is not None else None
        if candidate is not None:
            state.trailing_stop = (
                candidate if state.trailing_stop is None else max(state.trailing_stop, candidate)
            )
        _observe_trailing(runtime, index=index, before=previous, candidate=candidate)
        return
    # A short trails above the lowest low, and only ever tightens downward.
    state.peak_low = bar.l if state.peak_low <= 0 else min(state.peak_low, bar.l)
    if trailing is None:
        return
    if isinstance(trailing, PercentStop):
        short_candidate: float | None = state.peak_low * (1 + trailing.pct / 100)
    else:
        value = runtime.trailing_atr[index] if runtime.trailing_atr is not None else None
        short_candidate = state.peak_low + trailing.mult * value if value is not None else None
    if short_candidate is not None:
        state.trailing_stop = (
            short_candidate
            if state.trailing_stop is None
            else min(state.trailing_stop, short_candidate)
        )
    _observe_trailing(runtime, index=index, before=previous, candidate=short_candidate)


def _observe_trailing(
    runtime: _PoolRuntime, *, index: int, before: float | None, candidate: float | None
) -> None:
    if runtime.recorder is None or not runtime.recorder.collecting:
        return
    state = runtime.state
    _observe(
        runtime,
        kind="stopUpdated",
        phase="trailing",
        index=index,
        detail="completed-candle trailing candidate, effective for subsequent stop checks",
        evidence={
            "source": "trailing",
            "before": before,
            "candidate": candidate,
            "after": state.trailing_stop,
            "changed": before != state.trailing_stop,
            "stop_loss_price": state.stop_loss_price,
            "target_price": state.target_price,
            "effective_stop": _effective_stop(state),
            "peak_high": state.peak_high,
            "peak_low": state.peak_low,
            "known_at_ts": runtime.bars[index].ts + runtime.compiled.base_timeframe.seconds,
        },
    )


def _signal_blocked(settings: BacktestConfig, *, close_ts: int) -> bool:
    return any(start <= close_ts < end for start, end in settings.entry_blocked_windows)


def _pending_fill_blocked(runtime: _PoolRuntime, settings: BacktestConfig, *, fill_ts: int) -> bool:
    """A window overlapping the pending entry's life drops its fill.

    An entry armed before a pause must not fill after the resume merely
    because the resume precedes its fill bar: the window overlapped the
    interval between the arming close and the fill open, so it is dropped.
    """
    armed_at = runtime.state.pending_entry_signal_ts
    if armed_at is None:
        return False
    return any(start < fill_ts and end > armed_at for start, end in settings.entry_blocked_windows)


def _close_phase(
    runtime: _PoolRuntime,
    *,
    bar: Candle,
    index: int,
    is_last: bool,
    decisions: list[EntryDecision],
    halted: bool = False,
    risk_state: RiskState = RiskState.ACTIVE,
    settings: BacktestConfig,
) -> None:
    """Evaluate exits and entries at the close. A window boundary is not a sale.

    `halted` blocks new entries and nothing else: a stop armed inside the bar has
    already been checked, and a position is never force-closed by a halt. A signal
    that fires while halted is recorded as `skippedHalted`, so the log shows the
    entry the account refused instead of pretending the strategy never asked.
    """
    state = runtime.state
    compiled = runtime.compiled
    stops = compiled.strategy.stops

    _observe_skipped_rules(runtime, index=index, holding=state.position is not None)
    if state.liquidation_due:
        return
    if state.position is not None:
        if _rule_at(runtime, "exit", index) is True:
            state.pending_exit = ExitReason.SIGNAL
            state.pending_exit_intent = runtime.ledger.propose(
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
            state.pending_exit_intent = runtime.ledger.propose(
                kind=IntentKind.EXIT,
                ts=bar.ts,
                index=index,
                desired_notional_usd=state.position.quantity * bar.c,
                detail="holding limit reached at the close",
            )
        if state.pending_exit_intent is not None:
            _observe(
                runtime,
                kind="pending",
                phase="close",
                index=index,
                intent_id=state.pending_exit_intent,
                detail="exit armed for the next pool-local open",
                evidence={
                    "action": "exit",
                    "reason": state.pending_exit,
                    "signal": runtime.replay_exit_signal,
                    "proposal": {"ts": bar.ts, "candle_index": index},
                },
            )
    elif (
        state.position is None
        and settings.entries_from_ts is not None
        and bar.ts < settings.entries_from_ts
    ):
        # Warm-up bars feed indicators only; no entry is evaluated for them.
        pass
    elif state.position is None:
        long_signal = _rule_at(runtime, "entry", index) is True
        short_signal = _rule_at(runtime, "shortEntry", index) is True
        suspended = _signal_blocked(settings, close_ts=bar.ts + compiled.base_timeframe.seconds)
        if (halted or suspended) and (long_signal or short_signal):
            for kind, fired in (("long", long_signal), ("short", short_signal)):
                if not fired:
                    continue
                intent_id = runtime.ledger.propose(
                    kind=IntentKind.ENTRY,
                    ts=bar.ts,
                    index=index,
                    detail=f"{kind} entry signalled while the account was {risk_state.value}",
                )
                runtime.ledger.decide(
                    intent_id,
                    reason=TerminalReason.SKIPPED_HALTED,
                    detail=(
                        "entries are suspended for this interval, so no entry was taken"
                        if suspended and not halted
                        else f"the account is {risk_state.value}, so no entry was taken"
                    ),
                )
                _observe(
                    runtime,
                    kind="riskRejected",
                    phase="close",
                    index=index,
                    side=PositionSide.LONG if kind == "long" else PositionSide.SHORT,
                    intent_id=intent_id,
                    detail=f"the account is {risk_state.value}",
                    evidence={
                        "reason": TerminalReason.SKIPPED_HALTED.value,
                        "risk_state": risk_state.value,
                    },
                )
        elif long_signal and short_signal:
            # Two opposite signals on one close is not a preference to guess at.
            # No position is taken, and the refusal is recorded like any other.
            decisions.append(
                EntryDecision(
                    pool_id=runtime.pool_id,
                    ts=bar.ts,
                    index=index,
                    decision=SizingDecision(
                        approved=False,
                        reason=SizingRejection.CONFLICTING_SIGNAL,
                        detail=(
                            "long and short entries signalled on the same close, so no "
                            "position was taken"
                        ),
                    ),
                )
            )
            _observe(
                runtime,
                kind="riskRejected",
                phase="close",
                index=index,
                detail="long and short entries fired on the same completed close",
                evidence={
                    "reason": SizingRejection.CONFLICTING_SIGNAL.value,
                    "long_signal": long_signal,
                    "short_signal": short_signal,
                },
            )
        elif long_signal:
            state.pending_entry = PositionSide.LONG
            state.pending_entry_signal_ts = bar.ts + compiled.base_timeframe.seconds
        elif short_signal:
            state.pending_entry = PositionSide.SHORT
            state.pending_entry_signal_ts = bar.ts + compiled.base_timeframe.seconds
        if state.pending_entry is not None:
            _observe(
                runtime,
                kind="pending",
                phase="close",
                index=index,
                side=state.pending_entry,
                detail="entry armed for the next pool-local open",
                evidence={"action": "entry", "signal": runtime.replay_entry_signal},
            )

    if is_last and state.pending_exit_intent is not None:
        runtime.ledger.unfilled(
            state.pending_exit_intent,
            reason=TerminalReason.UNFILLED_NO_BAR,
            detail="the data ended before the next open",
        )
        _observe(
            runtime,
            kind="pending",
            phase="close",
            index=index,
            intent_id=state.pending_exit_intent,
            detail="the data ended before the next open",
            evidence={"action": "exit", "status": TerminalReason.UNFILLED_NO_BAR.value},
        )
        state.pending_exit_intent = None
        state.pending_exit = None


def _marked_positions(runtimes: Sequence[_PoolRuntime]) -> float:
    """Open positions at their latest known close, signed: a short is a liability."""
    total = 0.0
    for runtime in runtimes:
        position = runtime.state.position
        if position is None:
            continue
        mark = runtime.last_close if runtime.last_close is not None else position.entry_price
        total += _position_value(position, mark)
    return total


def _portfolio_state(
    runtimes: Sequence[_PoolRuntime],
    *,
    cash_usd: float,
    equity_usd: float,
) -> PortfolioState:
    """What the portfolio holds right now, as the allocator asks about it."""
    open_positions = 0
    open_risk = 0.0
    gross = 0.0
    symbol_notional: dict[str, float] = {}
    group_risk: dict[str, float] = {}
    for runtime in runtimes:
        position = runtime.state.position
        if position is None:
            continue
        open_positions += 1
        mark = runtime.last_close if runtime.last_close is not None else position.entry_price
        value = abs(_position_value(position, mark))
        gross += value
        symbol_notional[runtime.symbol] = symbol_notional.get(runtime.symbol, 0.0) + value
        stop = _effective_stop(runtime.state)
        risk_usd = position.quantity * abs(position.entry_price - stop) if stop is not None else 0.0
        open_risk += risk_usd
        group_risk[runtime.symbol] = group_risk.get(runtime.symbol, 0.0) + risk_usd
    return PortfolioState(
        cash_usd=cash_usd,
        equity_usd=equity_usd,
        open_positions=open_positions,
        open_stop_risk_usd=open_risk,
        gross_exposure_usd=gross,
        symbol_notional=symbol_notional,
        group_risk=group_risk,
    )


def _accrue_financing(
    runtime: _PoolRuntime, *, bar: Candle, index: int, settings: BacktestConfig
) -> float:
    """Charge one bar's borrow on the open position. Returns the signed cash moved.

    A long borrows quote only for the part of the entry the cash could not cover;
    a short borrows the base it sold. The rate is per day, so a bar pays its own
    fraction of a day. Spot never borrows, so it never pays.
    """
    position = runtime.state.position
    if position is None:
        return 0.0
    rate = settings.risk.borrow_rate_bps_per_day / 10_000
    if rate <= 0:
        return 0.0
    borrowed_value = position.borrowed_usd + position.borrowed_quantity * bar.c
    if borrowed_value <= 0:
        return 0.0
    days = runtime.compiled.base_timeframe.seconds / 86_400
    cost = borrowed_value * rate * days
    runtime.state.position = replace(position, financing_usd=position.financing_usd + cost)
    _observe(
        runtime,
        kind="financing",
        phase="financing",
        index=index,
        detail="modelled borrow accrued for the held bar",
        evidence={
            "borrowed_value_usd": borrowed_value,
            "rate_per_day": rate,
            "days": days,
            "cost_usd": cost,
            "cash_delta_usd": -cost,
            "before_usd": position.financing_usd,
            "after_usd": runtime.state.position.financing_usd,
        },
    )
    return -cost


def _liquidation_check(
    runtimes: Sequence[_PoolRuntime],
    *,
    active: dict[str, tuple[Candle, int]],
    account: _Account,
    settings: BacktestConfig,
    trades: list[Trade],
    monitor: RiskMonitor | None = None,
    recorder: ReplayRecorder | None = None,
) -> float:
    """Cross-margin maintenance check at this bar's adverse extreme.

    Equity is compared against maintenance on gross exposure. A breach closes
    every open position that has a bar at this timestamp at its adverse extreme
    and charges the liquidation fee on execution. Obligations persist through
    absent bars and rejected quotes until the position can actually close.
    """
    if settings.risk.market_mode is not MarketMode.MARGIN:
        return 0.0
    open_positions = [
        (runtime, runtime.state.position)
        for runtime in runtimes
        if runtime.state.position is not None
    ]
    if not open_positions:
        return 0.0

    def adverse(runtime: _PoolRuntime, position: Position) -> float:
        item = active.get(runtime.pool_id)
        if item is None:
            return runtime.last_close if runtime.last_close is not None else position.entry_price
        bar = item[0]
        return bar.l if position.side is PositionSide.LONG else bar.h

    equity_at_extreme = account.cash + sum(
        _position_value(position, adverse(runtime, position))
        for runtime, position in open_positions
    )
    gross_at_extreme = sum(
        position.quantity * adverse(runtime, position) for runtime, position in open_positions
    )
    maintenance = settings.risk.maintenance_margin_pct / 100 * gross_at_extreme
    if recorder is not None and recorder.collecting:
        recorder.emit(
            kind="riskCheck",
            phase="liquidation",
            detail="cross-margin maintenance at adverse marks",
            evidence={
                "operation": "maintenance",
                "cash_usd": account.cash,
                "equity_at_extreme_usd": equity_at_extreme,
                "gross_at_extreme_usd": gross_at_extreme,
                "maintenance_usd": maintenance,
                "breached": equity_at_extreme < maintenance,
                "positions": [
                    {
                        "pool_id": runtime.pool_id,
                        "position_id": runtime.replay_position_id,
                        "side": position.side.value,
                        "quantity": position.quantity,
                        "mark_price": adverse(runtime, position),
                        "active": runtime.pool_id in active,
                        "mark_ts": active[runtime.pool_id][0].ts
                        if runtime.pool_id in active
                        else runtime.replay_mark_ts,
                    }
                    for runtime, position in open_positions
                ],
            },
        )
    breached = equity_at_extreme < maintenance
    if not breached and not any(r.state.liquidation_due for r, _ in open_positions):
        return 0.0

    released = 0.0
    for runtime, position in sorted(open_positions, key=lambda item: item[0].pool_id):
        item = active.get(runtime.pool_id)
        if breached:
            runtime.state.liquidation_due = True
        if item is None or not runtime.state.liquidation_due:
            continue
        bar, index = item
        reference = adverse(runtime, position)
        if runtime.state.pending_exit_intent is not None:
            runtime.ledger.unfilled(
                runtime.state.pending_exit_intent,
                reason=TerminalReason.UNFILLED_NO_BAR,
                detail="the position was liquidated before the exit could fill",
            )
            _observe(
                runtime,
                kind="pending",
                phase="liquidation",
                index=index,
                intent_id=runtime.state.pending_exit_intent,
                detail="the position was liquidated before the exit could fill",
                evidence={"action": "exit", "status": TerminalReason.UNFILLED_NO_BAR.value},
            )
            runtime.state.pending_exit_intent = None
        intent_id = runtime.ledger.propose(
            kind=IntentKind.EXIT,
            ts=bar.ts,
            index=index,
            desired_notional_usd=position.quantity * reference,
            detail="cross-margin maintenance was breached",
        )
        closed = _try_close(
            runtime,
            position,
            intent_id=intent_id,
            phase="liquidation",
            spot=False,
            bar=bar,
            index=index,
            reference_price=reference,
            reason=ExitReason.LIQUIDATION,
            costs=settings.costs,
            stop_price=_effective_stop(runtime.state),
        )
        if closed is None:
            if monitor is not None and breached:
                monitor.liquidation(
                    ts=bar.ts,
                    pool_id=runtime.pool_id,
                    equity_usd=equity_at_extreme,
                    maintenance_usd=maintenance,
                    gross_usd=gross_at_extreme,
                    filled=False,
                )
                if recorder is not None:
                    recorder.risk_events(monitor.events, phase="liquidation")
            continue
        trade, cash_delta = closed
        liquidation_fee = trade.exit_notional_usd * settings.risk.liquidation_fee_bps / 10_000
        if liquidation_fee > 0:
            trade = replace(
                trade,
                fees_usd=trade.fees_usd + liquidation_fee,
                pnl_usd=trade.pnl_usd - liquidation_fee,
            )
            cash_delta -= liquidation_fee
        trades.append(trade)
        _record_exit(
            runtime.ledger,
            intent_id,
            position,
            trade,
            detail="liquidated at the bar's adverse extreme",
        )
        _observe_exit(
            runtime,
            intent_id=intent_id,
            trade=trade,
            phase="liquidation",
            reference_price=reference,
            evidence={
                "equity_at_extreme_usd": equity_at_extreme,
                "maintenance_usd": maintenance,
                "gross_at_extreme_usd": gross_at_extreme,
                "liquidation_fee_usd": liquidation_fee,
            },
        )
        _clear(runtime.state)
        runtime.state.pending_exit = None
        released += cash_delta
        if monitor is not None and breached:
            monitor.liquidation(
                ts=bar.ts,
                pool_id=runtime.pool_id,
                equity_usd=equity_at_extreme,
                maintenance_usd=maintenance,
                gross_usd=gross_at_extreme,
            )
            if recorder is not None:
                recorder.risk_events(monitor.events, phase="liquidation")
    return released


def _kill_check(
    runtimes: Sequence[_PoolRuntime],
    *,
    active: dict[str, tuple[Candle, int]],
    settings: BacktestConfig,
    trades: list[Trade],
) -> float:
    """Close every open position at the open of the kill bar.

    The emergency stop is not a warning: the position leaves at the first price
    available after the order, which is the next bar's open, and it pays the same
    slippage and fee as any other exit. A pool with no bar at this timestamp is
    closed on its own next bar, so a kill can never invent a price.
    """
    released = 0.0
    for runtime in sorted(runtimes, key=lambda item: item.pool_id):
        position = runtime.state.position
        if position is None:
            continue
        item = active.get(runtime.pool_id)
        if item is None:
            continue
        bar, index = item
        if runtime.state.pending_exit_intent is not None:
            runtime.ledger.unfilled(
                runtime.state.pending_exit_intent,
                reason=TerminalReason.UNFILLED_NO_BAR,
                detail="the session was killed before the exit could fill",
            )
            _observe(
                runtime,
                kind="pending",
                phase="kill",
                index=index,
                intent_id=runtime.state.pending_exit_intent,
                detail="the session was killed before the exit could fill",
                evidence={"action": "exit", "status": TerminalReason.UNFILLED_NO_BAR.value},
            )
            runtime.state.pending_exit_intent = None
        intent_id = runtime.ledger.propose(
            kind=IntentKind.EXIT,
            ts=bar.ts,
            index=index,
            desired_notional_usd=position.quantity * bar.o,
            detail="the session's emergency stop fired",
        )
        closed = _try_close(
            runtime,
            position,
            intent_id=intent_id,
            phase="kill",
            spot=settings.risk.market_mode is MarketMode.SPOT,
            bar=bar,
            index=index,
            reference_price=bar.o,
            reason=ExitReason.RISK_HALT,
            costs=settings.costs,
            stop_price=_effective_stop(runtime.state),
        )
        if closed is None:
            continue
        trade, cash_delta = closed
        trades.append(trade)
        _record_exit(
            runtime.ledger,
            intent_id,
            position,
            trade,
            detail="flattened at the open after the kill switch",
        )
        _observe_exit(
            runtime, intent_id=intent_id, trade=trade, phase="kill", reference_price=bar.o
        )
        _clear(runtime.state)
        runtime.state.pending_exit = None
        released += cash_delta
    return released


def _observe_dropped_entry(runtime: _PoolRuntime, *, index: int) -> None:
    if (
        runtime.recorder is None
        or not runtime.recorder.collecting
        or runtime.state.pending_entry is None
    ):
        return
    _observe(
        runtime,
        kind="pending",
        phase="kill",
        index=index,
        side=runtime.state.pending_entry,
        detail="the kill switch discarded the entry armed at an earlier close",
        evidence={
            "action": "entry",
            "status": "droppedKilled",
            "signal": runtime.replay_entry_signal,
        },
    )


def run_compiled(
    compiled: CompiledStrategy,
    *,
    pool_id: str,
    config: BacktestConfig | None = None,
    recorder: ReplayRecorder | None = None,
) -> BacktestResult:
    """Fold a compiled strategy over its bars."""
    settings = config or BacktestConfig()
    strategy = compiled.strategy
    _validate_market_mode(strategy, settings)
    bars = compiled.bars
    runtime = _make_runtime(
        compiled, pool_id=pool_id, symbol=pool_id, settings=settings, recorder=recorder
    )
    account = _Account(settings.initial_equity_usd)
    trades: list[Trade] = []
    equity: list[EquityPoint] = []
    decisions: list[EntryDecision] = []
    high_water = settings.initial_equity_usd
    monitor = RiskMonitor(settings.risk, initial_equity_usd=settings.initial_equity_usd)
    if recorder is not None:
        recorder.start(initial_equity_usd=settings.initial_equity_usd)

    for index, bar in enumerate(bars):
        if recorder is not None:
            recorder.begin_frame(
                ts=bar.ts,
                timeframe_seconds=compiled.base_timeframe.seconds,
                active=[(pool_id, bar, index)],
            )
        held_at_open = runtime.state.position is not None
        killed_here = settings.kill_at_ts is not None and bar.ts >= settings.kill_at_ts

        account.cash += _fill_pending_exit(
            runtime, bar=bar, index=index, settings=settings, trades=trades
        )
        if killed_here:
            _observe_dropped_entry(runtime, index=index)
            account.cash += _kill_check(
                [runtime],
                active={pool_id: (bar, index)},
                settings=settings,
                trades=trades,
            )
            monitor.kill(ts=bar.ts, pool_id=pool_id)
            if recorder is not None:
                recorder.risk_events(monitor.events, phase="kill")

        staged: _StagedEntry | None = None
        if (
            not killed_here
            and runtime.state.pending_entry is not None
            and runtime.state.position is None
            and not _pending_fill_blocked(runtime, settings, fill_ts=bar.ts)
        ):
            staged = _stage_entry(
                runtime,
                bar=bar,
                index=index,
                settings=settings,
                cash_usd=account.cash,
                equity_usd=account.cash,
                high_water=high_water,
                decisions=decisions,
            )
        runtime.state.pending_entry = None
        runtime.state.pending_entry_signal_ts = None
        if staged is not None:
            account.cash += _apply_entry(
                runtime,
                staged,
                bar=bar,
                settings=settings,
                cash_usd=account.cash,
                decisions=decisions,
            )

        active = {pool_id: (bar, index)}
        if settings.risk.liquidation_before_stop:
            account.cash += _liquidation_check(
                [runtime],
                active=active,
                account=account,
                settings=settings,
                trades=trades,
                monitor=monitor,
                recorder=recorder,
            )
            account.cash += _check_stops(
                runtime, bar=bar, index=index, settings=settings, trades=trades
            )
        else:
            account.cash += _check_stops(
                runtime, bar=bar, index=index, settings=settings, trades=trades
            )
            account.cash += _liquidation_check(
                [runtime],
                active=active,
                account=account,
                settings=settings,
                trades=trades,
                monitor=monitor,
                recorder=recorder,
            )
        _update_trailing(runtime, bar=bar, index=index)
        account.cash += _accrue_financing(runtime, bar=bar, index=index, settings=settings)
        risk_equity = _risk_equity(account.cash, runtime, bar)
        risk_before = monitor.state
        monitor.observe(
            ts=bar.ts,
            equity_usd=risk_equity,
            high_water_usd=max(high_water, risk_equity),
        )
        _observe_risk(
            recorder,
            monitor,
            equity_usd=risk_equity,
            high_water_usd=max(high_water, risk_equity),
            settings=settings,
            before=risk_before,
        )
        _close_phase(
            runtime,
            bar=bar,
            index=index,
            is_last=(index == len(bars) - 1),
            decisions=decisions,
            halted=not monitor.can_enter(),
            risk_state=monitor.state,
            settings=settings,
        )

        position_value = (
            _position_value(runtime.state.position, bar.c)
            if runtime.state.position is not None
            else 0.0
        )
        marked = account.cash + position_value
        high_water = max(high_water, marked)
        equity.append(
            EquityPoint(
                ts=bar.ts,
                cash_usd=account.cash,
                position_usd=position_value,
                equity_usd=marked,
            )
        )
        runtime.last_close = bar.c
        runtime.replay_mark_ts = bar.ts

        if held_at_open or runtime.state.position is not None:
            runtime.state.bars_in_market += 1
        if recorder is not None:
            _observe_frame(
                recorder,
                [runtime],
                active=[(runtime, bar, index)],
                point=equity[-1],
                trades=trades,
                risk_state=monitor.state,
            )

    positions = _single_open_position(runtime)
    metrics = compute_metrics(
        trades,
        equity,
        open_positions=positions,
        initial_equity_usd=settings.initial_equity_usd,
        bars_in_market=runtime.state.bars_in_market,
        total_bars=len(bars),
        ambiguous_bars=runtime.state.ambiguous_bars,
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
        intents=tuple(runtime.ledger.records),
        ambiguous_bars=runtime.state.ambiguous_bars,
        bars=len(bars),
        bars_in_market=runtime.state.bars_in_market,
        warmup_bars=compiled.warmup_bars,
        start_ts=bars[0].ts if bars else None,
        end_ts=bars[-1].ts if bars else None,
        pool_ids=(pool_id,),
        allocation=(),
        risk_events=monitor.events,
        risk_state=monitor.state,
        open_positions=positions,
        terminal=_terminal_states([runtime], settings),
    )


def run_portfolio(
    strategy: Strategy,
    pools: Sequence[PoolSpec],
    *,
    config: BacktestConfig | None = None,
    allocation: AllocationConfig | None = None,
    recorder: ReplayRecorder | None = None,
) -> BacktestResult:
    """Fold one strategy over several pools on one merged timeline.

    Every pool keeps its own bars, indicators, position and ledger. What they
    share is cash, the marked equity curve and the allocator, so a bar on which
    two pools signal is answered once, in the policy's order, rather than by
    whichever pool the loop visited first.
    """
    settings = config or BacktestConfig()
    allocation_config = allocation or AllocationConfig()
    _validate_market_mode(strategy, settings)
    specs = tuple(pools)
    if not specs:
        raise ValueError("a portfolio run needs at least one pool")
    seen: set[str] = set()
    for spec in specs:
        if spec.pool_id in seen:
            raise ValueError(f"pool {spec.pool_id} appears twice in one portfolio")
        seen.add(spec.pool_id)
        if not spec.candles:
            raise ValueError(f"pool {spec.pool_id} has no bars")

    runtimes: list[_PoolRuntime] = []
    for spec in specs:
        try:
            compiled = compile_strategy(strategy, spec.candles)
        except ValueError as exc:
            raise ValueError(f"pool {spec.pool_id}: {exc}") from exc
        runtimes.append(
            _make_runtime(
                compiled,
                pool_id=spec.pool_id,
                symbol=spec.symbol or spec.pool_id,
                settings=settings,
                recorder=recorder,
            )
        )

    declared_rank = {spec.pool_id: rank for rank, spec in enumerate(specs)}

    by_ts: dict[int, list[tuple[_PoolRuntime, Candle, int]]] = {}
    for runtime in runtimes:
        for index, bar in enumerate(runtime.bars):
            by_ts.setdefault(bar.ts, []).append((runtime, bar, index))
    timeline = sorted(by_ts.items())
    for _ts, active in timeline:
        active.sort(key=lambda item: item[0].pool_id)

    account = _Account(settings.initial_equity_usd)
    trades: list[Trade] = []
    equity: list[EquityPoint] = []
    decisions: list[EntryDecision] = []
    allocation_rows: list[AllocationRow] = []
    high_water = settings.initial_equity_usd
    bars_in_market = 0
    monitor = RiskMonitor(settings.risk, initial_equity_usd=settings.initial_equity_usd)
    if recorder is not None:
        recorder.start(initial_equity_usd=settings.initial_equity_usd)

    for ts, active in timeline:
        if recorder is not None:
            recorder.begin_frame(
                ts=ts,
                timeframe_seconds=strategy.base_timeframe.seconds,
                active=[(runtime.pool_id, bar, index) for runtime, bar, index in active],
            )
        in_market_at_open = any(runtime.state.position is not None for runtime in runtimes)

        killed_here = settings.kill_at_ts is not None and ts >= settings.kill_at_ts

        for runtime, bar, index in active:
            account.cash += _fill_pending_exit(
                runtime, bar=bar, index=index, settings=settings, trades=trades
            )
        if killed_here:
            for runtime, _bar, index in active:
                _observe_dropped_entry(runtime, index=index)
            account.cash += _kill_check(
                runtimes,
                active={runtime.pool_id: (bar, index) for runtime, bar, index in active},
                settings=settings,
                trades=trades,
            )
            # one account-level event, because the kill is not about one pool
            monitor.kill(ts=ts)
            if recorder is not None:
                recorder.risk_events(monitor.events, phase="kill")

        equity_before = account.cash + _marked_positions(runtimes)
        staged: list[tuple[_PoolRuntime, Candle, _StagedEntry]] = []
        for runtime, bar, index in active:
            if (
                not killed_here
                and not any(item.state.liquidation_due for item in runtimes)
                and runtime.state.pending_entry is not None
                and runtime.state.position is None
                and not _pending_fill_blocked(runtime, settings, fill_ts=bar.ts)
            ):
                item = _stage_entry(
                    runtime,
                    bar=bar,
                    index=index,
                    settings=settings,
                    cash_usd=account.cash,
                    equity_usd=equity_before,
                    high_water=high_water,
                    decisions=decisions,
                )
                if item is not None:
                    staged.append((runtime, bar, item))
            runtime.state.pending_entry = None
            runtime.state.pending_entry_signal_ts = None

        if staged:
            candidates = [
                EntryCandidate(
                    pool_id=runtime.pool_id,
                    symbol=runtime.symbol,
                    planned_notional_usd=item.decision.notional_usd,
                    planned_risk_usd=item.decision.planned_risk_usd or 0.0,
                    trailing_median_volume_usd=trailing_median_volume(
                        runtime.bars,
                        item.signal_index,
                        allocation_config.liquidity_lookback_bars,
                    ),
                    declared_rank=declared_rank[runtime.pool_id],
                )
                for runtime, _bar, item in staged
            ]
            state = _portfolio_state(runtimes, cash_usd=account.cash, equity_usd=equity_before)
            outcome = allocate(
                candidates, config=allocation_config, state=state, risk=settings.risk
            )
            allocation_rows.extend(outcome.rows)
            if recorder is not None and recorder.collecting:
                for row in outcome.rows:
                    runtime = next(item[0] for item in staged if item[0].pool_id == row.pool_id)
                    item = next(item[2] for item in staged if item[0].pool_id == row.pool_id)
                    _observe(
                        runtime,
                        kind="riskCheck",
                        phase="allocation",
                        index=item.index,
                        side=item.side,
                        intent_id=item.intent_id,
                        detail=row.detail,
                        evidence={
                            "operation": "allocate",
                            "allocation": asdict(row),
                            "policy": allocation_config.document(),
                            "state_before_walk": asdict(state),
                            "status": "notEvaluated"
                            if row.detail.startswith("not asked:")
                            else "approved"
                            if row.taken
                            else "refused",
                        },
                    )
            due = {runtime.pool_id: (runtime, bar, item) for runtime, bar, item in staged}
            for row in outcome.rows:
                runtime, bar, item = due[row.pool_id]
                if row.taken:
                    account.cash += _apply_entry(
                        runtime,
                        item,
                        bar=bar,
                        settings=settings,
                        cash_usd=account.cash,
                        decisions=decisions,
                    )
                else:
                    _refuse_entry(runtime, item, row)

        active_by_pool = {runtime.pool_id: (bar, index) for runtime, bar, index in active}
        if settings.risk.liquidation_before_stop:
            account.cash += _liquidation_check(
                runtimes,
                active=active_by_pool,
                account=account,
                settings=settings,
                trades=trades,
                monitor=monitor,
                recorder=recorder,
            )
            for runtime, bar, index in active:
                account.cash += _check_stops(
                    runtime, bar=bar, index=index, settings=settings, trades=trades
                )
        else:
            for runtime, bar, index in active:
                account.cash += _check_stops(
                    runtime, bar=bar, index=index, settings=settings, trades=trades
                )
            account.cash += _liquidation_check(
                runtimes,
                active=active_by_pool,
                account=account,
                settings=settings,
                trades=trades,
                monitor=monitor,
                recorder=recorder,
            )
        for runtime, bar, index in active:
            _update_trailing(runtime, bar=bar, index=index)
        for runtime, bar, index in active:
            account.cash += _accrue_financing(runtime, bar=bar, index=index, settings=settings)
        # Mark each active pool at the close this bar produced, so the risk
        # controls read this bar and not the one before it.
        for runtime, bar, _index in active:
            runtime.last_close = bar.c
            runtime.replay_mark_ts = bar.ts
        risk_equity = account.cash + _marked_positions(runtimes)
        risk_before = monitor.state
        monitor.observe(
            ts=ts,
            equity_usd=risk_equity,
            high_water_usd=max(high_water, risk_equity),
        )
        _observe_risk(
            recorder,
            monitor,
            equity_usd=risk_equity,
            high_water_usd=max(high_water, risk_equity),
            settings=settings,
            before=risk_before,
        )
        for runtime, bar, index in active:
            _close_phase(
                runtime,
                bar=bar,
                index=index,
                is_last=(index == len(runtime.bars) - 1),
                decisions=decisions,
                halted=not monitor.can_enter(),
                risk_state=monitor.state,
                settings=settings,
            )

        position_value = _marked_positions(runtimes)
        marked = account.cash + position_value
        high_water = max(high_water, marked)
        equity.append(
            EquityPoint(
                ts=ts,
                cash_usd=account.cash,
                position_usd=position_value,
                equity_usd=marked,
            )
        )
        if in_market_at_open or any(runtime.state.position is not None for runtime in runtimes):
            bars_in_market += 1
        if recorder is not None:
            _observe_frame(
                recorder,
                runtimes,
                active=active,
                point=equity[-1],
                trades=trades,
                risk_state=monitor.state,
            )

    trades.sort(key=lambda trade: (trade.exit_ts, trade.pool_id, trade.entry_ts, trade.entry_index))
    records = [record for runtime in runtimes for record in runtime.ledger.records]
    records.sort(key=lambda record: (record.ts, record.pool_id))

    positions = _all_open_positions(runtimes)
    metrics = compute_metrics(
        trades,
        equity,
        open_positions=positions,
        initial_equity_usd=settings.initial_equity_usd,
        bars_in_market=bars_in_market,
        total_bars=len(timeline),
        ambiguous_bars=sum(runtime.state.ambiguous_bars for runtime in runtimes),
    )

    return BacktestResult(
        pool_id="portfolio",
        strategy_hash=strategy.strategy_hash(),
        risk_hash=settings.risk.config_hash(),
        engine_version=ENGINE_VERSION,
        base_timeframe=strategy.base_timeframe,
        initial_equity_usd=settings.initial_equity_usd,
        trades=tuple(trades),
        equity=tuple(equity),
        metrics=metrics,
        decisions=tuple(decisions),
        intents=tuple(records),
        ambiguous_bars=sum(runtime.state.ambiguous_bars for runtime in runtimes),
        bars=len(timeline),
        bars_in_market=bars_in_market,
        warmup_bars=max(runtime.compiled.warmup_bars for runtime in runtimes),
        start_ts=timeline[0][0] if timeline else None,
        end_ts=timeline[-1][0] if timeline else None,
        pool_ids=tuple(sorted(runtime.pool_id for runtime in runtimes)),
        allocation=tuple(allocation_rows),
        risk_events=monitor.events,
        risk_state=monitor.state,
        open_positions=positions,
        terminal=_terminal_states(runtimes, settings),
    )


def run_backtest(
    strategy: Strategy,
    candles: list[Candle],
    *,
    pool_id: str,
    config: BacktestConfig | None = None,
    recorder: ReplayRecorder | None = None,
) -> BacktestResult:
    """Compile and run in one call, for the CLI and the API."""
    compiled = compile_strategy(strategy, candles)
    return run_compiled(compiled, pool_id=pool_id, config=config, recorder=recorder)
