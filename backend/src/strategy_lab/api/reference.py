"""The reference surface: health, the indicator registry, universes and pools.

Everything here is a read of the cache and of the registries the engine itself
reads, so a screen and a run cannot disagree about what an indicator parameter
means or which pools a universe holds.

Candle documents claim a provider only when each returned source bar has matching
ingestion evidence. Legacy cache rows and offline fixtures are not provider proof.
"""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, Depends, Query

from strategy_lab.api.deps import CacheDep, SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.engine.loop import ENGINE_VERSION
from strategy_lab.engine.manifest import risk_config_document
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.datasets import (
    DatasetWindow,
    coin_id_of,
    describe_asset_dataset,
    describe_dataset,
    month_window,
)
from strategy_lab.ingest.history import (
    CHART_TIMEFRAMES,
    CLOSE_GRACE_SECONDS,
    MAX_HISTORY_LIMIT,
    MAX_SOURCE_ROWS,
    MAX_TIMESTAMP,
    HistoryScanLimit,
    MarketHistory,
)
from strategy_lab.ingest.models import PoolMeta
from strategy_lab.ingest.universes import (
    ActivitySplit,
    Universe,
    split_by_activity,
    universe_document,
)
from strategy_lab.markets.store import MarketStore
from strategy_lab.risk.config import MarketMode, RiskConfig
from strategy_lab.store import connect
from strategy_lab.strategy.registry import get as get_indicator
from strategy_lab.strategy.registry import implementation_for, resolve_params
from strategy_lab.strategy.registry import names as indicator_names
from strategy_lab.timeframes import Timeframe

__all__ = ["router"]

router = APIRouter(prefix="/api", tags=["reference"])

DEFAULT_TIMEFRAME = Timeframe.M15
ACTIVE_WITHIN_DAYS = 7


def _market_connection(settings: SettingsDep) -> Iterator[sqlite3.Connection]:
    try:
        connection = connect(settings.database, read_only=True, check_same_thread=False)
    except (sqlite3.Error, OSError) as exc:
        raise ApiError(503, "market_data_unavailable", "Market data cache is unavailable.") from exc
    try:
        connection.execute("BEGIN")
        yield connection
    except sqlite3.Error as exc:
        raise ApiError(503, "market_data_unavailable", "Market data cache is unavailable.") from exc
    finally:
        connection.close()


MarketConnectionDep = Annotated[sqlite3.Connection, Depends(_market_connection)]


@router.get("/providers/status")
def provider_status(settings: SettingsDep) -> dict[str, Any]:
    """Configuration and local capabilities, never a paid connectivity probe."""
    available = False
    populated = False
    try:
        connection = connect(settings.database, read_only=True)
        try:
            populated = connection.execute("SELECT 1 FROM candles LIMIT 1").fetchone() is not None
            available = True
        finally:
            connection.close()
    except (sqlite3.Error, OSError):
        pass
    return {
        "provider": "coingecko",
        "configured": settings.has_api_key,
        "configured_plan": settings.coingecko_plan,
        "connectivity": "not_checked",
        "connectivity_verified": False,
        "provenance": "CoinGecko pool OHLCV via the local cache; no provider request made",
        "cache": {
            "available": available,
            "has_candles": populated,
            "status": "available" if available else "unavailable",
        },
        "capabilities": {
            "network": "solana",
            "currency": "usd",
            "token_side": "base",
            "public_reads": "cache_only",
            "closed_bars_only": True,
            "close_grace_seconds": CLOSE_GRACE_SECONDS,
            "native_timeframes": [tf.value for tf in Timeframe],
            "chart_timeframes": list(CHART_TIMEFRAMES),
            "chart_only_timeframes": ["30m"],
            "max_candles_per_page": MAX_HISTORY_LIMIT,
            "max_source_rows_per_page": MAX_SOURCE_ROWS,
            "websocket": False,
            "discovery": "operator_only; megafilter requires Analyst or above",
        },
    }


@router.get("/health")
def health(settings: SettingsDep) -> dict[str, Any]:
    """Is the service up, and is it serving real data.

    `mode` is always `live`: this service only ever reads the cache that the
    seeder filled from CoinGecko. There is no fixture mode to switch into, so the
    field answers a question the deployment genuinely has one answer to.
    """
    status = "ok"
    try:
        connection = connect(settings.database, read_only=True)
        try:
            connection.execute("SELECT id FROM runs LIMIT 1").fetchall()
        finally:
            connection.close()
    except Exception:
        status = "degraded"
    return {
        "status": status,
        "mode": "live",
        "engine_version": ENGINE_VERSION,
        "time": int(time.time()),
    }


