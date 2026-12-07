"""The reference surface: health, the indicator registry, universes and pools.

Everything here is a read of the cache and of the registries the engine itself
reads, so a screen and a run cannot disagree about what an indicator parameter
means or which pools a universe holds.

Every document that describes data says where it came from in `provenance`,
instead of the synthetic-fixture marker the web contract currently requires. The
candles are real CoinGecko bars, and a field that called them synthetic would be a
lie the schema forced.
"""

from __future__ import annotations

import time
from typing import Annotated, Any, cast

from fastapi import APIRouter, Query

from strategy_lab.api.deps import CacheDep, SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.engine.loop import ENGINE_VERSION
from strategy_lab.engine.manifest import risk_config_document
from strategy_lab.ingest.models import PoolMeta
from strategy_lab.ingest.universes import (
    ActivitySplit,
    Universe,
    split_by_activity,
    universe_document,
)
from strategy_lab.risk.config import MarketMode, RiskConfig
from strategy_lab.store import connect
from strategy_lab.strategy.registry import get as get_indicator
from strategy_lab.strategy.registry import names as indicator_names
from strategy_lab.timeframes import Timeframe

__all__ = ["router"]

router = APIRouter(prefix="/api", tags=["reference"])

DEFAULT_TIMEFRAME = Timeframe.M15
ACTIVE_WITHIN_DAYS = 7


@router.get("/health")
def health(settings: SettingsDep) -> dict[str, Any]:
    """Is the service up, and is it serving real data.

    `mode` is always `live`: this service only ever reads the cache that the
    seeder filled from CoinGecko. There is no fixture mode to switch into, so the
    field answers a question the deployment genuinely has one answer to.
    """
    status = "ok"
    try:
        connection = connect(settings.db_file, read_only=True)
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
    cache: CacheDep,
    timeframe: Annotated[str, Query(pattern="^(1m|5m|15m|1h|4h|12h|1d)$")] = "15m",
) -> dict[str, Any]:
    """Every pool the cache knows, with its last bar and whether it still trades."""
    tf = _timeframe(timeframe)
    now = int(time.time())
    metas = cache.iter_pools()
    last = cache.last_bar_ts(tf)
    split = split_by_activity(
        {meta.pool_id: last.get(meta.pool_id) for meta in metas},
        now=now,
        active_within_days=ACTIVE_WITHIN_DAYS,
    )
    status = _status_by_pool(split)
    pools = [
        {
            **_pool_row(meta),
            "last_bar_ts": last.get(meta.pool_id),
            "status": status.get(meta.pool_id, "unknown"),
            "died_at": last.get(meta.pool_id) if status.get(meta.pool_id) == "dead" else None,
        }
        for meta in metas
    ]
    return {
        "provenance": f"the pools and candles tables, last bar at {tf.value}",
        "pools": pools,
    }


@router.get("/pools/{pool_id}/candles")
def get_candles(
    pool_id: str,
    cache: CacheDep,
    timeframe: Annotated[str, Query(pattern="^(1m|5m|15m|1h|4h|12h|1d)$")] = "15m",
    start: Annotated[int | None, Query(ge=0)] = None,
    end: Annotated[int | None, Query(ge=0)] = None,
    limit: Annotated[int, Query(ge=1, le=5_000)] = 5_000,
) -> dict[str, Any]:
    """Closed bars only, oldest first. The last `limit` when there are more."""
    tf = _timeframe(timeframe)
    bare = pool_id[len("solana_") :] if pool_id.startswith("solana_") else pool_id
    candles = cache.read_candles(bare, tf, start=start, end=end)
    if not candles:
        raise ApiError(
            404,
            "no_data",
            f"No cached {tf.value} bars for {bare}. Seed the pool before charting it.",
        )
    window = candles[-limit:]
    return {
        "provenance": "CoinGecko pool OHLCV, closed bars only, gaps kept as gaps",
        "pool_id": bare,
        "timeframe": tf.value,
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
            for candle in window
        ],
    }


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
