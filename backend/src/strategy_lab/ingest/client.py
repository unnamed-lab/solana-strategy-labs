"""The only module allowed to talk to CoinGecko.

Every request goes through here, so the ledger, the budget guard, the limiter,
the raw-response store and the cache coverage log cannot be bypassed by a caller
that forgets about them. `scripts/check_boundaries.py` enforces this.
"""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import math
import os
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import httpx
import structlog

from strategy_lab.config import DEMO_BASE_URL, DEMO_HOST, PRO_BASE_URL, PRO_HOST, Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.capabilities import coin_cache_max_age
from strategy_lab.ingest.ledger import ApiLedger, BudgetGuard
from strategy_lab.ingest.limiter import RetryPolicy, TokenBucket, parse_retry_after
from strategy_lab.ingest.models import Candle, Interval, PoolMeta, PoolQuality, Timeframe
from strategy_lab.ingest.pools import (
    MAX_PAGES,
    MEGAFILTER_PATH,
    PAGE_SIZE,
    DiscoveryError,
    DiscoveryOutcome,
    discovery_params,
    parse_pool_page,
)
from strategy_lab.ingest.provenance import record_candle_provenance
from strategy_lab.ingest.universe_models import (
    DETAIL_TTL,
    DEX_TTL,
    DISCOVERY_TTL,
    DiscoveryPage,
    PoolSnapshot,
    canonical_address,
    parse_discovery_page,
)
from strategy_lab.ingest.universes import UniverseCriteria
from strategy_lab.ingest.validate import validate_candles

log = structlog.get_logger(__name__)

DEFAULT_PAGE_LIMIT = 1000
MAX_PAGES_PER_REQUEST = 200
MAX_RANGE_SECONDS = 6 * 30 * 86_400  # the API caps a single range at six months
MAX_RESPONSE_BYTES = 12 * 1024 * 1024
_ROUTE = re.compile(
    r"/key|/coins/(?:markets|list|[a-z0-9-]{1,128}/ohlc/range)|/search|/onchain/search/pools|"
    r"/onchain/networks/solana/(?:dexes|trending_pools|new_pools|"
    r"pools(?:/[A-Za-z0-9_-]{1,128}(?:/ohlcv/(?:day|hour|minute))?)?)"
)
CLOSE_GRACE_SECONDS = 15  # a bar is closed once its interval plus this is past

QueryValue = str | int | float | bool | None


class CoinGeckoError(RuntimeError):
    def __init__(self, message: str, *, status: int | None = None) -> None:
        self.status = status
        super().__init__(message)


class CandleOrderError(CoinGeckoError):
    def __init__(self, *, duplicate: bool) -> None:
        self.code = "duplicate" if duplicate else "out_of_order"
        issue = "duplicate timestamps" if duplicate else "out-of-order candles"
        super().__init__(f"CoinGecko returned {issue}. The page was rejected. Retry history.")


class MissingFixture(CoinGeckoError):
    """Offline mode was asked for a response that was never recorded."""


class Purpose(StrEnum):
    BACKFILL = "backfill"
    REFRESH = "refresh"


@dataclass(frozen=True, slots=True)
class FetchOutcome:
    pool_id: str
    timeframe: Timeframe
    requested: Interval
    covered: Interval | None
    quality: PoolQuality
    new_rows: int
    api_calls: int
    by_pool_seconds: float = 0.0
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def fetched_from_cache(self) -> bool:
        return self.api_calls == 0


@dataclass(frozen=True, slots=True)
class ApiUsage:
    """Validated account and API-key credit counters from the paid /key endpoint."""

    plan: str
    rate_limit_request_per_minute: int
    monthly_call_credit: int
    current_total_monthly_calls: int
    current_remaining_monthly_calls: int
    api_key_rate_limit_request_per_minute: int
    api_key_monthly_call_credit: int
    api_key_current_total_monthly_calls: int

    @classmethod
    def from_payload(cls, payload: object) -> ApiUsage:
        if not isinstance(payload, dict):
            raise CoinGeckoError("CoinGecko API usage response was not an object")
        plan = payload.get("plan")
        if not isinstance(plan, str) or not plan.strip():
            raise CoinGeckoError("CoinGecko API usage response had no plan")
        names = (
            "rate_limit_request_per_minute",
            "monthly_call_credit",
            "current_total_monthly_calls",
            "current_remaining_monthly_calls",
            "api_key_rate_limit_request_per_minute",
            "api_key_monthly_call_credit",
            "api_key_current_total_monthly_calls",
        )
        values: dict[str, int] = {}
        for name in names:
            value = payload.get(name)
            if type(value) is not int or value < 0:
                raise CoinGeckoError(f"CoinGecko API usage response had an invalid {name}")
            values[name] = value
        if values["current_remaining_monthly_calls"] > values["monthly_call_credit"]:
            raise CoinGeckoError("CoinGecko API usage response had inconsistent account credits")
        return cls(plan=plan.strip(), **values)


