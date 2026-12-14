"""Private forward paper sessions. All market inputs come from the server cache."""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
from typing import Any

from strategy_lab.auth.siws import SiwsError, decode_address
from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.manifest import EXECUTION_MODEL, TERMINAL_POLICY
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CLOSE_GRACE_SECONDS, candle_checksum
from strategy_lab.ingest.datasets import DatasetWindow, describe_dataset
from strategy_lab.ingest.models import Candle
from strategy_lab.ingest.provenance import verified_candle_source
from strategy_lab.paper.fold import fold_session
from strategy_lab.paper.models import (
    ForwardSnapshot,
    ForwardStart,
    ForwardState,
    PaperAccount,
    PaperConfig,
    PaperSession,
    PaperStatus,
    Receipt,
    SpotMarket,
    session_id,
)
from strategy_lab.paper.store import PaperStore
from strategy_lab.paper.sync import settled_bars
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.compile import compile_strategy
from strategy_lab.strategy.saved import SavedStrategyStore, owner_key
from strategy_lab.strategy.schema import Strategy
from strategy_lab.timeframes import Timeframe

TF = Timeframe.M15
STEP = TF.seconds
WARMUP_BARS = 96


class ForwardError(RuntimeError):
    def __init__(self, message: str, status: int = 422) -> None:
        self.status = status
        super().__init__(message)


