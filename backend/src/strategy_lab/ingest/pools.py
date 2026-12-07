"""Pool discovery: reading the megafilter page and selecting a universe.

Two jobs, both pure and both testable without a network.

Parsing turns the documented response into `PoolMeta` rows. The shapes are
validated here, at the boundary, because token names and symbols are set by
anyone and must never be trusted downstream.

Selection applies the criteria locally rather than in the query. The API's
`reserve_in_usd_min` filters on today's reserve, which removes exactly the pools
that died, so sending it would defeat the point of the exercise. The same goes
for a volume filter.

A creation window is different. Solana mints roughly 43,000 pools a day, so
paging from the newest pool back to a window three months old is about 195,000
requests and cannot be part of any honest budget. The megafilter therefore takes
the window server-side as an age band (`pool_created_hour_min` and
`pool_created_hour_max`), and that filter is safe for the survivorship claim
because age is a fact about the past: every pool created in the window is
eligible whether it trades today or not.

The band is rounded inward, to whole hours the window actually contains. Rounding
outward looks harmless and is not: the API answers in whole hours, so a band
whose newest edge sits mid-hour returns every pool from that partial hour, about
1,800 of them, and a capped universe spends its whole page budget there and
returns nothing. Rounding inward costs at most one hour at each edge, and those
pools are still inside the window for any later pass that widens it. A window
narrower than an hour has no representable band and is refused rather than
quietly answered with a neighbouring hour. The exact epoch bounds are still
applied locally, because the API's clock is not ours.

A pool's identity is its onchain address. The API's `solana_<address>` id is
kept as `api_pool_id` metadata, so a discovery row, a seed command and a run all
mean the same pool by the same key.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, ValidationError

from strategy_lab.ingest.models import PoolMeta
from strategy_lab.ingest.universes import UniverseCriteria

__all__ = [
    "MEGAFILTER_PATH",
    "PAGE_SIZE",
    "DiscoveryError",
    "DiscoveryOutcome",
    "DiscoveryPlan",
    "ParsedPage",
    "Selection",
    "discovery_params",
    "discovery_plan",
    "parse_pool_page",
    "select_pools",
]

MEGAFILTER_PATH = "/onchain/pools/megafilter"

#: The endpoint returns at most 20 pools per page.
PAGE_SIZE = 20

#: Paging bound. Fifty pages is 1,000 pools, more than any run should seed.
MAX_PAGES = 50

#: Megafilter is documented as Analyst plan and above.
REQUIRED_PLAN = "Analyst"


class DiscoveryError(ValueError):
    """Discovery was asked for something it cannot honestly deliver."""


class _Ref(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str


class _Relationship(BaseModel):
    model_config = ConfigDict(extra="ignore")

    data: _Ref | None = None


class _Relationships(BaseModel):
    model_config = ConfigDict(extra="ignore")

    base_token: _Relationship | None = None
    quote_token: _Relationship | None = None
    dex: _Relationship | None = None


class _Volume(BaseModel):
    model_config = ConfigDict(extra="ignore")

    h24: str | float | None = None


class _Attributes(BaseModel):
    model_config = ConfigDict(extra="ignore")

    address: str
    name: str | None = None
    pool_created_at: str | float | None = None
    reserve_in_usd: str | float | None = None
    volume_usd: _Volume | None = None


class _Item(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    type: str | None = None
    attributes: _Attributes
    relationships: _Relationships | None = None


class _IncludedAttributes(BaseModel):
    model_config = ConfigDict(extra="ignore")

    symbol: str | None = None


class _Included(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    type: str | None = None
    attributes: _IncludedAttributes | None = None


@dataclass(frozen=True, slots=True)
class ParsedPage:
    pools: tuple[PoolMeta, ...]
    skipped: tuple[str, ...]

    @property
    def size(self) -> int:
        return len(self.pools) + len(self.skipped)


@dataclass(frozen=True, slots=True)
class DiscoveryPlan:
    pages: int
    calls: int
    required_plan: str
    note: str


@dataclass(frozen=True, slots=True)
class DiscoveryOutcome:
    pools: tuple[PoolMeta, ...]
    pages: int
    api_calls: int
    skipped: tuple[str, ...]
    truncated: bool


@dataclass(frozen=True, slots=True)
class Selection:
    """What survived the criteria, plus why the rest did not."""

    pools: tuple[PoolMeta, ...]
    excluded_created_outside_window: int = 0
    excluded_unknown_created_at: int = 0
    excluded_dex: int = 0
    excluded_liquidity: int = 0
    dropped_by_cap: int = 0

    @property
    def size(self) -> int:
        return len(self.pools)

    @property
    def considered(self) -> int:
        return (
            self.size
            + self.dropped_by_cap
            + self.excluded_created_outside_window
            + self.excluded_unknown_created_at
            + self.excluded_dex
            + self.excluded_liquidity
        )


def discovery_plan(
    criteria: UniverseCriteria,
    *,
    now: int,
    limit: int | None = None,
) -> DiscoveryPlan:
    """Estimate the pages a discovery pass needs, before spending anything.

    Raises before a call is spent when the window cannot be expressed as an age
    band, so a dry run refuses for the same reason the live pass would.
    """
    discovery_params(criteria, 1, now=now)
    wanted = criteria.max_pools if limit is None else min(limit, criteria.max_pools)
    pages = min(MAX_PAGES, max(1, math.ceil(wanted / PAGE_SIZE)))
    return DiscoveryPlan(
        pages=pages,
        calls=pages,
        required_plan=REQUIRED_PLAN,
        note=(
            "Discovery asks only for pools created inside the window, newest first, "
            "with the window sent to the API as a pool-age band rounded inward to "
            "whole hours. No reserve or volume filter is sent, because either would "
            "drop the pools that died."
        ),
    )


def discovery_params(
    criteria: UniverseCriteria,
    page: int,
    *,
    now: int,
) -> dict[str, str | int]:
    """The exact query for one megafilter page.

    `now` is passed in rather than read here so the query for a given window and
    moment is reproducible in a test. A set bound becomes an age in whole hours,
    rounded inward: the ceiling for the newest allowed pool and the floor for the
    oldest, so the band never reaches outside the epoch window. Rounding outward
    instead would hand back the partial hour beyond the newest edge, which is
    where every pool in a capped universe would then come from.
    """
    if page < 1:
        raise ValueError(f"Page numbers start at 1, got {page}")
    params: dict[str, str | int] = {
        "networks": criteria.network,
        "sort": "pool_created_at_desc",
        "page": page,
        "include": "base_token,quote_token",
    }
    if criteria.dexes:
        params["dexes"] = ",".join(criteria.dexes)

    newest = (
        None
        if criteria.created_before is None
        else max(0, math.ceil((now - criteria.created_before) / 3600))
    )
    oldest = (
        None
        if criteria.created_after is None
        else max(0, math.floor((now - criteria.created_after) / 3600))
    )
    if newest is not None and oldest is not None and newest > oldest:
        raise DiscoveryError(
            "The creation window is narrower than the one-hour resolution of the "
            "pool-age filter, so no whole hour sits inside it. Widen the window by "
            "at least an hour."
        )
    if newest is not None:
        params["pool_created_hour_min"] = newest
    if oldest is not None:
        params["pool_created_hour_max"] = oldest
    return params


def _number(value: str | float | None) -> float | None:
    if value is None:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(parsed):
        return None
    return parsed


def _epoch(value: str | float | None) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return int(value) if math.isfinite(value) else None
    text = value.strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return int(parsed.timestamp())


def _clean(text: str | None) -> str | None:
    if text is None:
        return None
    stripped = "".join(character for character in text if character.isprintable()).strip()
    return stripped or None


def _ref_id(relationship: _Relationship | None) -> str | None:
    if relationship is None or relationship.data is None:
        return None
    return relationship.data.id.strip() or None


def _symbols(payload: dict[str, object]) -> dict[str, str]:
    included = payload.get("included")
    if not isinstance(included, list):
        return {}
    symbols: dict[str, str] = {}
    for entry in included:
        try:
            model = _Included.model_validate(entry)
        except ValidationError:
            continue
        if model.type is not None and model.type != "token":
            continue
        if model.attributes is None:
            continue
        symbol = _clean(model.attributes.symbol)
        if symbol:
            symbols[model.id] = symbol
    return symbols


def parse_pool_page(payload: object) -> ParsedPage:
    """Turn one megafilter page into pools. Bad items are reported, not repaired."""
    if not isinstance(payload, dict):
        raise DiscoveryError(
            f"Discovery expected an object with a data array, got {type(payload).__name__}"
        )
    data = payload.get("data")
    if not isinstance(data, list):
        raise DiscoveryError("Discovery response has no data array; the key or plan may be wrong")

    symbols = _symbols(payload)
    pools: list[PoolMeta] = []
    skipped: list[str] = []
    seen: set[str] = set()

    for index, entry in enumerate(data):
        try:
            item = _Item.model_validate(entry)
        except ValidationError as exc:
            first = exc.errors()[0]
            location = ".".join(str(part) for part in first["loc"])
            skipped.append(f"item {index}: {location or 'shape'} {first['msg']}")
            continue

        address = item.attributes.address.strip()
        pool_id = address
        api_pool_id = item.id.strip()
        if not api_pool_id or not pool_id:
            skipped.append(f"item {index}: empty pool id or address")
            continue
        if pool_id in seen:
            continue
        seen.add(pool_id)

        relationships = item.relationships or _Relationships()
        base_token = _ref_id(relationships.base_token)
        quote_token = _ref_id(relationships.quote_token)
        dex = _ref_id(relationships.dex)

        pools.append(
            PoolMeta(
                pool_id=pool_id,
                network="solana",
                address=address,
                api_pool_id=api_pool_id,
                dex=dex,
                base_token=base_token,
                quote_token=quote_token,
                created_at=_epoch(item.attributes.pool_created_at),
                name=_clean(item.attributes.name),
                base_symbol=symbols.get(base_token) if base_token else None,
                quote_symbol=symbols.get(quote_token) if quote_token else None,
                reserve_usd=_number(item.attributes.reserve_in_usd),
                volume_h24_usd=(
                    _number(item.attributes.volume_usd.h24)
                    if item.attributes.volume_usd is not None
                    else None
                ),
            )
        )

    return ParsedPage(pools=tuple(pools), skipped=tuple(skipped))


def select_pools(
    pools: Iterable[PoolMeta],
    criteria: UniverseCriteria,
    *,
    limit: int | None = None,
) -> Selection:
    """Apply the criteria locally and cap deterministically, newest first.

    A pool whose creation time is unknown is excluded once a window is set: the
    window is the claim, and a row that cannot be placed inside it cannot
    support that claim. With no window it is kept, because absence of a date is
    not evidence against the pool.
    """
    dexes = {dex.lower() for dex in criteria.dexes}
    windowed = criteria.created_after is not None or criteria.created_before is not None

    kept: list[PoolMeta] = []
    outside = unknown_created = wrong_dex = thin = 0

    for pool in pools:
        if dexes and (pool.dex or "").lower() not in dexes:
            wrong_dex += 1
            continue
        if windowed:
            created = pool.created_at
            if created is None:
                unknown_created += 1
                continue
            if criteria.created_after is not None and created < criteria.created_after:
                outside += 1
                continue
            if criteria.created_before is not None and created >= criteria.created_before:
                outside += 1
                continue
        if criteria.min_liquidity_usd_seen is not None:
            reserve = pool.reserve_usd
            if reserve is None or reserve < criteria.min_liquidity_usd_seen:
                thin += 1
                continue
        kept.append(pool)

    kept.sort(key=lambda pool: (-(pool.created_at or 0), pool.pool_id))
    cap = criteria.max_pools if limit is None else min(limit, criteria.max_pools)
    dropped = max(0, len(kept) - cap)

    return Selection(
        pools=tuple(kept[:cap]),
        excluded_created_outside_window=outside,
        excluded_unknown_created_at=unknown_created,
        excluded_dex=wrong_dex,
        excluded_liquidity=thin,
        dropped_by_cap=dropped,
    )
