"""Turning a strategy's sizing intent into a quantity, or a refusal.

`docs/risk-rulebook.md` section 0.3: the strategy proposes, risk decides. The DSL
carries intent only (`riskPct`, `pctEquity`, `fixedUsd`); this module is the single
place that converts intent into a quantity, and the build's boundary check stops
any other module from doing the arithmetic.

Order of operations is the rulebook's (section 4.3) and is tested, because
reordering silently changes sizes:

1. risk budget, scaled by the drawdown ladder;
2. unit risk, solved in two passes because costs depend on size;
3. quantity = budget / unit risk;
4. round down to the token increment;
5. cap by available cash;
6. cap by the per-symbol notional limit;
7. reject below the minimum notional. Never round up.

Capacity is not a sizing cap. The engine clamps the approved notional to what the
bar could absorb and records the fraction it filled, so the plan stays the plan
and the haircut is execution reality (`docs/research-framework.md` 4.3). Sizing
does price its two passes through the same capacity, because an order larger than
the bar would otherwise be costed at a slippage it can never pay.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from strategy_lab.engine.costs import CostModel, SlippageModel
from strategy_lab.engine.types import PositionSide
from strategy_lab.risk.config import MarketMode, RiskConfig
from strategy_lab.strategy.schema import (
    FixedUsdSizing,
    PercentEquitySizing,
    RiskPercentSizing,
    Sizing,
)

__all__ = [
    "SizingDecision",
    "SizingRejection",
    "affordable_quantity",
    "round_down_to_increment",
    "size_entry",
]

# A cap applied as an exact equality against the cost model's ceiling can tip over
# it through floating point, so caps are multiplied by this factor.
_CAP_HEADROOM = 1 - 1e-9


class SizingRejection(StrEnum):
    """Why an entry was refused. The code is stored and shown, not paraphrased."""

    UNDEFINED_RISK = "undefinedRisk"
    ZERO_DISTANCE = "zeroStopDistance"
    ZERO_BUDGET = "zeroRiskBudget"
    NO_CASH = "noCash"
    BANKRUPT = "bankrupt"
    NO_VOLUME = "noBarVolume"
    BELOW_MIN_NOTIONAL = "belowMinNotional"
    PARTICIPATION = "participationCap"
    CONFLICTING_SIGNAL = "conflictingSignal"


@dataclass(frozen=True, slots=True)
class SizingDecision:
    """One pre-trade decision. Every field is recorded, approved or not."""

    approved: bool
    quantity: float = 0.0
    notional_usd: float = 0.0
    entry_fill: float = 0.0
    stop_price: float | None = None
    unit_risk_usd: float | None = None
    planned_risk_usd: float | None = None
    passes: int = 0
    symbol_capped: bool = False
    cash_capped: bool = False
    leverage_capped: bool = False
    reason: SizingRejection | None = None
    detail: str = ""


def _rejected(reason: SizingRejection, detail: str) -> SizingDecision:
    return SizingDecision(approved=False, reason=reason, detail=detail)


def round_down_to_increment(quantity: float, increment: float) -> float:
    if quantity <= 0:
        return 0.0
    steps = quantity / increment
    if not math.isfinite(steps):
        raise ValueError("quantity outside increment range")
    # At most one representational step of tolerance, never a relative
    # tolerance that grows to several whole tokens on a large position.
    rounded = math.floor(math.nextafter(steps, math.inf)) * increment
    return min(rounded, quantity)


def affordable_quantity(
    quantity: float,
    *,
    cash_usd: float,
    fill_price: float,
    costs: CostModel,
    config: RiskConfig,
) -> float:
    """Trim an approved quantity to what the cash balance can pay for at this fill.

    Sizing runs before the engine costs the real order, and the real fill can be a
    shade worse than the price sizing assumed, so the cash cap is applied again
    here rather than in the engine. The arithmetic stays in this module because
    `docs/risk-rulebook.md` section 0.3 makes sizing the only place it lives.
    """
    if config.market_mode is MarketMode.MARGIN:
        # A margin entry is bounded by leverage and the portfolio gross cap, not
        # by the cash balance: borrowing quote is the point of the mode.
        return round_down_to_increment(quantity, config.quantity_increment)
    if quantity <= 0 or cash_usd <= 0 or fill_price <= 0:
        return 0.0
    fee_rate = costs.fee_bps / 10_000
    max_quantity = max(0.0, cash_usd - costs.network_fee_usd) / (fill_price * (1 + fee_rate))
    return round_down_to_increment(min(quantity, max_quantity), config.quantity_increment)


def _capped_notional(notional_usd: float, volume_usd: float, costs: CostModel) -> float:
    """The notional the two costing passes may assume.

    This is the same capacity the engine clamps against, minus a hair, so sizing
    never costs an order at a slippage the bar could not have produced.
    """
    cap = costs.entry_capacity_usd(volume_usd) * _CAP_HEADROOM
    return min(notional_usd, cap)


def _stop_price(entry_fill: float, distance: float, side: PositionSide) -> float:
    """A long stops below the entry, a short above it."""
    if side is PositionSide.LONG:
        return entry_fill - distance
    return entry_fill + distance


def _unit_risk(
    entry_fill: float,
    stop_price: float,
    quantity: float,
    volume_usd: float,
    costs: CostModel,
    side: PositionSide = PositionSide.LONG,
) -> float:
    """Stop distance plus the fees paid per token on both legs.

    Slippage is already inside both fill prices, so it is not added again. A long
    exits with a sale and a short exits with a cover, so the adverse fill differs.
    """
    # Estimate costs on the executable slice. Keep the original requested size
    # for allocation and fill-fraction reporting. A future stop is not guaranteed.
    # A short's adverse cover is larger than its entry. Price only the slice
    # supported on both legs; actual exits still require the entire position.
    larger_price = max(entry_fill, stop_price)
    estimate = _capped_notional(quantity * larger_price, volume_usd, costs)
    quantity = min(quantity, estimate / larger_price)
    if side is PositionSide.LONG:
        stop_fill = costs.sell_price(stop_price, quantity * stop_price, volume_usd)
        distance = entry_fill - stop_fill
    else:
        stop_fill = costs.cover_price(stop_price, quantity * stop_price, volume_usd)
        distance = stop_fill - entry_fill
    entry_fees = costs.fee_usd(quantity * entry_fill) / quantity
    exit_fees = costs.fee_usd(quantity * stop_fill) / quantity
    return distance + entry_fees + exit_fees


def size_entry(
    intent: Sizing,
    *,
    equity_usd: float,
    cash_usd: float,
    open_price: float,
    bar_volume_usd: float,
    stop_distance: Callable[[float], float | None],
    costs: CostModel,
    config: RiskConfig,
    drawdown_pct: float = 0.0,
    side: PositionSide = PositionSide.LONG,
) -> SizingDecision:
    """Size a proposed entry, or say why it cannot be sized.

    `stop_distance` receives a candidate fill price and returns the price distance
    to the stop, or None when the stop is not defined yet (for example an ATR that
    is still warming up). A percent stop scales with the fill; an ATR stop does not.

    A long buys and a short sells, so the entry fill, the stop side and the unit
    risk all flip. Spot refuses a short before it reaches here.
    """
    if equity_usd <= 0:
        raise ValueError("equity must be positive to size an entry")
    if open_price <= 0:
        raise ValueError("open price must be positive to size an entry")
    if bar_volume_usd <= 0 and costs.slippage_model is not SlippageModel.REFERENCE_PRICE:
        return _rejected(
            SizingRejection.NO_VOLUME,
            "no usable volume in the prior completed interval",
        )
    margin = config.market_mode is MarketMode.MARGIN
    if cash_usd <= 0 and not margin:
        return _rejected(SizingRejection.NO_CASH, "there is no cash left to fund an entry")

    def fill_at(notional_usd: float) -> float:
        if side is PositionSide.LONG:
            return costs.buy_price(open_price, notional_usd, bar_volume_usd)
        return costs.sell_price(open_price, notional_usd, bar_volume_usd)

    multiplier = config.multiplier_for(drawdown_pct)
    stop_price: float | None
    unit_risk: float | None
    planned_risk: float | None

    if isinstance(intent, RiskPercentSizing):
        budget = equity_usd * intent.pct / 100 * multiplier
        if budget <= 0:
            return _rejected(
                SizingRejection.ZERO_BUDGET,
                "the drawdown ladder has cut the risk budget to zero",
            )

        distance = stop_distance(open_price)
        if distance is None:
            return _rejected(
                SizingRejection.UNDEFINED_RISK,
                "the stop level is not defined on this bar, so the trade has no measurable risk",
            )
        if distance <= 0:
            return _rejected(
                SizingRejection.ZERO_DISTANCE, "the stop sits at or above the entry price"
            )

        # Pass one: approximate the order, cost it, then re-solve once.
        approx_notional = _capped_notional(budget / distance * open_price, bar_volume_usd, costs)
        first_fill = fill_at(approx_notional)
        first_quantity = approx_notional / first_fill
        first_distance = stop_distance(first_fill)
        if first_distance is None or first_distance <= 0:
            return _rejected(
                SizingRejection.ZERO_DISTANCE, "the stop sits at or above the entry price"
            )
        first_stop = _stop_price(first_fill, first_distance, side)
        first_risk = _unit_risk(first_fill, first_stop, first_quantity, bar_volume_usd, costs, side)
        if first_risk <= 0:
            return _rejected(
                SizingRejection.ZERO_DISTANCE, "costs and stop distance leave no unit risk"
            )
        quantity = budget / first_risk

        # Pass two: re-cost at the size the first pass implies, then stop.
        second_notional = _capped_notional(quantity * first_fill, bar_volume_usd, costs)
        entry_fill = fill_at(second_notional)
        distance = stop_distance(entry_fill)
        if distance is None or distance <= 0:
            return _rejected(
                SizingRejection.ZERO_DISTANCE, "the stop sits at or above the entry price"
            )
        stop_price = _stop_price(entry_fill, distance, side)
        unit_risk = _unit_risk(entry_fill, stop_price, quantity, bar_volume_usd, costs, side)
        if unit_risk <= 0:
            return _rejected(
                SizingRejection.ZERO_DISTANCE, "costs and stop distance leave no unit risk"
            )
        quantity = budget / unit_risk
        planned_risk = budget
        passes = 2
    else:
        if isinstance(intent, FixedUsdSizing):
            target = intent.usd
        else:
            assert isinstance(intent, PercentEquitySizing)  # the only member left
            target = equity_usd * intent.pct / 100 * multiplier
        if target <= 0:
            return _rejected(
                SizingRejection.ZERO_BUDGET,
                "the drawdown ladder has cut the entry size to zero",
            )
        entry_fill = fill_at(_capped_notional(target, bar_volume_usd, costs))
        quantity = target / entry_fill
        distance = stop_distance(entry_fill)
        stop_price = (
            _stop_price(entry_fill, distance, side)
            if distance is not None and distance > 0
            else None
        )
        unit_risk = planned_risk = None
        passes = 1

    # Order of caps is the contract (section 4.3, steps 5 and 6).
    quantity = round_down_to_increment(quantity, config.quantity_increment)
    cash_capped = symbol_capped = leverage_capped = False
    if quantity <= 0:
        return _rejected(SizingRejection.BELOW_MIN_NOTIONAL, "the size rounds down to nothing")

    if margin:
        # One position may not exceed equity times the leverage limit. The
        # portfolio gross cap is checked separately, across all positions.
        max_by_leverage = equity_usd * config.max_leverage / entry_fill
        if quantity > max_by_leverage:
            quantity = max_by_leverage
            leverage_capped = True
    else:
        fee_rate = costs.fee_bps / 10_000
        max_by_cash = max(0.0, cash_usd - costs.network_fee_usd) / (entry_fill * (1 + fee_rate))
        if quantity > max_by_cash:
            quantity = max_by_cash
            cash_capped = True

    if config.max_symbol_notional_pct is not None:
        # The symbol cap is a share of buying power. In spot buying power is
        # equity, because max_leverage is 1; in margin it is equity times the
        # leverage limit, so one pool can use its share of the borrowed budget.
        max_by_symbol = equity_usd * config.max_leverage * config.max_symbol_notional_pct / 100
        if quantity * entry_fill > max_by_symbol:
            quantity = max_by_symbol / entry_fill
            symbol_capped = True

    quantity = round_down_to_increment(quantity, config.quantity_increment)
    notional = quantity * entry_fill
    if quantity <= 0 or notional < config.min_notional_usd:
        return _rejected(
            SizingRejection.BELOW_MIN_NOTIONAL,
            f"the capped size is {notional:.4f} USD, below the {config.min_notional_usd:.2f} "
            "USD minimum",
        )

    if stop_price is not None:
        if unit_risk is None:
            unit_risk = _unit_risk(entry_fill, stop_price, quantity, bar_volume_usd, costs, side)
        planned_risk = unit_risk * quantity

    return SizingDecision(
        approved=True,
        quantity=quantity,
        notional_usd=notional,
        entry_fill=entry_fill,
        stop_price=stop_price,
        unit_risk_usd=unit_risk,
        planned_risk_usd=planned_risk,
        passes=passes,
        symbol_capped=symbol_capped,
        cash_capped=cash_capped,
        leverage_capped=leverage_capped,
        detail="approved",
    )
