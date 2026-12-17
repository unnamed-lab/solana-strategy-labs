"""Cache-only pool selection for the research workspace.

This is the picker behind research: it answers which cached Solana pools a
researcher may study, how much history each one actually has, and why a pool was
excluded. It never calls CoinGecko, never writes, and never turns a missing
candle into a zero.

A candle source is claimed only when every returned row still matches the hash
recorded by `record_candle_provenance`. A provenance row on its own is not proof:
a rewritten candle resolves to `unknown`, and so does a page with no evidence.

Two labels are deliberate. Liquidity and 24h volume are the highest values seen
at discovery, not the current state a swap would meet. Pool age is the pool's own
creation time, not the age of its base asset. Pool metadata comes from the local
discovery cache, so it is reported as cached, never as freshly verified.
"""

from __future__ import annotations

import json
import math
import sqlite3
import time
from collections import Counter
from collections.abc import Iterator
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

from strategy_lab.api.deps import SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.api.reference import ACTIVE_WITHIN_DAYS, _bare_pool_id, _pool_row
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle, PoolMeta
from strategy_lab.ingest.provenance import candle_row_hash
from strategy_lab.ingest.universe_models import ADDRESS_LIKE, PoolSnapshot
from strategy_lab.price_action.formations import FormationConfig, FormationResult, detect_formations
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe

__all__ = ["router"]

router = APIRouter(prefix="/api/research", tags=["research"])

ResearchTimeframe = Literal["15m", "1h", "4h", "1d"]
PoolAge = Literal["any", "newer", "established"]

_ALL_TIMEFRAMES = tuple(tf.value for tf in Timeframe)


class ChartAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    seconds: Literal[60, 300, 900, 3600, 14400, 43200, 86400]
    candles: list[
        tuple[StrictInt, StrictFloat, StrictFloat, StrictFloat, StrictFloat, StrictFloat]
    ] = Field(min_length=1, max_length=50_000)
    config: FormationConfig = FormationConfig()


@router.post("/structures", response_model=None)
def chart_structures(request: ChartAnalysis) -> FormationResult:
    """Analyse exactly the chart's OHLCV, including frozen runs with no current cache."""
    try:
        bars = [Candle(*row) for row in request.candles]
        if any(max(bar.h, bar.v) > 1e30 or bar.l < 1e-30 for bar in bars):
            raise ValueError("Unsupported price or volume scale.")
        return detect_formations(bars, request.seconds, request.config)
    except ValueError as exc:
        raise ApiError(422, "invalid_candles", str(exc)) from exc


def _evidence(
    pool_id: object,
    timeframe: object,
    ts: object,
    o: object,
    h: object,
    low: object,
    c: object,
    v: object,
    flags: object,
    source: object,
    candle_hash: object,
) -> int:
    """0 for no matching evidence, 1 for CoinGecko, 2 for a recorded fixture.

    Registered on the read-only connection so SQL can count exact matches without
    pulling every candle into Python. A malformed row counts as unverified.
    """
    if source not in ("coingecko", "fixture"):
        return 0
    if not isinstance(ts, int) or not isinstance(flags, int):
        return 0
    if not all(isinstance(value, (int, float)) for value in (o, h, low, c, v)):
        return 0
    try:
        bar = Candle(
            ts=ts,
            o=float(str(o)),
            h=float(str(h)),
            l=float(str(low)),
            c=float(str(c)),
            v=float(str(v)),
            flags=flags,
        )
        if not all(math.isfinite(value) for value in (bar.o, bar.h, bar.l, bar.c, bar.v)):
            return 0
        if min(bar.o, bar.h, bar.l, bar.c) <= 0 or bar.v < 0:
            return 0
        if not bar.l <= min(bar.o, bar.c) <= max(bar.o, bar.c) <= bar.h:
            return 0
        matches = candle_hash == candle_row_hash(str(pool_id), str(timeframe), bar)
    except (TypeError, ValueError, OverflowError):
        return 0
    if not matches:
        return 0
    return 1 if source == "coingecko" else 2


def _research_connection(settings: SettingsDep) -> Iterator[sqlite3.Connection]:
    try:
        connection = connect(settings.database, read_only=True, check_same_thread=False)
    except (sqlite3.Error, OSError) as exc:
        raise ApiError(
            503, "research_unavailable", "The local research cache is unavailable."
        ) from exc
    if settings.database_url is None:
        connection.create_function("research_evidence", 11, _evidence, deterministic=True)
    try:
        connection.execute("BEGIN")
        yield connection
    except sqlite3.Error as exc:
        raise ApiError(
            503, "research_unavailable", "The local research cache could not be read."
        ) from exc
    finally:
        connection.close()


