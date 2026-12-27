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
from typing import cast

from strategy_lab.config import Settings, get_settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.markets.store import MarketStore
from strategy_lab.markets.store import initialise as initialise_markets
from strategy_lab.modellab.fetch import SUBSET_TICKERS, fetch_max_history, plan_max_fetch
from strategy_lab.modellab.manifest import (
    ManifestWindow,
    build_hourly_manifest,
    power_preflight,
)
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
    manifest = commands.add_parser(
        "manifest", help="Build an offline cache-aware request and power preflight"
    )
    manifest.add_argument("--config", type=Path, required=True)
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


def _manifest_from_config(path: Path) -> dict[str, object]:
    """Build the manifest from a JSON file without opening a provider client."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read manifest config: {path}") from exc
    if not isinstance(document, dict):
        raise ValueError("Manifest config must be a JSON object")

    allowed_fields = {
        "assets",
        "windows",
        "coverage",
        "maxAttempts",
        "maxCredits",
        "creditPerCall",
        "power",
    }
    unknown_fields = sorted(set(document) - allowed_fields)
    if unknown_fields:
        raise ValueError(f"Manifest config has unsupported fields: {', '.join(unknown_fields)}")

    def value(key: str) -> object:
        if key not in document:
            raise ValueError(f"Manifest config is missing {key}")
        return document[key]

    def integer(key: str) -> int:
        raw = value(key)
        if type(raw) is not int:
            raise ValueError(f"Manifest config field {key} must be an integer")
        return raw

    def required_string(fields: dict[str, object], key: str, label: str) -> str:
        raw = fields.get(key)
        if type(raw) is not str or not raw.strip():
            raise ValueError(f"{label}.{key} must be a non-empty string")
        return raw

    def required_integer(fields: dict[str, object], key: str, label: str) -> int:
        raw = fields.get(key)
        if type(raw) is not int:
            raise ValueError(f"{label}.{key} must be an integer")
        return raw

    def required_number(fields: dict[str, object], key: str, label: str) -> float:
        raw = fields.get(key)
        if type(raw) not in (int, float):
            raise ValueError(f"{label}.{key} must be a number")
        return float(cast(int | float, raw))

    def reject_unknown(fields: dict[str, object], allowed: set[str], label: str) -> None:
        unknown = sorted(set(fields) - allowed)
        if unknown:
            raise ValueError(f"{label} has unsupported fields: {', '.join(unknown)}")

    assets_raw = value("assets")
    windows_raw = value("windows")
    coverage_raw = value("coverage")
    if (
        not isinstance(assets_raw, list)
        or not all(isinstance(asset, str) for asset in assets_raw)
        or not isinstance(windows_raw, list)
        or not isinstance(coverage_raw, dict)
    ):
        raise ValueError("Manifest config has invalid assets, windows or coverage")

    windows: list[ManifestWindow] = []
    for raw_window in windows_raw:
        if not isinstance(raw_window, dict):
            raise ValueError("Every manifest window must be an object")
        window = cast(dict[str, object], raw_window)
        reject_unknown(
            window,
            {"name", "scoreStart", "scoreEnd", "warmupHours", "settlementHours", "embargoHours"},
            "Manifest window",
        )
        windows.append(
            ManifestWindow(
                name=required_string(window, "name", "Manifest window"),
                score_start=required_integer(window, "scoreStart", "Manifest window"),
                score_end=required_integer(window, "scoreEnd", "Manifest window"),
                warmup_hours=required_integer(window, "warmupHours", "Manifest window"),
                settlement_hours=required_integer(window, "settlementHours", "Manifest window"),
                embargo_hours=required_integer(window, "embargoHours", "Manifest window"),
            )
        )

    coverage: dict[str, tuple[tuple[int, int], ...]] = {}
    for asset, raw_intervals in coverage_raw.items():
        if not isinstance(asset, str) or not isinstance(raw_intervals, list):
            raise ValueError("Manifest coverage must map asset ids to interval lists")
        intervals: list[tuple[int, int]] = []
        for raw_interval in raw_intervals:
            if (
                not isinstance(raw_interval, list)
                or len(raw_interval) != 2
                or not all(type(item) is int for item in raw_interval)
            ):
                raise ValueError("Manifest coverage intervals must be [start, end] integers")
            intervals.append((raw_interval[0], raw_interval[1]))
        coverage[asset] = tuple(intervals)

    power_raw = value("power")
    if not isinstance(power_raw, dict):
        raise ValueError("Manifest power must be an object")
    power = cast(dict[str, object], power_raw)
    reject_unknown(
        power,
        {
            "closedKept",
            "vetoedOpportunities",
            "effectiveObservations",
            "calendarBlocks",
            "pairedSdBps",
            "mdeLimitBps",
        },
        "Manifest power",
    )
    try:
        manifest = build_hourly_manifest(
            assets=tuple(assets_raw),
            windows=tuple(windows),
            coverage=coverage,
            max_attempts=integer("maxAttempts"),
            max_credits=integer("maxCredits"),
            credit_per_call=(integer("creditPerCall") if "creditPerCall" in document else 1),
        )
        power_result = power_preflight(
            closed_kept=required_integer(power, "closedKept", "Manifest power"),
            vetoed_opportunities=required_integer(power, "vetoedOpportunities", "Manifest power"),
            effective_observations=required_integer(
                power, "effectiveObservations", "Manifest power"
            ),
            calendar_blocks=required_integer(power, "calendarBlocks", "Manifest power"),
            paired_sd_bps=required_number(power, "pairedSdBps", "Manifest power"),
            mde_limit_bps=(
                required_number(power, "mdeLimitBps", "Manifest power")
                if "mdeLimitBps" in power
                else 10.0
            ),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Manifest preflight refused: {exc}") from exc
    return {
        "configPath": str(path),
        "manifest": manifest.document(),
        "power": power_result.document(),
    }


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "manifest":
            document = _manifest_from_config(args.config)
            print(json.dumps(document, indent=2, sort_keys=True, allow_nan=False))
            power = document["power"]
            return 0 if isinstance(power, dict) and power.get("eligible") is True else 2

        settings = get_settings()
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
