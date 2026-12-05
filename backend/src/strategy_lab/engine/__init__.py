"""The simulation engine: resampling, costs, metrics, and the bar loop."""

from strategy_lab.engine.allocate import (
    Allocation,
    AllocationConfig,
    AllocationPolicy,
    AllocationRow,
    EntryCandidate,
    allocate,
    rank_key,
    trailing_median_volume,
)
from strategy_lab.engine.costs import CostModel, OrderRejected, SlippageModel
from strategy_lab.engine.decisions import (
    FillLedger,
    IntentKind,
    IntentRecord,
    IntentStage,
    LedgerError,
    TerminalReason,
)
from strategy_lab.engine.loop import (
    ENGINE_VERSION,
    BacktestConfig,
    BacktestResult,
    EntryDecision,
    PoolSpec,
    run_backtest,
    run_compiled,
    run_portfolio,
)
from strategy_lab.engine.manifest import (
    Manifest,
    ManifestError,
    build_manifest,
    hash_document,
)
from strategy_lab.engine.metrics import Drawdown, Metrics, compute_metrics, max_drawdown
from strategy_lab.engine.report import result_payload, summary_line, trades_csv
from strategy_lab.engine.reproduce import (
    CandleSource,
    ReproduceReport,
    first_divergence,
    reproduce_run,
)
from strategy_lab.engine.runner import RunOutcome, candle_quality, single_pool_run
from strategy_lab.engine.runstore import RunExists, RunStore, StoredRun
from strategy_lab.engine.types import (
    EquityPoint,
    ExitReason,
    Position,
    PositionSide,
    Side,
    Trade,
)
from strategy_lab.resample import ResampledSeries, resample

__all__ = [
    "ENGINE_VERSION",
    "Allocation",
    "AllocationConfig",
    "AllocationPolicy",
    "AllocationRow",
    "BacktestConfig",
    "BacktestResult",
    "CandleSource",
    "CostModel",
    "Drawdown",
    "EntryCandidate",
    "EntryDecision",
    "EquityPoint",
    "ExitReason",
    "FillLedger",
    "IntentKind",
    "IntentRecord",
    "IntentStage",
    "LedgerError",
    "Manifest",
    "ManifestError",
    "Metrics",
    "OrderRejected",
    "PoolSpec",
    "Position",
    "PositionSide",
    "ReproduceReport",
    "ResampledSeries",
    "RunExists",
    "RunOutcome",
    "RunStore",
    "Side",
    "SlippageModel",
    "StoredRun",
    "TerminalReason",
    "Trade",
    "allocate",
    "build_manifest",
    "candle_quality",
    "compute_metrics",
    "first_divergence",
    "hash_document",
    "max_drawdown",
    "rank_key",
    "reproduce_run",
    "resample",
    "result_payload",
    "run_backtest",
    "run_compiled",
    "run_portfolio",
    "single_pool_run",
    "summary_line",
    "trades_csv",
    "trailing_median_volume",
]