class RawStore:
    """Compressed raw responses, keyed by canonical request.

    Same key on the way in and the way out, so a recorded response can be
    replayed forever and a parser fix never needs the network again.
    """

    def __init__(self, directory: Path, *, enabled: bool = True) -> None:
        self._directory = directory
        self._enabled = enabled

    @staticmethod
    def key_of(path: str, params: Mapping[str, QueryValue]) -> str:
        canonical = json.dumps(
            {"path": path, "params": params}, sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]

    def save(self, key: str, payload: object, *, observed_at: int | None = None) -> None:
        if not self._enabled:
            return
        self._directory.mkdir(parents=True, exist_ok=True)
        target = self._directory / f"{key}.json.gz"
        with gzip.open(target, "wt", encoding="utf-8") as handle:
            json.dump(payload, handle)
        if observed_at is not None:
            os.utime(target, (observed_at, observed_at))

    def observed_at(self, key: str) -> int | None:
        target = self._directory / f"{key}.json.gz"
        return int(target.stat().st_mtime) if target.is_file() else None

    def load(self, key: str) -> object | None:
        target = self._directory / f"{key}.json.gz"
        if not target.is_file():
            return None
        with gzip.open(target, "rt", encoding="utf-8") as handle:
            payload: object = json.load(handle)
        return payload

    def load_recent(self, key: str, *, max_age: int, now: int) -> object | None:
        target = self._directory / f"{key}.json.gz"
        if not target.is_file() or max(0.0, now - target.stat().st_mtime) > max_age:
            return None
        return self.load(key)


