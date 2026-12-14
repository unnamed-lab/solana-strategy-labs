"""The paper session surface.

Six routes, and every one of them answers from stored rows: a GET never folds a
session, because a read that costs a few hundred milliseconds of engine time is a
read that can be made slow by anyone holding the URL. The one route that does
fold is `verify`, and that is the point of it.

The documents are honest about what a pool-margin account is: there is no funding
line, so `funding` says `model: none` rather than reporting a zero it did not
compute, and borrow interest is reported separately as `financing_accrued_usd`.
"""

from __future__ import annotations

import secrets
import time
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request

from strategy_lab.api.auth import signed_in
from strategy_lab.api.build import allocation_for, costs_for, resolve_pools, risk_config_for
from strategy_lab.api.deps import CacheDep, ConnectionDep, PaperStoreDep
from strategy_lab.api.errors import ApiError
from strategy_lab.api.schemas import PaperCreateRequest
from strategy_lab.paper.models import PaperSession
from strategy_lab.paper.service import (
    PaperError,
    create_session,
    kill_session,
    pause_session,
    resume_session,
    verify_session,
)
from strategy_lab.paper.store import PaperExists, PaperStore
from strategy_lab.paper.tick import feed_status, next_bar_at, state_for_report
from strategy_lab.risk.config import RiskState

__all__ = ["router"]

router = APIRouter(prefix="/api/paper", tags=["paper"])

_SECONDS_PER_8H = 8.0
_EVENT_LIMIT = 200


def _now() -> int:
    """One clock for the route, so a test can move it without touching the engine."""
    return int(time.time())


@router.post("/sessions")
def create_paper_session(
    request: PaperCreateRequest,
    http_request: Request,
    connection: ConnectionDep,
    cache: CacheDep,
    store: PaperStoreDep,
) -> dict[str, Any]:
    """Start a session. A session belongs to a wallet, so this needs a sign-in.

    An unowned session would have no one allowed to stop it, and a public kill
    switch ends someone else's demo with one request.
    """
    address = _require_signed_in(http_request, connection)
    existing = store.live_for_owner(address)
    if existing is not None:
        raise ApiError(
            409,
            "session_exists",
            (
                f"This wallet already has a live session ({existing.id}). Finish it by "
                "killing it, or resume it rather than starting a second one."
            ),
        )
    risk = risk_config_for(request)
    costs = costs_for(request)
    specs = resolve_pools(
        universe_id=request.universe_id,
        pool_ids=request.pool_ids,
        timeframe=request.strategy.base_timeframe,
        cache=cache,
    )
    now = _now()
    try:
        started = create_session(
            store=store,
            cache=cache,
            strategy=request.strategy,
            risk=risk,
            costs=costs,
            allocation=allocation_for(),
            initial_equity_usd=request.initial_equity_usd,
            pool_ids=[spec.pool_id for spec in specs],
            symbols={spec.pool_id: spec.symbol for spec in specs},
            now=now,
            nonce=f"{now}:{len(specs)}:{secrets.token_hex(8)}",
            owner=address,
        )
    except PaperError as exc:
        raise ApiError(422, "paper_refused", str(exc)) from exc
    except PaperExists as exc:
        raise ApiError(409, "session_exists", str(exc)) from exc
    return {"session_id": started.session.id, "status": started.session.status.value}


