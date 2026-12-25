"""Max-training data fetch: top-snapshot coin hourly plus pool 15m (ML-03max).

All provider traffic goes through `CoinGeckoClient` (ledger, budget guard,
raw cache, token bucket). This module only decides *what* to request:
a reproducible top-10 market-cap snapshot with pegged stablecoins excluded
from training eligibility, hourly coin chunks over the requested window,
and pool 15m ranges through the coverage-aware pool loader. Re-runs skip
chunks whose stored bars are already (near-)complete, so a resumed fetch
after a failure spends calls only on what is missing.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from strategy_lab.config import Settings
from strategy_lab.markets.catalogue import parse_crypto
from strategy_lab.markets.models import MarketAsset, MarketCandle
from strategy_lab.markets.store import MarketStore
from strategy_lab.timeframes import Timeframe

__all__ = [
    "PAIR_WINDOW_SECONDS",
    "STABLECOIN_SYMBOLS",
    "SUBSET_TICKERS",
    "UNIVERSE_TICKERS",
    "AssetFetchReport",
    "MaxFetchReport",
    "chunk_ranges",
    "fetch_max_history",
    "plan_max_fetch",
    "select_training_assets",
]

STABLECOIN_SYMBOLS = frozenset({"USDT", "USDC", "DAI", "USDS", "FDUSD", "TUSD"})

# Initial 50-asset candidate universe (owner-specified 2026-12-24). Tickers
# are candidates only: identity is resolved against the live catalogue (or a
# bounded search probe) before any history is downloaded, and the snapshot
# report records every exclusion. Pegged stablecoins are not in this list.
UNIVERSE_TICKERS = (
    "ZEC", "ALGO", "ENA", "ONDO", "TIA", "WLD", "STX", "RUNE", "GALA", "JUP",
    "FIL", "FET", "LDO", "PEPE", "INJ", "NEAR", "CRV", "HBAR", "WIF", "SEI",
    "ICP", "BCH", "DOT", "UNI", "APT", "SAND", "DOGE", "AAVE", "VET", "ETC",
    "AXS", "BTC", "THETA", "BONK", "RENDER", "LTC", "OP", "SOL", "CHZ", "BNB",
    "IMX", "XLM", "ARB", "SUI", "FLOKI", "SHIB", "GRT", "ATOM", "FLOW", "ETH",
)

# Stage A subset (approved 2026-12-24): behaviour-diverse, all resolved and
# eligible in the ML-U50 snapshot. Expansion to the full eligible universe
# happens only after this subset verifies end to end.
SUBSET_TICKERS = ("BTC", "ETH", "SOL", "BNB", "DOGE", "LTC", "NEAR", "SUI")
PAIR_WINDOW_SECONDS = 180 * 86_400
_HOUR = 3_600
_BATCH = 8


class CoinHistoryClient(Protocol):
    async def fetch_top_crypto(self, *, keyless: bool = False) -> list[dict[str, object]]: ...

    async def fetch_coin_search(self, query: str) -> list[dict[str, object]]: ...

    async def fetch_coin_ohlc(
        self, coin_id: str, timeframe: str, *, start: int, end: int
    ) -> list[list[float]]: ...


def chunk_ranges(start: int, end: int, step: int, max_span: int) -> list[tuple[int, int]]:
    """Aligned half-open chunks of at most `max_span` seconds."""
    if step < 1 or max_span < step or start % step or end % step or end <= start:
        raise ValueError("chunk_ranges needs aligned bounds and a span at least one step")
    span = max_span - (max_span % step)
    chunks: list[tuple[int, int]] = []
    cursor = start
    while cursor < end:
        chunks.append((cursor, min(end, cursor + span)))
        cursor += span
    return chunks


def select_training_assets(
    assets: Sequence[MarketAsset],
    *,
    snapshot_size: int = 10,
    tickers: Sequence[str] | None = None,
) -> tuple[MarketAsset, ...]:
    """The candidate universe as verified in the catalogue snapshot.

    `snapshot_size` is retained for call compatibility; selection follows
    the requested ticker order (the full UNIVERSE_TICKERS by default, or a
    bounded subset such as SUBSET_TICKERS) by exact symbol match and simply
    skips tickers absent from the snapshot (the fetch report resolves or
    names them rather than inventing identities).
    """
    wanted = tuple(tickers) if tickers else UNIVERSE_TICKERS
    by_symbol = {asset.symbol.upper(): asset for asset in assets}
    return tuple(
        by_symbol[ticker]
        for ticker in wanted
        if ticker in by_symbol and by_symbol[ticker].symbol.upper() not in STABLECOIN_SYMBOLS
    )


def _aligned_end(now: int, step: int) -> int:
    return (now // step) * step


def plan_max_fetch(
    settings: Settings,
    connection: Any,
    *,
    years: float = 2.0,
    snapshot_size: int = 10,
    pool_limit: int = 6,
    tickers: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Dry-run plan from stored catalogue ranks. Performs no provider calls."""
    store = MarketStore(connection)
    assets, _total = store.search(kind="crypto", limit=100)
    selected = select_training_assets(assets, snapshot_size=snapshot_size, tickers=tickers)
    now = int(time.time())
    end = _aligned_end(now, _HOUR)
    start = end - int(years * 365.25 * 86_400)
    start -= start % _HOUR
    hourly_chunks = len(chunk_ranges(start, end, _HOUR, 31 * 86_400))
    pool_rows = connection.execute(
        "SELECT pool_id, COUNT(*) AS n FROM candles WHERE tf='15m' "
        "GROUP BY pool_id ORDER BY n DESC LIMIT ?",
        (pool_limit,),
    ).fetchall()
    return {
        "dryRun": True,
        "windowStart": start,
        "windowEnd": end,
        "snapshotSize": snapshot_size,
        "trainingAssets": [
            {"id": asset.id, "symbol": asset.symbol, "rank": asset.rank} for asset in selected
        ],
        "hourlyChunksPerAsset": hourly_chunks,
        "hourlyColdCallsMax": hourly_chunks * len(selected),
        "pool15mPools": [str(row[0]) for row in pool_rows],
        "pool15mColdCallsApprox": "missing bars / 1000 per pool, coverage-aware",
        "budgetSoft": settings.coingecko_budget_soft,
        "budgetHard": settings.coingecko_budget_hard,
    }