ResearchConnectionDep = Annotated[sqlite3.Connection, Depends(_research_connection)]

# Evidence is computed once per candle here and materialised by the caller
# as a CTE, so the aggregates below never re-evaluate the hashing UDF.
# AS MATERIALIZED is the portable fence (SQLite and PostgreSQL both support
# it); a LIMIT-based fence would break on PostgreSQL, which rejects
# negative limits.
_COVERAGE_SQL = """
SELECT c.pool_id, c.ts, c.flags,
       research_evidence(
         c.pool_id, c.tf, c.ts, c.o, c.h, c.l, c.c, c.v, c.flags,
         p.source, p.candle_hash) AS evidence,
       p.observed_at
FROM candles c
LEFT JOIN candle_provenance p
  ON p.pool_id = c.pool_id AND p.tf = c.tf AND p.ts = c.ts
WHERE c.tf = ?{pool_filter}
  AND c.ts + CASE c.tf WHEN '1m' THEN 60 WHEN '5m' THEN 300
      WHEN '15m' THEN 900 WHEN '1h' THEN 3600 WHEN '4h' THEN 14400
      WHEN '12h' THEN 43200 WHEN '1d' THEN 86400 END + 15 <= unixepoch()
"""

_AVAILABLE_SQL = """
WITH e AS MATERIALIZED (
    SELECT c.pool_id, c.tf, c.ts, c.flags,
           research_evidence(
             c.pool_id, c.tf, c.ts, c.o, c.h, c.l, c.c, c.v, c.flags,
             p.source, p.candle_hash) AS evidence,
           p.observed_at
    FROM candles c
    LEFT JOIN candle_provenance p
      ON p.pool_id = c.pool_id AND p.tf = c.tf AND p.ts = c.ts
    WHERE c.tf IN ({placeholders}) AND c.pool_id IN ({pool_ids})
      AND c.ts + CASE c.tf WHEN '1m' THEN 60 WHEN '5m' THEN 300
          WHEN '15m' THEN 900 WHEN '1h' THEN 3600 WHEN '4h' THEN 14400
          WHEN '12h' THEN 43200 WHEN '1d' THEN 86400 END + 15 <= unixepoch()
)
SELECT e.pool_id,
       e.tf,
       COUNT(*) AS candle_count,
       MIN(e.ts) AS first_ts,
       MAX(e.ts) AS last_ts,
       SUM(CASE WHEN e.flags != 0 THEN 1 ELSE 0 END) AS flagged_candles,
       SUM(CASE WHEN e.evidence = 1 THEN 1 ELSE 0 END) AS verified_coingecko,
       SUM(CASE WHEN e.evidence > 0 THEN 1 ELSE 0 END) AS verified_candles,
       MAX(CASE WHEN e.evidence > 0 THEN e.observed_at END) AS retrieved_at
FROM e
GROUP BY e.pool_id, e.tf
"""


def _source(count: int, verified: int, verified_coingecko: int) -> str:
    """A provider claim needs every row, not a sample and not a row count."""
    if count <= 0 or verified != count:
        return "unknown"
    if verified_coingecko == count:
        return "coingecko"
    return "fixture" if verified_coingecko == 0 else "unknown"


