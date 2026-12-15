"""The run surface: create a backtest, read it back, replay it, export it.

Creation always goes through `engine/runner`, so the API cannot produce a run the
CLI could not produce. Everything a route returns is the stored document, not a
re-computed summary, because a screen that shows a different number from the
manifest is worse than a screen that shows nothing.

POST holds the request until the store commits. Public runs use a time-limited
child and a durable reservation. The status route reads the stored run.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request

from strategy_lab.api.access import bound, execute_bounded, warm
from strategy_lab.api.build import (
    allocation_for,
    costs_for,
    resolve_pools,
    risk_config_for,
    split_for,
)
from strategy_lab.api.deps import CacheDep, ConnectionDep, SettingsDep, StoreDep
from strategy_lab.api.errors import ApiError
from strategy_lab.api.run_access import GUEST_COOKIE_NAME, JUDGE_OWNER, run_identity
from strategy_lab.api.schemas import CreateRunRequest
from strategy_lab.api.strategies import _mutation_guard
from strategy_lab.engine.costs import CostModel, SlippageModel
from strategy_lab.engine.loop import PoolSpec
from strategy_lab.engine.manifest import Manifest, risk_config_from_document
from strategy_lab.engine.replay_inputs import DataOrigin
from strategy_lab.engine.report import equity_csv_from_payload, trades_csv_from_payload
from strategy_lab.engine.reproduce import reproduce_run
from strategy_lab.engine.runner import portfolio_run, single_pool_run
from strategy_lab.engine.runstore import RunRow, StoredRun
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.datasets import coin_id_of, describe_asset_dataset, describe_dataset
from strategy_lab.markets.store import MarketStore
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.registry import get as get_indicator
from strategy_lab.strategy.registry.base import InputField
from strategy_lab.strategy.schema import Strategy
from strategy_lab.timeframes import Timeframe

__all__ = ["router"]


def _authorise_run(request: Request, connection: ConnectionDep, settings: SettingsDep) -> None:
    run_id = request.path_params.get("run_id")
    if run_id is None:
        return
    if settings.restricted and request.url.path.rstrip("/").endswith("/reproduce"):
        raise ApiError(403, "operation_disabled", "Use the stored replay for this run.")
    row = connection.execute("SELECT owner FROM runs WHERE id = ?", (run_id,)).fetchone()
    identity = run_identity(request, connection, settings)
    readable = identity is not None and (
        identity.owner == row["owner"] if row is not None else False
    )
    judge_readable = identity is not None and identity.owner == JUDGE_OWNER
    if row is None or (
        (settings.restricted or row["owner"] is not None)
        and run_id not in settings.replay_public_run_ids
        and not readable
        and not judge_readable
    ):
        raise ApiError(404, "not_found", "No accessible run was found.")


router = APIRouter(prefix="/api/runs", tags=["runs"], dependencies=[Depends(_authorise_run)])

_STORED_TO_WIRE_STATUS = {
    "complete": "succeeded",
    "failed": "failed",
}


def _wire_status(stored: str) -> str:
    return _STORED_TO_WIRE_STATUS.get(stored, "failed")


def _require(store: StoreDep, run_id: str) -> StoredRun:
    stored = store.get(run_id)
    if stored is None:
        raise ApiError(404, "not_found", f"No run with id {run_id}.")
    return stored


def _load_manifest(raw: str) -> Manifest:
    try:
        return Manifest.from_json(raw)
    except Exception as exc:
        raise ApiError(
            500,
            "corrupt_run",
            "A stored run has an unreadable manifest, so its summary cannot be trusted.",
        ) from exc


def _summary(row: RunRow, manifest: Manifest, universe_id: str | None) -> dict[str, Any]:
    """One history row, read from the manifest the run actually used."""
    strategy = Strategy.model_validate_json(manifest.strategy)
    risk = risk_config_from_document(manifest.risk_config)
    direction = "long" if strategy.short_entry is None or not risk.allow_short else "both"

    out_of_sample: float | None = None
    if row.splits_json is not None:
        splits = json.loads(row.splits_json)
        for segment in splits.get("segments", []):
            if segment.get("name") == "outOfSample":
                out_of_sample = float(segment["total_return"])
                break

    return {
        "id": row.run_id,
        "label": row.label,
        "created_at": row.started_at,
        "strategy_name": strategy.name,
        "strategy_version": strategy.version,
        # The configured maximum, not a realised average: a leverage of 3 that
        # never borrowed reports 3 here and the trades show what was borrowed.
        "leverage": risk.max_leverage,
        "direction": direction,
        "universe_id": universe_id,
        "universe_hash": row.universe_hash,
        "result_hash": row.result_hash if row.result_hash is not None else manifest.result_hash,
        "total_return": 0.0 if row.total_return is None else row.total_return,
        "max_drawdown_fraction": (
            0.0 if row.max_drawdown_fraction is None else row.max_drawdown_fraction
        ),
        "out_of_sample_return": out_of_sample,
        "liquidation_count": row.liquidation_count,
        "anchored": row.anchor_signature is not None,
        "anchor_signature": row.anchor_signature,
        "status": _wire_status(row.status),
    }


@router.post("")
def create_run(
    request: CreateRunRequest,
    http_request: Request,
    cache: CacheDep,
    store: StoreDep,
    connection: ConnectionDep,
    settings: SettingsDep,
    x_strategy_csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, Any]:
    """Run a strategy over cached bars and record it."""
    identity = run_identity(http_request, connection, settings)
    owner = identity.owner if identity else None
    if settings.restricted and (not owner or owner.startswith("guest:")):
        guidance = (
            "Sign in with Solana, or enter the judge access code on the Access page."
            if settings.judge_gate_enabled
            else "Sign in to run a historical backtest."
        )
        raise ApiError(401, "login_required", guidance)
    if owner is not None or GUEST_COOKIE_NAME in http_request.cookies:
        principal = _mutation_guard(http_request, connection, settings, x_strategy_csrf)
        if settings.restricted and principal != f"wallet:{owner}":
            raise ApiError(403, "session_changed", "Sign in again before submitting.")
    work = bound(request, settings) if settings.restricted else 0
    risk = risk_config_for(request)
    costs = costs_for(request)
    split = split_for(request)
    try:
        specs = resolve_pools(
            universe_id=request.universe_id,
            pool_ids=request.pool_ids,
            timeframe=request.strategy.base_timeframe,
            cache=cache,
            start=request.dataset.start if request.dataset else None,
            end=request.dataset.end if request.dataset else None,
            connection=connection,
        )
    except (ValueError, TypeError, OverflowError) as exc:
        raise _invalid_cached_candles() from exc
    _validate_cached_bars(specs, request.strategy.base_timeframe, connection, now=int(time.time()))
    if coin_id_of(specs[0].pool_id) is not None:
        if request.dataset is None:
            raise ApiError(
                422,
                "validation_error",
                "Asset runs require an explicit dataset window so the exact candles "
                "are validated and frozen with the run.",
                [{"path": "dataset", "message": "dataset window required for asset runs"}],
            )
        _require_asset_run_terms(costs, risk, request.strategy)

    datasets: dict[str, Any] | None = None
    origin: DataOrigin = "unknown"
    if request.dataset is not None:
        datasets = {}
        for spec in specs:
            try:
                coin_id = coin_id_of(spec.pool_id)
                if coin_id is not None:
                    market_store = MarketStore(connection)
                    asset = (
                        market_store.asset(f"coingecko:crypto:{coin_id}")
                        if market_store.available()
                        else None
                    )
                    if asset is None:
                        raise ValueError(f"Unknown asset instrument {spec.pool_id}")
                    description, snapshot = describe_asset_dataset(
                        connection,
                        asset,
                        request.strategy.base_timeframe,
                        request.dataset,
                        now=int(time.time()),
                    )
                else:
                    description, snapshot = describe_dataset(
                        connection,
                        spec.pool_id,
                        request.strategy.base_timeframe,
                        request.dataset,
                        now=int(time.time()),
                    )
            except ValueError as exc:
                raise ApiError(422, "invalid_dataset", str(exc)) from exc
            if tuple(snapshot) != spec.candles:
                raise ApiError(409, "dataset_changed", "History changed during validation. Retry.")
            if description["provider"] != "coingecko":
                raise ApiError(
                    422, "unverified_history", "Load verified CoinGecko history before running."
                )
            if len(snapshot) < 60:
                raise ApiError(
                    422, "insufficient_history", "At least 60 validated candles are required."
                )
            if not settings.restricted and not warm(request.strategy, snapshot):
                raise ApiError(
                    422,
                    "insufficient_warmup",
                    "History does not warm up every signal rule with a following execution candle.",
                )
            if request.dataset.fingerprint is not None and (
                len(specs) != 1 or description["fingerprint"] != request.dataset.fingerprint
            ):
                raise ApiError(
                    409,
                    "dataset_changed",
                    "Dataset changed since preview. Reload it before running.",
                )
            if not description["coverage_complete"] and not request.dataset.allow_partial:
                raise ApiError(
                    422,
                    "partial_history",
                    "History is not fully cached. Seed it or explicitly accept partial history.",
                )
            if not request.dataset.allow_partial and (
                description["actual_start"] != request.dataset.start
                or description["actual_end"] != request.dataset.end
            ):
                raise ApiError(
                    422,
                    "insufficient_history_range",
                    "Available candles do not span the requested period. Choose a supported range.",
                )
            if (settings.restricted or not request.dataset.allow_partial) and (
                description["missing_intervals"] or description["flagged_candles"]
            ):
                raise ApiError(
                    422, "history_quality", "Choose complete history without flags or gaps."
                )
            datasets[spec.pool_id] = description
        if all(item["provider"] == "coingecko" for item in datasets.values()):
            origin = "coingecko"

    try:
        if len(specs) == 1:
            only = specs[0]
            if settings.restricted and owner is not None:
                run_id = execute_bounded(
                    connection,
                    settings,
                    request,
                    owner,
                    work,
                    strategy=request.strategy,
                    pool_id=only.pool_id,
                    candles=only.candles,
                    initial_equity_usd=request.initial_equity_usd,
                    costs=costs,
                    risk=risk,
                    allocation=allocation_for(),
                    split=split,
                    label=request.label,
                    datasets=datasets,
                    data_origin=origin,
                )
                return {"run_id": run_id, "status": "succeeded"}
            outcome = single_pool_run(
                strategy=request.strategy,
                pool_id=only.pool_id,
                candles=only.candles,
                store=store,
                initial_equity_usd=request.initial_equity_usd,
                costs=costs,
                risk=risk,
                allocation=allocation_for(),
                split=split,
                label=request.label,
                owner=owner,
                datasets=datasets,
                data_origin=origin,
            )
        else:
            outcome = portfolio_run(
                strategy=request.strategy,
                pools=specs,
                store=store,
                initial_equity_usd=request.initial_equity_usd,
                costs=costs,
                risk=risk,
                allocation=allocation_for(),
                split=split,
                label=request.label,
                owner=owner,
                datasets=datasets,
                data_origin=origin,
            )
    except ValueError as exc:
        raise ApiError(422, "run_refused", f"The engine refused this run: {exc}") from exc

    return {"run_id": outcome.run_id, "status": "succeeded"}


def _volume_reference(document: object) -> str | None:
    """First volume-consuming operand in a strategy document, if any."""
    if isinstance(document, dict):
        if document.get("price") == "volume":
            return "the volume price field"
        name = document.get("ind")
        if isinstance(name, str) and InputField.VOLUME in get_indicator(name).inputs:
            return f"the {name} indicator"
        for value in document.values():
            found = _volume_reference(value)
            if found is not None:
                return found
    elif isinstance(document, list):
        for value in document:
            found = _volume_reference(value)
            if found is not None:
                return found
    return None


def _require_asset_run_terms(costs: CostModel, risk: RiskConfig, strategy: Strategy) -> None:
    """Asset reference candles have no venue, volume or borrow market.

    The run is a long-only simulation at reference prices with fixed per-side
    slippage. Long margin is synthetic modelled borrowing on those closes,
    exactly as pool margin is modelled, and is labelled as such. Shorts are
    refused by name instead of being silently repriced.
    """
    volume_use = _volume_reference(strategy.model_dump(mode="json"))
    if volume_use is not None:
        raise ApiError(
            422,
            "validation_error",
            f"This strategy reads {volume_use}, but coin OHLC reports no volume. "
            "Remove volume rules before running it on an asset reference series.",
            [{"path": "strategy", "message": f"{volume_use} is unavailable for asset runs"}],
        )
    if costs.slippage_model is not SlippageModel.REFERENCE_PRICE:
        raise ApiError(
            422,
            "validation_error",
            "Asset reference runs use referencePrice costs: coin OHLC has no bar "
            "volume and no pool liquidity to model participation against.",
            [{"path": "costs.slippage_model", "message": "choose referencePrice"}],
        )
    if risk.allow_short:
        raise ApiError(
            422,
            "validation_error",
            "Asset reference runs cannot short: an aggregated reference price has "
            "no base to borrow and no venue to sell into. Long margin stays a "
            "synthetic modelled-borrow simulation on reference closes.",
            [{"path": "risk.allow_short", "message": "choose a long-only account"}],
        )


def _invalid_cached_candles() -> ApiError:
    return ApiError(
        422,
        "invalid_cached_candles",
        "The selected cache contains malformed or unsettled candles. "
        "Check its data quality before running again.",
        [{"path": "pool_ids", "message": "cached candles are not usable"}],
    )


def _validate_cached_bars(
    specs: list[PoolSpec], timeframe: Timeframe, connection: ConnectionDep, *, now: int
) -> None:
    """Reject corrupt or unsettled cache rows before any engine output is stored."""
    for spec in specs:
        malformed = connection.execute(
            "SELECT 1 FROM candles WHERE pool_id = ? AND tf = ? AND "
            "(typeof(ts) != 'integer' OR typeof(flags) != 'integer' OR "
            "typeof(o) NOT IN ('integer', 'real') OR typeof(h) NOT IN ('integer', 'real') OR "
            "typeof(l) NOT IN ('integer', 'real') OR typeof(c) NOT IN ('integer', 'real') OR "
            "typeof(v) NOT IN ('integer', 'real')) LIMIT 1",
            (spec.pool_id, timeframe.value),
        ).fetchone()
        if malformed is not None:
            raise _invalid_cached_candles()
        previous: int | None = None
        for bar in spec.candles:
            valid = (
                bar.ts >= 0
                and bar.ts % timeframe.seconds == 0
                and (previous is None or bar.ts > previous)
                and bar.ts + timeframe.seconds + 15 <= now
                and all(math.isfinite(value) for value in (bar.o, bar.h, bar.l, bar.c, bar.v))
                and min(bar.o, bar.h, bar.l, bar.c) > 0
                and bar.l <= min(bar.o, bar.c) <= max(bar.o, bar.c) <= bar.h
                and bar.v >= 0
                and bar.flags >= 0
            )
            if not valid:
                raise _invalid_cached_candles()
            previous = bar.ts


@router.get("/{run_id}/dataset")
def run_dataset(run_id: str, store: StoreDep) -> dict[str, Any]:
    stored = _require(store, run_id)
    descriptions = stored.manifest.validation.get("datasets")
    if not isinstance(descriptions, dict) or len(descriptions) != 1:
        raise ApiError(
            404, "no_dataset", "This legacy or portfolio run has no single frozen dataset."
        )
    pool_id, description = next(iter(descriptions.items()))
    bars = store.dataset_candles(run_id, pool_id)
    if bars is None:
        raise ApiError(409, "dataset_missing", "The frozen dataset is unavailable.")
    from dataclasses import asdict

    rows = [asdict(bar) for bar in bars]
    digest = hashlib.sha256(
        json.dumps(
            rows,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()
    if digest != description["content_hash"]:
        raise ApiError(409, "dataset_changed", "The frozen dataset failed its integrity check.")
    return {"dataset": description, "candles": rows, "indicators": []}


@router.get("")
def list_runs(
    store: StoreDep,
    cache: CacheDep,
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    identity = run_identity(request, connection, settings)
    judge = identity is not None and identity.owner == JUDGE_OWNER
    rows = store.list_rows(
        limit=limit,
        offset=offset,
        owner_filter=None if judge else (identity.owner if identity else None),
        public_run_ids=settings.replay_public_run_ids,
        include_unowned=not settings.restricted,
        include_all=judge,
    )
    by_pools = cache.universe_id_by_pool_set()
    summaries = []
    for row in rows:
        manifest = _load_manifest(row.manifest_json)
        pools = frozenset(str(pool_id) for pool_id in manifest.allocation.get("pool_ids", []))
        summaries.append(_summary(row, manifest, by_pools.get(pools)))
    return {"runs": summaries}


@router.get("/{run_id}")
def get_run(run_id: str, store: StoreDep) -> dict[str, Any]:
    stored = _require(store, run_id)
    return {
        "run_id": stored.run_id,
        "manifest": stored.manifest.model_dump(mode="json"),
        "result": stored.result,
    }


@router.get("/{run_id}/status")
def get_run_status(run_id: str, store: StoreDep) -> dict[str, Any]:
    stored = _require(store, run_id)
    status = _wire_status(stored.status)
    return {
        "run_id": stored.run_id,
        "status": status,
        "progress": 1.0 if status == "succeeded" else 0.0,
        "message": None if status == "succeeded" else "The run did not finish.",
        "result_hash": None if status == "failed" else stored.manifest.result_hash,
        "error": None if status == "succeeded" else "The run did not finish.",
    }


@router.get("/{run_id}/trades")
def get_trades(
    run_id: str,
    store: StoreDep,
    limit: Annotated[int, Query(ge=1, le=5000)] = 500,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    stored = _require(store, run_id)
    trades = stored.result.get("trades", [])
    page = trades[offset : offset + limit]
    return {
        "run_id": stored.run_id,
        "total": len(trades),
        "truncated": offset > 0 or offset + len(page) < len(trades),
        "trades": page,
    }


def _downsample(points: list[dict[str, Any]], max_points: int) -> tuple[list[dict[str, Any]], bool]:
    """Keep the shape of the curve, and keep the last point exactly.

    Every kept point is a real bar. The alternative, averaging buckets, would
    draw a peak the account never had.
    """
    if len(points) <= max_points:
        return points, False
    step = math.ceil(len(points) / max_points)
    kept = points[::step]
    if kept[-1] is not points[-1]:
        kept.append(points[-1])
    return kept, True


@router.get("/{run_id}/equity")
def get_equity(
    run_id: str,
    store: StoreDep,
    max_points: Annotated[int, Query(ge=10, le=20_000)] = 2_000,
) -> dict[str, Any]:
    stored = _require(store, run_id)
    points, downsampled = _downsample(list(stored.result.get("equity", [])), max_points)
    return {"run_id": stored.run_id, "downsampled": downsampled, "points": points}


@router.get("/{run_id}/intents")
def get_intents(run_id: str, store: StoreDep) -> dict[str, Any]:
    stored = _require(store, run_id)
    return {"run_id": stored.run_id, "intents": stored.result.get("intents", [])}


@router.get("/{run_id}/risk-events")
def get_risk_events(run_id: str, store: StoreDep) -> dict[str, Any]:
    """The halt log, and the state the run ended in.

    A run stored before the halt engine landed never evaluated a state, so its
    state is null rather than `ACTIVE`: claiming a run was active would credit it
    with a check it never made.
    """
    stored = _require(store, run_id)
    events = list(stored.risk_events)
    state: str | None
    if events:
        state = events[-1].get("state_after")
    elif _supports_halts(stored.manifest.engine_version):
        state = "ACTIVE"
    else:
        state = None
    return {"run_id": stored.run_id, "state": state, "events": events}


def _supports_halts(engine_version: str) -> bool:
    """Versions before 0.8.0 never evaluated the halt state machine."""

    def parts(text: str) -> tuple[int, ...]:
        try:
            return tuple(int(part) for part in text.split("."))
        except ValueError:
            return (0,)

    return parts(engine_version) >= (0, 8, 0)


@router.post("/{run_id}/reproduce")
def post_reproduce(run_id: str, store: StoreDep, cache: CacheDep) -> dict[str, Any]:
    return _reproduce(run_id, store, cache)


@router.get("/{run_id}/reproduce")
def get_reproduce(run_id: str, store: StoreDep, cache: CacheDep) -> dict[str, Any]:
    """The web client calls reproduce as a POST; the CLI reads it as a GET."""
    return _reproduce(run_id, store, cache)


def _reproduce(run_id: str, store: StoreDep, cache: CandleCache) -> dict[str, Any]:
    _require(store, run_id)
    report = reproduce_run(run_id, store=store, cache=cache)
    return {
        "run_id": report.run_id,
        "match": report.ok,
        "stored_hash": report.stored_hash,
        "replayed_hash": report.recomputed_hash,
        "first_difference": report.first_divergence,
        "message": report.message,
    }


@router.get("/{run_id}/export")
def get_export(
    run_id: str,
    store: StoreDep,
    format: Annotated[str, Query(pattern="^(csv|json)$")] = "csv",
) -> dict[str, Any]:
    stored = _require(store, run_id)
    if format == "csv":
        return {
            "run_id": stored.run_id,
            "format": "csv",
            "filename": f"{stored.run_id}-trades.csv",
            "content_type": "text/csv",
            "body": trades_csv_from_payload(stored.result),
        }
    envelope = {
        "run_id": stored.run_id,
        "manifest": stored.manifest.model_dump(mode="json"),
        "result": stored.result,
    }
    return {
        "run_id": stored.run_id,
        "format": "json",
        "filename": f"{stored.run_id}.json",
        "content_type": "application/json",
        "body": json.dumps(envelope, indent=2, ensure_ascii=True),
    }


@router.get("/{run_id}/export/equity")
def get_equity_export(run_id: str, store: StoreDep) -> dict[str, Any]:
    stored = _require(store, run_id)
    return {
        "run_id": stored.run_id,
        "format": "csv",
        "filename": f"{stored.run_id}-equity.csv",
        "content_type": "text/csv",
        "body": equity_csv_from_payload(stored.result),
    }