@dataclass
class AssetFetchReport:
    asset_id: str
    symbol: str
    chunks_total: int = 0
    chunks_fetched: int = 0
    chunks_skipped: int = 0
    chunks_failed: int = 0
    bars_written: int = 0
    bars_stored: int = 0
    errors: list[str] = field(default_factory=list)

    def document(self) -> dict[str, Any]:
        return {
            "assetId": self.asset_id,
            "symbol": self.symbol,
            "chunksTotal": self.chunks_total,
            "chunksFetched": self.chunks_fetched,
            "chunksSkipped": self.chunks_skipped,
            "chunksFailed": self.chunks_failed,
            "barsWritten": self.bars_written,
            "barsStored": self.bars_stored,
            "errors": self.errors[:5],
        }


@dataclass
class MaxFetchReport:
    started_at: int
    window_start: int
    window_end: int
    ledger_before: int
    ledger_after: int = 0
    coins: list[AssetFetchReport] = field(default_factory=list)
    pools: list[dict[str, Any]] = field(default_factory=list)
    catalogue_assets: int = 0
    missing_assets: list[str] = field(default_factory=list)

    @property
    def ledger_delta(self) -> int:
        return self.ledger_after - self.ledger_before

    def document(self) -> dict[str, Any]:
        return {
            "startedAt": self.started_at,
            "windowStart": self.window_start,
            "windowEnd": self.window_end,
            "ledgerBefore": self.ledger_before,
            "ledgerAfter": self.ledger_after,
            "ledgerDelta": self.ledger_delta,
            "catalogueAssets": self.catalogue_assets,
            "missingAssets": self.missing_assets,
            "coins": [report.document() for report in self.coins],
            "pools": self.pools,
        }


async def _fetch_coin_asset(
    client: CoinHistoryClient,
    store: MarketStore,
    asset: MarketAsset,
    *,
    start: int,
    end: int,
) -> AssetFetchReport:
    report = AssetFetchReport(asset_id=asset.id, symbol=asset.symbol)
    chunks = chunk_ranges(start, end, _HOUR, 31 * 86_400)
    report.chunks_total = len(chunks)
    now = int(time.time())
    stored = {bar.ts for bar in store.candles_range(asset.id, "1h", start=start, end=end)}
    pending: list[tuple[int, int]] = []
    for chunk_start, chunk_end in chunks:
        expected = (chunk_end - chunk_start) // _HOUR
        present = sum(1 for ts in stored if chunk_start <= ts < chunk_end)
        if expected and present >= expected - 2:
            report.chunks_skipped += 1
        else:
            pending.append((chunk_start, chunk_end))
    for offset in range(0, len(pending), _BATCH):
        batch = pending[offset : offset + _BATCH]
        results = await asyncio.gather(
            *(
                client.fetch_coin_ohlc(asset.provider_asset_id, "1h", start=s, end=e)
                for s, e in batch
            ),
            return_exceptions=True,
        )
        for (chunk_start, chunk_end), result in zip(batch, results, strict=True):
            if isinstance(result, BaseException):
                report.chunks_failed += 1
                report.errors.append(f"{chunk_start}: {type(result).__name__}")
                continue
            report.chunks_fetched += 1
            bars = [
                MarketCandle(
                    ts=int(row[0]),
                    o=float(row[1]),
                    h=float(row[2]),
                    l=float(row[3]),
                    c=float(row[4]),
                )
                for row in result
                if chunk_start <= int(row[0]) < chunk_end
            ]
            if bars:
                report.bars_written += store.save_candles(
                    asset, "1h", bars, retrieved_at=now, volume_unit="unavailable"
                )
    report.bars_stored = len(store.candles_range(asset.id, "1h", start=start, end=end))
    return report


