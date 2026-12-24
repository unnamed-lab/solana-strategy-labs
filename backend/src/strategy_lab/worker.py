"""The paper worker: one tick every ten seconds over every session that can move.

A tick is: fetch the bars that closed since the last one, fold the session's
snapshot, write what changed. The fold is the same call the backtester makes, so
"a restart changes nothing" is true because nothing is carried between ticks.

The worker never places an order and never holds a key. Its only external effect
is a CoinGecko read, and only for the bars a session is missing, which on a
seeded cache is usually zero calls.

Run it with `pnpm worker`, or once with `pnpm worker --once` from a test.
"""

from __future__ import annotations

import argparse
import asyncio
import signal
import sys
import time
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import dataclass, field

import structlog

from strategy_lab.config import get_settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.paper.models import PaperSession, PaperStatus
from strategy_lab.paper.store import PaperStore
from strategy_lab.paper.sync import SyncSummary, sync_session
from strategy_lab.paper.tick import TickReport, tick_session
from strategy_lab.store import connect

# Imported lazily in the loop below: the executor pulls the optional ml
# extra only when a training job is actually claimed.

__all__ = ["TICK_SECONDS", "WorkerTick", "main", "tick_all"]

TICK_SECONDS = 10
log = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class WorkerTick:
    session_id: str
    synced: SyncSummary
    report: TickReport | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class TickBatch:
    now: int
    ticks: tuple[WorkerTick, ...] = field(default_factory=tuple)

    @property
    def new_bars(self) -> int:
        return sum(tick.synced.new_bars for tick in self.ticks)

    @property
    def api_calls(self) -> int:
        return sum(tick.synced.api_calls for tick in self.ticks)


def _due(store: PaperStore, session: PaperSession) -> bool:
    """Which sessions this tick should advance, and why.

    Running and starting sessions always. A paused one does not ingest, so it is
    left alone entirely. A killed one keeps going until its flatten has landed,
    because "close at the next open" needs the next open to exist.
    """
    if session.status in {PaperStatus.STARTING, PaperStatus.RUNNING}:
        return True
    if session.status is PaperStatus.KILLED:
        return session.needs_flatten(
            store.last_bar_ts(session.id), has_inventory=bool(store.read_positions(session.id))
        )
    return False


def _ingests(session: PaperSession) -> bool:
    return session.status in {PaperStatus.STARTING, PaperStatus.RUNNING, PaperStatus.KILLED}


async def tick_all(
    *,
    store: PaperStore,
    cache: CandleCache,
    client: CoinGeckoClient | None,
    now: int,
    lookback_days: int = 30,
    limit: int = 200,
) -> TickBatch:
    """One pass over the sessions that can move. Never raises for one session."""
    ticks: list[WorkerTick] = []
    for session in store.recent(limit=limit):
        if not _due(store, session):
            continue
        synced = SyncSummary()
        if client is not None and _ingests(session):
            try:
                synced = await sync_session(
                    store, session, client=client, cache=cache, now=now, lookback_days=lookback_days
                )
            except Exception as exc:
                synced = SyncSummary(errors=(str(exc),))
        try:
            report = tick_session(
                store,
                session,
                now=now,
                new_bars=synced.new_bars,
                feed_error=None if not synced.failed else "; ".join(synced.errors),
            )
        except Exception as exc:
            with store.transaction():
                # An older failed tick must not undo a control or a newer heartbeat.
                if store.get(session.id) == session:
                    store.set_status(session.id, PaperStatus.ERROR, error=str(exc))
                    store.append_events(
                        session.id,
                        [
                            {
                                "ts": now,
                                "kind": "system",
                                "message": "the tick failed",
                                "detail": str(exc),
                                "severity": "halt",
                            }
                        ],
                    )
            log.exception("paper tick failed", session=session.id)
            ticks.append(WorkerTick(session_id=session.id, synced=synced, error=str(exc)))
            continue
        ticks.append(WorkerTick(session_id=session.id, synced=synced, report=report))
    return TickBatch(now=now, ticks=tuple(ticks))


async def _loop(*, once: bool, interval: int) -> int:
    settings = get_settings()
    connection = connect(settings.db_file)
    store = PaperStore(connection)
    cache = CandleCache(connection)
    client = CoinGeckoClient(
        settings,
        cache=cache,
        ledger=ApiLedger(connection),
    )
    stopping = asyncio.Event()
    from strategy_lab.modellab.store import initialise as initialise_modellab

    initialise_modellab(connection)

    def _stop(*_: object) -> None:
        stopping.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        with suppress(ValueError, OSError):
            signal.signal(sig, _stop)

    try:
        while not stopping.is_set():
            batch = await tick_all(store=store, cache=cache, client=client, now=int(time.time()))
            log.info(
                "paper tick",
                sessions=len(batch.ticks),
                new_bars=batch.new_bars,
                api_calls=batch.api_calls,
            )
            try:
                from strategy_lab.modellab.executor import run_next_training_job

                outcome = run_next_training_job(
                    connection,
                    models_dir=settings.cache_dir / "models",
                    now=int(time.time()),
                )
                if outcome.status != "idle":
                    log.info("model lab job", status=outcome.status, job_id=outcome.job_id)
            except Exception:
                log.exception("model lab job pass failed")
            if once:
                return 0
            try:
                await asyncio.wait_for(stopping.wait(), timeout=interval)
            except TimeoutError:
                continue
    finally:
        connection.close()
    return 0


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategy_lab.worker", description=__doc__)
    parser.add_argument("--once", action="store_true", help="run a single tick and exit")
    parser.add_argument("--interval", type=int, default=TICK_SECONDS, help="seconds between ticks")
    args = parser.parse_args(list(argv) if argv is not None else None)
    return asyncio.run(_loop(once=args.once, interval=args.interval))


if __name__ == "__main__":  # pragma: no cover - process entry point
    sys.exit(main())
