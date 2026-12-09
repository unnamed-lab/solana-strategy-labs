"""Pure, append-only observations of the existing execution fold.

The recorder owns no execution state and has no I/O. Every frame is a complete
presentation snapshot, not a request to refold a prefix (which would force a new
pool-ended exit). JSON boundaries copy their inputs and reject non-finite values.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from strategy_lab.engine.types import EquityPoint, ExitReason, Trade
from strategy_lab.ingest.models import Candle
from strategy_lab.risk.events import RiskEvent

__all__ = ["RECORDER_VERSION", "ReplayRecorder", "canonical_json"]

RECORDER_VERSION = "1.0.0"
MAX_FRAMES = 100_000
MAX_EVENTS = 2_000_000
MAX_DECODED_BYTES = 256 * 1024 * 1024


def _validate_json(value: Any) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("replay numbers must be finite")
        return
    if isinstance(value, (list, tuple)):
        for member in value:
            _validate_json(member)
        return
    if isinstance(value, dict):
        for key, member in value.items():
            if not isinstance(key, str):
                raise TypeError("replay object keys must be strings")
            _validate_json(member)
        return
    raise TypeError(f"replay values must be JSON-like, not {type(value).__name__}")


def canonical_json(document: Any) -> str:
    """Strict finite JSON; never silently stringify an unknown Python object."""
    _validate_json(document)
    return json.dumps(
        document, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


def _copy(document: dict[str, Any]) -> dict[str, Any]:
    copied: dict[str, Any] = json.loads(canonical_json(document))
    return copied


class ReplayRecorder:
    """One recorder per engine invocation; exported documents are detached copies."""

    def __init__(self) -> None:
        self._frames: list[dict[str, Any]] = []
        self._events: list[dict[str, Any]] = []
        self._indicators: dict[tuple[str, str], dict[str, Any]] = {}
        self._initial: float | None = None
        self._current: dict[str, Any] | None = None
        self._peak: float | None = None
        self._max_drawdown = 0.0
        self._risk_seq = 0
        self._retained_bytes = 512
        self._current_bytes = 0
        self._unavailable_reason: str | None = None

    @property
    def collecting(self) -> bool:
        return self._unavailable_reason is None

    @property
    def unavailable_reason(self) -> str | None:
        return self._unavailable_reason

    def _refuse(self) -> None:
        self._unavailable_reason = "tooLarge"
        self._frames.clear()
        self._events.clear()
        self._indicators.clear()
        self._current = None
        self._current_bytes = self._retained_bytes = 0

    def _retain(
        self, document: dict[str, Any], *, replacing_bytes: int = 0, reserve_bytes: int = 0
    ) -> dict[str, Any] | None:
        """Bound serialisation before allocating a detached JSON document."""
        _validate_json(document)
        budget = MAX_DECODED_BYTES - self._retained_bytes + replacing_bytes - reserve_bytes
        pieces: list[str] = []
        size = 1
        encoder = json.JSONEncoder(
            sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
        )
        for piece in encoder.iterencode(document):
            size += len(piece)
            if size > budget:
                self._refuse()
                return None
            pieces.append(piece)
        copied: dict[str, Any] = json.loads("".join(pieces))
        self._retained_bytes += size - replacing_bytes + reserve_bytes
        return copied

    def start(self, *, initial_equity_usd: float) -> None:
        if self._initial is not None:
            raise ValueError("a replay recorder cannot be reused across engine invocations")
        canonical_json(initial_equity_usd)
        self._initial = initial_equity_usd

    def begin_frame(
        self, *, ts: int, timeframe_seconds: int, active: Sequence[tuple[str, Candle, int]]
    ) -> None:
        if not self.collecting:
            return
        if self._initial is None or self._current is not None:
            raise ValueError("start the recorder and complete its previous frame first")
        if self._frames and ts <= self._frames[-1]["ts"]:
            raise ValueError("replay frames must increase in time")
        if len(self._frames) >= MAX_FRAMES:
            self._refuse()
            return
        before = self._retained_bytes
        self._current = self._retain(
            {
                "frame_index": len(self._frames),
                "ts": ts,
                "close_ts": ts + timeframe_seconds,
                "active_candles": [
                    {"pool_id": pool, "index": index, "candle": asdict(candle)}
                    for pool, candle, index in active
                ],
                "event_start": len(self._events),
            }
        )
        self._current_bytes = self._retained_bytes - before if self.collecting else 0

    def emit(
        self,
        *,
        kind: str,
        phase: str,
        pool_id: str | None = None,
        candle_index: int | None = None,
        side: str | None = None,
        price: float | None = None,
        pnl_usd: float | None = None,
        intent_id: str | None = None,
        position_id: str | None = None,
        detail: str = "",
        evidence: dict[str, Any] | None = None,
    ) -> int | None:
        if not self.collecting:
            return None
        if self._current is None:
            raise ValueError("replay events require an active frame")
        seq = len(self._events)
        if seq >= MAX_EVENTS:
            self._refuse()
            return None
        event = self._retain(
            {
                "id": f"event:{seq}",
                "seq": seq,
                "frame_index": self._current["frame_index"],
                "ts": self._current["ts"],
                "pool_id": pool_id,
                "candle_index": candle_index,
                "phase": phase,
                "kind": kind,
                "side": side,
                "price": price,
                "pnl_usd": pnl_usd,
                "intent_id": intent_id,
                "position_id": position_id,
                "detail": detail,
                "evidence": evidence if evidence is not None else {},
            },
            # Publication replaces the five-character local identity with a
            # 64-character capture digest, independently of the artifact hash.
            reserve_bytes=59,
        )
        if event is None:
            return None
        self._events.append(event)
        return seq

    def risk_events(self, events: Sequence[RiskEvent], *, phase: str) -> None:
        """Copy interventions immediately after the authoritative monitor call."""
        if not self.collecting:
            return
        for event in events[self._risk_seq :]:
            index = None
            if self._current is not None and event.pool_id is not None:
                index = next(
                    (
                        item["index"]
                        for item in self._current["active_candles"]
                        if item["pool_id"] == event.pool_id
                    ),
                    None,
                )
            seq = self.emit(
                kind="riskState",
                phase=phase,
                pool_id=event.pool_id,
                candle_index=index,
                detail=event.detail,
                evidence={"risk_event": asdict(event)},
            )
            if seq is None:
                return
        self._risk_seq = len(events)

    def finish_frame(
        self,
        *,
        point: EquityPoint,
        positions: list[dict[str, Any]],
        trades: Sequence[Trade],
        risk_state: str,
        indicator_values: list[dict[str, Any]],
        pending_signals: list[dict[str, Any]],
    ) -> None:
        if not self.collecting:
            return
        if self._current is None or self._initial is None:
            raise ValueError("replay snapshots require an active frame")
        # The metrics oracle starts its peak at the first marked point, not at
        # initial equity. The risk monitor uses a different, pre-run high water.
        if self._peak is None or point.equity_usd > self._peak:
            self._peak = point.equity_usd
        drawdown = (self._peak - point.equity_usd) / self._peak if self._peak > 0 else 0.0
        self._max_drawdown = max(self._max_drawdown, drawdown)
        completed = sorted(
            trades,
            key=lambda trade: (trade.exit_ts, trade.pool_id, trade.entry_ts, trade.entry_index),
        )
        account = {
            **asdict(point),
            "realised_pnl_usd": sum(trade.pnl_usd for trade in completed),
            "unrealised_pnl_usd": sum(position["unrealised_pnl_usd"] for position in positions),
            "return_fraction": (point.equity_usd - self._initial) / self._initial,
            "drawdown_fraction": drawdown,
            "max_drawdown_fraction": self._max_drawdown,
            "fees_usd": sum(trade.fees_usd for trade in completed)
            + sum(position["entry_fees_usd"] for position in positions),
            "slippage_usd": sum(trade.slippage_usd for trade in completed)
            + sum(position["entry_slippage_usd"] for position in positions),
            "financing_usd": sum(trade.financing_usd for trade in completed)
            + sum(position["financing_usd"] for position in positions),
            "completed_trades": len(completed),
            "wins": sum(trade.pnl_usd > 0 for trade in completed),
            "losses": sum(trade.pnl_usd < 0 for trade in completed),
            "liquidations": sum(trade.exit_reason is ExitReason.LIQUIDATION for trade in completed),
            "risk_state": risk_state,
        }
        del account["ts"]
        for sample in indicator_values:
            definition = {
                key: value for key, value in sample.items() if key not in {"value", "known_at_ts"}
            }
            key = (sample["pool_id"], sample["key"])
            if key not in self._indicators:
                copied = self._retain(definition)
                if copied is None:
                    return
                self._indicators[key] = copied
        frame = self._retain(
            {
                **self._current,
                "account": account,
                "positions": positions,
                "pending_signals": pending_signals,
                "event_end": len(self._events),
                "indicator_values": indicator_values,
            },
            replacing_bytes=self._current_bytes,
        )
        if frame is None:
            return
        self._frames.append(frame)
        self._current = None
        self._current_bytes = 0

    def document(self) -> dict[str, Any]:
        if not self.collecting:
            raise ValueError("an oversized replay cannot be published")
        if self._current is not None:
            raise ValueError("an incomplete replay frame cannot be published")
        return _copy(
            {
                "schema": "replay-trace/v1",
                "frames": self._frames,
                "events": self._events,
                "indicators": [self._indicators[key] for key in sorted(self._indicators)],
            }
        )

    def canonical(self) -> str:
        return canonical_json(self.document())
