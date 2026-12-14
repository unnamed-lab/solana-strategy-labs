"""The fold a paper session runs: the backtester, over the session's own bars.

This module exists so there is exactly one place that turns a session's stored
bars into trades, equity and a risk log. The tick calls it, the verify route
calls it, and the tests call it, so "replay verified" is a comparison between two
runs of the same function rather than between the engine and a re-implementation
of it.

The fold is pure: the bars come from the store, the clock comes from the caller,
and nothing here reads the network or the wall clock.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from strategy_lab.engine.loop import (
    ENGINE_VERSION,
    BacktestConfig,
    BacktestResult,
    PoolSpec,
    run_backtest,
    run_portfolio,
)
from strategy_lab.engine.types import OpenPosition
from strategy_lab.ingest.models import Candle
from strategy_lab.paper.models import PaperSession
from strategy_lab.risk.config import RiskState

__all__ = ["PaperFold", "fold_session", "replay_hash"]


@dataclass(frozen=True, slots=True)
class PaperFold:
    """What one fold produced, in the shapes the store and the API use."""

    trades: tuple[dict[str, Any], ...] = ()
    equity: tuple[dict[str, Any], ...] = ()
    risk_events: tuple[dict[str, Any], ...] = ()
    positions: tuple[dict[str, Any], ...] = ()
    state: RiskState = RiskState.ACTIVE
    bars: int = 0
    last_bar_ts: int | None = None

    @property
    def equity_usd(self) -> float:
        return 0.0 if not self.equity else float(self.equity[-1]["equity_usd"])

    @property
    def financing_usd(self) -> float:
        return sum(float(p.get("financing_usd") or 0.0) for p in (*self.trades, *self.positions))

    def replay_hash(self) -> str:
        return replay_hash(self.trades, self.equity, self.risk_events, self.positions)


def fold_session(session: PaperSession, bars: dict[str, list[Candle]]) -> PaperFold:
    """Run the session's strategy over the bars it has stored.

    A pool with no bars yet is left out of the fold rather than filled with
    nothing: the engine refuses a pool it cannot compile, and inventing a bar
    would be the one mistake this project exists to avoid.
    """
    if session.config.forward is not None:
        raise ValueError("A forward session requires its recorded entry eligibility")
    if session.config.engine_version != ENGINE_VERSION:
        raise ValueError("Use the original engine for this session or start a new experiment")
    present = [
        PoolSpec(
            pool_id=pool_id,
            candles=tuple(bars.get(pool_id, ())),
            symbol=session.config.symbols.get(pool_id),
        )
        for pool_id in session.config.pools
    ]
    runnable = [spec for spec in present if spec.candles]
    if not runnable:
        return PaperFold()

    config = BacktestConfig(
        initial_equity_usd=session.config.initial_equity_usd,
        costs=session.config.costs,
        risk=session.config.risk,
        kill_at_ts=session.kill_at_ts,
    )
    result = _run(session, runnable, config=config)
    return PaperFold(
        trades=tuple(asdict(trade) for trade in result.trades),
        equity=tuple(asdict(point) for point in result.equity),
        risk_events=tuple(
            {**event.document(run_id=None), "session_id": session.id}
            for event in result.risk_events
        ),
        positions=tuple(_position_document(position) for position in result.open_positions),
        state=result.risk_state,
        bars=result.bars,
        last_bar_ts=result.end_ts,
    )


def _position_document(position: OpenPosition) -> dict[str, Any]:
    """The honest columns of an open position, without the perp fields we do not model."""
    return {
        "pool_id": position.pool_id,
        "entry_ts": position.entry_ts,
        "side": position.side.value,
        "quantity": position.quantity,
        "entry_price": position.entry_price,
        "notional_usd": position.notional_usd,
        "mark_price": position.mark_price,
        "unrealised_pnl_usd": position.unrealised_pnl_usd,
        "stop_price": position.stop_price,
        "target_price": position.target_price,
        "borrowed_usd": position.borrowed_usd,
        "financing_usd": position.financing_usd,
    }


def replay_hash(
    trades: Sequence[Mapping[str, Any]],
    equity: Sequence[Mapping[str, Any]],
    risk_events: Sequence[Mapping[str, Any]],
    positions: Sequence[Mapping[str, Any]] = (),
) -> str:
    """The replay must reproduce every trade, mark, halt and remaining position."""
    payload = {
        "positions": [dict(position) for position in positions],
        "trades": [dict(trade) for trade in trades],
        "equity": [dict(point) for point in equity],
        "risk_events": [dict(event) for event in risk_events],
    }
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _run(
    session: PaperSession,
    runnable: list[PoolSpec],
    *,
    config: BacktestConfig,
) -> BacktestResult:
    """One pool uses the single-pool loop; several use the portfolio loop.

    The choice is made from the session's declared pools, not from how many have
    bars today, so a session cannot change code path mid-flight when a pool goes
    quiet and come back on a different one.
    """
    if len(session.config.pools) == 1:
        only = runnable[0]
        return run_backtest(
            session.config.strategy,
            list(only.candles),
            pool_id=only.pool_id,
            config=config,
        )
    return run_portfolio(
        session.config.strategy,
        runnable,
        config=config,
        allocation=session.config.allocation,
    )
