"""What a route may ask a paper session to do, and nothing more.

Creating a session copies the closed bars the cache already holds and folds them
once, so the first screen a user sees has a curve instead of an empty box. No
network call happens on a public endpoint: the session starts from what the demo
has already seeded, and the worker is what keeps it current. That is also the
budget rule, because a public create that fetched thirty days per pool would let
anyone spend the Analyst key.

Pause, resume and kill are the only transitions, and each writes a lifecycle
event so the log explains the state rather than leaving a reader to infer it.
"""

from __future__ import annotations

from dataclasses import dataclass

from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.paper.fold import PaperFold, fold_session, replay_hash
from strategy_lab.paper.forward import ForwardError, ForwardSessions
from strategy_lab.paper.models import (
    ForwardStart,
    PaperConfig,
    PaperSession,
    PaperStatus,
    SpotMarket,
    session_id,
)
from strategy_lab.paper.store import PaperStore
from strategy_lab.paper.sync import DEFAULT_LOOKBACK_DAYS, settled_bars
from strategy_lab.paper.tick import TickReport, tick_session
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.schema import Strategy

__all__ = [
    "ForwardError",
    "ForwardSessions",
    "ForwardStart",
    "PaperError",
    "SessionStart",
    "SpotMarket",
    "VerifyReport",
    "create_session",
    "kill_session",
    "pause_session",
    "resume_session",
    "verify_session",
]


class PaperError(RuntimeError):
    """A request the paper layer refuses, with a sentence a user can act on."""


@dataclass(frozen=True, slots=True)
class SessionStart:
    session: PaperSession
    report: TickReport


@dataclass(frozen=True, slots=True)
class VerifyReport:
    session_id: str
    verified: bool
    bars: int
    trades: int
    first_difference: str | None


def create_session(
    *,
    store: PaperStore,
    cache: CandleCache,
    strategy: Strategy,
    risk: RiskConfig,
    costs: CostModel,
    allocation: AllocationConfig,
    initial_equity_usd: float,
    pool_ids: list[str],
    symbols: dict[str, str | None],
    now: int,
    nonce: str,
    owner: str | None = None,
) -> SessionStart:
    """Create the session, snapshot the cached bars and fold once."""
    unique: list[str] = []
    for pool_id in pool_ids:
        if pool_id not in unique:
            unique.append(pool_id)
    if not unique:
        raise PaperError("A paper session needs at least one pool.")

    timeframe = strategy.base_timeframe
    # Snapshot the window the session will actually fold, not everything the cache
    # has ever seen. A public create that copied the whole series would let one
    # request write tens of thousands of rows, and a session older than this window
    # is not what the Paper screen shows.
    since = now - DEFAULT_LOOKBACK_DAYS * 86_400
    snapshot = {
        pool_id: settled_bars(cache, pool_id, timeframe, start=since, now=now) for pool_id in unique
    }
    missing = [pool_id for pool_id in unique if not snapshot[pool_id]]
    if missing:
        listed = ", ".join(missing[:5])
        raise PaperError(
            f"{len(missing)} pool(s) have no settled {timeframe.value} bars: {listed}. "
            "Wait for the interval to settle or seed the missing history."
        )

    config = PaperConfig(
        strategy=strategy,
        risk=risk,
        costs=costs,
        allocation=allocation,
        initial_equity_usd=initial_equity_usd,
        pools=tuple(unique),
        symbols={pool_id: symbols.get(pool_id) for pool_id in unique},
    )
    created = PaperSession(
        id=session_id(nonce=nonce),
        status=PaperStatus.STARTING,
        config=config,
        created_at=now,
        started_at=now,
        last_tick_at=None,
        paused_at=None,
        killed_at=None,
        kill_at_ts=None,
        owner=owner,
    )
    with store.transaction():
        store.create(created)
        for pool_id in unique:
            store.append_bars(created.id, pool_id, snapshot[pool_id], observed_at=now)
        store.append_events(
            created.id,
            [
                {
                    "ts": now,
                    "kind": "system",
                    "message": "session created",
                    "detail": f"{len(unique)} pool(s), {initial_equity_usd:.2f} USD",
                    "severity": "info",
                }
            ],
        )
    report = tick_session(store, created, now=now)
    # the first tick is what makes a starting session running, so return the row
    # it wrote rather than the one it read
    return SessionStart(session=report.session, report=report)


def pause_session(store: PaperStore, session: PaperSession, *, now: int) -> PaperSession:
    if session.status is not PaperStatus.RUNNING:
        raise PaperError(
            f"Only a running session can be paused, and this one is {session.status.value}."
        )
    store.set_status(session.id, PaperStatus.PAUSED, paused_at=now)
    store.append_events(
        session.id,
        [
            {
                "ts": now,
                "kind": "system",
                "message": "session paused",
                "detail": "it stops ingesting bars; on resume it catches up and folds them",
                "severity": "info",
            }
        ],
    )
    return store.get(session.id) or session


