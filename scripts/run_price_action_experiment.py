"""Run one declared hypothesis from a read-only verified cache, with no fetching."""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
from pathlib import Path

from strategy_lab.config import get_settings
from strategy_lab.engine.reproduce import reproduce_run
from strategy_lab.engine.runner import single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.datasets import DatasetWindow, describe_dataset
from strategy_lab.price_action.runtime import RESISTANCE_BREAKOUT
from strategy_lab.store import connect
from strategy_lab.strategy.schema import Strategy
from strategy_lab.timeframes import Timeframe

ROOT = Path(__file__).resolve().parents[1]
HYPOTHESIS = ROOT / "docs/knowledge-base/price-action/resistance-breakout-strategy.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", required=True)
    parser.add_argument(
        "--start", type=int, required=True, help="Inclusive candle-open epoch seconds"
    )
    parser.add_argument(
        "--end", type=int, required=True, help="Exclusive epoch seconds"
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="New isolated output directory"
    )
    args = parser.parse_args()
    output = args.output.resolve()
    cache_root = (ROOT / ".cache").resolve()
    if not output.is_relative_to(cache_root) or output.exists():
        parser.error(
            "Choose a new output directory beneath this repository's ignored .cache"
        )
    strategy = Strategy.model_validate_json(HYPOTHESIS.read_text(encoding="utf-8"))
    frame = Timeframe.H1
    source_path = get_settings().db_file.resolve()
    if not source_path.is_file():
        parser.error("Local candle cache is unavailable. No provider request was made.")
    with sqlite3.connect(source_path.as_uri() + "?mode=ro", uri=True) as source:
        source.row_factory = sqlite3.Row
        source.execute("BEGIN")
        description, bars = describe_dataset(
            source,
            args.pool,
            frame,
            DatasetWindow(start=args.start, end=args.end),
            now=int(time.time()),
        )
        if (
            description["provider"] != "coingecko"
            or not description["coverage_complete"]
            or description["actual_start"] != args.start
            or description["actual_end"] != args.end
            or len(bars) < 60
        ):
            parser.error(
                "Requested history is incomplete or unverified. No replacement or fetch."
            )
        output.mkdir(parents=True)
        connection = connect(output / "experiment.sqlite")
        try:
            store = RunStore(connection)
            outcome = single_pool_run(
                strategy=strategy,
                pool_id=args.pool,
                candles=bars,
                store=store,
                initial_equity_usd=10_000,
                data_origin="coingecko",
                datasets={args.pool: description},
                label="One fixed price-action hypothesis, cache-only evaluation",
            )
            reproduction = reproduce_run(
                outcome.run_id, store=store, cache=CandleCache(source)
            )
            report = {
                "scope": "Simulation only. One observed history is not evidence of future profitability.",
                "hypothesis": RESISTANCE_BREAKOUT,
                "evaluation_count_in_this_invocation": 1,
                "selection_policy": "Explicit pool and range; no search, tuning or winner selection",
                "api_calls": 0,
                "run_id": outcome.run_id,
                "dataset": description,
                "manifest": outcome.manifest.model_dump(),
                "metrics": outcome.payload["metrics"],
                "splits": outcome.payload["splits"],
                "cost_sensitivity": outcome.payload.get("cost_sensitivity"),
                "reproduction": {
                    "ok": reproduction.ok,
                    "message": reproduction.message,
                    "stored_hash": reproduction.stored_hash,
                    "recomputed_hash": reproduction.recomputed_hash,
                },
                "limits": [
                    "One pool, one hypothesis, not the dead-pool universe",
                    "No ML training or measured model accuracy",
                    "Numeric signal replay only; no lifecycle geometry overlay",
                ],
            }
            (output / "report.json").write_text(
                json.dumps(report, indent=2, allow_nan=False) + "\n",
                encoding="utf-8",
            )
            print(
                json.dumps(
                    {
                        "run_id": outcome.run_id,
                        "metrics": report["metrics"],
                        "reproduced": reproduction.ok,
                        "api_calls": 0,
                    },
                    indent=2,
                )
            )
            return 0 if reproduction.ok else 1
        finally:
            connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