def _coverage(timeframe: Timeframe, row: sqlite3.Row) -> dict[str, Any]:
    count = int(row["candle_count"])
    first_ts = int(row["first_ts"])
    last_ts = int(row["last_ts"])
    verified = int(row["verified_candles"])
    step = timeframe.seconds
    gaps = max(0, (last_ts - first_ts) // step + 1 - count)
    return {
        "timeframe": timeframe.value,
        "first_ts": first_ts,
        "last_ts": last_ts,
        "candle_count": count,
        "history_days": round((last_ts - first_ts) / 86_400, 4) if count > 1 else 0.0,
        "source": _source(count, verified, int(row["verified_coingecko"])),
        "verified_candles": verified,
        "flagged_candles": int(row["flagged_candles"]),
        "gaps": gaps,
        "retrieved_at": (int(row["retrieved_at"]) if row["retrieved_at"] is not None else None),
    }


def _empty_coverage(timeframe: Timeframe) -> dict[str, Any]:
    return {
        "timeframe": timeframe.value,
        "first_ts": None,
        "last_ts": None,
        "candle_count": 0,
        "history_days": 0.0,
        "source": "unknown",
        "verified_candles": 0,
        "flagged_candles": 0,
        "gaps": 0,
        "retrieved_at": None,
    }


def _warnings(
    coverage: dict[str, Any],
    meta_created_at: int | None,
    reserve: float | None,
    volume: float | None,
) -> list[str]:
    warnings: list[str] = []
    if reserve is None:
        warnings.append("Liquidity is unknown in the discovery cache; it is not treated as zero.")
    if volume is None:
        warnings.append("24h volume is unknown in the discovery cache; it is not treated as zero.")
    if meta_created_at is None:
        warnings.append("Pool creation time is unknown, so pool age is unknown.")
    count = int(coverage["candle_count"])
    verified = int(coverage["verified_candles"])
    if count == 0:
        warnings.append(
            f"No cached {coverage['timeframe']} candles; coverage is unknown, not zero."
        )
    else:
        if coverage["source"] == "unknown":
            if verified == count:
                warnings.append(
                    "Candles have mixed provider and fixture provenance; "
                    "no single provider is claimed."
                )
            else:
                warnings.append(
                    f"{count - verified} of {count} cached candles lack matching "
                    "provenance evidence, so no provider source is claimed."
                )
        if coverage["source"] == "fixture":
            warnings.append(
                "Fixture candles only: offline synthetic data, not CoinGecko market data."
            )
        if int(coverage["gaps"]) > 0:
            warnings.append(
                f"{coverage['gaps']} intervals between the first and last candle are "
                "missing; gaps are not forward filled."
            )
    return warnings


def _cached_metadata(meta: PoolMeta, raw: str) -> dict[str, Any]:
    """An observation time for a peak is unknown unless the snapshot shows that value."""
    try:
        snapshot = PoolSnapshot.model_validate(json.loads(raw).get("market_snapshot"))
    except (AttributeError, ValueError, TypeError):
        return {}
    if (
        snapshot.address != meta.address
        or snapshot.base_token.address != (meta.base_token or "").removeprefix("solana_")
        or snapshot.quote_token.address != (meta.quote_token or "").removeprefix("solana_")
    ):
        return {}
    return {
        "base_name": snapshot.base_token.name,
        "quote_name": snapshot.quote_token.name,
        "discovered_at": snapshot.observed_at,
        "liquidity_observed_at": snapshot.observed_at
        if snapshot.liquidity_usd is not None and snapshot.liquidity_usd == meta.reserve_usd
        else None,
        "volume_observed_at": snapshot.observed_at
        if snapshot.volume_h24_usd is not None and snapshot.volume_h24_usd == meta.volume_h24_usd
        else None,
    }


def _search_clause(search: str) -> tuple[str, list[object]]:
    if not search:
        return "", []
    address = _bare_pool_id(search.removeprefix("solana:"))
    if ADDRESS_LIKE.fullmatch(address):
        # Base58 is case-sensitive. An address must never match a token's display name.
        return (
            "(p.address = ? OR p.base_token IN (?, ?) OR p.quote_token IN (?, ?))",
            [address, address, f"solana_{address}", address, f"solana_{address}"],
        )
    return (
        "instr(lower(p.pool_id || ' ' || p.address || ' ' || COALESCE(p.dex, '') || ' ' || "
        "COALESCE(p.base_token, '') || ' ' || COALESCE(p.quote_token, '') || ' ' || "
        "COALESCE(json_extract(p.meta_json, '$.name'), '') || ' ' || "
        "COALESCE(json_extract(p.meta_json, '$.market_snapshot.base_token.name'), '') || ' ' || "
        "COALESCE(json_extract(p.meta_json, '$.market_snapshot.quote_token.name'), '') || ' ' || "
        "COALESCE(json_extract(p.meta_json, '$.base_symbol'), '') || ' ' || "
        "COALESCE(json_extract(p.meta_json, '$.quote_symbol'), '')), lower(?)) > 0",
        [search],
    )


@router.get("/pools")
def list_research_pools(
    connection: ResearchConnectionDep,
    q: Annotated[str, Query(max_length=200)] = "",
    timeframe: ResearchTimeframe = "15m",
    min_liquidity_usd_seen: Annotated[float | None, Query(ge=0)] = None,
    min_volume_h24_usd_seen: Annotated[float | None, Query(ge=0)] = None,
    min_candles: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    min_history_days: Annotated[float, Query(ge=0, le=3_650)] = 0.0,
    pool_age: PoolAge = "any",
    pool_age_days: Annotated[int, Query(ge=1, le=3_650)] = 90,
    verified_only: bool = True,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> dict[str, Any]:
    """Select cached pools by explicit data and metadata criteria.

    The default is verified-only, so a pool is visible only when its candles at
    the working timeframe all match recorded provenance hashes. Set
    `verified_only=false` to inspect unverified or empty pools and see why they
    would be refused. No provider request is made, ever.
    """
    tf = Timeframe(timeframe)
    now = int(time.time())
    search = q.strip()
    clause, search_params = _search_clause(search)
    filters: dict[str, str] = {}
    params: list[object] = [tf.value]
    if clause:
        # The coverage CTE carries its own copy of the search predicate so
        # evidence hashing only runs for pools the search can match. The
        # main query below repeats the same predicate and parameters.
        params.extend(search_params)
    if min_liquidity_usd_seen is not None:
        filters["liquidity"] = (
            "typeof(json_extract(p.meta_json, '$.reserve_usd')) IN ('integer', 'real') "
            "AND CAST(json_extract(p.meta_json, '$.reserve_usd') AS REAL) >= ?"
        )
        params.append(min_liquidity_usd_seen)
    if min_volume_h24_usd_seen is not None:
        filters["volume"] = (
            "typeof(json_extract(p.meta_json, '$.volume_h24_usd')) IN ('integer', 'real') "
            "AND CAST(json_extract(p.meta_json, '$.volume_h24_usd') AS REAL) >= ?"
        )
        params.append(min_volume_h24_usd_seen)
    if pool_age == "newer":
        filters["age"] = "p.created_at IS NOT NULL AND p.created_at > ? AND p.created_at <= ?"
        params.extend([now - pool_age_days * 86_400, now])
    elif pool_age == "established":
        filters["age"] = "p.created_at IS NOT NULL AND p.created_at <= ?"
        params.append(now - pool_age_days * 86_400)
    if min_candles > 0:
        filters["candles"] = "COALESCE(cov.candle_count, 0) >= ?"
        params.append(min_candles)
    if min_history_days > 0:
        filters["span"] = "cov.candle_count > 0 AND (cov.last_ts - cov.first_ts) >= ?"
        params.append(min_history_days * 86_400)
    if verified_only:
        filters["verification"] = (
            "COALESCE(cov.candle_count, 0) > 0 AND cov.verified_coingecko = cov.candle_count"
        )

    # Report why matching pools are hidden using the same predicates as admission.
    checks = "".join(
        f", CASE WHEN {condition} THEN 1 ELSE 0 END AS meets_{key}"
        for key, condition in filters.items()
    )
    params.extend(search_params)
    # The clause is built from fixed fragments by _search_clause; the search
    # text itself only ever travels as a bound parameter.
    pool_filter = (
        f" AND c.pool_id IN (SELECT p.pool_id FROM pools p"  # noqa: S608
        f" WHERE p.network = 'solana' AND {clause})"
        if clause
        else ""
    )
    sql = f"""
WITH e AS MATERIALIZED ({_COVERAGE_SQL.format(pool_filter=pool_filter)}),
cov AS (
  SELECT e.pool_id,
         COUNT(*) AS candle_count,
         MIN(e.ts) AS first_ts,
         MAX(e.ts) AS last_ts,
         SUM(CASE WHEN e.flags != 0 THEN 1 ELSE 0 END) AS flagged_candles,
         SUM(CASE WHEN e.evidence = 1 THEN 1 ELSE 0 END) AS verified_coingecko,
         SUM(CASE WHEN e.evidence > 0 THEN 1 ELSE 0 END) AS verified_candles,
         MAX(CASE WHEN e.evidence > 0 THEN e.observed_at END) AS retrieved_at
  FROM e
  GROUP BY e.pool_id
)
SELECT p.pool_id, p.fetched_at, p.meta_json {checks}
FROM pools p
LEFT JOIN cov ON cov.pool_id = p.pool_id
WHERE p.network = 'solana' {"AND " + clause if clause else ""}
ORDER BY
  CASE
    WHEN cov.candle_count IS NULL OR cov.candle_count = 0 THEN 3
    WHEN cov.verified_candles = cov.candle_count
         AND cov.verified_coingecko = cov.candle_count THEN 0
    WHEN cov.verified_candles = cov.candle_count THEN 1
    WHEN cov.verified_candles > 0 THEN 2
    ELSE 3
  END,
  COALESCE(cov.last_ts - cov.first_ts, -1) DESC,
  COALESCE(cov.candle_count, 0) DESC,
  CASE WHEN typeof(json_extract(p.meta_json, '$.volume_h24_usd')) IN ('integer', 'real')
       THEN CAST(json_extract(p.meta_json, '$.volume_h24_usd') AS REAL) ELSE -1 END DESC,
  CASE WHEN typeof(json_extract(p.meta_json, '$.reserve_usd')) IN ('integer', 'real')
       THEN CAST(json_extract(p.meta_json, '$.reserve_usd') AS REAL) ELSE -1 END DESC,
  p.pool_id
"""  # noqa: S608
    excluded: Counter[str] = Counter()
    hidden = total = 0
    page: list[sqlite3.Row] = []
    for row in connection.execute(sql, params):
        failed = [key for key in filters if not row[f"meets_{key}"]]
        if failed:
            hidden += 1
            excluded.update(failed)
            continue
        if offset <= total < offset + limit:
            page.append(row)
        total += 1

    available = _available_coverage(connection, [str(row["pool_id"]) for row in page])
    cache = CandleCache(connection)
    threshold = now - ACTIVE_WITHIN_DAYS * 86_400
    pools: list[dict[str, Any]] = []
    for candidate in page:
        pool_id = str(candidate["pool_id"])
        meta = cache.get_pool(pool_id)
        if meta is None:
            continue
        selected = available.get(pool_id, {}).get(tf.value)
        coverage = _coverage(tf, selected) if selected is not None else _empty_coverage(tf)
        history = available.get(pool_id, {})
        timeframes = [
            _coverage(Timeframe(value), row)
            for value, row in sorted(history.items(), key=lambda item: Timeframe(item[0]).seconds)
        ]
        last_ts = coverage["last_ts"]
        activity = "unknown" if last_ts is None else "alive" if last_ts >= threshold else "dead"
        pools.append(
            {
                **_pool_row(meta),
                "metadata_cached_at": candidate["fetched_at"],
                **_cached_metadata(meta, candidate["meta_json"]),
                "pool_age_days": (now - meta.created_at) // 86400
                if meta.created_at is not None and meta.created_at <= now
                else None,
                "last_bar_ts": last_ts,
                "status": activity,
                "died_at": last_ts if activity == "dead" else None,
                "research": {
                    "provider": coverage["source"],
                    "timeframe": coverage["timeframe"],
                    "first_ts": coverage["first_ts"],
                    "last_ts": coverage["last_ts"],
                    "candle_count": coverage["candle_count"],
                    "history_days": coverage["history_days"],
                    "retrieved_at": coverage["retrieved_at"],
                    "flagged_candles": coverage["flagged_candles"],
                    "gaps": coverage["gaps"],
                    "verified_candles": coverage["verified_candles"],
                    "warnings": _warnings(
                        coverage, meta.created_at, meta.reserve_usd, meta.volume_h24_usd
                    ),
                    "available_timeframes": timeframes,
                },
            }
        )

    return {
        "pools": pools,
        "total": total,
        "hidden": hidden,
        "excluded": dict(excluded),
        "has_more": offset + len(page) < total,
        "criteria": {
            "q": q,
            "timeframe": timeframe,
            "min_liquidity_usd_seen": min_liquidity_usd_seen,
            "min_volume_h24_usd_seen": min_volume_h24_usd_seen,
            "min_candles": min_candles,
            "min_history_days": min_history_days,
            "pool_age": pool_age,
            "pool_age_days": pool_age_days,
            "verified_only": verified_only,
            "limit": limit,
            "offset": offset,
            "cache_only": True,
            "network": "solana",
            "liquidity_semantics": "highest_observed_at_discovery_not_current",
            "volume_semantics": "highest_observed_at_discovery_not_current",
            "pool_age_basis": "pool_creation_time_not_asset_age",
            "metadata_provenance": "local_discovery_cache_not_reverified",
            "source_verification": "exact_candle_provenance_hash_match",
        },
    }


def _available_coverage(
    connection: sqlite3.Connection, pool_ids: list[str]
) -> dict[str, dict[str, sqlite3.Row]]:
    """Exact per-timeframe coverage for the pools on this page."""
    if not pool_ids:
        return {}
    placeholders = ",".join("?" * len(_ALL_TIMEFRAMES))
    ids = ",".join("?" * len(pool_ids))
    sql = _AVAILABLE_SQL.format(placeholders=placeholders, pool_ids=ids)
    params: list[object] = [*_ALL_TIMEFRAMES, *pool_ids]
    rows = connection.execute(sql, params).fetchall()
    coverage: dict[str, dict[str, sqlite3.Row]] = {}
    for row in rows:
        coverage.setdefault(str(row["pool_id"]), {})[str(row["tf"])] = row
    return coverage
