"""API call ledger and budget guard.

Every attempt is recorded, retries included, because a retry is a call. The
guard exists so a bulk backfill cannot quietly consume the quota the hosted demo
and the judging window depend on.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

Clock = Callable[[], float]


class BudgetLevel(StrEnum):
    OK = "ok"
    SOFT = "soft"  # warn, and refuse bulk work without explicit approval
    HARD = "hard"  # refuse everything that is not essential


@dataclass(frozen=True, slots=True)
class BudgetState:
    spent: int
    soft_limit: int
    hard_limit: int
    level: BudgetLevel

    @property
    def remaining(self) -> int:
        return max(0, self.hard_limit - self.spent)

    @property
    def used_fraction(self) -> float:
        if self.hard_limit <= 0:
            return 1.0
        return min(1.0, self.spent / self.hard_limit)


class BudgetRefused(RuntimeError):
    """Raised when a call would breach the configured budget policy."""

    def __init__(self, state: BudgetState, *, essential: bool) -> None:
        self.state = state
        self.essential = essential
        kind = "essential" if essential else "bulk"
        super().__init__(
            f"CoinGecko budget is at the {state.level.value} limit "
            f"({state.spent:,} of {state.hard_limit:,} calls). Refusing {kind} work. "
            "Raise COINGECKO_BUDGET_SOFT/HARD deliberately, or run against the cache."
        )


class ApiLedger:
    def __init__(self, connection: sqlite3.Connection, *, clock: Clock = time.time) -> None:
        self._db = connection
        self._clock = clock

    def record(
        self,
        *,
        endpoint: str,
        params_hash: str,
        status: str,
        source: str = "rest",
    ) -> None:
        self._db.execute(
            "INSERT INTO api_ledger (ts, endpoint, params_hash, status, source) "
            "VALUES (?, ?, ?, ?, ?)",
            (int(self._now()), endpoint, params_hash, status, source),
        )

    def reserve(
        self,
        *,
        endpoint: str,
        params_hash: str,
        soft_limit: int,
        hard_limit: int,
        essential: bool,
        allow_over_soft: bool = False,
        source: Literal["rest", "keyless"] = "rest",
    ) -> int:
        """Commit an attempt before dispatch, serialised across SQLite connections."""
        if self._db.in_transaction:
            raise RuntimeError("Budget reservations require their own committed transaction")
        guard = BudgetGuard(self, soft_limit=soft_limit, hard_limit=hard_limit)
        self._db.execute("BEGIN IMMEDIATE")
        try:
            if source == "rest":
                guard.check(essential=essential, allow_over_soft=allow_over_soft)
            cursor = self._db.execute(
                "INSERT INTO api_ledger (ts, endpoint, params_hash, status, source) "
                "VALUES (?, ?, ?, 'pending', ?)",
                (int(self._now()), endpoint, params_hash, source),
            )
            reservation = cursor.lastrowid
            assert reservation is not None
            self._db.execute("COMMIT")
        except BaseException:
            self._db.execute("ROLLBACK")
            raise
        return reservation

    def complete(self, reservation: int, *, status: str) -> None:
        self._db.execute(
            "UPDATE api_ledger SET status = ? WHERE id = ? AND status = 'pending'",
            (status, reservation),
        )

    def note(self, calls: int, reason: str) -> None:
        """Record calls spent outside the client, for example via the MCP server."""
        if calls <= 0:
            raise ValueError("calls must be positive")
        if not reason.strip():
            raise ValueError("a budget note needs a reason")
        self._db.execute(
            "INSERT INTO budget_notes (ts, calls, reason) VALUES (?, ?, ?)",
            (int(self._now()), calls, reason.strip()),
        )

    def total_calls(self) -> int:
        rest_row = self._db.execute("SELECT COUNT(*) AS n FROM api_ledger").fetchone()
        note_row = self._db.execute(
            "SELECT COALESCE(SUM(calls), 0) AS n FROM budget_notes"
        ).fetchone()
        return int(rest_row["n"]) + int(note_row["n"])

    def budget_calls(self) -> int:
        """Paid attempts include pending reservations, but never fixture replays."""
        rest_row = self._db.execute(
            "SELECT COUNT(*) AS n FROM api_ledger "
            "WHERE source NOT IN ('fixture', 'cache', 'keyless')"
        ).fetchone()
        note_row = self._db.execute(
            "SELECT COALESCE(SUM(calls), 0) AS n FROM budget_notes"
        ).fetchone()
        return int(rest_row["n"]) + int(note_row["n"])

    def calls_by_endpoint(self) -> dict[str, int]:
        rows = self._db.execute(
            "SELECT endpoint, COUNT(*) AS n FROM api_ledger GROUP BY endpoint ORDER BY n DESC"
        ).fetchall()
        return {str(row["endpoint"]): int(row["n"]) for row in rows}

    def calls_by_day(self, *, days: int = 14) -> list[tuple[str, int]]:
        since = int(self._now()) - days * 86_400
        rows = self._db.execute(
            "SELECT date(ts, 'unixepoch') AS day, COUNT(*) AS n FROM api_ledger "
            "WHERE ts >= ? GROUP BY day ORDER BY day",
            (since,),
        ).fetchall()
        return [(str(row["day"]), int(row["n"])) for row in rows]

    def failure_count(self) -> int:
        row = self._db.execute(
            "SELECT COUNT(*) AS n FROM api_ledger WHERE status NOT LIKE '2%'"
        ).fetchone()
        return int(row["n"])

    def recent_notes(self, *, limit: int = 20) -> list[tuple[int, str]]:
        rows = self._db.execute(
            "SELECT calls, reason FROM budget_notes ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [(int(row["calls"]), str(row["reason"])) for row in rows]

    def _now(self) -> float:
        return float(self._clock())


class BudgetGuard:
    def __init__(self, ledger: ApiLedger, *, soft_limit: int, hard_limit: int) -> None:
        if soft_limit < 0 or hard_limit < soft_limit:
            raise ValueError("budget limits must satisfy 0 <= soft <= hard")
        self._ledger = ledger
        self._soft = soft_limit
        self._hard = hard_limit

    def state(self) -> BudgetState:
        spent = self._ledger.budget_calls()
        if spent >= self._hard:
            level = BudgetLevel.HARD
        elif spent >= self._soft:
            level = BudgetLevel.SOFT
        else:
            level = BudgetLevel.OK
        return BudgetState(spent=spent, soft_limit=self._soft, hard_limit=self._hard, level=level)

    def check(self, *, essential: bool, allow_over_soft: bool = False) -> BudgetState:
        """Raise `BudgetRefused` when policy says stop. Returns the state otherwise."""
        state = self.state()
        if state.level is BudgetLevel.HARD:
            raise BudgetRefused(state, essential=essential)
        if state.level is BudgetLevel.SOFT and not essential and not allow_over_soft:
            raise BudgetRefused(state, essential=essential)
        return state

    def reserve(
        self,
        *,
        endpoint: str,
        params_hash: str,
        essential: bool,
        allow_over_soft: bool = False,
    ) -> int:
        return self._ledger.reserve(
            endpoint=endpoint,
            params_hash=params_hash,
            soft_limit=self._soft,
            hard_limit=self._hard,
            essential=essential,
            allow_over_soft=allow_over_soft,
        )
