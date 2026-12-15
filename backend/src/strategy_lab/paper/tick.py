"""One tick of a paper session: fold the stored bars, then write what changed.

A tick does three things in this order, and the order is the contract.

First it folds the session's own bar snapshot with the same engine the
backtester uses. Then it decides whether the feed is stale, from the age of the
newest stored bar rather than from the clock the tick happened to run at. Then
it writes the fold, the session row and any lifecycle event in one transaction,
so a reader never sees a new equity point beside an old status.

Nothing here fetches. Ingesting the bars that closed since the last tick is
`paper/sync.py`, which the worker calls before this; a tick over the bars a
session already has is a complete, honest operation and is what the tests run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from strategy_lab.paper.fold import PaperFold, fold_session
from strategy_lab.paper.models import PaperSession, PaperStatus
from strategy_lab.paper.store import PaperStore
from strategy_lab.risk.config import RiskState

__all__ = ["TickReport", "feed_status", "next_bar_at", "tick_session"]

FEED_EVENT_KIND = "feed"


@dataclass(frozen=True, slots=True)
class TickReport:
    session: PaperSession
    fold: PaperFold = field(default_factory=PaperFold)
    new_bars: int = 0
    events: tuple[dict[str, Any], ...] = ()
    stale: bool = False
    write: bool = True


def next_bar_at(*, now: int, timeframe_seconds: int) -> int:
    """When the bar now forming closes. The clock the Paper screen counts down."""
    return (now // timeframe_seconds + 1) * timeframe_seconds


def feed_status(*, age_seconds: int | None, timeframe_seconds: int) -> str:
    """Fresh inside two bars, stale after that, unknown with no bar at all."""
    if age_seconds is None:
        return "unknown"
    return "fresh" if age_seconds <= 2 * timeframe_seconds else "stale"


def _is_stale(session: PaperSession, last_bar_ts: int | None, now: int | None) -> bool:
    if last_bar_ts is None or now is None:
        return False
    seconds = session.config.strategy.base_timeframe.seconds
    return now - last_bar_ts > 2 * seconds


def tick_session(
    store: PaperStore,
    session: PaperSession,
    *,
    now: int,
    new_bars: int = 0,
    feed_error: str | None = None,
) -> TickReport:
    """Fold and persist one tick. A session that cannot move is left untouched."""
    if session.status is PaperStatus.PAUSED:
        return TickReport(session=session, write=False)
    if not session.is_live() and not session.needs_flatten(
        store.last_bar_ts(session.id), has_inventory=bool(store.read_positions(session.id))
    ):
        return TickReport(session=session, write=False)

    bars = store.read_bars(session.id)
    fold = fold_session(session, bars)
    if not fold.bars and store.read_equity(session.id):
        # An empty source is not a new account. Retain the published history.
        store.invalidate_replay(session.id)
        return TickReport(session=session, stale=True, write=False)
    seconds = session.config.strategy.base_timeframe.seconds
    stale = fold.bars > 0 and _is_stale(session, fold.last_bar_ts, now)
    events: list[dict[str, Any]] = []

    if session.status is PaperStatus.STARTING:
        events.append(_event(now, "system", "session started", f"{fold.bars} bar(s) folded"))
    if feed_error is not None:
        events.append(_event(now, FEED_EVENT_KIND, "feed error", feed_error))
    if stale:
        events.append(
            _event(
                now,
                FEED_EVENT_KIND,
                "the feed is stale",
                f"No new bar for more than {2 * seconds // 60} minutes. Marks may be stale.",
            )
        )

    with store.transaction():
        # Fetching and folding can overlap a control or another worker. Check
        # the append-only input and lifecycle again under the writer lock.
        current = store.get(session.id)
        if (
            current is None
            or current.status != session.status
            or current.kill_at_ts != session.kill_at_ts
            or (current.last_tick_at is not None and current.last_tick_at > now)
            or store.bar_count(session.id) != sum(map(len, bars.values()))
        ):
            return TickReport(session=current or session, write=False)
        store.publish_derived(
            session.id,
            trades=fold.trades,
            equity=fold.equity,
            risk_events=fold.risk_events,
            positions=fold.positions,
        )
        store.append_events(session.id, events)
        store.touch(session.id, now=now)
        if new_bars > 0:
            # a replay badge must not survive the data it was checked against
            store.invalidate_replay(session.id)
        if session.status is PaperStatus.STARTING:
            store.set_status(session.id, PaperStatus.RUNNING)

    updated = store.get(session.id) or session
    return TickReport(
        session=updated,
        fold=fold,
        new_bars=new_bars,
        events=tuple(events),
        stale=stale,
    )


def _event(ts: int, kind: str, message: str, detail: str | None) -> dict[str, Any]:
    severity = "warning" if kind == FEED_EVENT_KIND and "stale" in message else "info"
    return {
        "ts": ts,
        "kind": kind,
        "message": message,
        "detail": detail,
        "severity": severity,
    }


def state_for_report(*, state: RiskState, stale: bool) -> RiskState:
    """The state a screen shows: a stale feed outranks an active account.

    The fold has no idea whether the network is up, so a dead feed is reported
    here rather than invented inside the engine.
    """
    if stale and state is RiskState.ACTIVE:
        return RiskState.STALE_FEED
    return state
