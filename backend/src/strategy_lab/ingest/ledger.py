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
        spent = self._ledger.total_calls()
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
