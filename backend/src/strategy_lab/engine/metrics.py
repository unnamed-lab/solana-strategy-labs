"""Metrics, computed once from trades and a marked equity curve.

Every definition is written down here because a number whose definition is
ambiguous is a number a judge cannot check. Equity is cash plus open positions
marked on every bar, so drawdown is measured on marked equity rather than on
closed trades only.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from strategy_lab.engine.types import EquityPoint, Trade

LOW_CONFIDENCE_TRADES = 30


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
        fees_usd=sum(trade.fees_usd for trade in trades),
        slippage_usd=sum(trade.slippage_usd for trade in trades),
        low_confidence=trade_count < LOW_CONFIDENCE_TRADES,
    )
