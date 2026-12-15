"""Turn a validated request into the exact engine inputs.

Nothing here computes a result. It chooses the pools, merges the risk and cost
documents over the shipped defaults, and refuses the requests the engine cannot
honour. A refusal is a 422 that names the field, never a silent substitution: a
run that quietly ignored `allow_short` or halved a leverage would be a different
experiment wearing the name the user chose.

One number, one source. `leverage` and `direction` from the request decide
`market_mode`, `max_leverage` and `allow_short`, and the risk document's copies
of those three are overwritten rather than trusted, so the manifest and the
ticket cannot disagree about the account the run used.
"""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from typing import Any

from strategy_lab.api.errors import ApiError
from strategy_lab.api.schemas import AccountRequest, CreateRunRequest, Direction, MarginMode
from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.loop import PoolSpec
from strategy_lab.engine.manifest import (
    ManifestError,
    cost_model_document,
    cost_model_from_document,
    risk_config_document,
    risk_config_from_document,
)
from strategy_lab.engine.splits import SplitConfig
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.datasets import coin_id_of
from strategy_lab.ingest.models import Candle
from strategy_lab.markets.models import MAX_TIMESTAMP
from strategy_lab.markets.store import MarketStore
from strategy_lab.risk.config import MarketMode, RiskConfig
from strategy_lab.timeframes import Timeframe

__all__ = [
    "LEVERAGE_CEILING",
    "allocation_for",
    "costs_for",
    "resolve_pools",
    "risk_config_for",
    "split_for",
]

LEVERAGE_CEILING = 40.0
_API_POOL_PREFIX = "solana_"
_MISSING_POOLS_LISTED = 5


def _overlay(
    defaults: dict[str, Any],
    supplied: dict[str, Any] | None,
    field: str,
) -> dict[str, Any]:
    """The shipped defaults with the caller's document laid over them.

    An unknown key is refused rather than dropped, because `RiskConfig` is strict
    about what it means and a typo in a threshold would otherwise run at the
    default while the UI showed the typed value.
    """
    if supplied is None:
        return dict(defaults)
    unknown = sorted(set(supplied) - set(defaults))
    if unknown:
        listed = ", ".join(unknown)
        raise ApiError(
            422,
            "validation_error",
            f"{field} has fields the engine does not know: {listed}.",
            [{"path": f"{field}.{name}", "message": "unknown field"} for name in unknown],
        )
    return {**defaults, **supplied}


def risk_config_for(request: AccountRequest) -> RiskConfig:
    """The effective risk config, after the request's account settings."""
    document = _overlay(risk_config_document(RiskConfig()), request.risk, "risk")
    try:
        base = risk_config_from_document(document)
    except (ManifestError, ValueError, TypeError) as exc:
        raise ApiError(
            422,
            "validation_error",
            f"The risk config is not valid: {exc}",
            [{"path": "risk", "message": str(exc)}],
        ) from exc

    mode, allow_short, max_leverage = _market_model(request)
    try:
        return replace(
            base,
            market_mode=mode,
            allow_short=allow_short,
            max_leverage=max_leverage,
        )
    except ValueError as exc:
        raise ApiError(
            422,
            "validation_error",
            f"These settings cannot be combined: {exc}",
            [{"path": "risk", "message": str(exc)}],
        ) from exc


