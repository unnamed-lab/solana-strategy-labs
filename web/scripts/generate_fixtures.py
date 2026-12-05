#!/usr/bin/env python3
"""Build the web fixtures from the real engine.

Nothing here is hand-written market data and nothing here calls the network. The
script opens a throwaway SQLite database in a temp directory, writes deterministic
synthetic candles into the real cache, and runs the real `single_pool_run` for
four scenarios:

* a long margin run that survives,
* a long run whose pool dies with the position still open (a real `poolEnded`),
* a long run that is liquidated (a real `liquidation` trade),
* a short margin run.

The engine output is copied through untouched. Only rows the engine does not
produce yet are added, and every one of those files carries
`_proposed: "placeholder, not engine output"`. The split report is real metrics
computed over real slices of the same run, not invented numbers.

Run it with `pnpm --dir web fixtures`. It refuses to write a fixture that does
not demonstrate the feature it is named after, so an empty trade list or a
missing liquidation fails the build instead of becoming a quiet empty screen.
"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import sys
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "web" / "fixtures"

sys.path[:0] = [
    str(ROOT / "backend" / "src"),
    str(ROOT / "backend"),
    str(ROOT / "backend" / "tests"),
]

TEMP_DIR = Path(tempfile.mkdtemp(prefix="strategy-lab-fixtures-"))
os.environ["DB_PATH"] = str(TEMP_DIR / "fixtures.sqlite")
os.environ.pop("COINGECKO_API_KEY", None)

from strategy_lab.config import get_settings  # noqa: E402

get_settings.cache_clear()

from strategy_lab.engine.allocate import AllocationConfig, AllocationPolicy  # noqa: E402
from strategy_lab.engine.costs import CostModel  # noqa: E402
from strategy_lab.engine.manifest import risk_config_document  # noqa: E402
from strategy_lab.engine.metrics import compute_metrics  # noqa: E402
from strategy_lab.engine.runner import candle_quality, single_pool_run  # noqa: E402
from strategy_lab.engine.runstore import RunStore  # noqa: E402
from strategy_lab.engine.types import EquityPoint, ExitReason, PositionSide, Trade  # noqa: E402
from strategy_lab.ingest.cache import CandleCache  # noqa: E402
from strategy_lab.ingest.models import Candle, PoolMeta  # noqa: E402
from strategy_lab.ingest.universes import (  # noqa: E402
    UniverseCriteria,
    make_universe,
    split_by_activity,
    universe_document,
)
from strategy_lab.risk.config import (  # noqa: E402
    DEFAULT_LADDER,
    AmbiguousBarPolicy,
    MarketMode,
    RiskConfig,
)
from strategy_lab.store import connect  # noqa: E402
from strategy_lab.strategy.registry import REGISTRY, names  # noqa: E402
from strategy_lab.strategy.schema import Strategy  # noqa: E402
from strategy_lab.timeframes import Timeframe  # noqa: E402

DATE = datetime.now(timezone.utc).date().isoformat()
PROVENANCE = f"synthetic, generated {DATE} by web/scripts/generate_fixtures.py"
PROPOSED = "placeholder, not engine output"
BASE_TF = Timeframe.M15
STEP = BASE_TF.seconds
INITIAL_EQUITY = 10_000.0

# 2026-09-01T00:00:00Z. Fixed so the fixtures are stable across runs.
START_TS = 1_788_220_800


def fail(message: str) -> None:
    print(f"fixture generation failed: {message}", file=sys.stderr)
    raise SystemExit(1)


def write_json(name: str, payload: dict[str, Any]) -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    path = FIXTURES / name
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(f"wrote {path.relative_to(ROOT)}")


def base58(seed: int, length: int = 44) -> str:
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    rng = random.Random(seed)
    return "".join(rng.choice(alphabet) for _ in range(length))


def candles_from_closes(
    closes: list[float],
    *,
    start_ts: int,
    volumes: list[float] | None = None,
    spread: float = 0.004,
) -> list[Candle]:
    rows: list[Candle] = []
    for index, close in enumerate(closes):
        open_ = closes[index - 1] if index else close
        high = max(open_, close) * (1 + spread)
        low = min(open_, close) * (1 - spread)
        volume = volumes[index] if volumes is not None else 60_000.0 + 20_000.0 * math.sin(index / 9)
        rows.append(
            Candle(
                ts=start_ts + index * STEP,
                o=round(open_, 8),
                h=round(high, 8),
                l=round(low, 8),
                c=round(close, 8),
                v=round(max(0.0, volume), 4),
            )
        )
    return rows


def wavy_series() -> list[Candle]:
    rng = random.Random(11)
    closes = [
        max(
            0.2,
            1.0 + 0.0009 * index + 0.16 * math.sin(index / 21) + 0.05 * math.sin(index / 6)
            + rng.uniform(-0.006, 0.006),
        )
        for index in range(480)
    ]
    volumes = [80_000.0 + 40_000.0 * (1 + math.sin(index / 9)) + rng.uniform(0, 10_000) for index in range(480)]
    return candles_from_closes(closes, start_ts=START_TS, volumes=volumes)


def dying_series() -> list[Candle]:
    """Flat, a dip, then a short rally that leaves a position open at the end.

    The rally is long enough to cross the entry average and short enough that
    neither the stop nor the take profit is reached before the data stops, so
    the run records a real `poolEnded` exit.
    """
    rng = random.Random(23)
    closes = [
        max(0.2, 0.8 + 0.05 * math.sin(index / 13) + rng.uniform(-0.002, 0.002))
        for index in range(300)
    ]
    for index in range(280, 290):
        closes[index] = closes[279] * (1 - 0.004 * (index - 279))
    base = closes[289]
    for index in range(290, 300):
        closes[index] = base * (1 + 0.009 * (index - 289))
    return candles_from_closes(closes, start_ts=START_TS - 40 * 86_400)


def crash_series() -> list[Candle]:
    """A deep pool that is wavy, plateaus, ticks up, then rugs in one bar.

    The entry fills on the tick-up, survives the grace bar, and is liquidated at
    the rug bar's low before the exit signal can fill at the next open. Volume is
    high because a 15x position on a thin pool would be clamped by the
    participation cap long before it could be liquidated, and this fixture exists
    to show a real liquidation.
    """
    rng = random.Random(31)
    closes: list[float] = []
    for index in range(100):
        closes.append(2.0 + 0.03 * math.sin(index / 5) + rng.uniform(-0.004, 0.004))
    for index in range(100, 140):
        closes.append(2.0 - (index - 100) * 0.003 + 0.01 * math.sin(index / 3))
    for _ in range(140, 160):
        closes.append(1.88)
    closes.append(1.90)
    closes.append(1.90)
    closes.append(1.86)
    for _ in range(163, 180):
        closes.append(1.85 + rng.uniform(-0.002, 0.002))
    volumes = [4_000_000.0 + 250_000.0 * math.sin(index / 7) for index in range(len(closes))]
    return candles_from_closes(
        closes, start_ts=START_TS - 40 * 86_400, volumes=volumes
    )


def declining_series() -> list[Candle]:
    rng = random.Random(47)
    closes = [
        max(0.2, 2.4 - 0.0015 * index + 0.06 * math.sin(index / 14) + rng.uniform(-0.004, 0.004))
        for index in range(360)
    ]
    return candles_from_closes(closes, start_ts=START_TS)


def never_true() -> dict[str, Any]:
    """A long entry that cannot fire, so a short-only fixture stays short-only."""
    return {"left": {"price": "close"}, "op": ">", "right": 1_000_000_000.0}


def long_strategy(*, name: str, fixed_usd: float, stop_pct: float) -> Strategy:
    return Strategy.model_validate(
        {
            "schema": "strategy/v1",
            "name": name,
            "version": "1.0.0",
            "baseTimeframe": "15m",
            "entry": {
                "left": {"price": "close"},
                "op": "crossesAbove",
                "right": {"ind": "sma", "period": 20},
            },
            "exit": {
                "left": {"price": "close"},
                "op": "crossesBelow",
                "right": {"ind": "sma", "period": 40},
            },
            "stops": {
                "stopLoss": {"type": "percent", "pct": stop_pct},
                "takeProfit": {"type": "rMultiple", "r": 2},
                "maxHoldBars": 96,
            },
            "sizing": {"type": "fixedUsd", "usd": fixed_usd},
        }
    )


def short_strategy() -> Strategy:
    return Strategy.model_validate(
        {
            "schema": "strategy/v1",
            "name": "Short the break",
            "version": "1.0.0",
            "baseTimeframe": "15m",
            "entry": never_true(),
            "shortEntry": {
                "left": {"price": "close"},
                "op": "crossesBelow",
                "right": {"ind": "sma", "period": 20},
            },
            "exit": {
                "left": {"price": "close"},
                "op": "crossesAbove",
                "right": {"ind": "sma", "period": 60},
            },
            "stops": {
                "stopLoss": {"type": "percent", "pct": 8},
                "takeProfit": {"type": "rMultiple", "r": 2},
                "maxHoldBars": 96,
            },
            "sizing": {"type": "fixedUsd", "usd": 24_000},
        }
    )


def margin_risk(leverage: float, *, profile: str) -> RiskConfig:
    return RiskConfig(
        profile=profile,
        market_mode=MarketMode.MARGIN,
        risk_per_trade_pct=1.0,
        max_open_stop_risk_pct=100.0,
        daily_loss_limit_pct=100.0,
        weekly_loss_limit_pct=100.0,
        max_drawdown_pct=100.0,
        max_gross_exposure_pct=100.0,
        max_symbol_notional_pct=None,
        max_correlated_group_risk_pct=100.0,
        max_positions=1,
        max_leverage=leverage,
        leverage_ceiling=40.0,
        allow_short=True,
        maintenance_margin_pct=5.0,
        liquidation_fee_bps=50.0,
        borrow_rate_bps_per_day=10.0,
        liquidation_before_stop=True,
        min_notional_usd=1.0,
        quantity_increment=1e-9,
        drawdown_ladder=DEFAULT_LADDER,
        require_defined_risk=False,
        ambiguous_bar_policy=AmbiguousBarPolicy.STOP_FIRST,
        flatten_on_halt=False,
        require_explicit_rearm=True,
    )


def equity_point(row: dict[str, Any]) -> EquityPoint:
    return EquityPoint(
        ts=int(row["ts"]),
        cash_usd=float(row["cash_usd"]),
        position_usd=float(row["position_usd"]),
        equity_usd=float(row["equity_usd"]),
    )


def trade_row(row: dict[str, Any]) -> Trade:
    data = dict(row)
    data["exit_reason"] = ExitReason(data["exit_reason"])
    data["side"] = PositionSide(data["side"])
    return Trade(**data)


def leverage_used(trades: list[dict[str, Any]], equity: list[dict[str, Any]]) -> float:
    """Leverage at entry, measured against the equity the sizing actually saw.

    The equity point at the entry index is marked after the entry, so it already
    carries that bar's move and fee. The bar before the fill is the honest
    denominator and keeps the figure at or below the configured cap.
    """
    values = []
    for trade in trades:
        index = int(trade["entry_index"]) - 1
        if index >= len(equity):
            index = len(equity) - 1
        if index >= 0:
            equity_at_entry = float(equity[index]["equity_usd"])
            if equity_at_entry > 0:
                values.append(float(trade["entry_notional_usd"]) / equity_at_entry)
    return round(max(values), 4) if values else 1.0


def liquidation_price(
    entry: float, leverage: float, maintenance_rate: float, side: str
) -> float | None:
    """No liquidation price at or below 1x: the position is fully funded."""
    if leverage <= 1.0:
        return None
    if side == "long":
        return round(entry * (1 - 1 / leverage + maintenance_rate), 8)
    return round(entry * (1 + 1 / leverage - maintenance_rate), 8)


def distance_to_liquidation(price: float, liq: float | None) -> float | None:
    if liq is None or price <= 0:
        return None
    return round(abs(price - liq) / price, 6)


def positions_from_trades(
    trades: list[dict[str, Any]],
    equity: list[dict[str, Any]],
    *,
    maintenance_rate: float,
) -> list[dict[str, Any]]:
    positions: list[dict[str, Any]] = []
    for trade in trades:
        entry = float(trade["entry_price"])
        exit_price = float(trade["exit_price"])
        side = str(trade["side"])
        index = int(trade["entry_index"]) - 1
        equity_at_entry = (
            float(equity[index]["equity_usd"]) if 0 <= index < len(equity) else INITIAL_EQUITY
        )
        notional = float(trade["entry_notional_usd"])
        used = notional / equity_at_entry if equity_at_entry > 0 else 1.0
        # Below 1x the position is fully funded, so the margin is the notional
        # itself rather than a fraction larger than the position it backs.
        margin = notional / max(used, 1.0)
        liq = liquidation_price(entry, used, maintenance_rate, side)
        distance = distance_to_liquidation(exit_price, liq)
        positions.append(
            {
                "pool_id": trade["pool_id"],
                "entry_ts": int(trade["entry_ts"]),
                "exit_ts": int(trade["exit_ts"]),
                "side": side,
                "quantity": float(trade["quantity"]),
                "entry_price": entry,
                "exit_price": exit_price,
                "notional_usd": notional,
                "margin_usd": round(margin, 2),
                "leverage": round(used, 4),
                "margin_mode": "isolated",
                "maintenance_margin_rate": maintenance_rate,
                "liquidation_price": liq,
                "funding_accrued_usd": 0.0,
                "distance_to_liquidation": (
                    round(max(0.0, min(1.0, distance)), 6) if distance is not None else None
                ),
                "pnl_usd": float(trade["pnl_usd"]),
            }
        )
    return positions


def funding_accruals(
    trades: list[dict[str, Any]],
    *,
    borrow_rate_bps_per_day: float,
) -> list[dict[str, Any]]:
    """A labelled 8h funding schedule, not engine output.

    The engine accrues borrow interest into `financing_usd`; it does not model a
    perpetual funding rate. The placeholder keeps the two visible and separate so
    the screen cannot silently add one to the other.
    """
    rate = borrow_rate_bps_per_day / 10_000.0 / 3.0
    accruals: list[dict[str, Any]] = []
    cumulative = 0.0
    for trade in trades:
        hours = float(trade["bars_held"]) * (STEP / 3600.0)
        intervals = int(hours // 8)
        notional = float(trade["entry_notional_usd"])
        entry_ts = int(trade["entry_ts"])
        exit_ts = int(trade["exit_ts"])
        for step in range(1, intervals + 1):
            payment = notional * rate
            cumulative += payment
            accruals.append(
                {
                    "ts": entry_ts + step * 8 * 3600,
                    "rate": rate,
                    "interval_hours": 8,
                    "payment_usd": round(payment, 6),
                    "cumulative_usd": round(cumulative, 6),
                    "source": "modelled",
                }
            )
        remainder = hours - intervals * 8
        if remainder > 0:
            payment = notional * rate * (remainder / 8.0)
            cumulative += payment
            accruals.append(
                {
                    "ts": exit_ts,
                    "rate": rate,
                    "interval_hours": round(remainder, 6),
                    "payment_usd": round(payment, 6),
                    "cumulative_usd": round(cumulative, 6),
                    "source": "modelled",
                }
            )
    accruals.sort(key=lambda row: row["ts"])
    return accruals


def liquidation_events(
    trades: list[dict[str, Any]],
    equity: list[dict[str, Any]],
    *,
    maintenance_rate: float,
) -> list[dict[str, Any]]:
    by_ts = {int(point["ts"]): float(point["equity_usd"]) for point in equity}
    events: list[dict[str, Any]] = []
    for trade in trades:
        if trade["exit_reason"] != ExitReason.LIQUIDATION.value:
            continue
        notional = float(trade["entry_notional_usd"])
        events.append(
            {
                "ts": int(trade["exit_ts"]),
                "price": float(trade["exit_price"]),
                "reason": "maintenanceMargin",
                "loss_usd": round(abs(min(float(trade["pnl_usd"]), 0.0)), 6),
                "equity_after_usd": round(by_ts.get(int(trade["exit_ts"]), 0.0), 6),
                "maintenance_margin_usd": round(notional * maintenance_rate, 6),
            }
        )
    return events


def enrich(
    payload: dict[str, Any],
    *,
    maintenance_rate: float,
    borrow_rate_bps_per_day: float,
) -> dict[str, Any]:
    trades = payload["trades"]
    equity = payload["equity"]
    metrics = dict(payload["metrics"])

    accruals = funding_accruals(trades, borrow_rate_bps_per_day=borrow_rate_bps_per_day)
    net_funding = round(sum(float(row["payment_usd"]) for row in accruals), 6)
    liquidations = liquidation_events(trades, equity, maintenance_rate=maintenance_rate)
    used = leverage_used(trades, equity)

    short_trades = [trade for trade in trades if trade["side"] == PositionSide.SHORT.value]
    if short_trades:
        short_pnl = sum(float(trade["pnl_usd"]) for trade in short_trades)
        short_wins = sum(1 for trade in short_trades if float(trade["pnl_usd"]) > 0)
        metrics["short_attribution"] = {
            "trade_count": len(short_trades),
            "pnl_usd": round(short_pnl, 6),
            "win_rate": round(short_wins / len(short_trades), 6),
            "contribution_to_total_return": round(short_pnl / INITIAL_EQUITY, 6),
        }

    metrics["net_funding_usd"] = net_funding
    metrics["funding_cost_bps"] = round(net_funding / INITIAL_EQUITY * 10_000.0, 6)
    metrics["liquidation_count"] = len(liquidations)
    metrics["min_margin_ratio"] = 1.0
    metrics["max_leverage_used"] = used
    metrics["time_in_liquidation_risk"] = 0.0

    payload["metrics"] = metrics
    payload["positions"] = positions_from_trades(
        trades, equity, maintenance_rate=maintenance_rate
    )
    payload["funding_accruals"] = accruals
    payload["liquidations"] = liquidations
    payload["_proposed"] = PROPOSED
    return payload


def run(
    *,
    run_id: str,
    strategy: Strategy,
    pool_id: str,
    candles: list[Candle],
    risk: RiskConfig,
    cache: CandleCache,
    store: RunStore,
) -> dict[str, Any]:
    cache.upsert_candles(pool_id, BASE_TF, candles)
    outcome = single_pool_run(
        strategy=strategy,
        pool_id=pool_id,
        candles=candles,
        store=store,
        initial_equity_usd=INITIAL_EQUITY,
        costs=CostModel(),
        risk=risk,
        allocation=AllocationConfig(
            policy=AllocationPolicy.LIQUIDITY_FIRST, liquidity_lookback_bars=500
        ),
        nonce=run_id,
    )
    manifest = outcome.manifest.model_dump(mode="json")
    payload = json.loads(json.dumps(outcome.payload))
    envelope = {
        "run_id": run_id,
        "manifest": manifest,
        "result": payload,
        "_proposed": PROPOSED,
    }
    return envelope


def main() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    connection = connect(Path(os.environ["DB_PATH"]))
    cache = CandleCache(connection)
    store = RunStore(connection)

    addresses = {
        "bonk": base58(1),
        "wif": base58(2),
        "popcat": base58(3),
        "jup": base58(4),
        "mew": base58(5),
        "slerf": base58(6),
        "sol": base58(7),
    }
    pools = {
        "bonk": PoolMeta(
            pool_id=f"solana_{addresses['bonk']}",
            network="solana",
            address=addresses["bonk"],
            dex="raydium",
            base_token=base58(11),
            quote_token=base58(12),
            base_symbol="BONK",
            quote_symbol="SOL",
            name="BONK/SOL",
            created_at=START_TS - 120 * 86_400,
            reserve_usd=420_000.0,
            volume_h24_usd=310_000.0,
        ),
        "wif": PoolMeta(
            pool_id=f"solana_{addresses['wif']}",
            network="solana",
            address=addresses["wif"],
            dex="orca",
            base_token=base58(13),
            quote_token=base58(14),
            base_symbol="WIF",
            quote_symbol="SOL",
            name="WIF/SOL",
            created_at=START_TS - 180 * 86_400,
            reserve_usd=88_000.0,
            volume_h24_usd=12_000.0,
        ),
        "popcat": PoolMeta(
            pool_id=f"solana_{addresses['popcat']}",
            network="solana",
            address=addresses["popcat"],
            dex="raydium",
            base_token=base58(15),
            quote_token=base58(16),
            base_symbol="POPCAT",
            quote_symbol="SOL",
            name="POPCAT/SOL",
            created_at=START_TS - 200 * 86_400,
            reserve_usd=210_000.0,
            volume_h24_usd=90_000.0,
        ),
        "jup": PoolMeta(
            pool_id=f"solana_{addresses['jup']}",
            network="solana",
            address=addresses["jup"],
            dex="meteora",
            base_token=base58(17),
            quote_token=base58(18),
            base_symbol="JUP",
            quote_symbol="SOL",
            name="JUP/SOL",
            created_at=START_TS - 240 * 86_400,
            reserve_usd=640_000.0,
            volume_h24_usd=520_000.0,
        ),
        "mew": PoolMeta(
            pool_id=f"solana_{addresses['mew']}",
            network="solana",
            address=addresses["mew"],
            dex="orca",
            base_token=base58(19),
            quote_token=base58(20),
            base_symbol="MEW",
            quote_symbol="SOL",
            name="MEW/SOL",
            created_at=START_TS - 300 * 86_400,
            reserve_usd=5_000.0,
            volume_h24_usd=0.0,
        ),
        "slerf": PoolMeta(
            pool_id=f"solana_{addresses['slerf']}",
            network="solana",
            address=addresses["slerf"],
            dex="raydium",
            base_token=base58(21),
            quote_token=base58(22),
            base_symbol="SLERF",
            quote_symbol="SOL",
            name="SLERF/SOL",
            created_at=START_TS - 400 * 86_400,
            reserve_usd=None,
            volume_h24_usd=None,
        ),
        "sol": PoolMeta(
            pool_id=f"solana_{addresses['sol']}",
            network="solana",
            address=addresses["sol"],
            dex="orca",
            base_token=base58(23),
            quote_token=base58(24),
            base_symbol="SOL",
            quote_symbol="USDC",
            name="SOL/USDC",
            created_at=START_TS - 600 * 86_400,
            reserve_usd=62_000_000.0,
            volume_h24_usd=384_000_000.0,
        ),
    }
    for pool in pools.values():
        cache.upsert_pool(pool)

    wavy = wavy_series()
    dying = dying_series()
    crash = crash_series()
    declining = declining_series()

    cache.upsert_candles(pools["bonk"].pool_id, BASE_TF, wavy)
    cache.upsert_candles(pools["wif"].pool_id, BASE_TF, dying)
    cache.upsert_candles(pools["popcat"].pool_id, BASE_TF, crash)
    cache.upsert_candles(pools["jup"].pool_id, BASE_TF, declining)
    cache.upsert_candles(pools["sol"].pool_id, BASE_TF, crash)

    long_3x = margin_risk(3.0, profile="fixture-long-3x")
    long_15x = margin_risk(15.0, profile="fixture-long-15x")
    short_3x = margin_risk(3.0, profile="fixture-short-3x")

    runs: dict[str, dict[str, Any]] = {}
    runs["synthetic"] = run(
        run_id="run-synthetic",
        strategy=long_strategy(name="Trend pullback, 3x", fixed_usd=24_000.0, stop_pct=8.0),
        pool_id=pools["bonk"].pool_id,
        candles=wavy,
        risk=long_3x,
        cache=cache,
        store=store,
    )
    runs["dead"] = run(
        run_id="run-dead-pool",
        strategy=long_strategy(name="Trend pullback, dead pool", fixed_usd=24_000.0, stop_pct=12.0),
        pool_id=pools["wif"].pool_id,
        candles=dying,
        risk=long_3x,
        cache=cache,
        store=store,
    )
    runs["liquidation"] = run(
        run_id="run-liquidation",
        strategy=long_strategy(name="Trend pullback, 15x", fixed_usd=150_000.0, stop_pct=50.0),
        pool_id=pools["sol"].pool_id,
        candles=crash,
        risk=long_15x,
        cache=cache,
        store=store,
    )
    runs["short"] = run(
        run_id="run-short",
        strategy=short_strategy(),
        pool_id=pools["jup"].pool_id,
        candles=declining,
        risk=short_3x,
        cache=cache,
        store=store,
    )

    for key, envelope in runs.items():
        trades = envelope["result"]["trades"]
        if not trades:
            fail(f"{key} produced no trades, so the screen would be empty")
        envelope["result"] = enrich(
            envelope["result"],
            maintenance_rate=float(envelope["manifest"]["risk_config"]["maintenance_margin_pct"]) / 100.0,
            borrow_rate_bps_per_day=float(
                envelope["manifest"]["risk_config"]["borrow_rate_bps_per_day"]
            ),
        )

    if not any(
        trade["exit_reason"] == ExitReason.POOL_ENDED.value
        for trade in runs["dead"]["result"]["trades"]
    ):
        fail("the dead-pool run has no poolEnded exit, so it does not demonstrate the feature")
    if not runs["liquidation"]["result"]["liquidations"]:
        fail("the liquidation run has no liquidation, so it does not demonstrate the feature")
    if not any(
        trade["side"] == PositionSide.SHORT.value
        for trade in runs["short"]["result"]["trades"]
    ):
        fail("the short run has no short trades")

    write_json("run-synthetic.json", runs["synthetic"])
    write_json("run-dead-pool.json", runs["dead"])
    write_json("run-liquidation.json", runs["liquidation"])
    write_json("run-short.json", runs["short"])

    # Universe -------------------------------------------------------------
    criteria = UniverseCriteria(
        network="solana",
        dexes=("raydium", "orca", "meteora"),
        created_after=START_TS - 500 * 86_400,
        created_before=START_TS,
        min_liquidity_usd_seen=0.0,
        max_pools=200,
        include_dead_pools=True,
    )
    universe = make_universe(criteria, [pool.pool_id for pool in pools.values()])
    document = universe_document(universe, list(pools.values()))

    last_bars = {
        pool_id: (bars[-1].ts if bars else None)
        for pool_id, bars in {
            pools["bonk"].pool_id: wavy,
            pools["wif"].pool_id: dying,
            pools["popcat"].pool_id: crash,
            pools["jup"].pool_id: declining,
            pools["sol"].pool_id: crash,
            pools["mew"].pool_id: [],
            pools["slerf"].pool_id: [],
        }.items()
    }
    now = max(ts for ts in last_bars.values() if ts is not None) + 2 * 86_400
    activity = split_by_activity(last_bars, now=now, active_within_days=7)
    status_by_pool = {
        **{pool_id: "alive" for pool_id in activity.alive},
        **{pool_id: "dead" for pool_id in activity.dead},
        **{pool_id: "unknown" for pool_id in activity.unknown},
    }
    dead_while_open = 1 if any(
        trade["exit_reason"] == ExitReason.POOL_ENDED.value
        for trade in runs["dead"]["result"]["trades"]
    ) else 0

    quality_by_pool = {
        pools["bonk"].pool_id: candle_quality(wavy, BASE_TF),
        pools["wif"].pool_id: candle_quality(dying, BASE_TF),
        pools["popcat"].pool_id: candle_quality(crash, BASE_TF),
        pools["jup"].pool_id: candle_quality(declining, BASE_TF),
        pools["sol"].pool_id: candle_quality(crash, BASE_TF),
    }

    rows = []
    for row in document["pools"]:
        pool_id = str(row["pool_id"])
        last_bar = last_bars[pool_id]
        status = status_by_pool[pool_id]
        enriched_row = dict(row)
        enriched_row["last_bar_ts"] = last_bar
        enriched_row["status"] = status
        enriched_row["died_at"] = (
            last_bar + STEP if status == "dead" and last_bar is not None else None
        )
        enriched_row["quality"] = quality_by_pool.get(pool_id)
        rows.append(enriched_row)

    document["pools"] = rows
    document["activity"] = {
        "alive": len(activity.alive),
        "dead": len(activity.dead),
        "unknown": len(activity.unknown),
        "dead_while_open": dead_while_open,
        "active_within_days": 7,
    }
    document["fixture"] = PROVENANCE
    write_json("universe.json", document)
    write_json(
        "pools.json",
        {"fixture": PROVENANCE, "pools": rows},
    )
    write_json(
        "candles.json",
        {
            "fixture": PROVENANCE,
            "pool_id": pools["bonk"].pool_id,
            "timeframe": BASE_TF.value,
            "candles": [asdict(bar) for bar in wavy],
        },
    )

    # Runs list ------------------------------------------------------------
    summaries = []
    for key, envelope in runs.items():
        manifest = envelope["manifest"]
        result = envelope["result"]
        strategy_doc = json.loads(manifest["strategy"])
        trades = result["trades"]
        sides = {trade["side"] for trade in trades}
        direction = "both" if sides == {"long", "short"} else ("short" if sides == {"short"} else "long")
        summaries.append(
            {
                "id": envelope["run_id"],
                "created_at": int(manifest["finished_at"]),
                "strategy_name": strategy_doc["name"],
                "strategy_version": strategy_doc["version"],
                "direction": direction,
                "leverage": leverage_used(trades, result["equity"]),
                "universe_id": universe.id,
                "universe_hash": universe.universe_hash,
                "result_hash": manifest["result_hash"],
                "total_return": result["metrics"]["total_return"],
                "max_drawdown_fraction": result["metrics"]["max_drawdown_fraction"],
                "out_of_sample_return": next(
                    segment["total_return"]
                    for segment in result["splits"]["segments"]
                    if segment["name"] == "outOfSample"
                ),
                "liquidation_count": result["metrics"]["liquidation_count"],
                "anchored": False,
                "anchor_signature": None,
                "status": "succeeded",
            }
        )
    summaries.sort(key=lambda row: row["created_at"], reverse=True)
    write_json("runs-list.json", {"fixture": PROVENANCE, "runs": summaries})

    # Indicators -----------------------------------------------------------
    indicators = []
    for name in names():
        spec = REGISTRY[name]
        dumped = spec.model_dump(mode="json")
        dumped["component_outputs"] = list(spec.component_outputs)
        indicators.append(dumped)
    write_json("indicators.json", {"fixture": PROVENANCE, "indicators": indicators})

    # Risk presets ---------------------------------------------------------
    presets = [
        {
            "id": "conservative",
            "name": "Conservative, spot",
            "description": "No leverage, no shorts, 0.25% risk per trade. The shipped default.",
            "config": risk_config_document(RiskConfig()),
        },
        {
            "id": "long-short-3x",
            "name": "Long and short, 3x",
            "description": "Margin profile with 3x cap, shorts allowed, 5% maintenance margin.",
            "config": risk_config_document(long_3x),
        },
        {
            "id": "aggressive-10x",
            "name": "Aggressive, 10x",
            "description": "10x cap with a wider leverage ceiling. Shown to make the cost visible, not recommended.",
            "config": risk_config_document(margin_risk(10.0, profile="fixture-aggressive-10x")),
        },
    ]
    write_json(
        "risk-presets.json",
        {"fixture": PROVENANCE, "_proposed": PROPOSED, "presets": presets},
    )

    # Risk events ----------------------------------------------------------
    liquidation_trade = next(
        (
            trade
            for trade in runs["liquidation"]["result"]["trades"]
            if trade["exit_reason"] == ExitReason.LIQUIDATION.value
        ),
        None,
    )
    if liquidation_trade is None:
        fail("no liquidation trade to build a risk event from")
    liquidation_event = runs["liquidation"]["result"]["liquidations"][0]
    maintenance_usd = float(liquidation_event["maintenance_margin_usd"])
    equity_after_usd = float(liquidation_event["equity_after_usd"])
    risk_events = {
        "fixture": PROVENANCE,
        "_proposed": PROPOSED,
        "run_id": runs["liquidation"]["run_id"],
        "session_id": None,
        "events": [
            {
                "seq": 1,
                "ts": int(liquidation_trade["entry_ts"]),
                "run_id": runs["liquidation"]["run_id"],
                "session_id": None,
                "pool_id": liquidation_trade["pool_id"],
                "rule": "maxLeverage",
                "severity": "warning",
                "observed": float(
                    runs["liquidation"]["result"]["metrics"]["max_leverage_used"]
                ),
                "limit": 15.0,
                "action": "accepted at the cap",
                "detail": "The position was sized to the leverage ceiling, leaving a thin maintenance buffer.",
                "state_after": "ACTIVE",
            },
            {
                "seq": 2,
                "ts": int(liquidation_trade["exit_ts"]),
                "run_id": runs["liquidation"]["run_id"],
                "session_id": None,
                "pool_id": liquidation_trade["pool_id"],
                "rule": "maintenanceMargin",
                "severity": "liquidation",
                "observed": round(equity_after_usd / maintenance_usd, 4)
                if maintenance_usd > 0
                else 0.0,
                "limit": 1.0,
                "action": "liquidated at the bar",
                "detail": (
                    "Equity fell to "
                    f"{equity_after_usd:.2f} USD against "
                    f"{maintenance_usd:.2f} USD of maintenance before the stop was reached."
                ),
                "state_after": "ACTIVE",
            },
        ],
    }
    write_json("risk-events.json", risk_events)

    # Paper session --------------------------------------------------------
    short_last = runs["short"]["result"]["trades"][-1]
    liquidation_equity = runs["liquidation"]["result"]["metrics"]["final_equity_usd"]
    paper_positions = [
        {
            "pool_id": short_last["pool_id"],
            "entry_ts": int(short_last["entry_ts"]),
            "exit_ts": None,
            "side": "short",
            "quantity": float(short_last["quantity"]),
            "entry_price": float(short_last["entry_price"]),
            "exit_price": None,
            "notional_usd": float(short_last["entry_notional_usd"]),
            "margin_usd": round(float(short_last["entry_notional_usd"]) / 3.0, 2),
            "leverage": 3.0,
            "margin_mode": "isolated",
            "maintenance_margin_rate": 0.05,
            "liquidation_price": liquidation_price(
                float(short_last["entry_price"]), 3.0, 0.05, "short"
            ),
            "funding_accrued_usd": 0.0,
            "distance_to_liquidation": distance_to_liquidation(
                float(short_last["entry_price"]),
                liquidation_price(float(short_last["entry_price"]), 3.0, 0.05, "short"),
            ),
            "pnl_usd": None,
        },
        {
            "pool_id": pools["popcat"].pool_id,
            "entry_ts": int(short_last["entry_ts"]) + 3_600,
            "exit_ts": None,
            "side": "long",
            "quantity": 1_000.0,
            "entry_price": round(float(crash[-1].c), 8),
            "exit_price": None,
            "notional_usd": round(1_000.0 * float(crash[-1].c), 6),
            "margin_usd": round(1_000.0 * float(crash[-1].c) / 2.0, 2),
            "leverage": 2.0,
            "margin_mode": "isolated",
            "maintenance_margin_rate": 0.05,
            "liquidation_price": liquidation_price(float(crash[-1].c), 2.0, 0.05, "long"),
            "funding_accrued_usd": 0.0,
            "distance_to_liquidation": distance_to_liquidation(
                float(crash[-1].c),
                liquidation_price(float(crash[-1].c), 2.0, 0.05, "long"),
            ),
            "pnl_usd": None,
        },
    ]
    paper_session = {
        "fixture": PROVENANCE,
        "_proposed": PROPOSED,
        "id": "paper-session-1",
        "status": "running",
        "started_at": int(short_last["exit_ts"]) + 900,
        "uptime_seconds": 86_400,
        "last_tick_at": int(short_last["exit_ts"]) + 900 + 86_400,
        "feed": {
            "status": "fresh",
            "last_bar_ts": int(short_last["exit_ts"]),
            "age_seconds": 240,
        },
        "next_bar_at": int(short_last["exit_ts"]) + 900,
        "initial_equity_usd": INITIAL_EQUITY,
        "equity_usd": round(INITIAL_EQUITY * 1.062, 2),
        "positions": paper_positions,
        "funding_accrued_usd": -3.42,
        "risk_state": "ACTIVE",
        "replay": {"verified": True, "bars": 288, "trades": 3, "first_difference": None},
        "strategy_name": "Short the break",
        "strategy_version": "1.0.0",
        "direction": "short",
        "leverage": 3.0,
        "margin_mode": "isolated",
        "pools": [pools["jup"].pool_id, pools["popcat"].pool_id],
        "funding": {
            "model": "fixedRate",
            "rate_per_8h": 0.000333,
            "interval_hours": 8,
            "source": "modelled",
        },
    }
    write_json("paper-session.json", paper_session)

    paper_events = {
        "fixture": PROVENANCE,
        "_proposed": PROPOSED,
        "session_id": "paper-session-1",
        "events": [
            {
                "ts": paper_session["started_at"],
                "kind": "system",
                "message": "Session started on closed 15m bars.",
                "detail": "2 pools, 3x cap, short allowed.",
                "severity": "info",
            },
            {
                "ts": paper_session["started_at"] + 3_600,
                "kind": "entry",
                "message": "Short opened on JUP/SOL.",
                "detail": "Signal crossed below the 20 period average.",
                "severity": "info",
            },
            {
                "ts": paper_session["started_at"] + 7_200,
                "kind": "funding",
                "message": "Modelled funding accrued.",
                "detail": "0.0333% per 8h on 24,000 USD notional.",
                "severity": "info",
            },
            {
                "ts": paper_session["started_at"] + 10_800,
                "kind": "risk",
                "message": "Long position is close to liquidation.",
                "detail": "4.5% of price remains before the maintenance requirement.",
                "severity": "warning",
            },
            {
                "ts": paper_session["started_at"] + 43_200,
                "kind": "feed",
                "message": "Feed is fresh.",
                "detail": "Last closed bar is 4 minutes old.",
                "severity": "info",
            },
        ],
    }
    write_json("paper-events.json", paper_events)

    print(
        "generated "
        f"{len(runs)} runs, 1 universe, {len(rows)} pools, {len(indicators)} indicators, "
        f"paper session at equity {liquidation_equity:.2f} (liquidation run final)"
    )
    connection.close()


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
