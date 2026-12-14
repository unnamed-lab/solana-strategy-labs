"""Time-based segments over one continuous run.

An out-of-sample number means nothing unless it is shown beside the training
number it was selected against, so a run is split once, by bar count, and every
number is reported per segment. The run itself is never re-started at a
boundary: a position opened in training is still open in validation, and hiding
that would flatter the holdout.

A trade belongs to the segment its exit falls in, because that is when its PnL
was realised. `entry_signals` counts the entries the strategy evaluated inside
a segment, and `holdout_evaluations` is that count for the holdout alone. It is
not the framework's `oos_evaluations` peek counter: that one counts how many
times the strategy was changed after seeing a holdout result, which needs run
history, and reusing the name for a per-run number would let a single run claim
it never peeked.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

from strategy_lab.engine.loop import BacktestResult
from strategy_lab.engine.metrics import LOW_CONFIDENCE_TRADES, max_drawdown
from strategy_lab.engine.types import EquityPoint, ExitReason, Trade

__all__ = ["SPLIT_REPORT_VERSION", "SegmentReport", "SplitConfig", "split_report"]

SPLIT_REPORT_VERSION = 3
_SEGMENT_NAMES = ("train", "validation", "outOfSample")


@dataclass(frozen=True, slots=True)
class SplitConfig:
    """The 60/20/20 default, and the only split the holdout mode needs."""

    train_pct: float = 60.0
    validation_pct: float = 20.0
    out_of_sample_pct: float = 20.0

    def __post_init__(self) -> None:
        values = (self.train_pct, self.validation_pct, self.out_of_sample_pct)
        for name, value in zip(("train", "validation", "out of sample"), values, strict=True):
            if not 5.0 < value < 100.0:
                raise ValueError(f"the {name} share must be above 5% and below 100%")
        total = sum(values)
        if abs(total - 100.0) > 1e-9:
            raise ValueError(f"split percentages sum to {total:g}, not 100")

    def document(self) -> dict[str, float]:
        return {
            "trainPct": self.train_pct,
            "validationPct": self.validation_pct,
            "outOfSamplePct": self.out_of_sample_pct,
        }

    @classmethod
    def from_document(cls, document: dict[str, Any]) -> SplitConfig:
        """Read back what `document()` wrote, so a replay splits the same way."""
        return cls(
            train_pct=float(document.get("trainPct", 60.0)),
            validation_pct=float(document.get("validationPct", 20.0)),
            out_of_sample_pct=float(document.get("outOfSamplePct", 20.0)),
        )

    def cuts(self, count: int) -> tuple[tuple[int, int], ...]:
        """Inclusive index ranges for the three segments, each at least one bar.

        The proportional cut is clamped so the three ranges always exist. A
        short run with a skewed split would otherwise produce an empty
        validation segment, and an empty segment reports a divide by zero
        instead of the honest "this run is too short for a split".
        """
        if count < 3:
            raise ValueError("a split needs at least three bars")
        train_end = min(max(math.floor(count * self.train_pct / 100.0), 1), count - 2)
        validation_end = min(
            max(
                math.floor(count * (self.train_pct + self.validation_pct) / 100.0),
                train_end + 1,
            ),
            count - 1,
        )
        return (
            (0, train_end - 1),
            (train_end, validation_end - 1),
            (validation_end, count - 1),
        )


@dataclass(frozen=True, slots=True)
class SegmentReport:
    name: str
    first_index: int
    last_index: int
    start_ts: int
    end_ts: int
    bars: int
    initial_equity_usd: float
    final_equity_usd: float
    total_return: float
    max_drawdown_fraction: float
    trade_count: int
    win_rate: float | None
    profit_factor: float | None
    fees_usd: float
    slippage_usd: float
    financing_usd: float
    liquidation_count: int
    entry_signals: int
    low_confidence: bool

    def document(self) -> dict[str, Any]:
        return asdict(self)


def _profit_factor(trades: list[Trade]) -> float | None:
    wins = sum(trade.pnl_usd for trade in trades if trade.pnl_usd > 0)
    losses = abs(sum(trade.pnl_usd for trade in trades if trade.pnl_usd < 0))
    if losses > 0:
        return wins / losses
    return None


def _segment(
    name: str,
    *,
    first_index: int,
    last_index: int,
    equity: tuple[EquityPoint, ...],
    trades: list[Trade],
    initial_equity_usd: float,
    entry_signals: int,
    include_opening: bool = True,
) -> SegmentReport:
    points = equity[first_index : last_index + 1]
    start_equity = equity[first_index - 1].equity_usd if first_index > 0 else initial_equity_usd
    if include_opening:
        opening = EquityPoint(
            ts=points[0].ts, cash_usd=start_equity, position_usd=0.0, equity_usd=start_equity
        )
        drawdown_points: tuple[EquityPoint, ...] = (opening, *points)
    else:
        drawdown_points = points
    final_equity = points[-1].equity_usd
    wins = [trade for trade in trades if trade.pnl_usd > 0]
    return SegmentReport(
        name=name,
        first_index=first_index,
        last_index=last_index,
        start_ts=points[0].ts,
        end_ts=points[-1].ts,
        bars=len(points),
        initial_equity_usd=start_equity,
        final_equity_usd=final_equity,
        total_return=(final_equity - start_equity) / start_equity if start_equity > 0 else 0.0,
        max_drawdown_fraction=max_drawdown(drawdown_points).fraction,
        trade_count=len(trades),
        win_rate=len(wins) / len(trades) if trades else None,
        profit_factor=_profit_factor(trades),
        fees_usd=sum(trade.fees_usd for trade in trades),
        slippage_usd=sum(trade.slippage_usd for trade in trades),
        financing_usd=sum(trade.financing_usd for trade in trades),
        liquidation_count=sum(1 for trade in trades if trade.exit_reason is ExitReason.LIQUIDATION),
        entry_signals=entry_signals,
        low_confidence=len(trades) < LOW_CONFIDENCE_TRADES,
    )


def split_report(
    result: BacktestResult,
    config: SplitConfig | None = None,
    *,
    version: int = SPLIT_REPORT_VERSION,
) -> dict[str, Any]:
    """Every segment, plus the holdout entry count, as a JSON document.

    Version 3 measures each segment's drawdown from its opening equity (the
    previous close, or the initial equity for train). Version 2 starts at the
    segment's first close, and is kept so stored version 2 reports reproduce.
    """
    if version not in (1, 2, SPLIT_REPORT_VERSION):
        raise ValueError(f"Unsupported split report version {version}")
    include_opening = version >= 3
    split = config or SplitConfig()
    cuts = split.cuts(len(result.equity))
    segments = []
    holdout = 0
    for name, (first_index, last_index) in zip(_SEGMENT_NAMES, cuts, strict=True):
        start_ts = result.equity[first_index].ts
        end_ts = result.equity[last_index].ts
        # Pool-local indices cannot identify positions in the merged portfolio timeline.
        segment_trades = [trade for trade in result.trades if start_ts <= trade.exit_ts <= end_ts]
        signals = sum(1 for decision in result.decisions if start_ts <= decision.ts <= end_ts)
        if name == "outOfSample":
            holdout = signals
        segments.append(
            _segment(
                name,
                first_index=first_index,
                last_index=last_index,
                equity=result.equity,
                trades=segment_trades,
                initial_equity_usd=result.initial_equity_usd,
                entry_signals=signals,
                include_opening=include_opening,
            ).document()
        )
    # Closed round trips are attributed at exit. Unclosed legs are attributed
    # at the window mark, with no synthetic trade or hypothetical exit fee.
    for position in result.open_positions:
        segments[-1]["fees_usd"] += position.entry_fees_usd
        segments[-1]["slippage_usd"] += position.entry_slippage_usd
        segments[-1]["financing_usd"] += position.financing_usd
    return {
        "config": split.document(),
        "segments": segments,
        "holdout_evaluations": holdout,
    }