def resume_session(store: PaperStore, session: PaperSession, *, now: int) -> PaperSession:
    if session.status is not PaperStatus.PAUSED:
        raise PaperError(
            f"Only a paused session can be resumed, and this one is {session.status.value}."
        )
    store.set_status(session.id, PaperStatus.RUNNING)
    store.clear_pause(session.id)
    store.append_events(
        session.id,
        [
            {
                "ts": now,
                "kind": "system",
                "message": "session resumed",
                "detail": "the bars that closed while it was paused are folded on the next tick",
                "severity": "info",
            }
        ],
    )
    return store.get(session.id) or session


def kill_session(store: PaperStore, session: PaperSession, *, now: int) -> PaperSession:
    """Emergency stop: terminal, and the flatten lands at the next open."""
    if session.status in {PaperStatus.KILLED, PaperStatus.STOPPED}:
        raise PaperError(f"This session is already {session.status.value}.")
    store.set_status(
        session.id,
        PaperStatus.KILLED,
        killed_at=now,
        kill_at_ts=now,
    )
    store.append_events(
        session.id,
        [
            {
                "ts": now,
                "kind": "system",
                "message": "session killed",
                "detail": (
                    "every open position closes at the first open after this moment; "
                    "no further entry is taken"
                ),
                "severity": "halt",
            }
        ],
    )
    return store.get(session.id) or session


def verify_session(store: PaperStore, session: PaperSession, *, now: int) -> VerifyReport:
    """Recompute the fold and compare it with what the store already holds.

    The comparison is over trades, equity and the risk log, which is what a
    replay is about. Lifecycle events are a record of ticks, not of the strategy,
    so they are not part of the hash.
    """
    # A caller can still hold the pre-tick row. Compare against the session at
    # the start of this verification, not the caller's last observed heartbeat.
    snapshot = store.get(session.id)
    if snapshot is None:
        raise PaperError("Paper session no longer exists.")
    bars = store.read_bars(session.id)
    fresh = fold_session(snapshot, bars)
    difference: str | None
    with store.transaction():
        # Do not hold SQLite's writer lock during the fold. A concurrent append
        # invalidates our result, not any newer verification another caller saved.
        same_input = store.bar_count(session.id) == sum(map(len, bars.values()))
        if not same_input or store.get(session.id) != snapshot:
            difference = "The session changed during verification. Retry with the latest snapshot."
        else:
            difference = _compare_published(store, session.id, fresh)
            store.save_replay(
                session.id,
                verified=difference is None,
                bars=fresh.bars,
                trades=len(fresh.trades),
                first_difference=difference,
                checked_at=now,
            )
    return VerifyReport(
        session_id=session.id,
        verified=difference is None,
        bars=fresh.bars,
        trades=len(fresh.trades),
        first_difference=difference,
    )


def _compare_published(store: PaperStore, sid: str, fresh: PaperFold) -> str | None:
    """Read all published evidence under the same lock as the verification write."""
    positions = store.read_positions(sid)
    if list(fresh.positions) != positions:
        return "terminal positions differ"
    trades = store.read_trades(sid)
    equity = store.read_equity(sid)
    events = store.read_risk_events(sid)
    if fresh.replay_hash() == replay_hash(trades, equity, events, positions):
        return None
    return _first_difference(
        stored_trades=trades,
        fresh_trades=list(fresh.trades),
        stored_equity=equity,
        fresh_equity=list(fresh.equity),
        stored_events=events,
        fresh_events=list(fresh.risk_events),
    )


def _first_difference(
    *,
    stored_trades: list[dict[str, object]],
    fresh_trades: list[dict[str, object]],
    stored_equity: list[dict[str, object]],
    fresh_equity: list[dict[str, object]],
    stored_events: list[dict[str, object]],
    fresh_events: list[dict[str, object]],
) -> str:
    for index, (was, now) in enumerate(zip(stored_trades, fresh_trades, strict=False)):
        if was != now:
            return f"trade {index} differs: stored pnl {was.get('pnl_usd')} -> {now.get('pnl_usd')}"
    if len(stored_trades) != len(fresh_trades):
        return f"trades stored {len(stored_trades)} -> replayed {len(fresh_trades)}"
    for index, (was, now) in enumerate(zip(stored_equity, fresh_equity, strict=False)):
        if was != now:
            return (
                f"equity point {index} differs: stored {was.get('equity_usd')} -> "
                f"{now.get('equity_usd')}"
            )
    if len(stored_equity) != len(fresh_equity):
        return f"equity points stored {len(stored_equity)} -> replayed {len(fresh_equity)}"
    for index, (was, now) in enumerate(zip(stored_events, fresh_events, strict=False)):
        if was != now:
            return f"risk event {index} differs: stored {was.get('rule')} -> {now.get('rule')}"
    return f"risk events stored {len(stored_events)} -> replayed {len(fresh_events)}"
