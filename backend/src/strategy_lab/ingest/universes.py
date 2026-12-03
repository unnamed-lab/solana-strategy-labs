"""Frozen pool universes.

A universe is not a query, it is a decision that a run points at: the criteria
that produced it plus the exact pools that were in it, hashed. That is what makes
a survivorship claim checkable later, when some of those pools are dead.

Pool discovery itself lives with the client, so this module stays pure and can be
tested without a network or a key.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from strategy_lab.ingest.models import PoolMeta


class UniverseCriteria(BaseModel):
    """The filters that produced a universe. Stored verbatim with the pools."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    network: Literal["solana"] = "solana"
    dexes: tuple[str, ...] = ()
    created_after: int | None = None
    created_before: int | None = None
    min_liquidity_usd_seen: float | None = Field(default=None, ge=0)
    max_pools: int = Field(default=200, ge=1, le=1_000)
    include_dead_pools: bool = True

    def canonical(self) -> str:
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True, slots=True)
class Universe:
    id: str
    criteria: UniverseCriteria
    pool_ids: tuple[str, ...]
    universe_hash: str
    created_at: int

    @property
    def size(self) -> int:
        return len(self.pool_ids)


@dataclass(frozen=True, slots=True)
class ActivitySplit:
    """Alive means the pool traded inside the window. Dead means it went quiet."""

    alive: tuple[str, ...]
    dead: tuple[str, ...]
    unknown: tuple[str, ...]

    @property
    def total(self) -> int:
        return len(self.alive) + len(self.dead) + len(self.unknown)


def compute_universe_hash(criteria: UniverseCriteria, pool_ids: Iterable[str]) -> str:
    payload = {
        "criteria": criteria.model_dump(mode="json"),
        "pools": sorted(pool_ids),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def make_universe(
    criteria: UniverseCriteria,
    pool_ids: Iterable[str],
    *,
    created_at: int | None = None,
) -> Universe:
    """Freeze a pool list. Order independent, capped deterministically."""
    unique = sorted({pool.strip() for pool in pool_ids if pool.strip()})
    if not unique:
        raise ValueError("A universe needs at least one pool")
    if len(unique) > criteria.max_pools:
        unique = unique[: criteria.max_pools]

    digest = compute_universe_hash(criteria, unique)
    stamp = int(time.time()) if created_at is None else int(created_at)
    return Universe(
        id=digest[:16],
        criteria=criteria,
        pool_ids=tuple(unique),
        universe_hash=digest,
        created_at=stamp,
    )


def universe_document(universe: Universe, pools: Iterable[PoolMeta]) -> dict[str, object]:
    """The JSON a run manifest and the Universe screen both read.

    Every field here is something the cache learned during discovery. Nothing is
    inferred: a pool with no recorded reserve shows `null`, not zero.
    """
    by_id = {pool.pool_id: pool for pool in pools}
    rows: list[dict[str, object]] = []
    for pool_id in universe.pool_ids:
        pool = by_id.get(pool_id)
        if pool is None:
            raise ValueError(f"Universe {universe.id} names a pool with no metadata: {pool_id}")
        rows.append(
            {
                "pool_id": pool.pool_id,
                "address": pool.address,
                "name": pool.name,
                "dex": pool.dex,
                "base_token": pool.base_token,
                "quote_token": pool.quote_token,
                "base_symbol": pool.base_symbol,
                "quote_symbol": pool.quote_symbol,
                "created_at": pool.created_at,
                "reserve_usd_seen": pool.reserve_usd,
                "volume_h24_usd_seen": pool.volume_h24_usd,
            }
        )
    return {
        "id": universe.id,
        "universe_hash": universe.universe_hash,
        "created_at": universe.created_at,
        "criteria": universe.criteria.model_dump(mode="json"),
        "pools": rows,
    }


def split_by_activity(
    last_bar_ts: Mapping[str, int | None],
    *,
    now: int,
    active_within_days: int = 7,
) -> ActivitySplit:
    """Separate pools that still trade from pools that went quiet.

    The test is presence of bars, not volume, because it is the one fact the
    cached candles prove. A pool with no data is reported as unknown rather than
    quietly counted as dead.
    """
    if active_within_days <= 0:
        raise ValueError("active_within_days must be positive")

    cutoff = now - active_within_days * 86_400
    alive: list[str] = []
    dead: list[str] = []
    unknown: list[str] = []

    for pool_id in sorted(last_bar_ts):
        last_ts = last_bar_ts[pool_id]
        if last_ts is None:
            unknown.append(pool_id)
        elif last_ts >= cutoff:
            alive.append(pool_id)
        else:
            dead.append(pool_id)

    return ActivitySplit(alive=tuple(alive), dead=tuple(dead), unknown=tuple(unknown))


def dead_fraction(split: ActivitySplit) -> float:
    """Share of pools with data that have gone quiet, for headline display."""
    known = len(split.alive) + len(split.dead)
    if known == 0:
        return 0.0
    return len(split.dead) / known
