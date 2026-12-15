"""The fill ledger: one row per proposal, one per decision, one per fill.

`docs/research-framework.md` section 4.1. Every entry and every exit passes
through this ledger, so the audit questions are answerable from the rows alone:
what the strategy asked for, what risk answered, what actually filled, and why
nothing filled when it did not.

The ledger is deliberately small. There are no resting orders, no amend path and
no cancel path, so a three-stage record is the whole lifecycle rather than a
state machine with states that can never be reached.

Nothing here reads a clock or a random source. Intent ids are built from the
pool, the kind, the bar index and a per-bar sequence, so two runs over the same
bars produce the same ledger.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

__all__ = [
    "FillLedger",
    "IntentKind",
    "IntentRecord",
    "IntentStage",
    "LedgerError",
    "TerminalReason",
]


class IntentKind(StrEnum):
    ENTRY = "entry"
    EXIT = "exit"


class IntentStage(StrEnum):
    PROPOSED = "proposed"
    DECIDED = "decided"
    FILLED = "filled"


class TerminalReason(StrEnum):
    """How an intent ended. One per record, and every intent gets exactly one."""

    FILLED = "filled"
    REJECTED_RISK = "rejectedRisk"
    REJECTED_CAPITAL = "rejectedCapital"
    REJECTED_NOTIONAL = "rejectedNotional"
    REJECTED_NO_VOLUME = "rejectedNoVolume"
    UNFILLED_NO_BAR = "unfilledNoBar"
    UNFILLED_LIQUIDITY = "unfilledLiquidity"
    SKIPPED_HALTED = "skippedHalted"


@dataclass(frozen=True, slots=True)
class IntentRecord:
    """One row of the ledger. Stage says which of the three it is."""

    intent_id: str
    stage: IntentStage
    kind: IntentKind
    pool_id: str
    ts: int
    index: int
    desired_notional_usd: float | None = None
    approved_notional_usd: float | None = None
    fill_notional_usd: float | None = None
    fill_price: float | None = None
    filled_fraction: float | None = None
    fees_usd: float | None = None
    slippage_usd: float | None = None
    reason: TerminalReason | None = None
    detail: str = ""


class LedgerError(RuntimeError):
    """A sequence the lifecycle cannot produce.

    Raised rather than tolerated: a fill without a decision, or two decisions on
    one proposal, means something bypassed the ledger, and a run that records it
    would be an audit trail nobody can trust.
    """


@dataclass(slots=True)
class FillLedger:
    """Append-only rows for one run over one pool."""

    pool_id: str
    records: list[IntentRecord] = field(default_factory=list)
    _decided: set[str] = field(default_factory=set, repr=False)
    _closed: set[str] = field(default_factory=set, repr=False)
    _sequences: dict[tuple[IntentKind, int], int] = field(default_factory=dict, repr=False)

    def propose(
        self,
        *,
        kind: IntentKind,
        ts: int,
        index: int,
        desired_notional_usd: float | None = None,
        detail: str = "",
    ) -> str:
        """Record what the strategy asked for, and return the id that links the rest."""
        key = (kind, index)
        sequence = self._sequences.get(key, 0)
        self._sequences[key] = sequence + 1
        intent_id = f"{self.pool_id}:{kind.value}:{index}:{sequence}"
        self.records.append(
            IntentRecord(
                intent_id=intent_id,
                stage=IntentStage.PROPOSED,
                kind=kind,
                pool_id=self.pool_id,
                ts=ts,
                index=index,
                desired_notional_usd=desired_notional_usd,
                detail=detail,
            )
        )
        return intent_id

    def decide(
        self,
        intent_id: str,
        *,
        approved_notional_usd: float | None = None,
        reason: TerminalReason | None = None,
        detail: str = "",
    ) -> None:
        """Record risk's answer. `reason` set means refused; unset means approved."""
        self._require_proposal(intent_id)
        if intent_id in self._decided:
            raise LedgerError(f"{intent_id} has already been decided")
        if reason is not None and reason in {
            TerminalReason.FILLED,
            TerminalReason.UNFILLED_NO_BAR,
            TerminalReason.UNFILLED_LIQUIDITY,
        }:
            raise LedgerError(f"{intent_id}: {reason} is an outcome, not a decision")
        if reason is None and approved_notional_usd is None:
            raise LedgerError(f"{intent_id} was approved without a notional")
        proposed = self._record(intent_id, IntentStage.PROPOSED)
        self._decided.add(intent_id)
        self.records.append(
            IntentRecord(
                intent_id=intent_id,
                stage=IntentStage.DECIDED,
                kind=proposed.kind,
                pool_id=self.pool_id,
                ts=proposed.ts,
                index=proposed.index,
                desired_notional_usd=proposed.desired_notional_usd,
                approved_notional_usd=approved_notional_usd,
                reason=reason,
                detail=detail,
            )
        )

    def fill(
        self,
        intent_id: str,
        *,
        fill_price: float,
        fill_notional_usd: float,
        fees_usd: float,
        slippage_usd: float,
        filled_fraction: float,
        detail: str = "",
    ) -> None:
        """Record what the next open actually gave."""
        self._require_approved(intent_id)
        proposed = self._record(intent_id, IntentStage.PROPOSED)
        decision = self._record(intent_id, IntentStage.DECIDED)
        self._closed.add(intent_id)
        self.records.append(
            IntentRecord(
                intent_id=intent_id,
                stage=IntentStage.FILLED,
                kind=proposed.kind,
                pool_id=self.pool_id,
                ts=proposed.ts,
                index=proposed.index,
                desired_notional_usd=proposed.desired_notional_usd,
                approved_notional_usd=decision.approved_notional_usd,
                fill_notional_usd=fill_notional_usd,
                fill_price=fill_price,
                filled_fraction=filled_fraction,
                fees_usd=fees_usd,
                slippage_usd=slippage_usd,
                reason=TerminalReason.FILLED,
                detail=detail,
            )
        )

    def unfilled(self, intent_id: str, *, reason: TerminalReason, detail: str = "") -> None:
        """Close an intent that never reached a fill, such as data ending.

        A pending exit proposed at the last bar has no decision yet, because no
        next bar arrived to carry one. It is approved here for the same reason
        every exit is approved: the position has to leave. The row then records
        that it could not fill, so the proposal is not left hanging.
        """
        proposed = self._record(intent_id, IntentStage.PROPOSED)
        if intent_id not in self._decided:
            if proposed.desired_notional_usd is None:
                raise LedgerError(f"{intent_id} needs a notional before it can be approved")
            self.decide(
                intent_id,
                approved_notional_usd=proposed.desired_notional_usd,
                detail="exit authorised, no executable fill",
            )
        if intent_id in self._closed:
            raise LedgerError(f"{intent_id} has already been closed")
        if reason in {TerminalReason.FILLED, TerminalReason.REJECTED_RISK}:
            raise LedgerError(f"{intent_id}: {reason} does not describe an unfilled intent")
        decision = self._record(intent_id, IntentStage.DECIDED)
        if decision.reason is not None:
            raise LedgerError(
                f"{intent_id} was refused with {decision.reason}, so it cannot unfill"
            )
        self._closed.add(intent_id)
        self.records.append(
            IntentRecord(
                intent_id=intent_id,
                stage=IntentStage.FILLED,
                kind=proposed.kind,
                pool_id=self.pool_id,
                ts=proposed.ts,
                index=proposed.index,
                desired_notional_usd=proposed.desired_notional_usd,
                approved_notional_usd=decision.approved_notional_usd,
                filled_fraction=0.0,
                reason=reason,
                detail=detail,
            )
        )

    def intents(self) -> dict[str, tuple[IntentRecord, ...]]:
        """Group the rows by intent, in the order they were written."""
        grouped: dict[str, list[IntentRecord]] = {}
        for record in self.records:
            grouped.setdefault(record.intent_id, []).append(record)
        return {key: tuple(rows) for key, rows in grouped.items()}

    def _record(self, intent_id: str, stage: IntentStage) -> IntentRecord:
        for record in self.records:
            if record.intent_id == intent_id and record.stage is stage:
                return record
        raise LedgerError(f"{intent_id} has no {stage.value} row")

    def _require_proposal(self, intent_id: str) -> None:
        self._record(intent_id, IntentStage.PROPOSED)

    def _require_approved(self, intent_id: str) -> None:
        if intent_id not in self._decided:
            raise LedgerError(f"{intent_id} cannot fill before it is decided")
        if intent_id in self._closed:
            raise LedgerError(f"{intent_id} has already been closed")
        decision = self._record(intent_id, IntentStage.DECIDED)
        if decision.reason is not None:
            raise LedgerError(f"{intent_id} was refused with {decision.reason}, so it cannot fill")