def _market_model(request: AccountRequest) -> tuple[MarketMode, bool, float]:
    """Spot is one-times and long only; everything else is cross-margin."""
    if request.direction is Direction.SHORT:
        raise ApiError(
            422,
            "not_implemented",
            (
                "A short-only run is not supported: the engine always evaluates the "
                "strategy's long entry group, so a short-only account would need a "
                "different DSL. Use direction both with a shortEntry group."
            ),
            [{"path": "direction", "message": "short-only runs are not modelled"}],
        )

    wants_short = request.direction is Direction.BOTH
    if wants_short and request.strategy.short_entry is None:
        raise ApiError(
            422,
            "validation_error",
            "A both-directions run needs a shortEntry group in the strategy.",
            [{"path": "strategy.shortEntry", "message": "required when direction is both"}],
        )

    margin = request.leverage > 1.0 or wants_short
    if not margin:
        return MarketMode.SPOT, False, 1.0

    if request.margin_mode is MarginMode.ISOLATED:
        raise ApiError(
            422,
            "not_implemented",
            (
                "Only cross-margin is modelled: one account secures every position, so "
                "a loss in one pool offsets a gain in another. Send margin_mode cross, "
                "or leverage 1 for a spot run."
            ),
            [{"path": "margin_mode", "message": "isolated margin is not modelled"}],
        )

    if request.leverage > LEVERAGE_CEILING:
        raise ApiError(
            422,
            "validation_error",
            f"Leverage is capped at {LEVERAGE_CEILING:g} times.",
            [{"path": "leverage", "message": f"must be at most {LEVERAGE_CEILING:g}"}],
        )

    return MarketMode.MARGIN, wants_short, request.leverage


def costs_for(request: AccountRequest) -> CostModel:
    document = _overlay(cost_model_document(CostModel()), request.costs, "costs")
    try:
        return cost_model_from_document(document)
    except (ManifestError, ValueError, TypeError) as exc:
        raise ApiError(
            422,
            "validation_error",
            f"The cost model is not valid: {exc}",
            [{"path": "costs", "message": str(exc)}],
        ) from exc


def split_for(request: CreateRunRequest) -> SplitConfig | None:
    """Fractions from the wire, percentages in the engine."""
    split = request.split
    if split is None:
        return None
    total = split.train + split.validation + split.out_of_sample
    if abs(total - 1.0) > 1e-9:
        raise ApiError(
            422,
            "validation_error",
            f"train, validation and out of sample sum to {total:g}, not 1.",
            [{"path": "split", "message": "the three shares must sum to 1"}],
        )
    try:
        return SplitConfig(
            train_pct=split.train * 100.0,
            validation_pct=split.validation * 100.0,
            out_of_sample_pct=split.out_of_sample * 100.0,
        )
    except ValueError as exc:
        raise ApiError(
            422,
            "validation_error",
            f"The split is not usable: {exc}",
            [{"path": "split", "message": str(exc)}],
        ) from exc


def allocation_for() -> AllocationConfig:
    """The one policy the request can ask for today: the declared default."""
    return AllocationConfig()


def _pool_id(raw: str) -> str:
    """The bare address. The API's own id keeps the `solana_` prefix."""
    text = raw.strip()
    if text.startswith(_API_POOL_PREFIX):
        return text[len(_API_POOL_PREFIX) :]
    return text


