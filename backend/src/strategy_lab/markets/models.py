"""Validated market catalogue and chart records, not execution instruments."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AssetKind = Literal["crypto", "stock", "forex"]
Provider = Literal["coingecko", "twelvedata"]
ChartTimeframe = Literal["1m", "5m", "15m", "30m", "1h", "4h", "1d"]
VolumeUnit = Literal["shares", "base", "unknown", "unavailable"]
TIMEFRAMES: dict[str, tuple[str, int]] = {
    "1m": ("1min", 60),
    "5m": ("5min", 300),
    "15m": ("15min", 900),
    "30m": ("30min", 1800),
    "1h": ("1h", 3600),
    "4h": ("4h", 14400),
    "1d": ("1day", 86400),
}
MAX_TIMESTAMP = 4_102_444_800
MAX_CATALOGUE_PAGE = 1000


def clean_text(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Expected text in market metadata")
    return "".join(char for char in value if not unicodedata.category(char).startswith("C")).strip()


class MarketAsset(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    id: str = Field(min_length=1, max_length=256)
    provider_asset_id: str = Field(min_length=1, max_length=256)
    symbol: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=300)
    kind: AssetKind
    exchange: str | None = Field(default=None, max_length=100)
    mic_code: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    currency: str | None = Field(default=None, max_length=100)
    rank: int | None = Field(default=None, ge=1, le=100, strict=True)
    provider: Provider
    updated_at: int = Field(ge=1, le=MAX_TIMESTAMP, strict=True)
    chart_only: Literal[True] = True

    @field_validator("id", "provider_asset_id", "symbol", "name", mode="before")
    @classmethod
    def required_text(cls, value: object) -> str:
        return clean_text(value)

    @field_validator("exchange", "mic_code", "country", "currency", mode="before")
    @classmethod
    def optional_text(cls, value: object) -> str | None:
        return None if value is None else clean_text(value) or None

    @model_validator(mode="after")
    def provider_and_rank(self) -> Self:
        if self.kind == "crypto":
            # The top-100 import always carries a rank. A coin found through
            # live search outside that page has no rank to report, and None
            # is stated rather than a guessed position.
            if self.provider != "coingecko":
                raise ValueError("Crypto catalogue requires the CoinGecko provider")
        elif self.provider != "twelvedata" or self.rank is not None:
            raise ValueError("Stock and forex catalogues are unranked Twelve Data instruments")
        if self.kind == "stock" and (self.exchange is None or self.country is None):
            raise ValueError("Stock identity requires exchange and country")
        return self

    def public_document(self) -> dict[str, object]:
        document = self.model_dump()
        document.update(
            asset_id=self.id, source=self.provider, retrieved_at=self.updated_at, chartOnly=True
        )
        return document


class MarketCandle(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    ts: int = Field(ge=1, le=MAX_TIMESTAMP, strict=True)
    o: float = Field(gt=0)
    h: float = Field(gt=0)
    l: float = Field(gt=0)  # noqa: E741 - exact compact OHLC wire-contract field
    c: float = Field(gt=0)
    v: float | None = Field(default=None, ge=0)

    @field_validator("o", "h", "l", "c", "v", mode="before")
    @classmethod
    def reject_boolean(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Candle values must be numeric, not boolean")
        return value

    @model_validator(mode="after")
    def consistent_ohlc(self) -> Self:
        if self.l > min(self.o, self.c) or self.h < max(self.o, self.c) or self.l > self.h:
            raise ValueError("Inconsistent OHLC range")
        return self


def stock_identity(symbol: str, exchange: str, country: str, currency: str | None) -> str:
    canonical = json.dumps([symbol, exchange, country, currency], ensure_ascii=True)
    return hashlib.sha256(canonical.encode()).hexdigest()[:32]