async def fetch_max_history(
    client: CoinHistoryClient,
    store: MarketStore,
    connection: Any,
    *,
    years: float = 2.0,
    snapshot_size: int = 10,
    pool_limit: int = 6,
    ledger_before: int = 0,
    tickers: Sequence[str] | None = None,
) -> MaxFetchReport:
    """Fetch the snapshot catalogue, coin hourly history, then pool 15m."""
    now = int(time.time())
    end = _aligned_end(now, _HOUR)
    start = end - int(years * 365.25 * 86_400)
    start -= start % _HOUR
    report = MaxFetchReport(
        started_at=now, window_start=start, window_end=end, ledger_before=ledger_before
    )
    rows = await client.fetch_top_crypto(keyless=False)
    assets = parse_crypto(rows, now)
    # Upsert only: replacing the catalogue would delete asset rows that
    # stored candles still reference (foreign-key constraint).
    store.save_assets(assets)
    report.catalogue_assets = len(assets)
    selected = select_training_assets(assets, snapshot_size=snapshot_size, tickers=tickers)
    present_symbols = {asset.symbol.upper() for asset in selected}
    for ticker in tickers or UNIVERSE_TICKERS:
        if ticker in present_symbols:
            continue
        try:
            found = await client.fetch_coin_search(ticker)
        except Exception:
            report.missing_assets.append(ticker)
            continue
        matches = [
            row
            for row in found
            if str(row.get("symbol") or "").upper() == ticker and isinstance(row.get("id"), str)
        ]
        distinct_ids = {str(row["id"]) for row in matches}
        if len(distinct_ids) != 1:
            report.missing_assets.append(
                f"{ticker}:ambiguous" if distinct_ids else ticker
            )
            continue
        match = matches[0]
        coin_id = str(match["id"])
        rank_raw = match.get("market_cap_rank")
        rank = rank_raw if type(rank_raw) is int and 1 <= rank_raw <= 100 else None
        asset = MarketAsset(
            id=f"coingecko:crypto:{coin_id}",
            provider_asset_id=coin_id,
            symbol=ticker,
            name=str(match.get("name") or coin_id),
            kind="crypto",
            currency="USD",
            rank=rank,
            provider="coingecko",
            updated_at=now,
        )
        store.save_assets([asset])
        selected = (*selected, asset)
        print(f"[fetch] resolved {ticker} -> {coin_id} via search (rank={rank})", flush=True)
    for asset in selected:
        asset_report = await _fetch_coin_asset(client, store, asset, start=start, end=end)
        report.coins.append(asset_report)
        print(
            f"[fetch] {asset.symbol} bars={asset_report.bars_stored} "
            f"fetched={asset_report.chunks_fetched} skipped={asset_report.chunks_skipped} "
            f"failed={asset_report.chunks_failed}",
            flush=True,
        )
    pool_rows = connection.execute(
        "SELECT pool_id FROM candles WHERE tf='15m' GROUP BY pool_id "
        "ORDER BY COUNT(*) DESC LIMIT ?",
        (pool_limit,),
    ).fetchall()
    pool_ids = [str(row[0]) for row in pool_rows]
    pool_client = client  # CoinGeckoClient with fetch_pool_ohlcv
    for pool_id in pool_ids:
        written = 0
        calls = 0
        cursor = start
        failures = 0
        while cursor < end:
            chunk_end = min(end, cursor + PAIR_WINDOW_SECONDS)
            try:
                outcome = await pool_client.fetch_pool_ohlcv(  # type: ignore[attr-defined]
                    pool_id,
                    Timeframe.M15,
                    start=cursor,
                    end=chunk_end,
                )
                written += int(outcome.new_rows)
                calls += int(outcome.api_calls)
            except Exception as exc:  # keep going pool by pool; retry is a re-run
                failures += 1
                print(
                    f"[fetch] pool {pool_id} chunk {cursor} failed: {type(exc).__name__}",
                    flush=True,
                )
            cursor = chunk_end
        stored_count = int(
            connection.execute(
                "SELECT COUNT(*) FROM candles WHERE pool_id=? AND tf='15m' AND ts>=? AND ts<?",
                (pool_id, start, end),
            ).fetchone()[0]
        )
        entry = {
            "poolId": pool_id,
            "barsStored": stored_count,
            "barsWritten": written,
            "apiCalls": calls,
            "chunkFailures": failures,
        }
        report.pools.append(entry)
        print(
            f"[fetch] pool 15m {pool_id} bars={stored_count} written={written} calls={calls}",
            flush=True,
        )
    return report
