"""Operator CLI for max training: `python -m strategy_lab.modellab ...`.

`fetch` is dry-run by default and prints the plan; `--yes` executes through
the guarded CoinGecko client. `train` reads only the local cache and writes
its report and artifacts under the cache directory. `all` runs both.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from strategy_lab.config import Settings, get_settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.markets.store import MarketStore
from strategy_lab.markets.store import initialise as initialise_markets
from strategy_lab.modellab.fetch import SUBSET_TICKERS, fetch_max_history, plan_max_fetch
from strategy_lab.modellab.store import initialise as initialise_modellab
from strategy_lab.store import connect


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Model Lab max-training operator tools")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="Fetch top-snapshot hourly coin and pool 15m history")
    fetch.add_argument(
        "--yes", action="store_true", help="Execute provider calls (default: dry run)"
    )
    fetch.add_argument("--years", type=float, default=2.0)
    fetch.add_argument(
        "--subset", action="store_true", help="Stage A subset tickers and top-3 pools only"
    )
    train = commands.add_parser("train", help="Run the stopped legacy pooled trainer")
    train.add_argument("--out", type=Path, default=None)
    train.add_argument(
        "--allow-legacy-forward-labels",
        action="store_true",
        help="Explicitly reproduce historical forward-label training; results are not promotable",
    )
    both = commands.add_parser("all", help="Fetch (with --yes) then train")
    both.add_argument("--yes", action="store_true")
    both.add_argument("--years", type=float, default=2.0)
    both.add_argument(
        "--subset", action="store_true", help="Stage A subset tickers and top-3 pools only"
    )
    both.add_argument("--out", type=Path, default=None)
    both.add_argument(
        "--allow-legacy-forward-labels",
        action="store_true",
        help="Explicitly reproduce historical forward-label training; results are not promotable",
    )
    return parser


async def _fetch(
    settings: Settings, *, subset: bool = False, years: float = 2.0
) -> dict[str, object]:
    run_settings = settings.model_copy(update={"coingecko_max_attempts": 3})
    connection = connect(run_settings.database)
    try:
        initialise_markets(connection)
        initialise_modellab(connection)
        store = MarketStore(connection)
        ledger = ApiLedger(connection)
        before = ledger.budget_calls()
        async with CoinGeckoClient(run_settings, CandleCache(connection), ledger) as client:
            report = await fetch_max_history(
                client,
                store,
                connection,
                years=years,
                pool_limit=3 if subset else 6,
                ledger_before=before,
                tickers=SUBSET_TICKERS if subset else None,
            )
        report.ledger_after = ledger.budget_calls()
        document = report.document()
        out_dir = run_settings.cache_path / "modellab"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"max-fetch-{report.started_at}.json"
        out_path.write_text(json.dumps(document, indent=2, sort_keys=True), encoding="utf-8")
        document["reportPath"] = str(out_path)
        return document
    finally:
        connection.close()


def _train(
    settings: Settings,
    out: Path | None,
    *,
    allow_legacy_forward_labels: bool = False,
) -> dict[str, object]:
    if not allow_legacy_forward_labels:
        raise RuntimeError(
            "Legacy forward-label training is stopped; use "
            "--allow-legacy-forward-labels only for historical reproduction"
        )
    from strategy_lab.modellab.pooled import run_max_training

    connection = connect(settings.database)
    try:
        initialise_markets(connection)
        initialise_modellab(connection)
        out_dir = out or (settings.cache_path / "modellab" / "max-training")
        print(
            "WARNING: legacy forward-label trainer (historical reproduction only)",
            file=sys.stderr,
        )
        return run_max_training(
            connection,
            settings,
            out_dir=out_dir,
            now=int(time.time()),
            allow_legacy_forward_labels=True,
        )
    finally:
        connection.close()


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = get_settings()
    try:
        if args.command == "fetch":
            if not args.yes:
                connection = connect(settings.database, read_only=True)
                try:
                    print(
                        json.dumps(
                            plan_max_fetch(
                                settings,
                                connection,
                                years=args.years,
                                pool_limit=3 if args.subset else 6,
                                tickers=SUBSET_TICKERS if args.subset else None,
                            ),
                            indent=2,
                        )
                    )
                finally:
                    connection.close()
                print("Dry run. No provider calls made. Add --yes to fetch.", file=sys.stderr)
                return 0
            document = asyncio.run(_fetch(settings, subset=args.subset, years=args.years))
            print(json.dumps(document, indent=2, sort_keys=True))
            return 0
        if args.command == "train":
            if not args.allow_legacy_forward_labels:
                print(
                    "Legacy forward-label training is stopped; no training was run.",
                    file=sys.stderr,
                )
                return 2
            summary = _train(settings, args.out, allow_legacy_forward_labels=True)
            print(json.dumps(summary, indent=2, sort_keys=True, default=str))
            return 0
        # all
        if not args.allow_legacy_forward_labels:
            print(
                "Legacy forward-label training is stopped; no fetch or training was run.",
                file=sys.stderr,
            )
            return 2
        if not args.yes:
            print(
                "Dry run only: fetch needs --yes before training can use fresh data.",
                file=sys.stderr,
            )
            return 2
        document = asyncio.run(_fetch(settings, subset=args.subset, years=args.years))
        print(json.dumps(document, indent=2, sort_keys=True))
        summary = _train(settings, args.out, allow_legacy_forward_labels=True)
        print(json.dumps(summary, indent=2, sort_keys=True, default=str))
        return 0
    except Exception as exc:
        print(f"Model Lab operator command failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
