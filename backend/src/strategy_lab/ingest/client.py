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
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import httpx
import structlog

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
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
from strategy_lab.ingest.universes import UniverseCriteria
from strategy_lab.ingest.validate import validate_candles

log = structlog.get_logger(__name__)

DEFAULT_PAGE_LIMIT = 1000
MAX_PAGES_PER_REQUEST = 200
MAX_RANGE_SECONDS = 6 * 30 * 86_400  # the API caps a single range at six months
CLOSE_GRACE_SECONDS = 15  # a bar is closed once its interval plus this is past

QueryValue = str | int | float | bool | None


class CoinGeckoError(RuntimeError):
    def __init__(self, message: str, *, status: int | None = None) -> None:
        self.status = status
        super().__init__(message)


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

    def save(self, key: str, payload: object) -> None:
        if not self._enabled:
            return
        self._directory.mkdir(parents=True, exist_ok=True)
        target = self._directory / f"{key}.json.gz"
        with gzip.open(target, "wt", encoding="utf-8") as handle:
            json.dump(payload, handle)

    def load(self, key: str) -> object | None:
        target = self._directory / f"{key}.json.gz"
        if not target.is_file():
            return None
        with gzip.open(target, "rt", encoding="utf-8") as handle:
            payload: object = json.load(handle)
        return payload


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
        if not isinstance(row, list) or len(row) < 6:
            raise CoinGeckoError(f"Malformed candle row for pool {pool_id}: {row!r}")
        rows.append([float(value) for value in row[:6]])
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
    ) -> None:
        self._settings = settings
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
        self._retry = retry or RetryPolicy()
        self._semaphore = asyncio.Semaphore(settings.coingecko_max_concurrency)
        self._inflight: dict[str, asyncio.Task[list[list[float]]]] = {}
        self._raw = RawStore(settings.cache_path / "http", enabled=store_raw)
        self._fixtures = FixtureStore(settings.cache_path / "fixtures")
        self._client = httpx.AsyncClient(
            base_url=settings.coingecko_api_base,
            timeout=httpx.Timeout(20.0, connect=10.0),
            transport=transport,
            headers={"Accept": "application/json"},
        )

    async def __aenter__(self) -> CoinGeckoClient:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    def _now(self) -> int:
        return int(self._clock())

    # Public API ------------------------------------------------------------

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
            if validated.dropped:
                notes.append(f"{validated.dropped} malformed rows dropped")
            forming = len(rows) - len(closed_rows)
            if forming:
                notes.append(f"{forming} forming bar(s) left for the next run")
            new_rows += self._cache.upsert_candles(pool_id, timeframe, validated.candles)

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
            self._cache.record_fetch(pool_id, timeframe, settled, rows=len(validated.candles))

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
                MEGAFILTER_PATH, params, key, label=f"pool discovery page {page_number}"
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
            self._guard.check(
                essential=purpose is Purpose.REFRESH,
                allow_over_soft=allow_over_soft_budget,
            )
            page = await self._page(pool_id, timeframe, before_ts=covered_from)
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
        self, pool_id: str, timeframe: Timeframe, *, before_ts: int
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

        task = asyncio.create_task(self._request_ohlcv(path, params, key, pool_id=pool_id))
        self._inflight[key] = task
        try:
            return await asyncio.shield(task)
        finally:
            self._inflight.pop(key, None)

    async def _request_ohlcv(
        self, path: str, params: dict[str, QueryValue], key: str, *, pool_id: str
    ) -> list[list[float]]:
        payload = await self._request_payload(path, params, key, label=f"pool {pool_id}")
        return _parse_ohlcv(payload, pool_id=pool_id)

    async def _request_payload(
        self, path: str, params: dict[str, QueryValue], key: str, *, label: str
    ) -> object:
        if self._offline:
            payload = self._raw.load(key) or self._fixtures.load(key)
            if payload is None:
                raise MissingFixture(
                    f"No recorded response for {path} with params {params}. "
                    "Record it once with a key, or add a fixture."
                )
            self._ledger.record(endpoint=path, params_hash=key, status="offline", source="fixture")
            return payload

        params_hash = key
        attempt = 0
        last_error: Exception | None = None

        while attempt < self._retry.max_attempts:
            attempt += 1
            await self._bucket.acquire()
            async with self._semaphore:
                try:
                    response = await self._client.get(
                        path, params=params, headers=self._auth_header()
                    )
                except httpx.HTTPError as exc:
                    last_error = exc
                    self._ledger.record(
                        endpoint=path, params_hash=params_hash, status="transport_error"
                    )
                    log.warning(
                        "coingecko.transport_error",
                        target=label,
                        attempt=attempt,
                        error=type(exc).__name__,
                    )
                    if attempt < self._retry.max_attempts:
                        await self._retry.wait(attempt)
                    continue

            self._ledger.record(
                endpoint=path, params_hash=params_hash, status=str(response.status_code)
            )

            if response.status_code == 200:
                payload = response.json()
                self._raw.save(key, payload)
                return payload

            if self._retry.is_retryable(response.status_code):
                retry_after = parse_retry_after(response.headers.get("retry-after"))
                log.warning(
                    "coingecko.retryable_status",
                    target=label,
                    status=response.status_code,
                    attempt=attempt,
                )
                if attempt < self._retry.max_attempts:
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
            f"CoinGecko failed for {label} after {attempt} attempts: {last_error}",
            status=getattr(last_error, "status", None),
        )

    def _auth_header(self) -> dict[str, str]:
        key = self._settings.require_api_key()
        return {self._settings.coingecko_key_header: key}

    def _refusal_message(self, response: httpx.Response, label: str) -> str:
        """Name the setup mistake behind a refusal, without echoing the key."""
        code, message = _error_status(response)
        plan = self._settings.coingecko_plan
        if code == 10002:
            advice = "The API key was rejected. Check COINGECKO_API_KEY."
        elif code == 10010:
            advice = (
                f"The key is valid but this endpoint is not included in the {plan} plan. "
                "On-chain pool discovery needs a Pro key on the Analyst plan or above."
            )
        elif code == 10011:
            advice = "The API key has expired. Renew it, then update COINGECKO_API_KEY."
        else:
            advice = message or _safe_detail(response)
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


def _safe_detail(response: httpx.Response) -> str:
    """A short error detail, never the request URL or headers."""
    try:
        body = response.text
    except Exception:
        return "no detail"
    return body[:200].replace("\n", " ")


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