@router.get("/indicators")
def indicators() -> dict[str, Any]:
    """The registry the DSL validator, the compiler and the builder all read."""
    specs = [get_indicator(name) for name in indicator_names()]
    return {
        "provenance": "strategy_lab.strategy.registry, read at request time",
        "indicators": [
            {
                **spec.model_dump(mode="json"),
                "component_outputs": list(spec.component_outputs),
            }
            for spec in specs
        ],
    }


@router.get("/risk-presets")
def risk_presets() -> dict[str, Any]:
    """Three real configs, each one a `RiskConfig` the engine accepts as written.

    They are curated starting points, not engine output, so they carry no
    placeholder marker and no fixture provenance. A preset is only useful if
    sending it back unchanged runs.
    """
    spot = RiskConfig()
    return {
        "provenance": "risk/config.py, validated by RiskConfig",
        "presets": [
            {
                "id": spot.profile,
                "name": "Conservative",
                "description": "Long only, one times, the shipped default.",
                "config": risk_config_document(spot),
            },
            {
                "id": "margin-three-times",
                "name": "Margin, three times",
                "description": "Cross margin up to three times, long and short.",
                "config": risk_config_document(
                    RiskConfig(
                        profile="margin-three-times",
                        market_mode=MarketMode.MARGIN,
                        max_leverage=3.0,
                        allow_short=True,
                    )
                ),
            },
            {
                "id": "halted-at-five-percent",
                "name": "Drawdown halt",
                "description": "Spot with a five percent drawdown halt, for a stressed run.",
                "config": risk_config_document(
                    RiskConfig(profile="halted-at-five-percent", max_drawdown_pct=5.0)
                ),
            },
        ],
    }


