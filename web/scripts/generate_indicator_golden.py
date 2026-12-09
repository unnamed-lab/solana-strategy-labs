#!/usr/bin/env python3
"""Write the indicator golden file the web chart is tested against.

The chart computes indicators in TypeScript so it can redraw on a wheel event
without a network round trip. The engine stays the authority, so this script
runs the real registry over deterministic bars and records every output. The
vitest parity test compares the TypeScript maths to this file value by value.

Nothing here is market data. The bars are a seeded walk, labelled as synthetic,
and they exist only to pin the formulas.

Run it with `pnpm --dir web fixtures:indicators`.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "web" / "tests" / "fixtures" / "indicator-golden.json"

sys.path[:0] = [
    str(ROOT / "backend" / "src"),
    str(ROOT / "backend"),
]

from strategy_lab.ingest.models import Candle  # noqa: E402
from strategy_lab.strategy.registry import get, implementation_for, resolve_params  # noqa: E402

START = 1_788_220_800  # 2026-09-01T00:00:00Z, a 15m boundary.

CASES: list[tuple[str, dict[str, Any]]] = [
    ("sma", {"period": 20}),
    ("ema", {"period": 20}),
    ("ema_cross", {"fast": 12, "slow": 26}),
    ("ema_slope", {"period": 20}),
    ("macd", {"fast": 12, "slow": 26, "signal": 9}),
    ("adx", {"period": 14}),
    ("rsi", {"period": 14}),
    ("stoch", {"period": 14, "smoothing": 3}),
    ("atr", {"period": 14}),
    ("bbands", {"period": 20, "deviations": 2.0}),
    ("bollinger_pos", {"period": 20, "deviations": 2.0}),
    ("volSma", {"period": 20}),
    ("vwap", {"period": 20}),
    ("volume_spike", {"period": 20}),
    ("returns", {"period": 3}),
    ("donchian", {"period": 20}),
]


def walk_bars(count: int = 240, seed: int = 20_261_207) -> list[Candle]:
    rng = random.Random(seed)
    price = 0.4213
    bars: list[Candle] = []
    for index in range(count):
        drift = math.sin(index / 11.0) * 0.004
        shock = (rng.random() - 0.5) * 0.02
        open_price = price
        close = max(0.0001, open_price * (1.0 + drift + shock))
        high = max(open_price, close) * (1.0 + rng.random() * 0.01)
        low = min(open_price, close) * (1.0 - rng.random() * 0.01)
        volume = 1_000.0 + rng.random() * 5_000.0
        bars.append(
            Candle(
                ts=START + index * 900,
                o=open_price,
                h=high,
                l=low,
                c=close,
                v=volume,
                flags=0,
            )
        )
        price = close
    return bars


def flat_bars(count: int = 60) -> list[Candle]:
    return [
        Candle(ts=START + index * 900, o=1.0, h=1.0, l=1.0, c=1.0, v=100.0, flags=0)
        for index in range(count)
    ]


def short_bars(count: int = 12) -> list[Candle]:
    return [
        Candle(
            ts=START + index * 900,
            o=1.0 + index * 0.01,
            h=1.02 + index * 0.01,
            l=0.99 + index * 0.01,
            c=1.01 + index * 0.01,
            v=10.0,
            flags=0,
        )
        for index in range(count)
    ]


def serialise_bars(bars: list[Candle]) -> list[list[float]]:
    return [[bar.ts, bar.o, bar.h, bar.l, bar.c, bar.v] for bar in bars]


def compute(bars: list[Candle], name: str, overrides: dict[str, Any]) -> dict[str, list[float | None]]:
    spec = get(name)
    params = resolve_params(spec, overrides)
    implementation = implementation_for(spec)
    return implementation.batch(bars, params)


def main() -> None:
    series = {
        "walk": walk_bars(),
        "flat": flat_bars(),
        "short": short_bars(),
    }

    documents: list[dict[str, Any]] = []
    for series_name, bars in series.items():
        for name, overrides in CASES:
            outputs = compute(bars, name, overrides)
            documents.append(
                {
                    "series": series_name,
                    "name": name,
                    "params": resolve_params(get(name), overrides),
                    "outputs": outputs,
                }
            )

    payload = {
        "note": (
            "Generated from the Python registry by web/scripts/generate_indicator_golden.py. "
            "Bars are deterministic synthetic values, not market data."
        ),
        "start_ts": START,
        "series": {name: serialise_bars(bars) for name, bars in series.items()},
        "cases": documents,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    size = OUT.stat().st_size
    print(f"wrote {OUT.relative_to(ROOT)} ({size} bytes, {len(documents)} cases)")


if __name__ == "__main__":
    main()
