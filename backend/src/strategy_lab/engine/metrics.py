"""Metrics, computed once from trades and a marked equity curve.

Every definition is written down here because a number whose definition is
ambiguous is a number a judge cannot check. Equity is cash plus open positions
marked on every bar, so drawdown is measured on marked equity rather than on
closed trades only.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from strategy_lab.engine.types import EquityPoint, ExitReason, OpenPosition, Trade

LOW_CONFIDENCE_TRADES = 30
STOP_REASONS = (ExitReason.STOP_LOSS, ExitReason.TRAILING_STOP)


@dataclass(frozen=True, slots=True)
class Drawdown:
    fraction: float
    peak_index: int
    trough_index: int
    bars: int
    peak_equity_usd: float
    trough_equity_usd: float


@dataclass(frozen=True, slots=True)
class Metrics:
    total_return: float
    final_equity_usd: float
    max_drawdown_fraction: float
    max_drawdown_bars: int
    max_drawdown_usd: float
    profit_factor: float | None
    profit_factor_note: str | None
    win_rate: float | None
    average_win_usd: float | None
    average_loss_usd: float | None
    largest_win_usd: float | None
    largest_loss_usd: float | None
    expected_payoff_usd: float | None
    trade_count: int
    winning_trades: int
    losing_trades: int
    time_in_market: float
    fees_usd: float
    slippage_usd: float
    low_confidence: bool
    stop_slippage_bps_mean: float | None
    stop_slippage_bps_worst: float | None
    gap_loss_usd: float
    risk_budget_breach_rate: float | None
    worst_budget_excess_usd: float | None
    turnover: float
    cost_contribution: float | None
    plan_vs_fill_fraction: float | None
    expected_shortfall_usd: float | None
    longest_losing_streak: int
    ambiguous_bars: int
    forced_exit_count: int
    financing_usd: float = 0.0
    liquidation_count: int = 0


def max_drawdown(equity: Sequence[EquityPoint]) -> Drawdown:
    """Peak to trough on marked equity, plus how many bars the fall took."""
    if not equity:
        return Drawdown(0.0, 0, 0, 0, 0.0, 0.0)

    peak = equity[0].equity_usd
    peak_index = 0
    worst = Drawdown(0.0, 0, 0, 0, equity[0].equity_usd, equity[0].equity_usd)

    for index, point in enumerate(equity):
        value = point.equity_usd
        if value > peak:
            peak = value
            peak_index = index
            continue
        if peak <= 0:
            continue
        fraction = (peak - value) / peak
        if fraction > worst.fraction:
            worst = Drawdown(
                fraction=fraction,
                peak_index=peak_index,
                trough_index=index,
                bars=index - peak_index,
                peak_equity_usd=peak,
                trough_equity_usd=value,
            )
    return worst


def compute_metrics(
    trades: Sequence[Trade],
    equity: Sequence[EquityPoint],
    *,
    initial_equity_usd: float,
    bars_in_market: int,
    total_bars: int,
    ambiguous_bars: int = 0,
    open_positions: Sequence[OpenPosition] = (),
) -> Metrics:
    if initial_equity_usd <= 0:
        raise ValueError("initial equity must be positive")

    wins = [trade.pnl_usd for trade in trades if trade.pnl_usd > 0]
    losses = [trade.pnl_usd for trade in trades if trade.pnl_usd < 0]
    trade_count = len(trades)

    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    if gross_loss > 0:
        profit_factor: float | None = gross_profit / gross_loss
        profit_factor_note: str | None = None
    elif gross_profit > 0:
        profit_factor = None
        profit_factor_note = "no losing trades, so the profit factor is undefined"
    else:
        profit_factor = None
        profit_factor_note = "no trades closed with a profit or a loss"

    win_rate = len(wins) / trade_count if trade_count else None
    average_win = gross_profit / len(wins) if wins else None
    average_loss = sum(losses) / len(losses) if losses else None

    if win_rate is not None and average_win is not None and average_loss is not None:
        expected_payoff: float | None = win_rate * average_win - (1 - win_rate) * abs(average_loss)
    else:
        expected_payoff = None

    drawdown = max_drawdown(equity)
    final_equity = equity[-1].equity_usd if equity else initial_equity_usd

    stopped = [trade for trade in trades if trade.exit_reason in STOP_REASONS]
    stop_slippage = [
        (trade.stop_price - trade.exit_price) / trade.stop_price * 10_000 * trade.side.sign
        for trade in stopped
        if trade.stop_price is not None and trade.stop_price > 0
    ]

    budgeted = [
        trade
        for trade in stopped
        if trade.planned_risk_usd is not None and trade.planned_risk_usd > 0
    ]
    excesses = [
        max(0.0, -trade.pnl_usd - trade.planned_risk_usd)
        for trade in budgeted
        if trade.pnl_usd < 0 and trade.planned_risk_usd is not None
    ]
    breaches = sum(1 for excess in excesses if excess > 0)

    sorted_pnls = sorted(trade.pnl_usd for trade in trades)
    if sorted_pnls:
        tail = max(1, math.ceil(len(sorted_pnls) * 0.05))
        expected_shortfall: float | None = sum(sorted_pnls[:tail]) / tail
    else:
        expected_shortfall = None

    longest_streak = 0
    current_streak = 0
    for trade in trades:
        if trade.pnl_usd < 0:
            current_streak += 1
            longest_streak = max(longest_streak, current_streak)
        else:
            current_streak = 0

    traded_notional = sum(trade.entry_notional_usd + trade.exit_notional_usd for trade in trades)
    mean_equity = (
        sum(point.equity_usd for point in equity) / len(equity) if equity else initial_equity_usd
    )
    gross_before_costs = sum(
        trade.pnl_usd + trade.fees_usd + trade.slippage_usd for trade in trades
    )
    total_fees = sum(trade.fees_usd for trade in trades)
    total_slippage = sum(trade.slippage_usd for trade in trades)
    planned_total = sum(
        trade.planned_notional_usd for trade in trades if trade.planned_notional_usd is not None
    )
    filled_total = sum(
        trade.entry_notional_usd for trade in trades if trade.planned_notional_usd is not None
    )
    total_fees += sum(p.entry_fees_usd for p in open_positions)
    total_slippage += sum(p.entry_slippage_usd for p in open_positions)
    for position in open_positions:
        executed = position.entry_price * position.quantity
        traded_notional += executed
        gross_before_costs += (
            position.unrealised_pnl_usd + position.entry_slippage_usd - position.financing_usd
        )
        if position.planned_notional_usd is not None:
            planned_total += position.planned_notional_usd
            filled_total += executed
    plan_vs_fill: float | None = filled_total / planned_total if planned_total > 0 else None

    return Metrics(
        total_return=(final_equity - initial_equity_usd) / initial_equity_usd,
        final_equity_usd=final_equity,
        max_drawdown_fraction=drawdown.fraction,
        max_drawdown_bars=drawdown.bars,
        max_drawdown_usd=drawdown.peak_equity_usd - drawdown.trough_equity_usd,
        profit_factor=profit_factor,
        profit_factor_note=profit_factor_note,
        win_rate=win_rate,
        average_win_usd=average_win,
        average_loss_usd=average_loss,
        largest_win_usd=max(wins) if wins else None,
        largest_loss_usd=min(losses) if losses else None,
        expected_payoff_usd=expected_payoff,
        trade_count=trade_count,
        winning_trades=len(wins),
        losing_trades=len(losses),
        time_in_market=(bars_in_market / total_bars) if total_bars else 0.0,
        fees_usd=total_fees,
        slippage_usd=total_slippage,
        low_confidence=trade_count < LOW_CONFIDENCE_TRADES,
        stop_slippage_bps_mean=(sum(stop_slippage) / len(stop_slippage)) if stop_slippage else None,
        stop_slippage_bps_worst=max(stop_slippage) if stop_slippage else None,
        gap_loss_usd=sum(trade.gap_loss_usd for trade in trades),
        risk_budget_breach_rate=(breaches / len(budgeted)) if budgeted else None,
        worst_budget_excess_usd=max(excesses) if excesses else None,
        turnover=(traded_notional / mean_equity) if mean_equity > 0 else 0.0,
        cost_contribution=(
            (total_fees + total_slippage) / gross_before_costs if gross_before_costs > 0 else None
        ),
        plan_vs_fill_fraction=plan_vs_fill,
        expected_shortfall_usd=expected_shortfall,
        longest_losing_streak=longest_streak,
        ambiguous_bars=ambiguous_bars,
        forced_exit_count=sum(1 for trade in trades if trade.exit_reason is ExitReason.POOL_ENDED),
        financing_usd=sum(trade.financing_usd for trade in trades)
        + sum(p.financing_usd for p in open_positions),
        liquidation_count=sum(1 for trade in trades if trade.exit_reason is ExitReason.LIQUIDATION),
    )
