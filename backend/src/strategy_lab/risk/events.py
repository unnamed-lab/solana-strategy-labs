"""The halt state and the risk event log for one run.

The rulebook requires every decision that changes an outcome to be visible as a
rule, an observed value, a limit and an action. A halt that silently suppressed
an entry would be indistinguishable from a strategy that never signalled, which
is exactly what this log exists to prevent, and it is why the events are stored
rows rather than log lines.

Three windows, three controls, in the rulebook's order:

- the daily loss limit, anchored at the first bar at or after 00:00 UTC;
- the weekly loss limit, anchored the same way at the first bar of a UTC week;
- the drawdown ladder, measured from the run's high water mark. At the zero band
  the account is `DRAWDOWN_HALTED` and entries stay blocked for the rest of the
  run, because the rulebook requires an explicit rearm and a backtest has no one
  to ask.

A halt blocks new entries and nothing else. Stops and exits are managed normally,
and no position is force-closed: the rulebook's halt policy keeps
`flatten_on_halt` off, so a drawdown halt does not stop the curve falling. That is
stated on screen rather than hidden, and it is the reason the ladder exists.

Time is the bar's own timestamp throughout, never the wall clock, so a replay
produces the same states and the same log.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from strategy_lab.risk.config import DrawdownBand, RiskConfig, RiskState

__all__ = ["RiskEvent", "RiskMonitor", "RiskRule", "Severity"]

SECONDS_PER_DAY = 86_400
# Day zero of the Unix epoch was a Thursday, three days after a Monday.
_DAYS_AFTER_MONDAY = 3


class Severity(StrEnum):
    """How much the event changed. The web contract's four values."""

    INFO = "info"
    WARNING = "warning"
    HALT = "halt"
    LIQUIDATION = "liquidation"


class RiskRule(StrEnum):
    """The limit that fired. One name per control, so a test can pin one."""

    DAILY_LOSS = "dailyLoss"
    WEEKLY_LOSS = "weeklyLoss"
    DRAWDOWN_LADDER = "drawdownLadder"
    DRAWDOWN_HALT = "drawdownHalt"
    MAINTENANCE_MARGIN = "maintenanceMargin"
    KILL_SWITCH = "killSwitch"


@dataclass(frozen=True, slots=True)
class RiskEvent:
    """One decision that changed an outcome, with the number that caused it."""

    seq: int
    ts: int
    rule: str
    severity: str
    observed: float | None
    limit: float | None
    action: str
    detail: str = ""
    pool_id: str | None = None
    state_after: str | None = None

    def document(self, *, run_id: str | None) -> dict[str, object]:
        """The shape the API and the store use. `session_id` is for M6."""
        return {
            "seq": self.seq,
            "ts": self.ts,
            "run_id": run_id,
            "session_id": None,
            "pool_id": self.pool_id,
            "rule": self.rule,
            "severity": self.severity,
            "observed": self.observed,
            "limit": self.limit,
            "action": self.action,
            "detail": self.detail,
            "state_after": self.state_after,
        }


