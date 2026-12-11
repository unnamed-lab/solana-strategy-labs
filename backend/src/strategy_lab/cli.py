"""Command line entry points.

Bulk work is a dry run unless `--yes` is passed, because a seed script that
silently spends quota is how a hackathon key disappears in an afternoon.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import structlog
from pydantic import ValidationError

from strategy_lab.config import Settings, get_settings
from strategy_lab.engine.allocate import AllocationConfig, AllocationPolicy
from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.loop import PoolSpec
from strategy_lab.engine.report import equity_csv, summary_line, trades_csv
from strategy_lab.engine.reproduce import reproduce_run
from strategy_lab.engine.runner import portfolio_run, single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.engine.splits import SplitConfig
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.ingest.models import PoolMeta, Timeframe
from strategy_lab.ingest.pools import PAGE_SIZE, DiscoveryError, discovery_plan, select_pools
from strategy_lab.ingest.universes import (
    UniverseCriteria,
    dead_fraction,
    make_universe,
    split_by_activity,
    universe_document,
)
from strategy_lab.risk.config import MarketMode, RiskConfig
from strategy_lab.store import connect
from strategy_lab.strategy.schema import format_errors, parse_strategy_json

log = structlog.get_logger(__name__)

CONFIRM_THRESHOLD = 2_000


def _configure_logging() -> None:
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(20),
    )


def _build(args: argparse.Namespace) -> tuple[Settings, CandleCache, ApiLedger, sqlite3.Connection]:
    settings = get_settings()
    connection = connect(Path(settings.db_file))
    return settings, CandleCache(connection), ApiLedger(connection), connection


def _plan_pages(seconds: int, timeframe: Timeframe) -> int:
    per_page = timeframe.seconds * 1000
    return max(1, -(-seconds // per_page))


async def _seed(args: argparse.Namespace) -> int:
    settings, cache, ledger, _connection = _build(args)
    timeframe = Timeframe.parse(args.tf)
    end = int(time.time())
    start = end - args.days * 86_400
    if args.start:
        start = args.start
    if args.end:
        end = args.end

    pools = args.pool or []
    if not pools:
        print("No --pool given. Nothing to seed.")
        return 2

    planned = sum(_plan_pages(end - start, timeframe) for _ in pools)
    print(f"Plan: {len(pools)} pool(s), {timeframe.value} bars, {(end - start) // 86_400} days")
    print(f"Estimated API calls: {planned}")

    if not args.yes:
        print("\nDry run. Re-run with --yes to spend the estimated calls.")
        return 0
    if planned > CONFIRM_THRESHOLD and not args.i_know_the_cost:
        print(
            f"\nThis plan needs {planned:,} calls, above the {CONFIRM_THRESHOLD:,} guard. "
            "Add --i-know-the-cost if that is intended."
        )
        return 2

    async with CoinGeckoClient(settings, cache, ledger, offline=args.offline) as client:
        total_calls = 0
        for address in pools:
            address = _pool_id(address)
            cache.upsert_pool(PoolMeta(pool_id=address, network="solana", address=address))
            outcome = await client.fetch_pool_ohlcv(
                address,
                timeframe,
                start=start,
                end=end,
                allow_over_soft_budget=args.allow_over_soft,
            )
            total_calls += outcome.api_calls
            quality = outcome.quality
            print(
                f"{address[:10]}... {timeframe.value}: {quality.rows} rows, "
                f"{quality.gaps} gaps, {quality.flagged_bars} flagged, "
                f"{quality.completeness:.1%} complete, {outcome.new_rows} new, "
                f"{outcome.api_calls} calls"
            )
            for note in outcome.notes:
                print(f"  note: {note}")

    print(f"\nTotal API calls this run: {total_calls}")
    return 0


def _stamp(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%d %H:%M UTC")


def _write_json(target: Path, document: dict[str, object]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


async def _universe(args: argparse.Namespace) -> int:
    settings, cache, ledger, _connection = _build(args)
    now = int(time.time())
    created_after = args.after if args.after is not None else now - args.days * 86_400
    criteria = UniverseCriteria(
        dexes=tuple(args.dex),
        created_after=created_after,
        created_before=args.before,
        min_liquidity_usd_seen=args.min_liquidity,
        max_pools=args.max_pools,
    )

    dexes = ", ".join(criteria.dexes) if criteria.dexes else "any"
    print(f"Window: {_stamp(created_after)} to {_stamp(args.before or now)}")
    print(
        f"Criteria: {criteria.network}, dexes {dexes}, "
        f"reserve ever seen at least ${criteria.min_liquidity_usd_seen or 0:,.0f}, "
        f"at most {criteria.max_pools} pools"
    )

    if args.offline:
        catalogue = cache.iter_pools()
        if not catalogue:
            print("No cached pools. Run once without --offline to discover them.")
            return 2
        print(f"Catalogue: {len(catalogue):,} cached pool(s), no calls spent")
        candidates: tuple[PoolMeta, ...] = tuple(catalogue)
        api_calls = 0
    else:
        try:
            plan = discovery_plan(criteria, now=now)
        except DiscoveryError as exc:
            print(f"Discovery refused: {exc}")
            return 1
        print(f"Estimated API calls: {plan.calls} ({plan.pages} page(s) of {PAGE_SIZE})")
        print(f"Plan needed: CoinGecko {plan.required_plan} or above.")
        print(f"Note: {plan.note}")
        if not args.yes:
            print("\nDry run. Re-run with --yes to spend the estimated calls.")
            return 0
        try:
            async with CoinGeckoClient(settings, cache, ledger) as client:
                discovery = await client.discover_pools(
                    criteria, allow_over_soft_budget=args.allow_over_soft
                )
        except DiscoveryError as exc:
            print(f"Discovery refused: {exc}")
            return 1
        candidates = discovery.pools
        api_calls = discovery.api_calls
        if discovery.truncated:
            print("Warning: the page cap was reached, so the window is not fully covered.")
        for note in discovery.skipped[:5]:
            print(f"  skipped: {note}")

    selection = select_pools(candidates, criteria)
    if not selection.pools:
        print("No pool matched the criteria.")
        print(
            f"  considered {selection.considered}: "
            f"{selection.excluded_created_outside_window} outside the window, "
            f"{selection.excluded_unknown_created_at} with no creation time, "
            f"{selection.excluded_dex} on another dex, "
            f"{selection.excluded_liquidity} below the reserve floor"
        )
        return 1

    universe = make_universe(criteria, (pool.pool_id for pool in selection.pools), created_at=now)
    cache.save_universe(universe)

    last = cache.last_bar_ts(Timeframe.parse(args.tf))
    split = split_by_activity(
        {pool_id: last.get(pool_id) for pool_id in universe.pool_ids}, now=now
    )

    print(f"\nSelected {selection.size} of {selection.considered} candidate(s)")
    print(
        f"  dropped: {selection.dropped_by_cap} over the cap, "
        f"{selection.excluded_liquidity} below the reserve floor, "
        f"{selection.excluded_dex} on another dex, "
        f"{selection.excluded_created_outside_window} outside the window, "
        f"{selection.excluded_unknown_created_at} with no creation time"
    )
    print(f"Universe {universe.id}: {universe.size} pools, hash {universe.universe_hash}")
    print(
        f"Activity on {args.tf} bars: {len(split.alive)} alive, "
        f"{len(split.dead)} dead, {len(split.unknown)} with no cached candles"
    )
    known = len(split.alive) + len(split.dead)
    if known:
        print(f"Dead share of known pools: {dead_fraction(split):.1%}")
    else:
        print("Seed candles before reading the dead share: no pool has data yet.")
    print(f"API calls this run: {api_calls}")

    if args.json:
        target = Path(args.json)
        document = universe_document(universe, selection.pools)
        _write_json(target, document)
        print(f"Wrote {target}")
    return 0


def _budget(args: argparse.Namespace) -> int:
    settings, _cache, ledger, _connection = _build(args)
    if args.budget_command == "note":
        if args.calls is None or not args.reason:
            print('Usage: budget note <calls> "<why>"')
            return 2
        ledger.note(args.calls, args.reason)
        print(f"Recorded {args.calls} calls: {args.reason}")

    attempts = ledger.total_calls()
    paid = ledger.budget_calls()
    print(f"CoinGecko attempts recorded: {attempts:,} ({paid:,} paid-budget calls)")
    print(
        f"Budgets: soft {settings.coingecko_budget_soft:,}, "
        f"hard {settings.coingecko_budget_hard:,}, "
        f"remaining {max(0, settings.coingecko_budget_hard - paid):,}"
    )

    by_endpoint = ledger.calls_by_endpoint()
    if by_endpoint:
        print("\nBy endpoint:")
        for endpoint, count in by_endpoint.items():
            print(f"  {count:>8,}  {endpoint}")

    by_day = ledger.calls_by_day()
    if by_day:
        print("\nBy day:")
        for day, count in by_day:
            print(f"  {count:>8,}  {day}")

    notes = ledger.recent_notes()
    if notes:
        print("\nManual notes:")
        for calls, reason in notes:
            print(f"  {calls:>8,}  {reason}")
    return 0


def _strategy_check(args: argparse.Namespace) -> int:
    path = Path(args.path)
    if not path.is_file():
        print(f"No such file: {path}")
        return 2
    try:
        strategy = parse_strategy_json(path.read_text(encoding="utf-8"))
    except ValidationError as exc:
        problems = format_errors(exc)
        print(f"{path}: {len(problems)} problem(s)")
        for problem in problems:
            print(f"  {problem.path or '(root)'}: {problem.message}")
        return 1
    except ValueError as exc:
        print(f"{path}: {exc}")
        return 1

    print(f"{strategy.name} v{strategy.version}")
    print(f"  base timeframe: {strategy.base_timeframe.value}")
    print(f"  timeframes: {', '.join(frame.value for frame in strategy.used_timeframes())}")
    print(f"  sizing: {strategy.sizing.type}")
    print(f"  strategy hash: {strategy.strategy_hash()}")
    return 0


def _pool_id(pool: str) -> str:
    """The pool address is the identity; a discovery id is the same thing prefixed.

    CoinGecko returns `solana_<address>` as the pool id and the bare address in
    the OHLCV path. The lab keys everything by the address and keeps the API id
    as metadata, so either spelling a user pastes means the same pool.
    """
    return pool.removeprefix("solana_")


def _multipliers(text: str) -> tuple[float, ...]:
    values = tuple(float(part) for part in text.split(",") if part.strip())
    if not values:
        raise ValueError("at least one cost multiplier is required")
    return values


def _quality_total(quality: dict[str, dict[str, object]], key: str) -> int:
    total = 0
    for pool_quality in quality.values():
        value = pool_quality.get(key)
        if isinstance(value, int):
            total += value
    return total


def _print_segments(payload: dict[str, Any]) -> None:
    splits = payload.get("splits")
    if not isinstance(splits, dict):
        return
    segments = splits.get("segments") or []
    print("  segments, split by bar count:")
    for segment in segments:
        name = str(segment["name"])
        trade_count = int(segment["trade_count"])
        total_return = float(segment["total_return"]) * 100.0
        drawdown = float(segment["max_drawdown_fraction"]) * 100.0
        note = " (low confidence)" if segment["low_confidence"] else ""
        print(
            f"    {name:<12} {trade_count:>4} trades  "
            f"return {total_return:+7.2f}%  max drawdown {drawdown:6.2f}%{note}"
        )
    print(f"  holdout entry signals: {int(splits['holdout_evaluations'])}")


def _backtest(args: argparse.Namespace) -> int:
    _settings, cache, _ledger, connection = _build(args)
    path = Path(args.strategy)
    if not path.is_file():
        print(f"No such strategy file: {path}")
        return 2
    try:
        strategy = parse_strategy_json(path.read_text(encoding="utf-8"))
    except ValidationError as exc:
        print(f"{path}: {len(format_errors(exc))} problem(s)")
        for problem in format_errors(exc):
            print(f"  {problem.path or '(root)'}: {problem.message}")
        return 1
    except ValueError as exc:
        print(f"{path}: {exc}")
        return 1

    requested = args.pool or []
    if not requested:
        print("At least one --pool is required.")
        return 2
    timeframe = strategy.base_timeframe
    pool_ids: list[str] = []
    for pool in requested:
        pool_id = _pool_id(pool)
        if pool_id not in pool_ids:
            pool_ids.append(pool_id)

    specs: list[PoolSpec] = []
    for pool_id in pool_ids:
        meta = cache.get_pool(pool_id)
        if meta is None:
            print(f"No cached pool matches {pool_id}.")
            print(f"  Seed it first: pnpm seed --pool {pool_id} --tf {timeframe.value} --yes")
            return 2
        candles = cache.read_candles(pool_id, timeframe, start=args.start, end=args.end)
        if not candles:
            print(f"No cached {timeframe.value} bars for {pool_id} over that window.")
            print("  Seed the range first, then run again. Nothing was computed.")
            return 2
        specs.append(PoolSpec(pool_id=pool_id, candles=tuple(candles), symbol=meta.base_symbol))

    try:
        multipliers = _multipliers(args.sensitivity)
        split = SplitConfig(
            train_pct=args.split_train,
            validation_pct=args.split_validation,
            out_of_sample_pct=args.split_oos,
        )
        risk = RiskConfig(
            market_mode=MarketMode(args.market_mode),
            max_leverage=args.max_leverage,
            allow_short=args.allow_short,
            maintenance_margin_pct=args.maintenance_pct,
            liquidation_fee_bps=args.liquidation_fee_bps,
            borrow_rate_bps_per_day=args.borrow_rate_bps,
        )
        allocation = AllocationConfig(policy=AllocationPolicy(args.policy))
    except ValueError as exc:
        print(f"Invalid assumption: {exc}")
        return 2

    costs = CostModel(
        fee_bps=args.fee_bps,
        network_fee_usd=args.network_fee,
        base_slippage_bps=args.slippage_bps,
        impact_bps=args.impact_bps,
    )
    store = RunStore(connection)
    try:
        if len(specs) == 1:
            spec = specs[0]
            outcome = single_pool_run(
                strategy=strategy,
                pool_id=spec.pool_id,
                candles=spec.candles,
                store=store,
                initial_equity_usd=args.initial_equity,
                costs=costs,
                risk=risk,
                allocation=allocation,
                split=split,
                multipliers=multipliers,
            )
        else:
            outcome = portfolio_run(
                strategy=strategy,
                pools=specs,
                store=store,
                initial_equity_usd=args.initial_equity,
                costs=costs,
                risk=risk,
                allocation=allocation,
                split=split,
                multipliers=multipliers,
            )
    except ValueError as exc:
        print(f"Nothing ran: {exc}")
        return 2
    manifest = outcome.manifest
    payload = outcome.payload
    result = outcome.result

    where = pool_ids[0] if len(pool_ids) == 1 else f"{len(pool_ids)} pools"
    print(f"{strategy.name} v{strategy.version} on {where}, {risk.market_mode.value} account")
    print(
        f"  {result.bars} {timeframe.value} bars from "
        f"{_stamp(result.start_ts or 0)} to {_stamp(result.end_ts or 0)}"
    )
    total_gaps = _quality_total(outcome.quality, "gaps")
    total_missing = _quality_total(outcome.quality, "missing_bars")
    total_flagged = _quality_total(outcome.quality, "flagged_bars")
    print(
        f"  data: {total_gaps} gap(s), {total_missing} missing bar(s), "
        f"{total_flagged} flagged across {len(outcome.quality)} pool(s)"
    )
    print(f"  {summary_line(payload)}")
    if result.ambiguous_bars:
        print(f"  {result.ambiguous_bars} bar(s) touched both stop and target, stop assumed first")
    if result.risk_events:
        print(f"  risk: {result.risk_state.value}, {len(result.risk_events)} event(s)")
        for event in result.risk_events:
            print(f"    {event.ts}  {event.rule}  {event.action}  {event.detail}")
    else:
        print(f"  risk: {result.risk_state.value}, no halt fired")
    _print_segments(payload)
    if outcome.sensitivity:
        print("  cost sensitivity, same run replayed:")
        for row in outcome.sensitivity:
            print(
                f"    {row.multiplier:>4g}x  return {row.total_return * 100.0:+7.2f}%  "
                f"max drawdown {row.max_drawdown_fraction * 100.0:6.2f}%  "
                f"{row.trade_count} trades"
            )
    print(f"Result hash {manifest.result_hash[:12]}, manifest {manifest.manifest_hash()[:12]}")
    if manifest.code_dirty:
        print("Code state: working tree dirty, so this run is not tied to a commit.")
    print(f"Run stored as {outcome.run_id}")
    print(f"  Prove it with: pnpm cli reproduce {outcome.run_id}")

    if args.json:
        target = Path(args.json)
        _write_json(
            target,
            {
                "run_id": outcome.run_id,
                "manifest": manifest.model_dump(),
                "result": payload,
            },
        )
        print(f"Wrote {target}")
    if args.csv:
        target = Path(args.csv)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(trades_csv(result), encoding="utf-8", newline="")
        print(f"Wrote {target}")
    if args.equity_csv:
        target = Path(args.equity_csv)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(equity_csv(result), encoding="utf-8", newline="")
        print(f"Wrote {target}")
    return 0


def _reproduce(args: argparse.Namespace) -> int:
    _settings, cache, _ledger, connection = _build(args)
    report = reproduce_run(args.run_id, store=RunStore(connection), cache=cache)
    print(report.message)
    if report.first_divergence:
        print(f"  first difference: {report.first_divergence}")
    if report.ok:
        return 0
    return 2 if report.recomputed_hash is None else 1


def main(argv: list[str] | None = None) -> int:
    _configure_logging()
    parser = argparse.ArgumentParser(prog="strategy-lab", description="Solana Strategy Lab CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    seed = sub.add_parser("seed", help="Fetch and cache pool OHLCV")
    seed.add_argument("--pool", action="append", help="Pool address. Repeatable.")
    seed.add_argument("--tf", default="15m", help="Base timeframe, e.g. 15m or 1h")
    seed.add_argument("--days", type=int, default=30, help="Days of history to fetch")
    seed.add_argument("--start", type=int, default=None, help="Range start, epoch seconds")
    seed.add_argument("--end", type=int, default=None, help="Range end, epoch seconds")
    seed.add_argument("--offline", action="store_true", help="Replay recorded responses only")
    seed.add_argument("--yes", action="store_true", help="Actually spend the estimated calls")
    seed.add_argument(
        "--i-know-the-cost", action="store_true", help="Confirm a plan above the guard"
    )
    seed.add_argument(
        "--allow-over-soft", action="store_true", help="Proceed past the soft budget limit"
    )

    universe = sub.add_parser("universe", help="Discover pools and freeze a universe")
    universe.add_argument("--days", type=int, default=30, help="Window ending now, in days")
    universe.add_argument("--after", type=int, default=None, help="Window start, epoch seconds")
    universe.add_argument("--before", type=int, default=None, help="Window end, epoch seconds")
    universe.add_argument("--dex", action="append", default=[], help="DEX id. Repeatable.")
    universe.add_argument(
        "--min-liquidity",
        type=float,
        default=None,
        help="Minimum reserve in USD ever seen, not today's reserve",
    )
    universe.add_argument("--max-pools", type=int, default=200, help="Universe cap")
    universe.add_argument("--tf", default="15m", help="Timeframe for the activity split")
    universe.add_argument("--json", default=None, help="Write the frozen universe document here")
    universe.add_argument(
        "--offline", action="store_true", help="Build from the cached catalogue, spend nothing"
    )
    universe.add_argument("--yes", action="store_true", help="Actually spend the estimated calls")
    universe.add_argument(
        "--allow-over-soft", action="store_true", help="Proceed past the soft budget limit"
    )

    budget = sub.add_parser("budget", help="Show or annotate API usage")
    budget_sub = budget.add_subparsers(dest="budget_command")
    note = budget_sub.add_parser("note", help="Record calls spent outside the client")
    note.add_argument("calls", type=int)
    note.add_argument("reason")

    strategy = sub.add_parser("strategy", help="Work with strategy documents")
    strategy_sub = strategy.add_subparsers(dest="strategy_command", required=True)
    check = strategy_sub.add_parser("check", help="Validate a strategy JSON file")
    check.add_argument("path")

    backtest = sub.add_parser("backtest", help="Run a strategy over cached candles")
    backtest.add_argument("--strategy", required=True, help="Strategy JSON file")
    backtest.add_argument(
        "--pool",
        action="append",
        help="Pool address. Repeatable; more than one shares one cash account.",
    )
    backtest.add_argument("--start", type=int, default=None, help="Range start, epoch seconds")
    backtest.add_argument("--end", type=int, default=None, help="Range end, epoch seconds")
    backtest.add_argument(
        "--initial-equity", type=float, default=10_000.0, help="Starting cash in USD"
    )
    backtest.add_argument("--fee-bps", type=float, default=30.0, help="Fee per side, basis points")
    backtest.add_argument(
        "--network-fee", type=float, default=0.02, help="Flat network cost per transaction, USD"
    )
    backtest.add_argument(
        "--slippage-bps", type=float, default=5.0, help="Slippage floor per side, basis points"
    )
    backtest.add_argument(
        "--impact-bps",
        type=float,
        default=100.0,
        help="Impact at 100%% of bar volume, basis points",
    )
    backtest.add_argument(
        "--policy",
        default=AllocationPolicy.LIQUIDITY_FIRST.value,
        choices=[policy.value for policy in AllocationPolicy],
        help="Allocation policy when more than one pool is given",
    )
    backtest.add_argument(
        "--market-mode",
        default=MarketMode.SPOT.value,
        choices=[mode.value for mode in MarketMode],
        help="spot is long only; margin is a simulated leveraged account",
    )
    backtest.add_argument(
        "--max-leverage", type=float, default=1.0, help="Run leverage ceiling, at most 40"
    )
    backtest.add_argument(
        "--allow-short", action="store_true", help="Allow shortEntry in a margin run"
    )
    backtest.add_argument(
        "--maintenance-pct", type=float, default=5.0, help="Maintenance margin, percent of gross"
    )
    backtest.add_argument(
        "--liquidation-fee-bps", type=float, default=50.0, help="Fee on a liquidated position"
    )
    backtest.add_argument(
        "--borrow-rate-bps", type=float, default=10.0, help="Modelled borrow rate per day"
    )
    backtest.add_argument("--split-train", type=float, default=60.0, help="Training share, percent")
    backtest.add_argument(
        "--split-validation", type=float, default=20.0, help="Validation share, percent"
    )
    backtest.add_argument(
        "--split-oos", type=float, default=20.0, help="Out-of-sample share, percent"
    )
    backtest.add_argument(
        "--sensitivity",
        default="1,2",
        help="Cost multipliers to replay, comma separated. Default 1,2",
    )
    backtest.add_argument("--json", default=None, help="Write the run with its manifest here")
    backtest.add_argument("--csv", default=None, help="Write the trade list here")
    backtest.add_argument("--equity-csv", default=None, help="Write the marked equity curve here")

    reproduce = sub.add_parser("reproduce", help="Re-run a stored result and compare hashes")
    reproduce.add_argument("run_id")

    args = parser.parse_args(argv)
    if args.command == "seed":
        return asyncio.run(_seed(args))
    if args.command == "universe":
        return asyncio.run(_universe(args))
    if args.command == "budget":
        return _budget(args)
    if args.command == "strategy":
        return _strategy_check(args)
    if args.command == "backtest":
        return _backtest(args)
    if args.command == "reproduce":
        return _reproduce(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