@router.get("/sessions")
def list_paper_sessions(
    store: PaperStoreDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    now = _now()
    return {
        "sessions": [_document(store, session, now=now) for session in store.recent(limit=limit)]
    }


@router.get("/sessions/current")
def current_paper_session(store: PaperStoreDep) -> dict[str, Any]:
    """The session a screen should show. 404 means "start one", not "broken"."""
    session = store.current()
    if session is None:
        raise ApiError(
            404,
            "not_found",
            "No paper session is running. Start one from a universe or a pool list.",
        )
    return _document(store, session, now=_now())


@router.get("/sessions/current/events")
def current_paper_events(
    store: PaperStoreDep,
    limit: Annotated[int, Query(ge=1, le=1000)] = _EVENT_LIMIT,
) -> dict[str, Any]:
    session = store.current()
    if session is None:
        raise ApiError(404, "not_found", "No paper session is running.")
    return {"session_id": session.id, "events": _events(store, session, limit=limit)}


@router.post("/sessions/{session_id}/pause")
def pause_paper_session(
    session_id: str,
    http_request: Request,
    connection: ConnectionDep,
    store: PaperStoreDep,
) -> dict[str, Any]:
    session = _require_owned(http_request, connection, store, session_id)
    try:
        paused = pause_session(store, session, now=_now())
    except PaperError as exc:
        raise ApiError(409, "wrong_state", str(exc)) from exc
    return {"session_id": paused.id, "status": paused.status.value}


@router.post("/sessions/{session_id}/resume")
def resume_paper_session(
    session_id: str,
    http_request: Request,
    connection: ConnectionDep,
    store: PaperStoreDep,
) -> dict[str, Any]:
    session = _require_owned(http_request, connection, store, session_id)
    try:
        resumed = resume_session(store, session, now=_now())
    except PaperError as exc:
        raise ApiError(409, "wrong_state", str(exc)) from exc
    return {"session_id": resumed.id, "status": resumed.status.value}


@router.post("/sessions/{session_id}/kill")
def kill_paper_session(
    session_id: str,
    http_request: Request,
    connection: ConnectionDep,
    store: PaperStoreDep,
) -> dict[str, Any]:
    session = _require_owned(http_request, connection, store, session_id)
    try:
        killed = kill_session(store, session, now=_now())
    except PaperError as exc:
        raise ApiError(409, "wrong_state", str(exc)) from exc
    return {"session_id": killed.id, "status": killed.status.value}


@router.post("/sessions/{session_id}/verify")
def verify_paper_session(session_id: str, store: PaperStoreDep) -> dict[str, Any]:
    """Re-fold the stored bars and prove the stored rows are what the engine says."""
    session = _require(store, session_id)
    report = verify_session(store, session, now=_now())
    return {
        "session_id": report.session_id,
        "verified": report.verified,
        "bars": report.bars,
        "trades": report.trades,
        "first_difference": report.first_difference,
    }


def _require(store: PaperStore, session_id: str) -> PaperSession:
    session = store.get(session_id)
    if session is None:
        raise ApiError(404, "not_found", f"No paper session with id {session_id}.")
    return session


def _require_signed_in(request: Request, connection: ConnectionDep) -> str:
    address = signed_in(request, connection)
    if address is None:
        raise ApiError(
            401,
            "signed_out",
            (
                "Sign in with your wallet first. A paper session belongs to the address that "
                "started it, which is what stops anyone else from killing it."
            ),
        )
    return address


def _require_owned(
    request: Request,
    connection: ConnectionDep,
    store: PaperStore,
    session_id: str,
) -> PaperSession:
    address = _require_signed_in(request, connection)
    session = _require(store, session_id)
    if session.owner != address:
        raise ApiError(
            403,
            "not_your_session",
            (
                "This session belongs to another wallet. Sign in with the address that "
                "started it, or start your own."
            ),
        )
    return session


def _document(store: PaperStore, session: PaperSession, *, now: int) -> dict[str, Any]:
    """The session as the Paper screen reads it, from stored rows only."""
    config = session.config
    timeframe = config.strategy.base_timeframe
    seconds = timeframe.seconds
    last_bar_ts = store.last_bar_ts(session.id)
    newest = max(last_bar_ts.values()) if last_bar_ts else None
    age = None if newest is None else max(0, now - newest)
    feed = feed_status(age_seconds=age, timeframe_seconds=seconds)
    stale = feed == "stale"

    equity = store.read_equity(session.id)
    trades = store.read_trades(session.id)
    risk_events = store.read_risk_events(session.id)
    reported_state = state_for_report(state=_state(risk_events), stale=stale)
    replay = store.get_replay(session.id) or {
        "verified": False,
        "bars": 0,
        "trades": 0,
        "first_difference": None,
    }
    risk = config.risk
    direction = "long" if config.strategy.short_entry is None or not risk.allow_short else "both"

    return {
        "id": session.id,
        "status": session.status.value,
        "started_at": session.started_at,
        "uptime_seconds": max(0, now - session.started_at),
        "last_tick_at": session.last_tick_at,
        "feed": {"status": feed, "last_bar_ts": newest, "age_seconds": age},
        "next_bar_at": next_bar_at(now=now, timeframe_seconds=seconds),
        "initial_equity_usd": config.initial_equity_usd,
        "equity_usd": 0.0 if not equity else float(equity[-1]["equity_usd"]),
        "positions": store.read_positions(session.id),
        "funding_accrued_usd": 0.0,
        "financing_accrued_usd": sum(
            float(row.get("financing_usd") or 0.0)
            for row in (*trades, *store.read_positions(session.id))
        ),
        "risk_state": reported_state.value,
        "replay": replay,
        "strategy_name": config.strategy.name,
        "strategy_version": config.strategy.version,
        "direction": direction,
        "leverage": risk.max_leverage,
        "margin_mode": "cross",
        "pools": list(config.pools),
        "funding": {
            "model": "none",
            "rate_per_8h": 0.0,
            "interval_hours": _SECONDS_PER_8H,
            "source": "modelled",
        },
        "provenance": (
            "simulation only: closed CoinGecko bars, a modelled borrow rate and no venue "
            "order of any kind"
        ),
    }


def _state(risk_events: list[dict[str, Any]]) -> RiskState:
    if not risk_events:
        return RiskState.ACTIVE
    value = risk_events[-1].get("state_after")
    try:
        return RiskState(str(value))
    except ValueError:
        return RiskState.ACTIVE


def _events(store: PaperStore, session: PaperSession, *, limit: int) -> list[dict[str, Any]]:
    """Lifecycle rows plus what the fold produced, in time order.

    An entry and an exit are derived from the stored trades rather than stored a
    second time: one fact, one place, and the log cannot disagree with the trades
    the screen shows beside it.
    """
    rows = list(store.read_events(session.id, limit=limit))
    for trade in store.read_trades(session.id):
        pool = str(trade.get("pool_id", ""))
        rows.append(
            {
                "ts": int(trade["entry_ts"]),
                "kind": "entry",
                "message": f"entered {pool}",
                "detail": (
                    f"{float(trade['quantity']):.8g} at {float(trade['entry_price']):.8g}, "
                    f"{float(trade['entry_notional_usd']):.2f} USD"
                ),
                "severity": "info",
            }
        )
        rows.append(
            {
                "ts": int(trade["exit_ts"]),
                "kind": "exit",
                "message": f"left {pool} ({trade.get('exit_reason')})",
                "detail": (
                    f"pnl {float(trade['pnl_usd']):+.2f} USD after "
                    f"{float(trade['fees_usd']):.2f} in fees"
                ),
                "severity": "info",
            }
        )
    for event in store.read_risk_events(session.id):
        severity = str(event.get("severity") or "info")
        rows.append(
            {
                "ts": int(event["ts"]),
                "kind": "liquidation" if severity == "liquidation" else "risk",
                "message": str(event.get("rule") or "risk"),
                "detail": str(event.get("detail") or "") or None,
                "severity": severity,
            }
        )
    rows.sort(key=lambda row: (row["ts"], row["kind"]))
    return rows[-limit:]