class RiskMonitor:
    """The account's halt state, evaluated at each completed bar's close."""

    def __init__(self, config: RiskConfig, *, initial_equity_usd: float) -> None:
        if initial_equity_usd <= 0:
            raise ValueError("a risk monitor needs a positive opening equity")
        self._config = config
        self._state = RiskState.ACTIVE
        self._day_key: int | None = None
        self._week_key: int | None = None
        self._day_open = initial_equity_usd
        self._week_open = initial_equity_usd
        self._multiplier: float | None = None
        self._events: list[RiskEvent] = []

    @property
    def state(self) -> RiskState:
        return self._state

    @property
    def events(self) -> tuple[RiskEvent, ...]:
        return tuple(self._events)

    def can_enter(self) -> bool:
        """Only `ACTIVE` may open a position. Stops are never blocked."""
        return self._state is RiskState.ACTIVE

    def observe(
        self,
        *,
        ts: int,
        equity_usd: float,
        high_water_usd: float,
        pool_id: str | None = None,
    ) -> RiskState:
        """Anchor the windows, then apply each control in the rulebook's order."""
        if self._state is RiskState.KILLED:
            # The kill switch is terminal for the session: nothing re-arms it and
            # no later bar may overwrite it with a softer state.
            return self._state
        self._roll(ts=ts, equity_usd=equity_usd)

        if self._state not in {RiskState.WEEK_HALTED, RiskState.DRAWDOWN_HALTED}:
            self._daily(ts=ts, equity_usd=equity_usd, pool_id=pool_id)
        if self._state is not RiskState.DRAWDOWN_HALTED:
            self._weekly(ts=ts, equity_usd=equity_usd, pool_id=pool_id)
        self._ladder(ts=ts, equity_usd=equity_usd, high_water_usd=high_water_usd, pool_id=pool_id)
        return self._state

    def kill(self, *, ts: int, pool_id: str | None = None) -> None:
        """The emergency stop fired. Terminal, and it logs why the position left."""
        if self._state is RiskState.KILLED:
            return
        self._state = RiskState.KILLED
        self._emit(
            ts=ts,
            rule=RiskRule.KILL_SWITCH,
            severity=Severity.HALT,
            observed=None,
            limit=None,
            action="flattenedPositions",
            detail=(
                "the session was killed by the operator; every open position closed at "
                "the first open after the stop and no entry is taken again"
            ),
            pool_id=pool_id,
            state_after=self._state,
        )

    def liquidation(
        self,
        *,
        ts: int,
        pool_id: str | None,
        equity_usd: float,
        maintenance_usd: float,
        gross_usd: float,
    ) -> None:
        """A maintenance breach is the strongest evidence the log can carry."""
        self._emit(
            ts=ts,
            rule=RiskRule.MAINTENANCE_MARGIN,
            severity=Severity.LIQUIDATION,
            observed=equity_usd,
            limit=maintenance_usd,
            action="closedPositions",
            detail=(
                f"equity {equity_usd:.2f} USD fell below maintenance "
                f"{maintenance_usd:.2f} USD on gross {gross_usd:.2f} USD"
            ),
            pool_id=pool_id,
            state_after=self._state,
        )

    def _roll(self, *, ts: int, equity_usd: float) -> None:
        """Move the day and week anchors, and clear the halts that expire."""
        day = ts // SECONDS_PER_DAY
        week = (day + _DAYS_AFTER_MONDAY) // 7
        if self._day_key is None:
            self._day_key, self._week_key = day, week
            return
        if week != self._week_key:
            self._week_key = week
            self._week_open = equity_usd
            if self._state is RiskState.WEEK_HALTED:
                self._resume(ts=ts, rule=RiskRule.WEEKLY_LOSS, why="a new UTC week opened")
        if day != self._day_key:
            self._day_key = day
            self._day_open = equity_usd
            if self._state is RiskState.DAY_HALTED:
                self._resume(ts=ts, rule=RiskRule.DAILY_LOSS, why="a new UTC day opened")

    def _resume(self, *, ts: int, rule: RiskRule, why: str) -> None:
        self._state = RiskState.ACTIVE
        self._emit(
            ts=ts,
            rule=rule,
            severity=Severity.INFO,
            observed=None,
            limit=None,
            action="resumedEntries",
            detail=why,
            state_after=self._state,
        )

    def _daily(self, *, ts: int, equity_usd: float, pool_id: str | None) -> None:
        limit = self._config.daily_loss_limit_pct
        loss = self._loss_pct(self._day_open, equity_usd)
        if loss < limit:
            return
        self._state = RiskState.DAY_HALTED
        self._emit(
            ts=ts,
            rule=RiskRule.DAILY_LOSS,
            severity=Severity.HALT,
            observed=loss,
            limit=limit,
            action="haltedEntries",
            detail=(
                f"the account is {loss:.2f}% below its 00:00 UTC equity; "
                "entries resume at the next UTC day, stops still run"
            ),
            pool_id=pool_id,
            state_after=self._state,
        )

    def _weekly(self, *, ts: int, equity_usd: float, pool_id: str | None) -> None:
        limit = self._config.weekly_loss_limit_pct
        loss = self._loss_pct(self._week_open, equity_usd)
        if loss < limit:
            return
        self._state = RiskState.WEEK_HALTED
        self._emit(
            ts=ts,
            rule=RiskRule.WEEKLY_LOSS,
            severity=Severity.HALT,
            observed=loss,
            limit=limit,
            action="haltedEntries",
            detail=(
                f"the account is {loss:.2f}% below its Monday 00:00 UTC equity; "
                "entries resume at the next UTC week"
            ),
            pool_id=pool_id,
            state_after=self._state,
        )

    def _ladder(
        self,
        *,
        ts: int,
        equity_usd: float,
        high_water_usd: float,
        pool_id: str | None,
    ) -> None:
        """Report each step down the ladder, and halt at `max_drawdown_pct`.

        The ladder scales the budget; `max_drawdown_pct` is the threshold at which
        entries stop. In the shipped profile they coincide at 10%, and a profile
        that separates them halts on the configured number, so the limit a screen
        prints is the limit that fired.
        """
        drawdown = self._loss_pct(high_water_usd, equity_usd)
        multiplier = self._config.multiplier_for(drawdown)
        previous = self._multiplier
        self._multiplier = multiplier
        if previous is not None and multiplier < previous:
            band = self._band_for(drawdown)
            self._emit(
                ts=ts,
                rule=RiskRule.DRAWDOWN_LADDER,
                severity=Severity.WARNING,
                observed=drawdown,
                limit=band.min_pct if band is not None else None,
                action="reducedBudget",
                detail=(
                    f"the ladder cut the risk budget to {multiplier:g} times at "
                    f"{drawdown:.2f}% from the high water mark"
                ),
                pool_id=pool_id,
                state_after=self._state,
            )
        limit = self._config.max_drawdown_pct
        if drawdown < limit or self._state is RiskState.DRAWDOWN_HALTED:
            return
        self._state = RiskState.DRAWDOWN_HALTED
        self._emit(
            ts=ts,
            rule=RiskRule.DRAWDOWN_HALT,
            severity=Severity.HALT,
            observed=drawdown,
            limit=limit,
            action="haltedEntries",
            detail=(
                f"{drawdown:.2f}% from the high water mark; entries stay blocked for "
                "the rest of the run, open positions are not force-closed"
            ),
            pool_id=pool_id,
            state_after=self._state,
        )

    def _band_for(self, drawdown: float) -> DrawdownBand | None:
        for band in self._config.drawdown_ladder:
            if drawdown >= band.min_pct and (band.max_pct is None or drawdown < band.max_pct):
                return band
        return None

    @staticmethod
    def _loss_pct(anchor: float, equity_usd: float) -> float:
        if anchor <= 0:
            return 0.0
        return (anchor - equity_usd) / anchor * 100.0

    def _emit(
        self,
        *,
        ts: int,
        rule: RiskRule,
        severity: Severity,
        observed: float | None,
        limit: float | None,
        action: str,
        detail: str,
        pool_id: str | None = None,
        state_after: RiskState | None = None,
    ) -> None:
        self._events.append(
            RiskEvent(
                seq=len(self._events),
                ts=ts,
                rule=rule.value,
                severity=severity.value,
                observed=observed,
                limit=limit,
                action=action,
                detail=detail,
                pool_id=pool_id,
                state_after=None if state_after is None else state_after.value,
            )
        )