def _digest(action: str, payload: object) -> str:
    encoded = json.dumps([action, payload], sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def _observations(
    db: sqlite3.Connection, market: SpotMarket, bars: list[Candle], now: int
) -> list[tuple[int, int, str]]:
    evidence = db.execute(
        "SELECT ts,observed_at,candle_hash,source FROM candle_provenance "
        "WHERE pool_id=? AND tf=? AND ts BETWEEN ? AND ? ORDER BY ts",
        (market.pool_id, TF.value, bars[0].ts, bars[-1].ts),
    ).fetchall()
    if len(evidence) != len(bars):
        raise ForwardError("Missing candle observations")
    for bar, row in zip(bars, evidence, strict=True):
        source = verified_candle_source(
            market.pool_id, TF.value, bar, source=row[3], candle_hash=row[2]
        )
        if (
            source != market.provider
            or row[0] != bar.ts
            or not bar.ts + STEP + CLOSE_GRACE_SECONDS <= row[1] <= now
        ):
            raise ForwardError("Invalid candle observation. Wait for verified settled data.")
    return [(row[0], row[1], row[2]) for row in evidence]


def _validate_strategy(strategy: Strategy, risk: RiskConfig, bars: list[Candle]) -> None:
    stop = strategy.stops.stop_loss
    if (
        strategy.used_timeframes() != [TF]
        or strategy.short_entry is not None
        or strategy.sizing.type != "riskPct"
        or strategy.sizing.pct > risk.risk_per_trade_pct
        or stop is None
        or (stop.type == "percent" and stop.pct >= 100)
    ):
        raise ForwardError("Choose a long-only 15m strategy with a stop and at most 0.25% risk.")
    compiled = compile_strategy(strategy, bars)
    last = len(bars) - 1
    if (
        compiled.entry_at(last) is None
        or (strategy.exit is not None and compiled.exit_at(last) is None)
        or any(sample["value"] is None for sample in compiled.replay_indicators(last))
    ):
        raise ForwardError("This strategy needs more indicator history than paper supports.")


def _recorded_windows(events: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """Pause windows from control events plus recorded feed suspensions."""
    windows: list[tuple[int, int]] = []
    paused_at: int | None = None
    for event in events:
        if event["kind"] == "paused":
            paused_at = int(event["recorded_at"])
        elif event["kind"] == "resumed" and paused_at is not None:
            windows.append((paused_at, int(event["recorded_at"])))
            paused_at = None
        elif event["kind"] == "entries_suspended":
            windows.append((int(event["payload"]["from_ts"]), int(event["payload"]["to_ts"])))
    if paused_at is not None:
        windows.append((paused_at, 1 << 62))
    return windows


def _merge_windows(windows: list[tuple[int, int]]) -> tuple[tuple[int, int], ...]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(windows):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return tuple(merged)


def _data_status(*, last_processed_ts: int | None, previous: str, gap: bool, now: int) -> str:
    if last_processed_ts is None:
        return previous
    if gap:
        return "gap"
    age = now - last_processed_ts
    if age > 2 * STEP + CLOSE_GRACE_SECONDS:
        return "stale"
    if age > STEP + CLOSE_GRACE_SECONDS:
        return "delayed"
    return "current"


class ForwardSessions:
    """The caller supplies an authenticated wallet and an operator-approved market."""

    def __init__(
        self, db: sqlite3.Connection, *, wallet: str, market: SpotMarket | None = None
    ) -> None:
        owner = owner_key(wallet=wallet, guest_token=None)
        if not owner or len(wallet) > 44:
            raise ForwardError("A signed-in wallet is required", 401)
        try:
            decode_address(wallet)
        except SiwsError as exc:
            raise ForwardError("A signed-in wallet is required", 401) from exc
        self.owner = owner
        self.market = market
        self.db = db
        self.store = PaperStore(db)

    def get(self, sid: str) -> ForwardState | None:
        return self.store.forward(self.owner, sid)

    def events(self, sid: str, *, after: int = -1, limit: int = 50) -> list[dict[str, Any]]:
        if self.get(sid) is None:
            raise ForwardError("Paper session unavailable", 404)
        return self.store.journal_page(self.owner, sid, after=after, limit=limit)

    def control(
        self,
        sid: str,
        action: str,
        *,
        revision: int,
        key: str,
        now: int,
    ) -> Receipt:
        if action not in {"pause", "resume", "stop"}:
            raise ForwardError("Choose pause, resume or stop")
        digest = _digest(action, {"session_id": sid, "revision": revision})
        with self.store.transaction():
            previous = self._retry(key, digest)
            if previous is not None:
                return previous
            state = self.store.forward(self.owner, sid)
            if state is None:
                raise ForwardError("Paper session unavailable", 404)
            if revision != state.revision:
                raise ForwardError(
                    "Paper session revision changed. Reload before controlling it.", 409
                )
            status = state.session.status
            if action == "pause":
                if status is not PaperStatus.RUNNING:
                    raise ForwardError(f"This session cannot pause while {status.value}", 409)
                next_status = PaperStatus.PAUSED
                timestamp = now
                stop_at = None
                stop_reason = None
                kind = "paused"
            elif action == "resume":
                if status is not PaperStatus.PAUSED:
                    raise ForwardError(f"This session cannot resume while {status.value}", 409)
                last = self.db.execute(
                    "SELECT MAX(ts) FROM paper_observations WHERE session_id=?", (sid,)
                ).fetchone()[0]
                if last is None:
                    raise ForwardError("Resume blocked: reconcile the market feed first", 409)
                next_due = int(last) + 2 * STEP + CLOSE_GRACE_SECONDS
                if state.data_status != "current" or now >= next_due:
                    raise ForwardError("Resume blocked: reconcile the market feed first", 409)
                next_status = PaperStatus.RUNNING
                timestamp = None
                stop_at = now
                stop_reason = None
                kind = "resumed"
            else:
                if status not in {PaperStatus.RUNNING, PaperStatus.PAUSED}:
                    raise ForwardError("This session cannot be stopped again", 409)
                inventory = self.store.read_positions(sid)
                pending_exit = state.account.pending == "exit"
                if inventory or pending_exit:
                    next_status = PaperStatus.STOPPING
                    stop_at = ((now + STEP - 1) // STEP) * STEP
                    timestamp = stop_at
                else:
                    next_status = PaperStatus.STOPPED
                    timestamp = None
                    stop_at = now
                stop_reason = "user"
                kind = "stopping" if next_status is PaperStatus.STOPPING else "stopped"

            revision_after = state.revision + 1
            account = state.account
            if action in {"pause", "stop"} and account.pending == "entry":
                account = account.model_copy(update={"pending": None})
                self.db.execute(
                    "UPDATE paper_forward SET account_json=? WHERE session_id=?",
                    (account.model_dump_json(), sid),
                )
            if action == "pause":
                self.db.execute(
                    "UPDATE paper_sessions SET status=?, paused_at=? WHERE id=? AND owner=?",
                    (next_status.value, timestamp, sid, self.owner),
                )
                self.db.execute(
                    "UPDATE paper_forward SET revision=? WHERE session_id=?",
                    (revision_after, sid),
                )
            elif action == "resume":
                self.db.execute(
                    "UPDATE paper_sessions SET status=?, paused_at=NULL WHERE id=? AND owner=?",
                    (next_status.value, sid, self.owner),
                )
                self.db.execute(
                    "UPDATE paper_forward SET revision=?, resumed_at=? WHERE session_id=?",
                    (revision_after, stop_at, sid),
                )
            else:
                self.db.execute(
                    "UPDATE paper_sessions SET status=?, kill_at_ts=? WHERE id=? AND owner=?",
                    (next_status.value, timestamp, sid, self.owner),
                )
                self.db.execute(
                    "UPDATE paper_forward SET revision=?, stopped_at=?, stop_reason=?, "
                    "active_owner=? WHERE session_id=?",
                    (
                        revision_after,
                        stop_at if next_status is PaperStatus.STOPPED else None,
                        stop_reason,
                        None if next_status is PaperStatus.STOPPED else self.owner,
                        sid,
                    ),
                )
            self.store.journal(
                sid,
                recorded_at=now,
                kind=kind,
                request_key=key,
                payload={
                    "revision": revision_after,
                    "status": next_status.value,
                    "reason": stop_reason,
                },
            )
            result = Receipt(sid, next_status, revision_after)
            self.store.save_command(self.owner, key, digest, result)
            return result

    def _retry(self, key: str, digest: str) -> Receipt | None:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", key):
            raise ForwardError("Provide a valid request key")
        previous = self.store.command(self.owner, key)
        if previous is None:
            return None
        if previous[0] != digest:
            raise ForwardError("Request key already used with different inputs", 409)
        return previous[1]

    def start(self, request: ForwardStart, *, key: str, now: int) -> Receipt:
        digest = _digest("start", request.model_dump(mode="json"))
        with self.store.transaction():
            previous = self._retry(key, digest)
            if previous is not None:
                return previous
            if self.db.execute(
                "SELECT 1 FROM paper_forward WHERE active_owner=?", (self.owner,)
            ).fetchone():
                raise ForwardError("Stop the active paper session before starting another", 409)
            config, bars = self._snapshot(request, now)
            if self.market is None:
                raise ForwardError("No verified market is available")
            observations = _observations(self.db, self.market, bars, now)
            session = PaperSession(
                id=session_id(nonce=secrets.token_hex(32)),
                owner=self.owner,
                config=config,
                status=PaperStatus.RUNNING,
                created_at=now,
                started_at=now,
                last_tick_at=None,
                paused_at=None,
                killed_at=None,
                kill_at_ts=None,
            )
            self.store.create_forward(session, bars, observations)
            self.store.journal(
                session.id,
                recorded_at=now,
                kind="created",
                request_key=key,
                payload={"config_hash": config.hash(), "saved_revision": request.revision},
            )
            self.store.journal(
                session.id,
                recorded_at=now,
                kind="started",
                request_key=key,
                payload={"cash_usd": config.initial_equity_usd, "revision": 1},
            )
            result = Receipt(session.id, session.status, 1)
            self.store.save_command(self.owner, key, digest, result)
            return result

    def advance_from_cache(self, sid: str, *, now: int) -> ForwardState:
        """Process settled cache bars beyond the cursor, verifying provenance."""
        state = self.get(sid)
        if state is None:
            raise ForwardError("Paper session unavailable", 404)
        forward = state.session.config.forward
        if forward is None:
            raise ForwardError("Paper session unavailable", 404)
        start = (
            state.last_processed_ts + STEP
            if state.last_processed_ts is not None
            else forward.first_open_ts
        )
        bars = settled_bars(CandleCache(self.db), forward.market.pool_id, TF, start=start, now=now)[
            :1000
        ]
        if bars:
            _observations(self.db, forward.market, bars, now)
        return self.advance(sid, now=now, candles=bars)

    def advance(self, sid: str, *, now: int, candles: list[Candle]) -> ForwardState:
        """Append settled bars and fold them in one transaction.

        Evidence, derived rows, account projection and cursor commit together;
        a retry with the same bars appends nothing and journals nothing twice.
        """
        ordered = sorted(candles, key=lambda candle: candle.ts)
        if any(
            candle.ts % STEP != 0 or candle.ts + STEP + CLOSE_GRACE_SECONDS > now
            for candle in ordered
        ) or len({candle.ts for candle in ordered}) != len(ordered):
            raise ForwardError("Only settled, aligned, unique candles can be processed")
        with self.store.transaction():
            state = self.store.forward(self.owner, sid)
            if state is None:
                raise ForwardError("Paper session unavailable", 404)
            forward = state.session.config.forward
            if forward is None:
                raise ForwardError("Paper session unavailable", 404)
            if state.session.status is PaperStatus.STOPPED:
                return state
            pool = forward.market.pool_id
            events = self._all_events(sid)
            windows = _recorded_windows(events)
            cursor = state.last_processed_ts
            expected = cursor + STEP if cursor is not None else forward.first_open_ts
            recorded = {
                (int(event["payload"]["from_ts"]), int(event["payload"]["to_ts"]))
                for event in events
                if event["kind"] == "entries_suspended"
            }
            gap_windows: list[tuple[int, int]] = []
            probe = expected
            for candle in ordered:
                if candle.ts < probe:
                    continue
                if candle.ts > probe:
                    gap_windows.append((probe, candle.ts + STEP))
                probe = candle.ts + STEP
            for window in gap_windows:
                if window not in recorded:
                    self.store.journal(
                        sid,
                        recorded_at=now,
                        kind="entries_suspended",
                        phase="observation",
                        candle_ts=window[0],
                        payload={"from_ts": window[0], "to_ts": window[1], "reason": "gap"},
                    )
                windows.append(window)
            merged = _merge_windows(windows)
            if ordered:
                self.store.append_bars(sid, pool, ordered, observed_at=now)
                self.db.executemany(
                    "INSERT INTO paper_observations(session_id,pool_id,ts,observed_at,candle_hash) "
                    "VALUES (?,?,?,?,?) ON CONFLICT(session_id,pool_id,ts) DO NOTHING",
                    [(sid, pool, candle.ts, now, candle_checksum([candle])) for candle in ordered],
                )
            bars_by_pool = self.store.read_bars(sid)
            stored_ts = [candle.ts for candle in bars_by_pool.get(pool, [])]
            processed_to = max(
                (ts for ts in stored_ts if ts >= forward.first_open_ts), default=None
            )
            new_status = _data_status(
                last_processed_ts=processed_to,
                previous=state.data_status,
                gap=bool(gap_windows),
                now=now,
            )
            if processed_to is None or (cursor is not None and processed_to <= cursor):
                if new_status != state.data_status:
                    self.db.execute(
                        "UPDATE paper_forward SET data_status=? WHERE session_id=?",
                        (new_status, sid),
                    )
                    self.store.journal(
                        sid,
                        recorded_at=now,
                        kind="data_status",
                        phase="observation",
                        candle_ts=processed_to,
                        payload={"status": new_status, "last_processed_ts": processed_to},
                    )
                refreshed = self.store.forward(self.owner, sid)
                if refreshed is None:
                    raise ForwardError("Paper session unavailable", 404)
                return refreshed

            session = state.session
            fold = fold_session(session, bars_by_pool, blocked_windows=merged)
            equity = tuple(
                point for point in fold.equity if int(point["ts"]) >= forward.first_open_ts
            )
            risk_events = tuple(
                event
                for event in fold.risk_events
                if int(event.get("ts", 0)) >= forward.first_open_ts
            )
            existing_trades = len(self.store.read_trades(sid))
            existing_risk = len(self.store.read_risk_events(sid))
            existing_decisions = sum(1 for event in events if event["kind"] == "decision")
            for ordinal, decision in enumerate(
                fold.decisions[existing_decisions:], start=existing_decisions
            ):
                self.store.journal(
                    sid,
                    recorded_at=now,
                    kind="decision",
                    phase="open",
                    candle_ts=int(decision["ts"]),
                    ordinal=ordinal,
                    payload=decision,
                )
            for ordinal, trade in enumerate(fold.trades[existing_trades:], start=existing_trades):
                common = {
                    "order_id": f"order-{ordinal}",
                    "position_id": f"position-{ordinal}",
                    "trade_id": f"trade-{ordinal}",
                }
                self.store.journal(
                    sid,
                    recorded_at=now,
                    kind="fill",
                    phase="open",
                    candle_ts=int(trade["entry_ts"]),
                    market_ts=int(trade["entry_ts"]),
                    ordinal=ordinal,
                    fill_id=f"fill-{ordinal}-open",
                    payload={
                        "entry_ts": trade["entry_ts"],
                        "entry_price": trade["entry_price"],
                        "quantity": trade["quantity"],
                        "entry_notional_usd": trade["entry_notional_usd"],
                    },
                    **common,
                )
                self.store.journal(
                    sid,
                    recorded_at=now,
                    kind="fill",
                    phase="close",
                    candle_ts=int(trade["exit_ts"]),
                    market_ts=int(trade["exit_ts"]),
                    ordinal=ordinal,
                    fill_id=f"fill-{ordinal}-close",
                    payload={
                        "exit_ts": trade["exit_ts"],
                        "exit_price": trade["exit_price"],
                        "exit_notional_usd": trade["exit_notional_usd"],
                        "pnl_usd": trade["pnl_usd"],
                        "fees_usd": trade["fees_usd"],
                        "exit_reason": str(trade["exit_reason"]),
                    },
                    **common,
                )
            for ordinal, event in enumerate(risk_events[existing_risk:], start=existing_risk):
                self.store.journal(
                    sid,
                    recorded_at=now,
                    kind="risk_event",
                    phase="risk",
                    candle_ts=int(event.get("ts", processed_to)),
                    ordinal=ordinal,
                    payload=event,
                )
            self.store.publish_derived(
                sid,
                trades=fold.trades,
                equity=equity,
                risk_events=risk_events,
                positions=fold.positions,
            )
            last_equity = equity[-1] if equity else None
            account = PaperAccount(
                cash_usd=float(last_equity["cash_usd"]) if last_equity else state.account.cash_usd,
                equity_usd=float(last_equity["equity_usd"])
                if last_equity
                else state.account.equity_usd,
                peak_usd=max(
                    state.account.peak_usd,
                    max((float(point["equity_usd"]) for point in fold.equity), default=0.0),
                ),
                realised_usd=sum(float(trade["pnl_usd"]) for trade in fold.trades),
                fees_usd=sum(float(trade["fees_usd"]) for trade in fold.trades)
                + fold.open_fees_usd,
                risk_state=fold.state,
                pending=fold.pending,
            )
            observed = self.db.execute(
                "SELECT MAX(observed_at) FROM paper_observations WHERE session_id=?", (sid,)
            ).fetchone()[0]
            self.db.execute(
                "UPDATE paper_forward SET last_processed_ts=?, last_data_at=?, data_status=?, "
                "account_json=? WHERE session_id=?",
                (
                    processed_to,
                    int(observed) if observed is not None else state.last_data_at,
                    new_status,
                    account.model_dump_json(),
                    sid,
                ),
            )
            if new_status != state.data_status:
                self.store.journal(
                    sid,
                    recorded_at=now,
                    kind="data_status",
                    phase="observation",
                    candle_ts=processed_to,
                    payload={"status": new_status, "last_processed_ts": processed_to},
                )
            if (
                state.session.status is PaperStatus.STOPPING
                and not fold.positions
                and session.kill_at_ts is not None
                and fold.last_bar_ts is not None
                and fold.last_bar_ts >= session.kill_at_ts
            ):
                revision_after = state.revision + 1
                self.db.execute(
                    "UPDATE paper_sessions SET status=? WHERE id=? AND owner=?",
                    (PaperStatus.STOPPED.value, sid, self.owner),
                )
                self.db.execute(
                    "UPDATE paper_forward SET revision=?, stopped_at=?, active_owner=NULL "
                    "WHERE session_id=?",
                    (revision_after, now, sid),
                )
                self.store.journal(
                    sid,
                    recorded_at=now,
                    kind="stopped",
                    payload={
                        "revision": revision_after,
                        "status": PaperStatus.STOPPED.value,
                        "reason": state.stop_reason,
                    },
                )
            refreshed = self.store.forward(self.owner, sid)
            if refreshed is None:
                raise ForwardError("Paper session unavailable", 404)
            return refreshed

    def _all_events(self, sid: str) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []
        after = -1
        while True:
            page = self.store.journal_page(self.owner, sid, after=after, limit=100)
            if not page:
                return collected
            collected.extend(page)
            after = int(page[-1]["seq"])

    def _snapshot(self, request: ForwardStart, now: int) -> tuple[PaperConfig, list[Candle]]:
        saved = SavedStrategyStore(self.db).get(self.owner, request.saved_id)
        if saved is None or saved.archived_at is not None:
            raise ForwardError("Saved strategy unavailable", 404)
        if request.revision != saved.revision:
            raise ForwardError("Saved revision changed. Review the strategy again.", 409)
        market = self.market
        if market is None or request.pool_id != market.pool_id:
            raise ForwardError("No verified market is available")
        pool = CandleCache(self.db).get_pool(market.pool_id)
        if (
            pool is None
            or pool.network != market.network
            or pool.address != market.pool_id
            or pool.base_token != market.base_mint
            or pool.quote_token != market.quote_mint
            or pool.dex != market.dex
        ):
            raise ForwardError("Cached pool differs from the verified market")
        end = (now - CLOSE_GRACE_SECONDS) // STEP * STEP
        window = DatasetWindow(start=end - WARMUP_BARS * STEP, end=end)
        evidence, bars = describe_dataset(self.db, market.pool_id, TF, window, now=now)
        if (
            not evidence["coverage_complete"]
            or evidence["provider"] != market.provider
            or evidence["flagged_candles"]
            or len(bars) != WARMUP_BARS
        ):
            raise ForwardError("Paper requires a complete verified day of 15m warm-up data")
        strategy = Strategy.model_validate(saved.document)
        risk = RiskConfig.paper_spot(decimals=market.decimals)
        _validate_strategy(strategy, risk, bars)
        snapshot = ForwardSnapshot(
            saved_id=saved.id,
            saved_revision=saved.revision,
            strategy_hash=saved.strategy_hash,
            market=market,
            warmup_hash=evidence["fingerprint"],
            first_open_ts=((now + STEP - 1) // STEP) * STEP,
            execution=EXECUTION_MODEL,
            valuation=TERMINAL_POLICY,
        )
        return PaperConfig(
            strategy=strategy,
            risk=risk,
            costs=CostModel(fee_bps=market.fee_bps),
            allocation=AllocationConfig(),
            initial_equity_usd=request.initial_equity_usd,
            pools=(market.pool_id,),
            symbols={market.pool_id: pool.base_symbol},
            forward=snapshot,
        ), bars