@router.get("/universes")
def list_universes(
    cache: CacheDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    """Frozen pool lists, newest first, with how many still trade."""
    now = int(time.time())
    last = cache.last_bar_ts(DEFAULT_TIMEFRAME)
    summaries = []
    for universe in cache.list_universes(limit=limit):
        split = split_by_activity(
            {pool_id: last.get(pool_id) for pool_id in universe.pool_ids},
            now=now,
            active_within_days=ACTIVE_WITHIN_DAYS,
        )
        summaries.append(
            {
                "id": universe.id,
                "universe_hash": universe.universe_hash,
                "created_at": universe.created_at,
                "pool_count": universe.size,
                "alive": len(split.alive),
                "dead": len(split.dead),
                "criteria": universe.criteria.model_dump(mode="json"),
            }
        )
    return {"provenance": "the frozen universes table", "universes": summaries}


@router.get("/universe")
def get_universe(
    cache: CacheDep,
    universe_id: Annotated[str | None, Query(min_length=1)] = None,
) -> dict[str, Any]:
    """One universe and its pools. The latest one when no id is given."""
    universe = cache.get_universe(universe_id) if universe_id else cache.latest_universe()
    if universe is None:
        raise ApiError(
            404,
            "not_found",
            "No universe has been built yet. Run `pnpm universe` first.",
        )
    return _universe_body(cache, universe)


def _universe_body(cache: CacheDep, universe: Universe) -> dict[str, Any]:
    missing = [pool_id for pool_id in universe.pool_ids if cache.get_pool(pool_id) is None]
    if missing:
        raise ApiError(
            409,
            "incomplete_universe",
            (
                f"Universe {universe.id} names {len(missing)} pool(s) with no metadata "
                f"in this database, starting with {missing[0]}. It was frozen against a "
                "different cache, so rebuild it here before showing it."
            ),
        )

    metas = [cache.get_pool(pool_id) for pool_id in universe.pool_ids]
    document = universe_document(universe, [meta for meta in metas if meta is not None])
    base_rows = cast(list[dict[str, Any]], document["pools"])

    now = int(time.time())
    last = cache.last_bar_ts(DEFAULT_TIMEFRAME)
    split = split_by_activity(
        {pool_id: last.get(pool_id) for pool_id in universe.pool_ids},
        now=now,
        active_within_days=ACTIVE_WITHIN_DAYS,
    )
    status = _status_by_pool(split)

    rows = [
        {
            **row,
            "last_bar_ts": last.get(str(row["pool_id"])),
            "status": status.get(str(row["pool_id"]), "unknown"),
            "died_at": (
                last.get(str(row["pool_id"])) if status.get(str(row["pool_id"])) == "dead" else None
            ),
        }
        for row in base_rows
    ]

    return {
        **document,
        "pools": rows,
        "provenance": (
            "CoinGecko pool OHLCV cached locally, activity from the last "
            f"{DEFAULT_TIMEFRAME.value} bar"
        ),
    }


@router.get("/pools")
def list_pools(
    connection: MarketConnectionDep,
    timeframe: Annotated[str, Query(pattern="^(1m|5m|15m|1h|4h|12h|1d)$")] = "15m",
    q: Annotated[str | None, Query(max_length=200)] = None,
    dex: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    status: Annotated[Literal["alive", "dead", "unknown"] | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 500,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    include_metadata: bool = False,
    ranked: bool = False,
) -> dict[str, Any]:
    """Search the local Solana catalogue, never the provider's live index."""
    tf = _timeframe(timeframe)
    rows, total = _pool_page(
        connection, tf, q=q, dex=dex, status=status, limit=limit, offset=offset, ranked=ranked
    )
    body: dict[str, Any] = {
        "provenance": f"the pools and candles tables, last bar at {tf.value}",
        "pools": rows,
    }
    if include_metadata:
        body.update(total=total, limit=limit, offset=offset, has_more=offset + len(rows) < total)
    return body


@router.get("/pools/{pool_id}")
def get_pool(
    pool_id: str,
    connection: MarketConnectionDep,
    timeframe: Annotated[str, Query(pattern="^(1m|5m|15m|1h|4h|12h|1d)$")] = "15m",
) -> dict[str, Any]:
    """One cached pool in the same envelope and row shape as /pools."""
    bare = _bare_pool_id(pool_id)
    rows, _ = _pool_page(connection, _timeframe(timeframe), pool_id=bare, limit=1)
    if not rows:
        raise ApiError(404, "not_found", "Pool is not in the local catalogue. Seed it first.")
    return {
        "provenance": f"the pools and candles tables, last bar at {timeframe}",
        "pools": rows,
    }


@router.get("/pools/{pool_id}/candles")
def get_candles(
    pool_id: str,
    connection: MarketConnectionDep,
    timeframe: Annotated[str, Query(pattern="^(1m|5m|15m|30m|1h|4h|12h|1d)$")] = "15m",
    start: Annotated[int | None, Query(ge=0, le=MAX_TIMESTAMP)] = None,
    end: Annotated[int | None, Query(ge=0, le=MAX_TIMESTAMP)] = None,
    limit: Annotated[int, Query(ge=1, le=5_000)] = 5_000,
    include_metadata: bool = False,
) -> dict[str, Any]:
    """Closed bars, oldest first. Pass end=oldest_ts for the preceding page."""
    bare = _bare_pool_id(pool_id)
    try:
        page = MarketHistory(connection).page(
            bare, timeframe, start=start, end=end, limit=limit, now=int(time.time())
        )
    except HistoryScanLimit as exc:
        raise ApiError(422, "history_scan_limit", str(exc)) from exc
    except ValueError as exc:
        raise ApiError(
            422, "validation_error", str(exc), [{"path": "start", "message": str(exc)}]
        ) from exc
    if not page.candles:
        raise ApiError(
            404,
            "no_data",
            f"No complete cached {timeframe} bars in this window. "
            "Seed the pool before charting it.",
        )
    source = (
        f"derived from cached {page.source_timeframe}, complete epoch-aligned buckets only"
        if page.derived
        else f"cached native {timeframe}"
    )
    origin = {
        "coingecko": "CoinGecko pool OHLCV in USD",
        "fixture": "Offline fixture pool OHLCV, not verified provider data",
        "unknown": "Local pool OHLCV with unverified source",
    }[page.source]
    body: dict[str, Any] = {
        "provenance": f"{origin}, {source}, closed bars only, gaps kept as gaps",
        "pool_id": bare,
        "timeframe": timeframe,
        "candles": [
            {
                "ts": candle.ts,
                "o": candle.o,
                "h": candle.h,
                "l": candle.l,
                "c": candle.c,
                "v": candle.v,
                "flags": candle.flags,
            }
            for candle in page.candles
        ],
    }
    if include_metadata:
        body.update(
            provider=page.provider,
            currency="usd",
            source_timeframe=page.source_timeframe,
            derived=page.derived,
            has_more=page.has_more,
            oldest_ts=page.oldest_ts,
            next_end=page.oldest_ts if page.has_more else None,
        )
    return body


@router.get("/pools/{pool_id}/dataset")
def get_dataset(
    pool_id: str,
    connection: MarketConnectionDep,
    settings: SettingsDep,
    timeframe: Annotated[str, Query(pattern="^(15m|1h|4h|1d)$")] = "15m",
    months: Annotated[int, Query()] = 2,
    start: Annotated[int | None, Query(ge=0)] = None,
    end: Annotated[int | None, Query(ge=0)] = None,
    studies: Annotated[list[str] | None, Query(max_length=12)] = None,
) -> dict[str, Any]:
    """Preview an exact cached execution range. No provider requests are made."""
    tf = _timeframe(timeframe)
    try:
        if (start is None) != (end is None):
            raise ValueError("Supply both start and end, or a supported month period")
        window = (
            DatasetWindow(start=start, end=end)
            if start is not None and end is not None
            else month_window(months, tf, now=int(time.time()))
        )
        if settings.restricted and (
            window.end - window.start > settings.backtest_max_days * 86400
            or window.end - window.start > settings.backtest_max_candles * tf.seconds
        ):
            raise ValueError("Choose a shorter interval for this hosted preview")
        coin_id = coin_id_of(pool_id)
        if coin_id is not None:
            market_store = MarketStore(connection)
            asset = (
                market_store.asset(f"coingecko:crypto:{coin_id}")
                if market_store.available()
                else None
            )
            if asset is None:
                raise ValueError(f"Unknown asset instrument {pool_id}")
            description, bars = describe_asset_dataset(
                connection, asset, tf, window, now=int(time.time())
            )
        else:
            description, bars = describe_dataset(
                connection, _bare_pool_id(pool_id), tf, window, now=int(time.time())
            )
    except ValueError as exc:
        raise ApiError(422, "invalid_dataset", str(exc)) from exc
    outputs = []
    for request in studies or []:
        try:
            if len(request) > 1500:
                raise ValueError("Indicator preview request is too large")
            selection = json.loads(request)
            name = selection["name"]
            spec = get_indicator(name)
            params = resolve_params(spec, selection["params"])
            values = implementation_for(spec).batch(bars, params, timeframe=tf)
            component = selection.get("component") or spec.outputs[0]
            if component not in values:
                raise ValueError("Unknown indicator output")
            outputs.append(
                {
                    "id": request,
                    "name": name,
                    "period": params.get("period", 1),
                    "component": component,
                    "values": values[component],
                }
            )
        except (
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OverflowError,
            RecursionError,
        ) as exc:
            raise ApiError(
                422, "invalid_indicator", "Choose valid registered indicator parameters and output."
            ) from exc
    return {
        "dataset": description,
        "indicators": outputs,
        "candles": [
            {
                "ts": bar.ts,
                "o": bar.o,
                "h": bar.h,
                "l": bar.l,
                "c": bar.c,
                "v": bar.v,
                "flags": bar.flags,
            }
            for bar in bars
        ],
    }


def _bare_pool_id(pool_id: str) -> str:
    return pool_id[len("solana_") :] if pool_id.startswith("solana_") else pool_id


_POOL_SEARCH_SQL = """
WITH matched AS MATERIALIZED (
    SELECT p.pool_id,
      CASE WHEN upper(COALESCE(json_extract(p.meta_json, '$.base_symbol'), ''))
        IN ('USDC','USDT','DAI','USDS','USD1','PYUSD','USDE','FDUSD','TUSD','FRAX','EURC')
        THEN 1 ELSE 0 END AS stable_base,
      COALESCE(json_extract(p.meta_json, '$.volume_h24_usd'), -1) AS rank_volume,
      COALESCE(json_extract(p.meta_json, '$.reserve_usd'), -1) AS rank_liquidity, (
        SELECT MAX(c.ts) FROM candles c
        WHERE c.pool_id = p.pool_id AND c.tf = :timeframe AND c.ts <= :settled_ts
    ) AS last_ts
    FROM pools p
    WHERE p.network = 'solana'
      AND (:pool_id IS NULL OR p.pool_id = :pool_id)
      AND (:dex IS NULL OR p.dex = :dex COLLATE NOCASE)
      AND (:exact IS NULL OR p.pool_id = :exact OR p.address = :exact)
      AND (:query IS NULL OR instr(lower(
           p.pool_id || ' ' || p.address || ' ' ||
           COALESCE(p.dex, '') || ' ' ||
          COALESCE(p.base_token, '') || ' ' || COALESCE(p.quote_token, '') || ' ' ||
          COALESCE(json_extract(p.meta_json, '$.name'), '') || ' ' ||
          COALESCE(json_extract(p.meta_json, '$.base_symbol'), '') || ' ' ||
          COALESCE(json_extract(p.meta_json, '$.quote_symbol'), '')
      ), lower(:query)) > 0)
), filtered AS (
    SELECT * FROM matched
    WHERE :status IS NULL
       OR (:status = 'unknown' AND last_ts IS NULL)
       OR (:status = 'alive' AND last_ts >= :threshold)
       OR (:status = 'dead' AND last_ts < :threshold)
), page AS (
    SELECT * FROM filtered ORDER BY
      CASE WHEN :ranked THEN stable_base ELSE 0 END,
      CASE WHEN :ranked THEN rank_volume ELSE 0 END DESC,
      CASE WHEN :ranked THEN rank_liquidity ELSE 0 END DESC,
      pool_id LIMIT :limit OFFSET :offset
)
SELECT page.pool_id, page.last_ts, counts.total
FROM (SELECT COUNT(*) AS total FROM filtered) AS counts
LEFT JOIN page ON 1 = 1
ORDER BY CASE WHEN :ranked THEN page.stable_base ELSE 0 END,
  CASE WHEN :ranked THEN page.rank_volume ELSE 0 END DESC,
  CASE WHEN :ranked THEN page.rank_liquidity ELSE 0 END DESC, page.pool_id
"""


def _pool_page(
    connection: sqlite3.Connection,
    timeframe: Timeframe,
    *,
    pool_id: str | None = None,
    q: str | None = None,
    dex: str | None = None,
    status: str | None = None,
    limit: int = 500,
    offset: int = 0,
    ranked: bool = False,
) -> tuple[list[dict[str, Any]], int]:
    now = int(time.time())
    threshold = now - ACTIVE_WITHIN_DAYS * 86_400
    search = q.strip() if q is not None else ""
    exact = _bare_pool_id(search) if search.startswith("solana_") else None
    params: dict[str, object] = {
        "timeframe": timeframe.value,
        "settled_ts": now - timeframe.seconds - CLOSE_GRACE_SECONDS,
        "pool_id": pool_id,
        "dex": dex,
        "exact": exact,
        "query": search if search and exact is None else None,
        "status": status,
        "threshold": threshold,
        "limit": limit,
        "offset": offset,
        "ranked": ranked,
    }
    selected = connection.execute(_POOL_SEARCH_SQL, params).fetchall()
    total = int(selected[0]["total"])
    cache = CandleCache(connection)
    page_ids = [str(row["pool_id"]) for row in selected if row["pool_id"] is not None]
    metas = cache.get_pools(page_ids)
    rows = []
    for row in selected:
        if row["pool_id"] is None:
            continue
        meta = metas.get(str(row["pool_id"]))
        if meta is None:
            continue
        last = int(row["last_ts"]) if row["last_ts"] is not None else None
        activity = "unknown" if last is None else "alive" if last >= threshold else "dead"
        rows.append(
            {
                **_pool_row(meta),
                "last_bar_ts": last,
                "status": activity,
                "died_at": last if activity == "dead" else None,
            }
        )
    return rows, total


def _timeframe(value: str) -> Timeframe:
    try:
        return Timeframe.parse(value)
    except ValueError as exc:
        raise ApiError(
            422,
            "validation_error",
            str(exc),
            [{"path": "timeframe", "message": str(exc)}],
        ) from exc


def _pool_row(meta: PoolMeta) -> dict[str, Any]:
    return {
        "pool_id": meta.pool_id,
        "address": meta.address,
        "name": meta.name,
        "dex": meta.dex,
        "base_token": meta.base_token,
        "quote_token": meta.quote_token,
        "base_symbol": meta.base_symbol,
        "quote_symbol": meta.quote_symbol,
        "created_at": meta.created_at,
        "reserve_usd_seen": meta.reserve_usd,
        "volume_h24_usd_seen": meta.volume_h24_usd,
    }


def _status_by_pool(split: ActivitySplit) -> dict[str, str]:
    status: dict[str, str] = {}
    status.update({pool_id: "alive" for pool_id in split.alive})
    status.update({pool_id: "dead" for pool_id in split.dead})
    status.update({pool_id: "unknown" for pool_id in split.unknown})
    return status
