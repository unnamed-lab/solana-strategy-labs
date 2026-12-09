"""Operator-only Twelve Data ingestion. No public route imports this client."""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import math
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Self

import httpx
from pydantic import SecretStr, ValidationError

from strategy_lab.ingest.limiter import RetryPolicy, TokenBucket
from strategy_lab.markets.catalogue import parse_twelve_catalogue
from strategy_lab.markets.models import (
    MAX_CATALOGUE_PAGE,
    TIMEFRAMES,
    MarketAsset,
    MarketCandle,
    VolumeUnit,
)
from strategy_lab.markets.store import MarketStore

_HOST = "https://api.twelvedata.com"
_ENDPOINTS = frozenset({"/stocks", "/forex_pairs", "/time_series"})
_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
_MAX_RETRY_WAIT = 60.0


class TwelveDataError(RuntimeError):
    """A sanitised provider refusal, never a raw body or a request URL."""


def require_key(value: SecretStr | None) -> SecretStr:
    if value is None or not value.get_secret_value().strip():
        raise TwelveDataError(
            "TWELVEDATA_API_KEY is not configured. Set it in the server environment."
        )
    return value


def retry_after_seconds(value: str | None, *, now: float) -> float | None:
    if value is None:
        return None
    try:
        numeric = float(value)
        return max(0.0, numeric) if math.isfinite(numeric) else None
    except ValueError:
        try:
            timestamp = parsedate_to_datetime(value)
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=UTC)
            return max(0.0, timestamp.timestamp() - now)
        except (ValueError, TypeError, OverflowError):
            return None


def parse_time_series(
    payload: object,
    asset: MarketAsset,
    timeframe: str,
    *,
    retrieved_at: int,
) -> tuple[list[MarketCandle], VolumeUnit]:
    if timeframe not in TIMEFRAMES or timeframe == "1d":
        raise ValueError("Unsupported chart timeframe; automatic and daily intervals are refused")
    if not isinstance(payload, dict) or payload.get("status") != "ok":
        raise ValueError("Twelve Data history is not a successful response")
    meta = payload.get("meta")
    if not isinstance(meta, dict) or meta.get("symbol") != asset.symbol:
        raise ValueError("History symbol does not match the imported catalogue identity")
    if meta.get("interval") != TIMEFRAMES[timeframe][0]:
        raise ValueError("History interval does not match the requested interval")
    if asset.kind == "stock" and meta.get("exchange") != asset.exchange:
        raise ValueError("History exchange does not match the imported catalogue identity")
    if asset.mic_code and meta.get("mic_code") != asset.mic_code:
        raise ValueError("History MIC does not match the imported catalogue identity")
    if asset.currency and meta.get("currency") not in {None, "", asset.currency}:
        raise ValueError("History currency does not match the imported catalogue identity")
    rows = payload.get("values")
    if not isinstance(rows, list) or len(rows) > 5000:
        raise ValueError("History exceeds 5000 bars or has no values array")
    candles = []
    seen: set[int] = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("datetime"), str):
            raise ValueError("Invalid historical candle timestamp")
        opened = datetime.fromisoformat(row["datetime"])
        if opened.tzinfo is not None and opened.utcoffset() != UTC.utcoffset(opened):
            raise ValueError("History must use UTC timestamps")
        # The request explicitly selected UTC; naive intraday values are in that zone.
        opened = opened.replace(tzinfo=UTC)
        timestamp = opened.timestamp()
        if not timestamp.is_integer() or opened.second or opened.microsecond:
            raise ValueError("History timestamp must identify an intraday bar opening")
        bar = MarketCandle.model_validate(
            {
                "ts": int(timestamp),
                "o": row.get("open"),
                "h": row.get("high"),
                "l": row.get("low"),
                "c": row.get("close"),
                "v": row.get("volume"),
            }
        )
        if bar.ts in seen:
            raise ValueError("Duplicate historical candle timestamp")
        seen.add(bar.ts)
        if bar.ts + TIMEFRAMES[timeframe][1] + 15 <= retrieved_at:
            candles.append(bar)
    candles.sort(key=lambda bar: bar.ts)
    unit: VolumeUnit = "unavailable"
    if any(bar.v is not None for bar in candles):
        unit = "shares" if asset.kind == "stock" else "unknown"
    return candles, unit


