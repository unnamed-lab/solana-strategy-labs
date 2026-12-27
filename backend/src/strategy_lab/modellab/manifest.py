"""Offline request manifests and power preflight for the expectancy protocol.

The manifest is a frozen description of what a later approved request would
ask for. It reads caller-supplied cache coverage only; it never opens a
network client, reserves a provider call or inspects holdout outcomes.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import NormalDist

__all__ = [
    "ManifestError",
    "ManifestRequest",
    "ManifestWindow",
    "PowerPreflight",
    "RequestManifest",
    "build_hourly_manifest",
    "power_preflight",
]

MANIFEST_SCHEMA = "ml-request-manifest/v1"
_HOUR = 3_600
_DAY = 86_400
_MAX_HOURLY_SPAN = 31 * _DAY
_COIN_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,127}")
_Z_ALPHA = NormalDist().inv_cdf(0.975)
_Z_POWER = NormalDist().inv_cdf(0.8)

Interval = tuple[int, int]


class ManifestError(ValueError):
    """The proposed request or power design cannot be frozen safely."""


def _hash(payload: object) -> str:
    canonical = json.dumps(
        payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"), sort_keys=True
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _validate_range(start: int, end: int, *, label: str) -> None:
    if type(start) is not int or type(end) is not int:
        raise ManifestError(f"{label} bounds must be integers")
    if start < 0 or end <= start or start % _HOUR or end % _HOUR:
        raise ManifestError(f"{label} bounds must be aligned, positive and non-empty")


@dataclass(frozen=True, slots=True)
class ManifestWindow:
    """One scored window plus its causal feature warm-up and settlement tail."""

    name: str
    score_start: int
    score_end: int
    warmup_hours: int
    settlement_hours: int
    embargo_hours: int

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ManifestError("Every manifest window needs a name")
        _validate_range(self.score_start, self.score_end, label="score window")
        if self.warmup_hours < 1 or self.settlement_hours < 1:
            raise ManifestError("Manifest warm-up and settlement must be positive")
        if self.embargo_hours < 25:
            raise ManifestError("Manifest embargo must be at least 25 hours")

    @property
    def data_start(self) -> int:
        return self.score_start - self.warmup_hours * _HOUR

    @property
    def data_end(self) -> int:
        return self.score_end + self.settlement_hours * _HOUR

    def document(self) -> dict[str, object]:
        return {
            "name": self.name,
            "scoreStart": self.score_start,
            "scoreEnd": self.score_end,
            "dataStart": self.data_start,
            "dataEnd": self.data_end,
            "warmupHours": self.warmup_hours,
            "settlementHours": self.settlement_hours,
            "embargoHours": self.embargo_hours,
        }


@dataclass(frozen=True, slots=True)
class ManifestRequest:
    ordinal: int
    window: str
    asset_id: str
    start: int
    end: int
    endpoint: str
    params_hash: str

    def document(self) -> dict[str, object]:
        return {
            "ordinal": self.ordinal,
            "window": self.window,
            "assetId": self.asset_id,
            "start": self.start,
            "end": self.end,
            "endpoint": self.endpoint,
            "paramsHash": self.params_hash,
        }


@dataclass(frozen=True, slots=True)
class RequestManifest:
    assets: tuple[str, ...]
    windows: tuple[ManifestWindow, ...]
    requests: tuple[ManifestRequest, ...]
    cold_calls: int
    incremental_calls: int
    max_attempts: int
    max_credits: int
    credit_per_call: int

    @property
    def manifest_hash(self) -> str:
        return _hash(self._document_without_hash())

    def _document_without_hash(self) -> dict[str, object]:
        return {
            "schema": MANIFEST_SCHEMA,
            "provider": "coingecko",
            "endpointFamily": "coins/{id}/ohlc/range",
            "timeframe": "1h",
            "assets": list(self.assets),
            "windows": [window.document() for window in self.windows],
            "requests": [request.document() for request in self.requests],
            "coldCalls": self.cold_calls,
            "incrementalCalls": self.incremental_calls,
            "maxAttempts": self.max_attempts,
            "maxCredits": self.max_credits,
            "creditPerCall": self.credit_per_call,
        }

    def document(self) -> dict[str, object]:
        return {**self._document_without_hash(), "manifestHash": self.manifest_hash}


@dataclass(frozen=True, slots=True)
class PowerPreflight:
    eligible: bool
    mde_bps: float
    closed_kept: int
    vetoed_opportunities: int
    effective_observations: int
    calendar_blocks: int
    reasons: tuple[str, ...]

    def document(self) -> dict[str, object]:
        return {
            "eligible": self.eligible,
            "mdeBps": self.mde_bps if math.isfinite(self.mde_bps) else None,
            "closedKept": self.closed_kept,
            "vetoedOpportunities": self.vetoed_opportunities,
            "effectiveObservations": self.effective_observations,
            "calendarBlocks": self.calendar_blocks,
            "reasons": list(self.reasons),
        }


def _merge(intervals: Sequence[Interval]) -> tuple[Interval, ...]:
    ordered = sorted(intervals)
    merged: list[list[int]] = []
    for start, end in ordered:
        _validate_range(start, end, label="coverage")
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        else:
            merged[-1][1] = max(merged[-1][1], end)
    return tuple((start, end) for start, end in merged)


def _missing(requested: Interval, coverage: Sequence[Interval]) -> tuple[Interval, ...]:
    cursor = requested[0]
    missing: list[Interval] = []
    for start, end in _merge(coverage):
        if end <= cursor:
            continue
        if start > cursor:
            missing.append((cursor, min(start, requested[1])))
        cursor = max(cursor, end)
        if cursor >= requested[1]:
            break
    if cursor < requested[1]:
        missing.append((cursor, requested[1]))
    return tuple((start, end) for start, end in missing if end > start)


def _chunks(interval: Interval) -> tuple[Interval, ...]:
    start, end = interval
    chunks: list[Interval] = []
    while start < end:
        chunk_end = min(end, start + _MAX_HOURLY_SPAN)
        chunks.append((start, chunk_end))
        start = chunk_end
    return tuple(chunks)


def _validate_windows(windows: Sequence[ManifestWindow]) -> tuple[ManifestWindow, ...]:
    if len(windows) != 2:
        raise ManifestError("The expectancy manifest requires exactly two windows")
    ordered = tuple(sorted(windows, key=lambda window: window.score_start))
    if len({window.name for window in ordered}) != len(ordered):
        raise ManifestError("Manifest window names must be unique")
    previous = ordered[0]
    for current in ordered[1:]:
        if current.score_start < previous.score_end:
            raise ManifestError("Scored manifest windows overlap")
        if current.data_start <= previous.data_end:
            raise ManifestError("Requested manifest windows overlap")
        if current.score_start - previous.score_end < previous.embargo_hours * _HOUR:
            raise ManifestError("Manifest windows do not satisfy the embargo")
        previous = current
    return ordered


def build_hourly_manifest(
    *,
    assets: Sequence[str],
    windows: Sequence[ManifestWindow],
    coverage: Mapping[str, Sequence[Interval]],
    max_attempts: int,
    max_credits: int,
    credit_per_call: int = 1,
) -> RequestManifest:
    """Build a deterministic, cache-aware manifest without making requests."""
    if not assets:
        raise ManifestError("The manifest needs at least one asset")
    canonical_assets = tuple(assets)
    if len(set(canonical_assets)) != len(canonical_assets):
        raise ManifestError("Manifest assets must be unique")
    if any(_COIN_ID.fullmatch(asset) is None for asset in canonical_assets):
        raise ManifestError("Manifest assets must be canonical CoinGecko ids")
    if max_attempts < 1 or max_credits < 1 or credit_per_call < 1:
        raise ManifestError("Manifest caps and credit_per_call must be positive")
    ordered_windows = _validate_windows(windows)
    requests: list[ManifestRequest] = []
    cold_calls = 0
    for window in ordered_windows:
        requested = (window.data_start, window.data_end)
        _validate_range(*requested, label="requested data")
        for asset_id in canonical_assets:
            missing = _missing(requested, coverage.get(asset_id, ()))
            cold_calls += len(_chunks(requested))
            for interval in missing:
                for start, end in _chunks(interval):
                    params_hash = _hash(
                        {
                            "from": start,
                            "interval": "hourly",
                            "to": end,
                            "vs_currency": "usd",
                        }
                    )
                    requests.append(
                        ManifestRequest(
                            ordinal=len(requests) + 1,
                            window=window.name,
                            asset_id=asset_id,
                            start=start,
                            end=end,
                            endpoint=f"/coins/{asset_id}/ohlc/range",
                            params_hash=params_hash,
                        )
                    )
    incremental_calls = len(requests)
    if incremental_calls > max_attempts:
        raise ManifestError("Manifest exceeds the attempt cap")
    if incremental_calls * credit_per_call > max_credits:
        raise ManifestError("Manifest exceeds the credit cap")
    return RequestManifest(
        assets=canonical_assets,
        windows=ordered_windows,
        requests=tuple(requests),
        cold_calls=cold_calls,
        incremental_calls=incremental_calls,
        max_attempts=max_attempts,
        max_credits=max_credits,
        credit_per_call=credit_per_call,
    )


def power_preflight(
    *,
    closed_kept: int,
    vetoed_opportunities: int,
    effective_observations: int,
    calendar_blocks: int,
    paired_sd_bps: float,
    mde_limit_bps: float = 10.0,
) -> PowerPreflight:
    """Apply the pre-registered count, dependence and MDE gates offline."""
    values = (
        closed_kept,
        vetoed_opportunities,
        effective_observations,
        calendar_blocks,
    )
    if any(type(value) is not int or value < 0 for value in values):
        raise ManifestError("Power counts must be non-negative integers")
    if (
        not math.isfinite(paired_sd_bps)
        or paired_sd_bps < 0
        or not math.isfinite(mde_limit_bps)
        or mde_limit_bps <= 0
    ):
        raise ManifestError("Power deviations and MDE limit must be finite and valid")
    mde_bps = math.inf
    if effective_observations > 0:
        mde_bps = (_Z_ALPHA + _Z_POWER) * paired_sd_bps / math.sqrt(effective_observations)
    reasons: list[str] = []
    if closed_kept < 100:
        reasons.append("fewer than 100 closed kept trades")
    if vetoed_opportunities < 30:
        reasons.append("fewer than 30 vetoed opportunities")
    if effective_observations < 30:
        reasons.append("fewer than 30 effective observations")
    if calendar_blocks < 30:
        reasons.append("fewer than 30 calendar blocks")
    if mde_bps > mde_limit_bps:
        reasons.append(f"MDE {mde_bps:.3f} bps exceeds {mde_limit_bps:.3f} bps")
    return PowerPreflight(
        eligible=not reasons,
        mde_bps=mde_bps,
        closed_kept=closed_kept,
        vetoed_opportunities=vetoed_opportunities,
        effective_observations=effective_observations,
        calendar_blocks=calendar_blocks,
        reasons=tuple(reasons),
    )
