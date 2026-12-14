"""Bring a session's bars up to the last closed bar, and no further.

A session asks for the interval it is missing, per pool, and copies what comes
back into its own snapshot. Two properties matter and both come from the data
layer rather than from this module: only settled bars are ever requested or
stored, and a range that reaches into the bar still forming is clamped back, so a
pool with no new bar due costs no call at all.

A failure on one pool is reported and does not stop the others. A tick with a
failed feed still folds the bars the session already has, which is why the Paper
screen can show a stale banner with a live equity curve behind it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CLOSE_GRACE_SECONDS, CoinGeckoClient, Purpose
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.paper.models import PaperSession
from strategy_lab.paper.store import PaperStore

__all__ = ["PoolSync", "SyncSummary", "settled_bars", "sync_session"]

# A session created today still wants the history that makes its first screen
# worth opening. Thirty days of 15m bars is 2,880 rows per pool, a handful of
# pages, and it is the window the demo seeds.
DEFAULT_LOOKBACK_DAYS = 30


def settled_bars(
    cache: CandleCache, pool_id: str, timeframe: Timeframe, *, start: int, now: int
) -> list[Candle]:
    """Use the same settlement rule on creation and refresh, even for cached data."""
    last_open = now - timeframe.seconds - CLOSE_GRACE_SECONDS
    return cache.read_candles(pool_id, timeframe, start=start, end=last_open + 1)


@dataclass(frozen=True, slots=True)
class PoolSync:
    pool_id: str
    new_bars: int
    api_calls: int
    last_bar_ts: int | None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class SyncSummary:
    pools: tuple[PoolSync, ...] = ()
    new_bars: int = 0
    api_calls: int = 0
    errors: tuple[str, ...] = field(default_factory=tuple)

    @property
    def failed(self) -> bool:
        return bool(self.errors)


async def sync_session(
    store: PaperStore,
    session: PaperSession,
    *,
    client: CoinGeckoClient,
    cache: CandleCache,
    now: int,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> SyncSummary:
    """Fetch what the session is missing, pool by pool."""
    timeframe: Timeframe = session.config.strategy.base_timeframe
    step = timeframe.seconds
    cursors = store.last_bar_ts(session.id)
    reports: list[PoolSync] = []
    errors: list[str] = []

    for pool_id in session.config.pools:
        cursor = cursors.get(pool_id)
        start = (cursor + step) if cursor is not None else (now - lookback_days * 86_400)
        if start >= now:
            reports.append(PoolSync(pool_id, 0, 0, cursor))
            continue
        try:
            outcome = await client.fetch_pool_ohlcv(
                pool_id,
                timeframe,
                start=start,
                end=now,
                purpose=Purpose.REFRESH,
            )
        except ValueError:
            # The range is empty once clamped to the last settled bar: no bar has
            # closed since the cursor, so there is nothing to ask for.
            reports.append(PoolSync(pool_id, 0, 0, cursor))
            continue
        except Exception as exc:
            message = f"{pool_id}: {exc}"
            errors.append(message)
            reports.append(PoolSync(pool_id, 0, 0, cursor, error=str(exc)))
            continue

        # Compare the last cached observation too, without refetching old history.
        candles = settled_bars(
            cache, pool_id, timeframe, start=cursor if cursor is not None else start, now=now
        )
        with store.transaction():
            # A pause or kill may have committed while the request was in flight.
            if store.get(session.id) != session:
                reports.append(PoolSync(pool_id, 0, outcome.api_calls, cursor))
                break
            new_bars = store.append_bars(session.id, pool_id, candles, observed_at=now)
        last = max((candle.ts for candle in candles), default=cursor)
        reports.append(PoolSync(pool_id, new_bars, outcome.api_calls, last))

    return SyncSummary(
        pools=tuple(reports),
        new_bars=sum(report.new_bars for report in reports),
        api_calls=sum(report.api_calls for report in reports),
        errors=tuple(errors),
    )