class FixtureStore:
    """Committed, synthetic-by-default fixtures for tests and offline runs."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def load(self, key: str) -> object | None:
        target = self._directory / f"{key}.json"
        if not target.is_file():
            return None
        with target.open("rt", encoding="utf-8") as handle:
            payload: object = json.load(handle)
        return payload


def _settled_end(now: int, timeframe: Timeframe) -> int:
    """Exclusive end of the newest bar whose interval and grace are in the past."""
    step = timeframe.seconds
    return ((now - step - CLOSE_GRACE_SECONDS) // step) * step + step


def _parse_ohlcv(payload: object, *, pool_id: str) -> list[list[float]]:
    if not isinstance(payload, dict):
        raise CoinGeckoError(f"Unexpected response body for pool {pool_id}: not an object")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise CoinGeckoError(f"Unexpected response body for pool {pool_id}: missing 'data'")
    attributes = data.get("attributes")
    if not isinstance(attributes, dict):
        raise CoinGeckoError(f"Unexpected response body for pool {pool_id}: missing 'attributes'")
    raw_list = attributes.get("ohlcv_list")
    if not isinstance(raw_list, list):
        raise CoinGeckoError(f"Unexpected response body for pool {pool_id}: missing 'ohlcv_list'")

    rows: list[list[float]] = []
    for row in raw_list:
        if (
            not isinstance(row, list)
            or len(row) != 6
            or any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in row)
        ):
            raise CoinGeckoError(f"Malformed numeric candle row for pool {pool_id}")
        values = [float(value) for value in row]
        if not all(math.isfinite(value) for value in values):
            raise CoinGeckoError(f"Non-finite candle row for pool {pool_id}")
        rows.append(values)
    # Check each page before sorting. Pagination may repeat its inclusive boundary
    # on the next page, which _fetch_interval removes before joining pages.
    timestamps = [row[0] for row in rows]
    if len(set(timestamps)) != len(timestamps):
        raise CandleOrderError(duplicate=True)
    if timestamps != sorted(timestamps) and timestamps != sorted(timestamps, reverse=True):
        raise CandleOrderError(duplicate=False)
    return rows


class CoinGeckoClient:
    def __init__(
        self,
        settings: Settings,
        cache: CandleCache,
        ledger: ApiLedger,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        offline: bool = False,
        store_raw: bool = True,
        clock: Callable[[], float] = time.time,
        bucket: TokenBucket | None = None,
        retry: RetryPolicy | None = None,
        max_total_attempts: int | None = None,
    ) -> None:
        expected = PRO_BASE_URL if settings.coingecko_plan == "pro" else DEMO_BASE_URL
        self._official = settings.coingecko_api_base == expected or isinstance(
            transport, httpx.MockTransport
        )
        self._settings = settings
        self._max_total_attempts = max_total_attempts
        self._dispatched_attempts = 0
        self._cache = cache
        self._ledger = ledger
        self._offline = offline
        self._clock = clock
        self._guard = BudgetGuard(
            ledger,
            soft_limit=settings.coingecko_budget_soft,
            hard_limit=settings.coingecko_budget_hard,
        )
        self._bucket = bucket or TokenBucket(settings.coingecko_max_rpm)
        self._keyless_bucket = TokenBucket(5)
        self._retry = retry or RetryPolicy(max_attempts=settings.coingecko_max_attempts)
        self._semaphore = asyncio.Semaphore(settings.coingecko_max_concurrency)
        self._inflight: dict[str, asyncio.Task[list[list[float]]]] = {}
        self._market_inflight: dict[str, asyncio.Task[object]] = {}
        self._raw = RawStore(settings.cache_path / "http", enabled=store_raw)
        self._fixtures = FixtureStore(settings.cache_path / "fixtures")
        self._client = httpx.AsyncClient(
            base_url=settings.coingecko_api_base,
            timeout=httpx.Timeout(
                settings.coingecko_request_timeout_seconds,
                connect=min(10.0, settings.coingecko_request_timeout_seconds),
            ),
            transport=transport,
            headers={"Accept": "application/json", "Accept-Encoding": "identity"},
            follow_redirects=False,
        )

    async def __aenter__(self) -> CoinGeckoClient:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        # Shared requests survive an individual waiter, but never their owning client.
        pending = (*self._market_inflight.values(), *self._inflight.values())
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        await self._client.aclose()

    def _now(self) -> int:
        return int(self._clock())

    @property
    def dispatched_attempts(self) -> int:
        return self._dispatched_attempts

    # Public API ------------------------------------------------------------

    async def fetch_api_usage(self) -> ApiUsage:
        """Read validated account and key credit counters through the ledgered client."""
        path = "/key"
        params: dict[str, QueryValue] = {}
        key = RawStore.key_of(path, params)
        payload = await self._request_payload(path, params, key, label="API usage")
        return ApiUsage.from_payload(payload)

    async def _market_payload(
        self, path: str, params: dict[str, QueryValue], *, ttl: int
    ) -> object:
        key = RawStore.key_of(path, params)
        task = self._market_inflight.get(key)
        if task is None:
            task = asyncio.create_task(
                self._request_payload(
                    path,
                    params,
                    key,
                    label="Solana pool discovery",
                    cache_max_age=ttl,
                )
            )
            self._market_inflight[key] = task

            def finished(completed: asyncio.Task[object]) -> None:
                if self._market_inflight.get(key) is completed:
                    self._market_inflight.pop(key, None)
                if not completed.cancelled():
                    completed.exception()

            task.add_done_callback(finished)
        return await asyncio.shield(task)

    async def fetch_discovery_page(
        self, kind: str, *, page: int = 1, query: str = ""
    ) -> DiscoveryPage:
        """One bounded page. Only search is exposed through private Lab discovery."""
        if kind not in {"top", "trending", "new", "search"} or not 1 <= page <= 10:
            raise ValueError("Choose top, trending, new or search and a page from 1 to 10")
        if kind == "search" and not 1 <= len(query.strip()) <= 100:
            raise ValueError("Pool search requires 1 to 100 characters")
        paths = {
            "top": "/onchain/networks/solana/pools",
            "trending": "/onchain/networks/solana/trending_pools",
            "new": "/onchain/networks/solana/new_pools",
            "search": "/onchain/search/pools",
        }
        params: dict[str, QueryValue] = {"include": "base_token,quote_token,dex", "page": page}
        if kind == "top":
            params["sort"] = "h24_tx_count_desc"
        elif kind == "trending":
            params["duration"] = "24h"
        elif kind == "search":
            params.update(network="solana", query=query.strip())
        payload = await self._market_payload(paths[kind], params, ttl=DISCOVERY_TTL)
        try:
            observed = self._raw.observed_at(RawStore.key_of(paths[kind], params))
            return parse_discovery_page(payload, observed_at=observed or self._now())
        except ValueError as exc:
            raise CoinGeckoError("CoinGecko pool discovery returned an invalid data array") from exc

    async def fetch_market_pool(self, pool_id: str) -> PoolSnapshot:
        address = canonical_address(pool_id)
        path = f"/onchain/networks/solana/pools/{address}"
        params: dict[str, QueryValue] = {"include": "base_token,quote_token,dex"}
        payload = await self._market_payload(
            path,
            params,
            ttl=DETAIL_TTL,
        )
        if not isinstance(payload, dict):
            raise CoinGeckoError("CoinGecko pool detail is unavailable")
        try:
            result = parse_discovery_page(
                {"data": [payload.get("data")], "included": payload.get("included", [])},
                observed_at=self._raw.observed_at(RawStore.key_of(path, params)) or self._now(),
            )
        except ValueError as exc:
            raise CoinGeckoError("CoinGecko pool detail is invalid") from exc
        if len(result.pools) != 1 or result.pools[0].pool_id != address:
            raise CoinGeckoError("CoinGecko pool detail does not match the requested address")
        return result.pools[0]

    async def fetch_pool_dexes(self, *, page: int = 1) -> list[dict[str, str]]:
        if not 1 <= page <= 10:
            raise ValueError("DEX pages must be between 1 and 10")
        payload = await self._market_payload(
            "/onchain/networks/solana/dexes",
            {"page": page},
            ttl=DEX_TTL,
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise CoinGeckoError("CoinGecko DEX metadata is unavailable")
        rows: list[dict[str, str]] = []
        for raw in payload["data"]:
            if not isinstance(raw, dict) or raw.get("type") != "dex":
                raise CoinGeckoError("Invalid DEX metadata")
            identifier, attributes = raw.get("id"), raw.get("attributes")
            if (
                not isinstance(identifier, str)
                or not re.fullmatch(r"[a-z0-9_-]{1,100}", identifier)
                or not isinstance(attributes, dict)
            ):
                raise CoinGeckoError("Invalid DEX identity")
            name = attributes.get("name")
            if not isinstance(name, str) or not 1 <= len(name) <= 160:
                raise CoinGeckoError("Invalid DEX name")
            rows.append({"id": identifier, "name": "".join(c for c in name if c.isprintable())})
        return rows

    async def fetch_top_crypto(self, *, keyless: bool = False) -> list[dict[str, object]]:
        """One operator-requested top-100 catalogue, not a pool or execution feed."""
        path = "/coins/markets"
        params: dict[str, QueryValue] = {
            "vs_currency": "usd",
            "order": "market_cap_desc",
            "per_page": 100,
            "page": 1,
            "sparkline": "false",
        }
        payload = await self._request_payload(
            path,
            params,
            RawStore.key_of(path, params),
            label="top crypto catalogue",
            keyless=keyless,
            cache_max_age=86_400,
        )
        if not isinstance(payload, list) or not 1 <= len(payload) <= 100:
            raise CoinGeckoError("Unexpected top crypto catalogue response")
        rows: list[dict[str, object]] = []
        seen: set[str] = set()
        for item in payload:
            if not isinstance(item, dict):
                raise CoinGeckoError("Invalid crypto catalogue entry")
            coin_id, symbol, name = (item.get(key) for key in ("id", "symbol", "name"))
            rank = item.get("market_cap_rank")
            if (
                not all(
                    isinstance(value, str) and 0 < len(value) <= 300
                    for value in (coin_id, symbol, name)
                )
                or not isinstance(coin_id, str)
                or coin_id in seen
                or (rank is not None and (type(rank) is not int or rank < 1))
            ):
                raise CoinGeckoError("Invalid crypto catalogue identity or rank")
            seen.add(coin_id)
            rows.append({"id": coin_id, "symbol": symbol, "name": name, "market_cap_rank": rank})
        return rows

    async def fetch_coin_list(self, *, keyless: bool = True) -> list[dict[str, str]]:
        """Canonical active coin identities only, never a market-cap ranking."""
        path = "/coins/list"
        params: dict[str, QueryValue] = {"include_platform": "false"}
        payload = await self._request_payload(
            path,
            params,
            RawStore.key_of(path, params),
            label="coin identities",
            keyless=keyless,
            cache_max_age=86_400,
        )
        if not isinstance(payload, list) or len(payload) > 100_000:
            raise CoinGeckoError("Unexpected coin identity catalogue")
        rows: list[dict[str, str]] = []
        seen: set[str] = set()
        for item in payload:
            if not isinstance(item, dict):
                raise CoinGeckoError("Invalid coin identity")
            values = {key: item.get(key) for key in ("id", "symbol", "name")}
            if any(
                not isinstance(value, str) or not 0 < len(value) <= 300 for value in values.values()
            ):
                raise CoinGeckoError("Invalid coin identity fields")
            row = {key: str(value) for key, value in values.items()}
            if row["id"] in seen:
                raise CoinGeckoError("Duplicate coin identity")
            seen.add(row["id"])
            rows.append(row)
        return rows

    async def fetch_coin_search(self, query: str) -> list[dict[str, object]]:
        """Resolve a name or symbol to coin identities. Discovery only.

        A search hit proves identity, never that historical OHLC exists for a
        requested range. That check happens when history loads.
        """
        text = query.strip()
        if not 1 <= len(text) <= 100 or not all(c.isprintable() or c == " " for c in text):
            raise ValueError("Coin search needs 1 to 100 printable characters")
        path = "/search"
        params: dict[str, QueryValue] = {"query": text}
        payload = await self._request_payload(
            path,
            params,
            RawStore.key_of(path, params),
            label="coin search",
            cache_max_age=300,
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("coins"), list):
            raise CoinGeckoError("Unexpected coin search response")
        rows: list[dict[str, object]] = []
        seen: set[str] = set()
        for item in payload["coins"]:
            if not isinstance(item, dict):
                raise CoinGeckoError("Invalid coin search entry")
            coin_id, symbol, name = (item.get(key) for key in ("id", "symbol", "name"))
            rank = item.get("market_cap_rank")
            if not all(
                isinstance(value, str) and 0 < len(value) <= 300
                for value in (coin_id, symbol, name)
            ):
                raise CoinGeckoError("Invalid coin search identity")
            assert isinstance(coin_id, str) and isinstance(symbol, str) and isinstance(name, str)
            if (
                re.fullmatch(r"[a-z0-9][a-z0-9-]{0,127}", coin_id) is None
                or coin_id in seen
                or (rank is not None and (type(rank) is not int or rank < 1))
            ):
                raise CoinGeckoError("Invalid coin search identity")
            seen.add(coin_id)
            rows.append(
                {
                    "id": coin_id,
                    "symbol": "".join(c for c in symbol if c.isprintable()),
                    "name": "".join(c for c in name if c.isprintable()),
                    "market_cap_rank": rank,
                }
            )
            if len(rows) >= 50:
                break
        return rows

    async def fetch_coin_ohlc(
        self, coin_id: str, timeframe: str, *, start: int, end: int
    ) -> list[list[float]]:
        """Chart-only coin candles; upstream close milliseconds become open seconds.

        Coin OHLC has no volume. A caller must retain unavailable volume rather
        than substituting rolling 24-hour volume from a market-chart response.
        """
        if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,127}", coin_id) is None:
            raise ValueError("Use a canonical CoinGecko coin id")
        if timeframe not in {"1h", "1d"}:
            raise ValueError("Coin OHLC supports only 1h and 1d in this application")
        step = 3_600 if timeframe == "1h" else 86_400
        max_range = (31 if timeframe == "1h" else 180) * 86_400
        if (
            type(start) is not int
            or type(end) is not int
            or start < 0
            or end <= start
            or end - start > max_range
            or start % step
            or end % step
        ):
            raise ValueError("Choose an aligned coin OHLC range within the provider limit")
        path = f"/coins/{coin_id}/ohlc/range"
        params: dict[str, QueryValue] = {
            "vs_currency": "usd",
            "from": start,
            "to": end,
            "interval": "hourly" if timeframe == "1h" else "daily",
        }
        payload = await self._request_payload(
            path,
            params,
            RawStore.key_of(path, params),
            label="coin OHLC history",
            cache_max_age=coin_cache_max_age(end, self._now()),
        )
        if not isinstance(payload, list) or len(payload) > 745:
            raise CoinGeckoError("Unexpected coin OHLC response")
        candles: dict[int, list[float]] = {}
        for row in payload:
            if (
                not isinstance(row, list)
                or len(row) != 5
                or any(
                    isinstance(value, bool) or not isinstance(value, (int, float)) for value in row
                )
            ):
                raise CoinGeckoError("Invalid coin OHLC row")
            values = [float(value) for value in row]
            close_ms, opening, high, low, close = values
            if (
                not all(math.isfinite(value) for value in values)
                or close_ms % (step * 1000)
                or min(opening, high, low, close) <= 0
                or high < max(opening, close)
                or low > min(opening, close)
                or high < low
            ):
                raise CoinGeckoError("Invalid coin OHLC values or close timestamp")
            ts = int(close_ms // 1000) - step
            if start <= ts < end and ts + step + CLOSE_GRACE_SECONDS <= self._now():
                candidate = [float(ts), opening, high, low, close]
                if ts in candles and candles[ts] != candidate:
                    raise CoinGeckoError("Conflicting duplicate coin OHLC candle")
                candles[ts] = candidate
        return [candles[ts] for ts in sorted(candles)]

    async def fetch_pool_metadata(
        self, pool_id: str, *, allow_over_soft_budget: bool = False
    ) -> PoolMeta:
        """Resolve a known address once, without requiring Analyst discovery.

        Cached metadata contains historical maxima, not a live liquidity quote.
        Only the fixed Solana pool endpoint is used for a missing identity.
        """
        bare = pool_id.removeprefix("solana_")
        if not bare or not bare.isalnum() or len(bare) > 128:
            raise ValueError("A pool address must contain only letters and digits")
        cached = self._cache.get_pool(bare)
        if cached is not None:
            return cached
        if not self._offline:
            self._guard.check(essential=False, allow_over_soft=allow_over_soft_budget)
        path = f"/onchain/networks/solana/pools/{bare}"
        params: dict[str, QueryValue] = {"include": "base_token,quote_token,dex"}
        payload = await self._request_payload(
            path,
            params,
            RawStore.key_of(path, params),
            label=f"pool {bare}",
            allow_over_soft_budget=allow_over_soft_budget,
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
            raise CoinGeckoError(f"Unexpected pool metadata for {bare}")
        parsed = parse_pool_page(
            {"data": [payload["data"]], "included": payload.get("included", [])}
        )
        if len(parsed.pools) != 1 or parsed.pools[0].pool_id != bare:
            raise CoinGeckoError(f"Invalid or mismatched pool metadata for {bare}")
        meta = parsed.pools[0]
        self._cache.upsert_pool(meta)
        return meta

    async def fetch_pool_ohlcv(
        self,
        pool_id: str,
        timeframe: Timeframe,
        *,
        start: int,
        end: int | None = None,
        purpose: Purpose = Purpose.BACKFILL,
        allow_over_soft_budget: bool = False,
        max_pages: int = MAX_PAGES_PER_REQUEST,
    ) -> FetchOutcome:
        """Fetch the missing part of a range, cache it, and report the quality.

        `pool_id` is the pool address, which is what the OHLCV path needs and
        what the cache keys on. CoinGecko's `solana_<address>` id is kept as
        metadata on the pool, not used as an identity.

        Only closed bars are requested and stored. A range that reaches into the
        bar still forming is clamped back to the last settled bar, so a pool with
        no new bar due costs no call at all.
        """
        now = self._now()
        end_ts = now if end is None else min(end, now)
        if end_ts <= start:
            raise ValueError(f"Empty range: start {start} is not before end {end_ts}")
        if end_ts - start > MAX_RANGE_SECONDS:
            raise ValueError(
                "Requested range is longer than six months, which the API refuses. "
                "Split it into smaller ranges."
            )

        # Nothing can be known about a bar before it closes, so the API is never
        # asked for one. Clamping to the newest settled bar is also what makes a
        # repeat run free: the tail moves only when a bar closes, and asking again
        # inside the same bar would spend a call to learn nothing.
        settled_to = min(end_ts, _settled_end(now, timeframe))
        if settled_to <= start:
            return FetchOutcome(
                pool_id=pool_id,
                timeframe=timeframe,
                requested=Interval(start, end_ts),
                covered=None,
                quality=self._cache.quality(pool_id, timeframe),
                new_rows=0,
                api_calls=0,
                notes=("the range sits inside the bar that is still forming",),
            )

        requested = Interval(start, settled_to)
        gaps = self._cache.missing(pool_id, timeframe, requested)

        new_rows = 0
        calls = 0
        covered_parts: list[Interval] = []
        notes: list[str] = []

        for gap in gaps:
            rows, calls_for_gap, gap_covered = await self._fetch_interval(
                pool_id,
                timeframe,
                gap,
                purpose=purpose,
                allow_over_soft_budget=allow_over_soft_budget,
                max_pages=max_pages,
            )
            calls += calls_for_gap
            if gap_covered is None:
                continue

            # A bar is closed when its whole interval plus the grace period is in
            # the past. The newest bar on a live request is still forming, and
            # caching it as if it were closed would leak the future into every
            # backtest: `ON CONFLICT DO NOTHING` would then keep that partial bar
            # forever. It is dropped here, at the boundary, and refetched on the
            # next run once it is closed.
            closed_rows = [
                row for row in rows if int(row[0]) + timeframe.seconds + CLOSE_GRACE_SECONDS <= now
            ]
            validated = validate_candles(closed_rows, timeframe, pool_id=pool_id)
            if validated.dropped or any(
                bar.ts % timeframe.seconds
                or not 0 < bar.l <= min(bar.o, bar.c) <= max(bar.o, bar.c) <= bar.h
                or bar.v < 0
                for bar in validated.candles
            ):
                raise CoinGeckoError("Invalid history batch; coverage has not been recorded")
            forming = len(rows) - len(closed_rows)
            if forming:
                notes.append(f"{forming} forming bar(s) left for the next run")
            # Coverage is a claim about settled bars, not about the clock. Ending
            # it at wall-clock now would claim the forming bar that was just
            # dropped, and `subtract` would then never ask for it again.
            settled = Interval(
                gap_covered.start,
                max(gap_covered.start, min(gap_covered.end, _settled_end(now, timeframe))),
            )
            covered_parts.append(settled)
            # Coverage is recorded even when the range held no trades: a gap is a
            # fact about the pool, not a missing fetch, and refetching it wastes calls.
            # Autocommit per row can take minutes and leave bars without evidence.
            # Only the write phase is transactional, never the provider requests.
            db = self._cache._db
            db.execute("SAVEPOINT history_batch")
            try:
                new_rows += self._cache.upsert_candles(pool_id, timeframe, validated.candles)
                record_candle_provenance(
                    db,
                    pool_id,
                    timeframe,
                    validated.candles,
                    source="fixture" if self._offline else "coingecko",
                    observed_at=now,
                )
                self._cache.record_fetch(
                    pool_id,
                    timeframe,
                    settled,
                    rows=len(validated.candles),
                    source="fixture" if self._offline else "rest",
                )
            except BaseException:
                db.execute("ROLLBACK TO history_batch")
                raise
            finally:
                db.execute("RELEASE history_batch")

        covered: Interval | None = None
        if covered_parts:
            covered = Interval(
                min(part.start for part in covered_parts),
                max(part.end for part in covered_parts),
            )

        return FetchOutcome(
            pool_id=pool_id,
            timeframe=timeframe,
            requested=requested,
            covered=covered,
            quality=self._cache.quality(pool_id, timeframe),
            new_rows=new_rows,
            api_calls=calls,
            notes=tuple(notes),
        )

    async def discover_pools(
        self,
        criteria: UniverseCriteria,
        *,
        max_pages: int = MAX_PAGES,
        allow_over_soft_budget: bool = False,
    ) -> DiscoveryOutcome:
        """Read the megafilter newest first, until the window is covered.

        The API pages forwards only and sorts by creation time, so the stop
        condition is the oldest creation time on the page, not a timestamp
        cursor. A window is sent as an age band, which is what makes an older
        window reachable at all: roughly 43,000 pools a day exist, so paging from
        the newest pool back three months would cost about 195,000 requests. No
        reserve or volume filter is sent: either would remove the pools that
        stopped trading, which are the ones worth testing on.
        """
        if self._offline:
            raise DiscoveryError(
                "Discovery needs a live key. Recorded pages are keyed by page and "
                "window, so they cannot be replayed for a different window. Offline, "
                "build the universe from the cached pool catalogue instead."
            )
        if self._settings.coingecko_plan != "pro":
            raise DiscoveryError(
                "Pool discovery uses the megafilter endpoint, which needs a Pro key on "
                "the Analyst plan or above. A Demo key can still seed candles for a pool "
                "you already know, and the seeded demo runs from stored data."
            )

        collected: list[PoolMeta] = []
        seen: set[str] = set()
        skipped: list[str] = []
        pages = 0

        for page_number in range(1, max_pages + 1):
            self._guard.check(essential=False, allow_over_soft=allow_over_soft_budget)
            params: dict[str, QueryValue] = dict(
                discovery_params(criteria, page_number, now=self._now())
            )
            key = RawStore.key_of(MEGAFILTER_PATH, params)
            payload = await self._request_payload(
                MEGAFILTER_PATH,
                params,
                key,
                label=f"pool discovery page {page_number}",
                allow_over_soft_budget=allow_over_soft_budget,
            )
            parsed = parse_pool_page(payload)
            pages += 1
            skipped.extend(parsed.skipped)

            for pool in parsed.pools:
                if pool.pool_id in seen:
                    continue
                seen.add(pool.pool_id)
                collected.append(pool)
                self._cache.upsert_pool(pool)

            if len(collected) >= criteria.max_pools:
                collected = collected[: criteria.max_pools]
                break
            if parsed.size < PAGE_SIZE:
                break
            oldest = min(
                (pool.created_at for pool in parsed.pools if pool.created_at is not None),
                default=None,
            )
            if (
                criteria.created_after is not None
                and oldest is not None
                and oldest < criteria.created_after
            ):
                break
        else:
            return DiscoveryOutcome(
                pools=tuple(collected),
                pages=pages,
                api_calls=pages,
                skipped=tuple(skipped),
                truncated=True,
            )

        return DiscoveryOutcome(
            pools=tuple(collected),
            pages=pages,
            api_calls=pages,
            skipped=tuple(skipped),
            truncated=False,
        )

    # Internals -------------------------------------------------------------

    async def _fetch_interval(
        self,
        pool_id: str,
        timeframe: Timeframe,
        interval: Interval,
        *,
        purpose: Purpose,
        allow_over_soft_budget: bool,
        max_pages: int,
    ) -> tuple[list[list[float]], int, Interval | None]:
        collected: list[list[float]] = []
        covered_from = interval.end
        pages = 0

        for _ in range(max_pages):
            if not self._offline:
                self._guard.check(
                    essential=purpose is Purpose.REFRESH,
                    allow_over_soft=allow_over_soft_budget,
                )
            page = await self._page(
                pool_id,
                timeframe,
                before_ts=covered_from,
                purpose=purpose,
                allow_over_soft_budget=allow_over_soft_budget,
            )
            pages += 1

            usable = [row for row in page if row[0] < covered_from]
            if not usable:
                covered_from = interval.start
                break

            oldest = int(min(row[0] for row in usable))
            collected.extend(row for row in usable if row[0] >= interval.start)
            covered_from = oldest
            if covered_from <= interval.start:
                covered_from = interval.start
                break

        if covered_from > interval.end:
            covered_from = interval.end
        effective = Interval(covered_from, interval.end)
        # Replayed fixtures spend no quota, so they must not inflate the call count.
        return collected, (0 if self._offline else pages), (effective if pages else None)

    async def _page(
        self,
        pool_id: str,
        timeframe: Timeframe,
        *,
        before_ts: int,
        purpose: Purpose = Purpose.BACKFILL,
        allow_over_soft_budget: bool = False,
    ) -> list[list[float]]:
        path = f"/onchain/networks/solana/pools/{pool_id}/ohlcv/{timeframe.api_path}"
        params: dict[str, QueryValue] = {
            "aggregate": timeframe.api_aggregate,
            "before_timestamp": before_ts,
            "limit": DEFAULT_PAGE_LIMIT,
            "currency": "usd",
        }
        key = RawStore.key_of(path, params)

        existing = self._inflight.get(key)
        if existing is not None:
            return await asyncio.shield(existing)

        task = asyncio.create_task(
            self._request_ohlcv(
                path,
                params,
                key,
                pool_id=pool_id,
                purpose=purpose,
                allow_over_soft_budget=allow_over_soft_budget,
            )
        )
        self._inflight[key] = task

        def finished(completed: asyncio.Task[list[list[float]]]) -> None:
            self._inflight.pop(key, None)
            if not completed.cancelled():
                completed.exception()

        task.add_done_callback(finished)
        return await asyncio.shield(task)

    async def _request_ohlcv(
        self,
        path: str,
        params: dict[str, QueryValue],
        key: str,
        *,
        pool_id: str,
        purpose: Purpose = Purpose.BACKFILL,
        allow_over_soft_budget: bool = False,
    ) -> list[list[float]]:
        payload = await self._request_payload(
            path,
            params,
            key,
            label=f"pool {pool_id}",
            essential=purpose is Purpose.REFRESH,
            allow_over_soft_budget=allow_over_soft_budget,
        )
        meta = payload.get("meta") if isinstance(payload, dict) else None
        if isinstance(meta, dict) and (pool := self._cache.get_pool(pool_id)):
            for side, expected in (("base", pool.base_token), ("quote", pool.quote_token)):
                token = meta.get(side)
                if (
                    isinstance(token, dict)
                    and expected
                    and token.get("address") is not None
                    and token["address"] != expected.removeprefix("solana_")
                ):
                    raise CoinGeckoError("Candle token identity does not match the pool")
        return _parse_ohlcv(payload, pool_id=pool_id)

    async def _request_payload(
        self,
        path: str,
        params: dict[str, QueryValue],
        key: str,
        *,
        label: str,
        essential: bool = False,
        allow_over_soft_budget: bool = False,
        keyless: bool = False,
        cache_max_age: int | None = None,
    ) -> object:
        if path != MEGAFILTER_PATH and not _ROUTE.fullmatch(path):
            raise ValueError("Unsupported CoinGecko endpoint")
        if keyless:
            if path not in {"/coins/list", "/coins/markets"}:
                raise ValueError("Only public coin catalogues use keyless access")
            key = RawStore.key_of("keyless:" + path, params)
        if self._offline:
            payload = self._raw.load(key)
            if payload is None:
                payload = self._fixtures.load(key)
            if payload is None:
                raise MissingFixture(
                    f"No recorded response for {path} with params {params}. "
                    "Record it once with a key, or add a fixture."
                )
            self._ledger.record(endpoint=path, params_hash=key, status="offline", source="fixture")
            return payload

        if cache_max_age is not None:
            cached = self._raw.load_recent(key, max_age=cache_max_age, now=self._now())
            if cached is not None:
                self._ledger.record(endpoint=path, params_hash=key, status="cached", source="cache")
                return cached

        if not keyless and not self._official:
            raise CoinGeckoError("Choose the official CoinGecko host for the configured plan")
        attempt = 0
        last_error: Exception | None = None

        max_attempts = 1 if keyless else self._retry.max_attempts
        while attempt < max_attempts:
            attempt += 1
            await (self._keyless_bucket if keyless else self._bucket).acquire()
            async with self._semaphore:
                headers = {} if keyless else self._auth_header()
                if (
                    self._max_total_attempts is not None
                    and self._dispatched_attempts >= self._max_total_attempts
                ):
                    raise CoinGeckoError(
                        "The operator import reached its whole-operation attempt ceiling"
                    )
                reservation = self._ledger.reserve(
                    endpoint=path,
                    params_hash=key,
                    soft_limit=self._settings.coingecko_budget_soft,
                    hard_limit=self._settings.coingecko_budget_hard,
                    essential=essential,
                    allow_over_soft=allow_over_soft_budget,
                    source="keyless" if keyless else "rest",
                )
                self._dispatched_attempts += 1
                received_status = None
                try:
                    url = DEMO_BASE_URL + path if keyless else path
                    async with asyncio.timeout(self._settings.coingecko_request_timeout_seconds):
                        async with self._client.stream(
                            "GET", url, params=params, headers=headers
                        ) as upstream:
                            received_status = upstream.status_code
                            length = upstream.headers.get("content-length")
                            if length and (
                                not length.isdecimal()
                                or len(length) > 10
                                or int(length) > MAX_RESPONSE_BYTES
                            ):
                                raise CoinGeckoError("CoinGecko response exceeded the size limit")
                            content = bytearray()
                            async for chunk in upstream.aiter_bytes(65536):
                                if len(content) + len(chunk) > MAX_RESPONSE_BYTES:
                                    raise CoinGeckoError(
                                        "CoinGecko response exceeded the size limit"
                                    )
                                content.extend(chunk)
                            response = httpx.Response(
                                upstream.status_code,
                                content=bytes(content),
                                headers={"retry-after": upstream.headers.get("retry-after", "")},
                            )
                except CoinGeckoError:
                    self._ledger.complete(reservation, status="response_too_large")
                    raise
                except asyncio.CancelledError:
                    self._ledger.complete(reservation, status="cancelled")
                    raise
                except (httpx.HTTPError, TimeoutError) as exc:
                    if received_status and 400 <= received_status < 500 and received_status != 429:
                        self._ledger.complete(reservation, status=str(received_status))
                        raise CoinGeckoError(
                            "CoinGecko refused the request", status=received_status
                        ) from None
                    last_error = exc
                    self._ledger.complete(reservation, status="transport_error")
                    log.warning(
                        "coingecko.transport_error",
                        target=label,
                        attempt=attempt,
                        error=type(exc).__name__,
                    )
                    if attempt < max_attempts:
                        await self._retry.wait(attempt)
                    continue

            if response.status_code == 200:
                try:
                    payload = response.json()
                except (ValueError, RecursionError) as exc:
                    self._ledger.complete(reservation, status="invalid_json")
                    raise CoinGeckoError("CoinGecko returned invalid JSON", status=200) from exc
                self._ledger.complete(reservation, status="200")
                self._raw.save(key, payload, observed_at=self._now())
                return payload

            self._ledger.complete(reservation, status=str(response.status_code))
            if self._retry.is_retryable(response.status_code):
                retry_after = parse_retry_after(response.headers.get("retry-after"))
                log.warning(
                    "coingecko.retryable_status",
                    target=label,
                    status=response.status_code,
                    attempt=attempt,
                )
                if attempt < max_attempts:
                    await self._retry.wait(attempt, retry_after=retry_after)
                last_error = CoinGeckoError(
                    f"CoinGecko returned {response.status_code} after {attempt} attempts",
                    status=response.status_code,
                )
                continue

            raise CoinGeckoError(
                self._refusal_message(response, label),
                status=response.status_code,
            )

        raise CoinGeckoError(
            f"CoinGecko failed for {label} after {attempt} attempts ({type(last_error).__name__})",
            status=getattr(last_error, "status", None),
        )

    def _auth_header(self) -> dict[str, str]:
        key = self._settings.require_api_key()
        return {self._settings.coingecko_key_header: key}

    def _refusal_message(self, response: httpx.Response, label: str) -> str:
        """Name the setup mistake behind a refusal, without echoing the key."""
        code, _message = _error_status(response)
        if code == 10002:
            advice = "An API key is required. Check configured credentials or access mode."
        elif code == 10005:
            advice = "This endpoint is not included in the configured plan."
        elif code == 10010:
            advice = f"A Pro key must use {PRO_HOST}. Check the configured API host."
        elif code == 10011:
            advice = f"A Demo key must use {DEMO_HOST}. Check the configured API host."
        else:
            advice = "Check the pool address, selected plan and provider availability."
        return f"CoinGecko refused the request for {label}: HTTP {response.status_code}. {advice}"


def _error_status(response: httpx.Response) -> tuple[int | None, str | None]:
    """The documented error code and message, when the body carries them."""
    try:
        payload = response.json()
    except ValueError:
        return None, None
    if not isinstance(payload, dict):
        return None, None
    status = payload.get("status")
    if not isinstance(status, dict):
        return None, None
    code = status.get("error_code")
    message = status.get("error_message")
    return (
        code if isinstance(code, int) and not isinstance(code, bool) else None,
        message if isinstance(message, str) else None,
    )


def summarise_quality(outcomes: Sequence[FetchOutcome]) -> dict[str, int]:
    """Aggregate counts for a CLI summary or a run manifest."""
    return {
        "pools": len(outcomes),
        "rows": sum(outcome.quality.rows for outcome in outcomes),
        "new_rows": sum(outcome.new_rows for outcome in outcomes),
        "gaps": sum(outcome.quality.gaps for outcome in outcomes),
        "flagged_bars": sum(outcome.quality.flagged_bars for outcome in outcomes),
        "api_calls": sum(outcome.api_calls for outcome in outcomes),
    }


def candle_checksum(candles: Sequence[Candle]) -> str:
    """Stable hash of a candle series, used in the run manifest."""
    digest = hashlib.sha256()
    for bar in candles:
        digest.update(
            f"{bar.ts}:{bar.o!r}:{bar.h!r}:{bar.l!r}:{bar.c!r}:{bar.v!r}:{bar.flags};".encode()
        )
    return digest.hexdigest()
