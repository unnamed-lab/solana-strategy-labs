"""Parse provider catalogues without making a network request."""

from __future__ import annotations

from collections.abc import Sequence

from strategy_lab.markets.models import (
    MAX_CATALOGUE_PAGE,
    MarketAsset,
    clean_text,
    stock_identity,
)


def parse_crypto(rows: Sequence[dict[str, object]], retrieved_at: int) -> list[MarketAsset]:
    if not rows or len(rows) > 100:
        raise ValueError("Expected one non-empty top-100 crypto page")
    result = []
    for row in rows:
        coin_id = clean_text(row.get("id"))
        rank = row.get("market_cap_rank")
        if type(rank) is not int or not 1 <= rank <= 100:
            raise ValueError("Crypto catalogue requires a top-100 market-cap rank")
        result.append(
            MarketAsset(
                id=f"coingecko:crypto:{coin_id}",
                provider_asset_id=coin_id,
                symbol=clean_text(row.get("symbol")).upper(),
                name=clean_text(row.get("name")),
                kind="crypto",
                currency="USD",
                rank=rank,
                provider="coingecko",
                updated_at=retrieved_at,
            )
        )
    _unique(result)
    if len({asset.rank for asset in result}) != len(result):
        raise ValueError("Duplicate crypto market-cap ranks")
    return result


def parse_twelve_catalogue(payload: object, *, kind: str, retrieved_at: int) -> list[MarketAsset]:
    if kind not in {"stock", "forex"}:
        raise ValueError("Only stock and forex catalogues use Twelve Data")
    if not isinstance(payload, dict) or payload.get("status") != "ok":
        raise ValueError("Twelve Data catalogue is not a successful response")
    rows = payload.get("data")
    if not isinstance(rows, list) or len(rows) > MAX_CATALOGUE_PAGE:
        raise ValueError("Twelve Data catalogue exceeds the bounded page or has no data array")
    result = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid Twelve Data catalogue row")
        symbol = clean_text(row.get("symbol"))
        if kind == "stock":
            exchange = clean_text(row.get("exchange"))
            country = clean_text(row.get("country"))
            raw_currency = row.get("currency")
            currency = clean_text(raw_currency) if raw_currency else None
            identity = stock_identity(symbol, exchange, country, currency)
            result.append(
                MarketAsset(
                    id=f"twelvedata:stock:{identity}",
                    provider_asset_id=identity,
                    symbol=symbol,
                    name=clean_text(row.get("name")),
                    kind="stock",
                    exchange=exchange,
                    mic_code=row.get("mic_code"),
                    country=country,
                    currency=currency,
                    provider="twelvedata",
                    updated_at=retrieved_at,
                )
            )
        else:
            if len(symbol.split("/")) != 2 or not all(symbol.split("/")):
                raise ValueError("Forex symbol must contain one base/quote pair")
            result.append(
                MarketAsset(
                    id=f"twelvedata:forex:{symbol}",
                    provider_asset_id=symbol,
                    symbol=symbol,
                    name=symbol,
                    kind="forex",
                    currency=symbol.split("/")[1],
                    provider="twelvedata",
                    updated_at=retrieved_at,
                )
            )
    _unique(result)
    return result


def _unique(assets: Sequence[MarketAsset]) -> None:
    if len({asset.id for asset in assets}) != len(assets):
        raise ValueError("Duplicate catalogue asset identities")