class TwelveDataClient:
    def __init__(
        self,
        key: SecretStr,
        store: MarketStore,
        raw_directory: Path,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._key = require_key(key)
        self._store = store
        self._raw_directory = raw_directory
        self._clock = clock
        self.retrieved_at = 0
        self._bucket = TokenBucket(8, sleep=sleep)
        self._retry = RetryPolicy(max_attempts=3, max_delay=_MAX_RETRY_WAIT, sleep=sleep)
        self._client = httpx.AsyncClient(
            transport=transport,
            timeout=httpx.Timeout(20.0, connect=5.0),
            follow_redirects=False,
            trust_env=False,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self._client.aclose()

    async def catalogue(self, kind: str, *, page: int = 1) -> list[MarketAsset]:
        if kind not in {"stock", "forex"} or not 1 <= page <= 1000:
            raise ValueError("Catalogue kind or page is outside the supported bounds")
        endpoint = "/stocks" if kind == "stock" else "/forex_pairs"
        payload = await self._request(
            endpoint,
            {
                "format": "JSON",
                "page": page,
                "outputsize": MAX_CATALOGUE_PAGE,
            },
            use_cache=False,
        )
        try:
            return parse_twelve_catalogue(payload, kind=kind, retrieved_at=self.retrieved_at)
        except (ValueError, ValidationError):
            raise TwelveDataError(
                "Twelve Data returned invalid catalogue metadata; no assets imported."
            ) from None

    async def candles(
        self,
        asset: MarketAsset,
        timeframe: str,
        *,
        limit: int = 500,
        before: int | None = None,
    ) -> tuple[list[MarketCandle], VolumeUnit]:
        if asset.provider != "twelvedata" or asset.kind == "crypto":
            raise ValueError(
                "Crypto chart ingestion is unavailable; CoinGecko IDs are not pool IDs"
            )
        if timeframe not in TIMEFRAMES or timeframe == "1d" or not 1 <= limit <= 5000:
            raise ValueError("Chart imports require a supported intraday interval and 1..5000 bars")
        now = int(self._clock())
        if before is not None and not 1 <= before <= now:
            raise ValueError("Historical cursor must be a positive timestamp no later than now")
        seconds = TIMEFRAMES[timeframe][1]
        # A bounded, settled end is part of the raw-cache identity, never a forming bar.
        settled_open = (now - seconds - 15) // seconds * seconds
        end = min(before - 1 if before is not None else settled_open, settled_open)
        params: dict[str, str | int] = {
            "symbol": asset.symbol,
            "interval": TIMEFRAMES[timeframe][0],
            "outputsize": limit,
            "timezone": "UTC",
            "format": "JSON",
            "order": "asc",
            "prepost": "false",
            "adjust": "none",
            "end_date": datetime.fromtimestamp(end, UTC).strftime("%Y-%m-%dT%H:%M:%S"),
        }
        if asset.kind == "stock":
            assert asset.exchange is not None and asset.country is not None
            params.update(exchange=asset.exchange, country=asset.country)
            if asset.mic_code:
                params["mic_code"] = asset.mic_code
        payload = await self._request("/time_series", params, use_cache=True)
        try:
            bars, unit = parse_time_series(
                payload, asset, timeframe, retrieved_at=self.retrieved_at
            )
        except (ValueError, ValidationError, OverflowError):
            raise TwelveDataError(
                "Twelve Data returned invalid history; no candles imported."
            ) from None
        if len(bars) > limit or (before is not None and any(bar.ts >= before for bar in bars)):
            raise TwelveDataError("Twelve Data returned history outside the requested page.")
        return bars, unit

    async def _request(
        self,
        endpoint: str,
        params: dict[str, str | int],
        *,
        use_cache: bool,
    ) -> object:
        if endpoint not in _ENDPOINTS:
            raise ValueError("Endpoint is not in the Twelve Data ingestion allowlist")
        canonical = json.dumps({"endpoint": endpoint, "params": params}, sort_keys=True)
        digest = hashlib.sha256(canonical.encode()).hexdigest()
        target = self._raw_directory / f"{digest}.json.gz"
        if use_cache and target.is_file():
            try:
                with gzip.open(target, "rb") as handle:
                    raw = handle.read(_MAX_RESPONSE_BYTES + 1)
                if len(raw) > _MAX_RESPONSE_BYTES:
                    raise ValueError("Raw response exceeds import size limit")
                envelope: object = json.loads(raw)
                if not isinstance(envelope, dict) or type(envelope.get("retrieved_at")) is not int:
                    raise ValueError("Recorded response has no retrieval provenance")
                retrieved_at = envelope["retrieved_at"]
                if not 1 <= retrieved_at <= int(self._clock()):
                    raise ValueError("Recorded response has invalid retrieval provenance")
                self.retrieved_at = retrieved_at
                return envelope.get("payload")
            except (OSError, ValueError):
                raise TwelveDataError(
                    "Recorded market response is unreadable; inspect the operator cache."
                ) from None
        for attempt in range(1, self._retry.max_attempts + 1):
            await self._bucket.acquire()
            retry_after = None
            status: int | None = None
            try:
                async with self._client.stream(
                    "GET",
                    _HOST + endpoint,
                    params=params,
                    headers={
                        "Authorization": "apikey " + self._key.get_secret_value().strip(),
                        "Accept": "application/json",
                    },
                ) as response:
                    status = response.status_code
                    retry_after = retry_after_seconds(
                        response.headers.get("Retry-After"), now=self._clock()
                    )
                    chunks = bytearray()
                    async for chunk in response.aiter_bytes():
                        chunks.extend(chunk)
                        if len(chunks) > _MAX_RESPONSE_BYTES:
                            raise TwelveDataError(
                                "Market provider response exceeded the bounded import size."
                            )
            except httpx.HTTPError:
                self._record(endpoint, params, status, "transport_error")
                if attempt == self._retry.max_attempts:
                    raise TwelveDataError(
                        "Market provider transport failed after three attempts."
                    ) from None
                await self._retry.wait(attempt)
                continue
            except TwelveDataError:
                self._record(endpoint, params, status, "response_too_large")
                raise
            if status != 200:
                self._record(endpoint, params, status, "http_error")
                if status is not None and self._retry.is_retryable(status) and attempt < 3:
                    if retry_after is not None and retry_after > _MAX_RETRY_WAIT:
                        raise TwelveDataError(
                            "Market provider requested a long retry delay. Try again later."
                        )
                    await self._retry.wait(attempt, retry_after=retry_after)
                    continue
                raise TwelveDataError(
                    "Market provider refused the import. Check credentials, plan and quota."
                )
            try:
                payload: object = json.loads(chunks)
            except ValueError:
                self._record(endpoint, params, status, "invalid_json")
                raise TwelveDataError(
                    "Market provider returned invalid JSON; nothing imported."
                ) from None
            if not isinstance(payload, dict) or payload.get("status") != "ok":
                self._record(endpoint, params, status, "provider_error")
                raise TwelveDataError(
                    "Market provider refused the import. Check credentials, access and quota."
                )
            self._record(endpoint, params, status, "ok")
            self.retrieved_at = int(self._clock())
            self._raw_directory.mkdir(parents=True, exist_ok=True)
            # Even a successful provider payload must never persist an echoed credential.
            encoded = json.dumps({"payload": payload, "retrieved_at": self.retrieved_at}).replace(
                self._key.get_secret_value().strip(), "[redacted]"
            )
            target.write_bytes(gzip.compress(encoded.encode()))
            sanitised: dict[str, object] = json.loads(encoded)
            return sanitised["payload"]
        raise TwelveDataError("Market import attempt limit reached.")

    def _record(
        self,
        endpoint: str,
        params: dict[str, str | int],
        status: int | None,
        outcome: str,
    ) -> None:
        self._store.record_attempt(
            ts=int(self._clock()),
            endpoint=endpoint,
            params=params,
            status=status,
            outcome=outcome,
        )
