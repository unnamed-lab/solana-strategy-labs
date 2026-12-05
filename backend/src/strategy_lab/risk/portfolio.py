"""Portfolio-level permission checks, so the allocator only orders and stops.

`docs/research-framework.md` 5.4 makes the split explicit: the allocator decides
which candidate is asked about first and when to stop asking, and every limit it
asks about is answered here. Keeping the arithmetic in this module is what stops
the allocator drifting into a limit of its own.

A permission is a yes or a no, and a no names the constraint that refused it.
Portfolio limits refuse rather than resize: `docs/risk-rulebook.md` 5.3 chooses
rejection for heat so the reason is legible, and the same argument holds for
exposure and cash. A refusal carries `binds_remaining` when the constraint is a
property of the portfolio rather than of the candidate, which is how the
allocator knows to stop the walk instead of trying the next pool.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum

from strategy_lab.risk.config import MarketMode, RiskConfig

__all__ = [
    "PORTFOLIO_WIDE",
    "EntryRequest",
    "Permission",
    "PortfolioConstraint",
    "PortfolioState",
    "permit_entry",
]


class PortfolioConstraint(StrEnum):
    MAX_POSITIONS = "maxPositions"
    HEAT = "portfolioHeat"
    GROSS_EXPOSURE = "grossExposure"
    SYMBOL_NOTIONAL = "symbolNotional"
    CORRELATED_GROUP = "correlatedGroup"
    CASH = "cash"
    MIN_NOTIONAL = "minNotional"


PORTFOLIO_WIDE: frozenset[PortfolioConstraint] = frozenset(
    {
        PortfolioConstraint.MAX_POSITIONS,
        PortfolioConstraint.HEAT,
        PortfolioConstraint.GROSS_EXPOSURE,
        PortfolioConstraint.CASH,
    }
)


@dataclass(frozen=True, slots=True)
class PortfolioState:
    """What the portfolio holds as the allocator walks one bar.

    The dictionaries are replaced, never mutated, so a frozen state can be
    shared without one allocation step seeing another's edits.
    """

    cash_usd: float
    equity_usd: float
    open_positions: int = 0
    open_stop_risk_usd: float = 0.0
    gross_exposure_usd: float = 0.0
    symbol_notional: dict[str, float] = field(default_factory=dict)
    group_risk: dict[str, float] = field(default_factory=dict)

    def take(self, request: EntryRequest) -> PortfolioState:
        """Record an approved entry, so the next candidate sees the room left."""
        symbol_notional = dict(self.symbol_notional)
        symbol_notional[request.symbol] = (
            symbol_notional.get(request.symbol, 0.0) + request.planned_notional_usd
        )
        group_risk = dict(self.group_risk)
        group_risk[request.symbol] = group_risk.get(request.symbol, 0.0) + request.planned_risk_usd
        return replace(
            self,
            cash_usd=self.cash_usd - request.planned_notional_usd,
            open_positions=self.open_positions + 1,
            open_stop_risk_usd=self.open_stop_risk_usd + request.planned_risk_usd,
            gross_exposure_usd=self.gross_exposure_usd + request.planned_notional_usd,
            symbol_notional=symbol_notional,
            group_risk=group_risk,
        )


@dataclass(frozen=True, slots=True)
class EntryRequest:
    """What the strategy asked for on this bar, before the portfolio answers."""

    pool_id: str
    symbol: str
    planned_notional_usd: float
    planned_risk_usd: float


@dataclass(frozen=True, slots=True)
class Permission:
    approved: bool
    approved_notional_usd: float
    approved_risk_usd: float
    constraint: PortfolioConstraint | None
    detail: str

    @property
    def binds_remaining(self) -> bool:
        """Whether the refusal applies to every candidate after this one."""
        return not self.approved and self.constraint in PORTFOLIO_WIDE


def permit_entry(
    request: EntryRequest,
    *,
    state: PortfolioState,
    config: RiskConfig,
) -> Permission:
    """Answer one entry request against the portfolio, or name what stopped it.

    The checks run in a fixed order so two runs cannot disagree about which
    constraint is reported when two of them would bind. The order follows
    `docs/risk-rulebook.md`: a dust plan, then slots, then risk, then notional,
    then cash.
    """
    if request.planned_notional_usd < config.min_notional_usd:
        return _refused(
            PortfolioConstraint.MIN_NOTIONAL,
            f"the plan is {request.planned_notional_usd:.2f} USD, below the "
            f"{config.min_notional_usd:.2f} USD minimum",
        )

    if state.open_positions >= config.max_positions:
        return _refused(
            PortfolioConstraint.MAX_POSITIONS,
            f"{state.open_positions} positions are open and the limit is {config.max_positions}",
        )

    heat_cap = state.equity_usd * config.max_open_stop_risk_pct / 100
    if state.open_stop_risk_usd + request.planned_risk_usd > heat_cap:
        return _refused(
            PortfolioConstraint.HEAT,
            f"open stop risk is {state.open_stop_risk_usd:.2f} USD and the entry adds "
            f"{request.planned_risk_usd:.2f} USD against a {config.max_open_stop_risk_pct:.2f}% "
            "ceiling",
        )

    if config.market_mode is MarketMode.MARGIN:
        # Leverage replaces the spot exposure cap: gross may reach equity times
        # the leverage limit, and the cash balance is not a bound at all.
        gross_cap = state.equity_usd * config.max_leverage
        cap_label = f"{config.max_leverage:g}x leverage limit"
    else:
        gross_cap = state.equity_usd * config.max_gross_exposure_pct / 100
        cap_label = f"{config.max_gross_exposure_pct:.2f}% ceiling"
    if state.gross_exposure_usd + request.planned_notional_usd > gross_cap:
        return _refused(
            PortfolioConstraint.GROSS_EXPOSURE,
            f"gross exposure is {state.gross_exposure_usd:.2f} USD and the entry adds "
            f"{request.planned_notional_usd:.2f} USD against a {cap_label}",
        )

    if config.max_symbol_notional_pct is not None:
        # A share of buying power, which is equity in spot (max_leverage is 1)
        # and equity times the leverage limit in margin, matching the sizing cap.
        symbol_cap = state.equity_usd * config.max_leverage * config.max_symbol_notional_pct / 100
        held = state.symbol_notional.get(request.symbol, 0.0)
        if held + request.planned_notional_usd > symbol_cap:
            return _refused(
                PortfolioConstraint.SYMBOL_NOTIONAL,
                f"{request.symbol} holds {held:.2f} USD and the entry adds "
                f"{request.planned_notional_usd:.2f} USD against a "
                f"{config.max_symbol_notional_pct:.2f}% per-token ceiling",
            )

    if config.max_correlated_group_risk_pct is not None:
        # The correlated group is the base token (DECISIONS 45), so the risk held
        # is the same key the notional check used.
        group_cap = state.equity_usd * config.max_correlated_group_risk_pct / 100
        held_risk = state.group_risk.get(request.symbol, 0.0)
        if held_risk + request.planned_risk_usd > group_cap:
            return _refused(
                PortfolioConstraint.CORRELATED_GROUP,
                f"{request.symbol} holds {held_risk:.2f} USD of stop risk and the entry adds "
                f"{request.planned_risk_usd:.2f} USD against a "
                f"{config.max_correlated_group_risk_pct:.2f}% ceiling",
            )

    if config.market_mode is MarketMode.SPOT and request.planned_notional_usd > state.cash_usd:
        return _refused(
            PortfolioConstraint.CASH,
            f"cash is {state.cash_usd:.2f} USD and the entry needs "
            f"{request.planned_notional_usd:.2f} USD",
        )

    return Permission(
        approved=True,
        approved_notional_usd=request.planned_notional_usd,
        approved_risk_usd=request.planned_risk_usd,
        constraint=None,
        detail="approved at the planned size",
    )


def _refused(constraint: PortfolioConstraint, detail: str) -> Permission:
    return Permission(
        approved=False,
        approved_notional_usd=0.0,
        approved_risk_usd=0.0,
        constraint=constraint,
        detail=detail,
    )