def resolve_pools(
    *,
    universe_id: str | None,
    pool_ids: list[str] | None,
    timeframe: Timeframe,
    cache: CandleCache,
    start: int | None = None,
    end: int | None = None,
    connection: sqlite3.Connection | None = None,
) -> list[PoolSpec]:
    """The pools a run or a session may use, in the order the caller declared them."""
    if (universe_id is None) == (pool_ids is None):
        raise ApiError(
            422,
            "validation_error",
            "Choose a universe or an explicit pool list, not both and not neither.",
            [{"path": "universe_id", "message": "set exactly one of universe_id or pool_ids"}],
        )

    if universe_id is not None:
        universe = cache.get_universe(universe_id)
        if universe is None:
            raise ApiError(
                404,
                "not_found",
                f"No universe with id {universe_id}.",
                [{"path": "universe_id", "message": "unknown universe"}],
            )
        ids = list(universe.pool_ids)
    else:
        ids = list(dict.fromkeys(_pool_id(raw) for raw in pool_ids or []))
    if any(coin_id_of(pool_id) is not None for pool_id in ids):
        return _resolve_coins(ids, timeframe, start=start, end=end, connection=connection)
    specs: list[PoolSpec] = []
    missing: list[str] = []
    for pool_id in ids:
        candles = cache.read_candles(pool_id, timeframe, start=start, end=end)
        if not candles:
            missing.append(pool_id)
            continue
        meta = cache.get_pool(pool_id)
        specs.append(
            PoolSpec(
                pool_id=pool_id,
                candles=tuple(candles),
                symbol=meta.base_symbol if meta is not None else None,
            )
        )

    if missing:
        listed = ", ".join(missing[:_MISSING_POOLS_LISTED])
        more = len(missing) - _MISSING_POOLS_LISTED
        tail = f" and {more} more" if more > 0 else ""
        raise ApiError(
            422,
            "no_data",
            (
                f"{len(missing)} pool(s) have no cached {timeframe.value} bars: "
                f"{listed}{tail}. Seed them with `pnpm seed` before running, because a "
                "run over invented bars is not a result."
            ),
            [{"path": "pool_ids", "message": f"no cached bars for {listed}{tail}"}],
        )
    if not specs:
        raise ApiError(
            422,
            "no_data",
            "The request selected no pool, so there is nothing to run.",
            [{"path": "pool_ids", "message": "no pools selected"}],
        )
    return specs


def _resolve_coins(
    ids: list[str],
    timeframe: Timeframe,
    *,
    start: int | None,
    end: int | None,
    connection: sqlite3.Connection | None,
) -> list[PoolSpec]:
    """Asset-reference instruments from the markets cache, never pool tables.

    One instrument kind per run: mixing a coin reference series with pool
    OHLCV would price one account from two different execution meanings.
    """
    if any(coin_id_of(pool_id) is None for pool_id in ids):
        raise ApiError(
            422,
            "validation_error",
            "Choose Solana pools or asset reference instruments, not both in one run.",
            [{"path": "pool_ids", "message": "mixed instrument kinds are not modelled"}],
        )
    if timeframe not in (Timeframe.H1, Timeframe.D1):
        raise ApiError(
            422,
            "validation_error",
            "CoinGecko coin OHLC is native hourly or daily only.",
            [{"path": "strategy.baseTimeframe", "message": "choose 1h or 1d for an asset run"}],
        )
    if connection is None:
        raise ApiError(503, "market_cache_unavailable", "The asset cache is unavailable.")
    store = MarketStore(connection)
    if not store.available():
        raise ApiError(
            422,
            "no_data",
            "No asset catalogue is cached. An operator must import one before running.",
            [{"path": "pool_ids", "message": "asset catalogue is not cached"}],
        )
    specs: list[PoolSpec] = []
    missing: list[str] = []
    for instrument_id in ids:
        coin_id = coin_id_of(instrument_id)
        assert coin_id is not None
        asset = store.asset(f"coingecko:crypto:{coin_id}")
        bars = (
            store.candles_range(
                asset.id, timeframe.value, start=start or 0, end=end or MAX_TIMESTAMP
            )
            if asset is not None and asset.kind == "crypto"
            else []
        )
        if asset is None or asset.kind != "crypto" or not bars:
            missing.append(instrument_id)
            continue
        specs.append(
            PoolSpec(
                pool_id=instrument_id,
                candles=tuple(
                    Candle(ts=bar.ts, o=bar.o, h=bar.h, l=bar.l, c=bar.c, v=0.0) for bar in bars
                ),
                symbol=asset.symbol,
            )
        )
    if missing:
        listed = ", ".join(missing[:_MISSING_POOLS_LISTED])
        raise ApiError(
            422,
            "no_data",
            (
                f"{len(missing)} asset(s) have no cached {timeframe.value} bars: {listed}. "
                "Load their CoinGecko history before running, because a run over "
                "invented bars is not a result."
            ),
            [{"path": "pool_ids", "message": f"no cached bars for {listed}"}],
        )
    return specs
