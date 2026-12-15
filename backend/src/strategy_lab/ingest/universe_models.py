"""Validated market snapshots, separate from the research catalogue's maxima."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator

DiscoveryKind = Literal["top", "trending", "new", "search"]
ADDRESS_PATTERN = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")
ADDRESS_LIKE = re.compile(r"[a-zA-Z0-9]{32,44}")
NATIVE_INTERVALS = ("1m", "5m", "15m", "1h", "4h", "12h", "1d")
DISCOVERY_TTL = 300
DETAIL_TTL = 60
DEX_TTL = 86_400


class TokenSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    address: str | None = None
    symbol: str | None = None
    name: str | None = None
    image_url: str | None = None


class PoolSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    id: str
    pool_id: str
    network: Literal["solana"] = "solana"
    address: str
    name: str | None = None
    dex_id: str | None = None
    dex_name: str | None = None
    base_token: TokenSnapshot
    quote_token: TokenSnapshot
    created_at: int | None = Field(default=None, ge=0)
    price_usd: float | None = Field(default=None, gt=0)
    change_h24_pct: float | None = None
    volume_h24_usd: float | None = Field(default=None, ge=0)
    liquidity_usd: float | None = Field(default=None, ge=0)
    buys_h24: int | None = Field(default=None, ge=0)
    sells_h24: int | None = Field(default=None, ge=0)
    observed_at: int = Field(ge=0)
    issues: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        if (
            not ADDRESS_PATTERN.fullmatch(self.address)
            or self.pool_id != self.address
            or self.id != f"solana:{self.address}"
        ):
            raise ValueError("Pool address and network identity disagree")
        return self


@dataclass(frozen=True, slots=True)
class DiscoveryPage:
    pools: tuple[PoolSnapshot, ...]
    skipped: int = 0
    raw_count: int = 0
    observed_at: int = 0


def canonical_address(value: str) -> str:
    bare = value.removeprefix("solana:").removeprefix("solana_")
    if ADDRESS_PATTERN.fullmatch(bare) is None:
        raise ValueError("Choose a valid Solana pool address")
    return bare


def _mapping(value: object) -> dict[str, object]:
    return {str(key): item for key, item in value.items()} if isinstance(value, dict) else {}


def _text(value: object, limit: int = 160) -> str | None:
    if not isinstance(value, str):
        return None
    clean = "".join(char for char in value if char.isprintable()).strip()
    return clean[:limit] or None


def _number(value: object, *, nonnegative: bool = True) -> float | None:
    if isinstance(value, bool) or not isinstance(value, str | float | int) or value == "":
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    if not math.isfinite(number) or (nonnegative and number < 0):
        return None
    return number


def _count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _relationship(relationships: dict[str, object], key: str) -> str | None:
    return _text(_mapping(_mapping(relationships.get(key)).get("data")).get("id"), 128)


def _token(identifier: str | None, included: dict[str, dict[str, object]]) -> TokenSnapshot:
    entry = included.get(identifier or "", {})
    attributes = _mapping(entry.get("attributes"))
    address: str | None = None
    expected = (identifier or "").removeprefix("solana_")
    if identifier and identifier.startswith("solana_") and ADDRESS_PATTERN.fullmatch(expected):
        address = expected
    if entry and (entry.get("type") != "token" or attributes.get("address") != address):
        attributes = {}
    image = _text(attributes.get("image_url"), 2048)
    if image:
        try:
            parsed = urlsplit(image)
            valid = (
                parsed.scheme == "https"
                and parsed.hostname
                in {"assets.geckoterminal.com", "coin-images.coingecko.com", "assets.coingecko.com"}
                and parsed.port in (None, 443)
                and not parsed.username
                and not parsed.password
            )
        except ValueError:
            valid = False
        if not valid:
            image = None
    return TokenSnapshot(
        address=address,
        symbol=_text(attributes.get("symbol"), 40),
        name=_text(attributes.get("name")),
        image_url=image,
    )


def _created(value: object, observed_at: int) -> int | None:
    if not isinstance(value, str):
        return None
    try:
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if date.tzinfo is None:
            return None
        ts = int(date.timestamp())
        return ts if 0 <= ts <= observed_at else None
    except (ValueError, OverflowError, OSError):
        return None


def parse_discovery_page(payload: object, *, observed_at: int) -> DiscoveryPage:
    root = _mapping(payload)
    data = root.get("data")
    if not isinstance(data, list) or len(data) > 20:
        raise ValueError("CoinGecko response must contain a bounded data array")
    raw_included = root.get("included", [])
    included: dict[str, dict[str, object]] = {}
    if isinstance(raw_included, list):
        for raw in raw_included[:600]:
            entry = _mapping(raw)
            identifier = _text(entry.get("id"), 128)
            if identifier:
                included[identifier] = entry
    pools: dict[str, PoolSnapshot] = {}
    skipped = 0
    for raw in data:
        entry = _mapping(raw)
        attributes = _mapping(entry.get("attributes"))
        address = attributes.get("address")
        try:
            if not isinstance(address, str):
                raise ValueError("Missing address")
            address = canonical_address(address)
            if entry.get("id") != f"solana_{address}" or entry.get("type") != "pool":
                raise ValueError("Mismatched pool identity")
        except ValueError:
            skipped += 1
            continue
        if address in pools:
            continue
        relationships = _mapping(entry.get("relationships"))
        dex = _relationship(relationships, "dex")
        price = _number(attributes.get("base_token_price_usd"))
        volume = _number(_mapping(attributes.get("volume_usd")).get("h24"))
        liquidity = _number(attributes.get("reserve_in_usd"))
        transactions = _mapping(_mapping(attributes.get("transactions")).get("h24"))
        issues = tuple(
            label
            for label, value in (
                ("Price unavailable", price),
                ("24h volume unavailable", volume),
                ("Liquidity unavailable", liquidity),
            )
            if value is None or (label == "Price unavailable" and value == 0)
        )
        pools[address] = PoolSnapshot(
            id=f"solana:{address}",
            pool_id=address,
            address=address,
            name=_text(attributes.get("name")),
            dex_id=dex,
            dex_name=_text(_mapping(included.get(dex or "", {}).get("attributes")).get("name")),
            base_token=_token(_relationship(relationships, "base_token"), included),
            quote_token=_token(_relationship(relationships, "quote_token"), included),
            created_at=_created(attributes.get("pool_created_at"), observed_at),
            price_usd=price if price else None,
            change_h24_pct=_number(
                _mapping(attributes.get("price_change_percentage")).get("h24"), nonnegative=False
            ),
            volume_h24_usd=volume,
            liquidity_usd=liquidity,
            buys_h24=_count(transactions.get("buys")),
            sells_h24=_count(transactions.get("sells")),
            observed_at=observed_at,
            issues=issues,
        )
    return DiscoveryPage(tuple(pools.values()), skipped, len(data), observed_at)


def snapshot_status(pool: PoolSnapshot) -> Literal["active", "inactive", "unknown"]:
    if (pool.volume_h24_usd or 0) > 0 or (pool.buys_h24 or 0) + (pool.sells_h24 or 0) > 0:
        return "active"
    old_enough = pool.created_at is not None and pool.observed_at - pool.created_at >= 86_400
    if old_enough and pool.volume_h24_usd == 0 and pool.buys_h24 == pool.sells_h24 == 0:
        return "inactive"
    return "unknown"
