"""One JSON shape for a finished run, shared by the CLI, the store and the API.

The store keeps this payload verbatim so `reproduce` can name the first
divergence without re-running anything, and so the dashboard can render a run
exactly as it was computed.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Mapping
from dataclasses import asdict
from typing import Any

from strategy_lab.engine.loop import BacktestResult

__all__ = [
    "EQUITY_COLUMNS",
    "TRADE_COLUMNS",
    "equity_csv",
    "equity_csv_from_payload",
    "result_payload",
    "summary_line",
    "trades_csv",
    "trades_csv_from_payload",
]

TRADE_COLUMNS = (
    "pool_id",
    "side",
    "entry_ts",
    "exit_ts",
    "entry_price",
    "exit_price",
    "quantity",
    "entry_notional_usd",
    "exit_notional_usd",
    "fees_usd",
    "slippage_usd",
    "financing_usd",
    "pnl_usd",
    "exit_reason",
    "bars_held",
)

EQUITY_COLUMNS = ("ts", "cash_usd", "position_usd", "equity_usd")


def result_payload(result: BacktestResult) -> dict[str, Any]:
    """A run result as plain JSON types, in a stable key order."""
    return {
        "pool_id": result.pool_id,
        "strategy_hash": result.strategy_hash,
        "risk_hash": result.risk_hash,
        "engine_version": result.engine_version,
        "base_timeframe": result.base_timeframe.value,
        "initial_equity_usd": result.initial_equity_usd,
        "net_pnl_usd": result.metrics.final_equity_usd - result.initial_equity_usd,
        "realised_pnl_usd": sum(t.pnl_usd for t in result.trades),
        "open_positions": [asdict(p) for p in result.open_positions],
        "terminal": [asdict(state) for state in result.terminal],
        "result_hash": result.result_hash(),
        "bars": result.bars,
        "bars_in_market": result.bars_in_market,
        "warmup_bars": result.warmup_bars,
        "ambiguous_bars": result.ambiguous_bars,
        "start_ts": result.start_ts,
        "end_ts": result.end_ts,
        "metrics": asdict(result.metrics),
        "trades": [asdict(trade) for trade in result.trades],
        "equity": [asdict(point) for point in result.equity],
        "decisions": [asdict(decision) for decision in result.decisions],
        "intents": [asdict(intent) for intent in result.intents],
    }


def trades_csv_from_payload(payload: Mapping[str, Any]) -> str:
    """The stored payload, so an export cannot disagree with the run it exports."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(TRADE_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for trade in payload.get("trades", []):
        writer.writerow({column: trade.get(column, "") for column in TRADE_COLUMNS})
    return buffer.getvalue()


def equity_csv_from_payload(payload: Mapping[str, Any]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(EQUITY_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for point in payload.get("equity", []):
        writer.writerow({column: point.get(column, "") for column in EQUITY_COLUMNS})
    return buffer.getvalue()


def trades_csv(result: BacktestResult) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(TRADE_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for trade in result.trades:
        row = asdict(trade)
        writer.writerow({column: row[column] for column in TRADE_COLUMNS})
    return buffer.getvalue()


def equity_csv(result: BacktestResult) -> str:
    """The marked curve, one row per bar, so a chart can be checked in a spreadsheet."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(EQUITY_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for point in result.equity:
        row = asdict(point)
        writer.writerow({column: row[column] for column in EQUITY_COLUMNS})
    return buffer.getvalue()


def summary_line(payload: dict[str, Any]) -> str:
    """The two numbers a trader reads first, plus the honesty flags."""
    metrics = payload["metrics"]
    total_return = float(metrics["total_return"]) * 100.0
    drawdown = float(metrics["max_drawdown_fraction"]) * 100.0
    parts = [
        f"{int(metrics['trade_count'])} trades",
        f"return {total_return:+.2f}%",
        f"max drawdown {drawdown:.2f}%",
        f"fees {float(metrics['fees_usd']):.2f} USD",
        f"slippage {float(metrics['slippage_usd']):.2f} USD",
    ]
    if metrics["low_confidence"]:
        parts.append("low confidence, under 30 trades")
    if metrics["profit_factor"] is None:
        parts.append("profit factor withheld, no losing trades")
    return ", ".join(parts)
