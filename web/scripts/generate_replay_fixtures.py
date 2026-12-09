#!/usr/bin/env python3
"""Capture dedicated synthetic replay fixtures through the real engine and store.

Run with `.venv/Scripts/python.exe -B web/scripts/generate_replay_fixtures.py`
from the repository root. No settings, environment file, runtime database or
network client is opened. Each scenario executes one complete recorded fold;
cost-sensitivity repeats are deliberately disabled, not invented afterwards.

The four 0.7.0 fixtures are historical evidence and are never regenerated here.
ReplayStore owns the descriptor, chunking, serialisation and integrity checks.
Its responses are exported verbatim, including fields awaiting web-contract
normalisation. A contract mismatch must fail the regression tests, not cause this
generator to discard recorded evidence or manufacture a replacement trace.
"""

from __future__ import annotations

import hashlib
import math
import os
import sqlite3
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "web" / "fixtures" / "replay" / "v1"
sys.path.insert(0, str(ROOT / "backend" / "src"))

from strategy_lab.engine.costs import CostModel  # noqa: E402
from strategy_lab.engine.manifest import Manifest  # noqa: E402
from strategy_lab.engine.replay_inputs import ReplayInputs, read_inputs  # noqa: E402
from strategy_lab.engine.replaystore import (  # noqa: E402
    ReplayStore,
    canonical_json,
    source_binding,
)
from strategy_lab.engine.runner import RunOutcome, single_pool_run  # noqa: E402
from strategy_lab.engine.runstore import RunStore  # noqa: E402
from strategy_lab.ingest.cache import CandleCache  # noqa: E402
from strategy_lab.ingest.models import Candle  # noqa: E402
from strategy_lab.risk.config import MarketMode, RiskConfig  # noqa: E402
from strategy_lab.store import connect  # noqa: E402
from strategy_lab.strategy.schema import Strategy  # noqa: E402
from strategy_lab.timeframes import Timeframe  # noqa: E402

# Recorder evidence contains heterogeneous, already validated finite JSON.
Document = dict[str, Any]
PROVENANCE = "synthetic, generated 2026-12-07 by generate_replay_fixtures.py"
GENERATED_AT = int(datetime(2026, 12, 7, tzinfo=UTC).timestamp())
START_TS = 1_788_220_800
BASE_TIMEFRAME = Timeframe.M15
INITIAL_EQUITY_USD = 10_000.0
MAX_FILE_BYTES = 2 * 1024 * 1024
LEGACY_FILES = (
    "run-synthetic.json",
    "run-dead-pool.json",
    "run-short.json",
    "run-liquidation.json",
)


@dataclass(frozen=True)
class Scenario:
    run_id: str
    pool_id: str
    label: str
    candles: tuple[Candle, ...]
    strategy: Strategy
    risk: RiskConfig


class FixtureRunStore(RunStore):
    """Bind the public fixture id before the normal store seals its sidecar.

    Runner ids normally include a nonce hash. A fixture needs an addressable name;
    only that storage key and risk-log foreign key change. The manifest, result,
    trace and every financial value pass through unchanged to RunStore.save.
    """

    def __init__(self, connection: sqlite3.Connection, fixture_id: str) -> None:
        super().__init__(connection)
        self.fixture_id = fixture_id

    def save(
        self,
        run_id: str,
        manifest: Manifest,
        result: Document,
        *,
        owner: str | None = None,
        label: str | None = None,
        risk_events: Sequence[Mapping[str, Any]] = (),
        replay_trace: Document | None = None,
        replay_source: ReplayInputs | None = None,
        replay_unavailable_reason: str | None = None,
    ) -> None:
        super().save(
            self.fixture_id,
            manifest,
            result,
            owner=owner,
            label=label,
            risk_events=[{**event, "run_id": self.fixture_id} for event in risk_events],
            replay_trace=replay_trace,
            replay_source=replay_source,
            replay_unavailable_reason=replay_unavailable_reason,
        )


def candles_from_closes(
    closes: Sequence[float], *, volume: float = 4_000_000.0, spread: float = 0.002
) -> tuple[Candle, ...]:
    rows = []
    for index, close in enumerate(closes):
        opening = closes[index - 1] if index else close
        rows.append(
            Candle(
                ts=START_TS + index * BASE_TIMEFRAME.seconds,
                o=round(opening, 8),
                h=round(max(opening, close) * (1 + spread), 8),
                l=round(min(opening, close) * (1 - spread), 8),
                c=round(close, 8),
                v=round(volume * (1 + 0.12 * math.sin(index / 9)), 4),
            )
        )
    return tuple(rows)


def wave_candles(*, declining: bool = False) -> tuple[Candle, ...]:
    return candles_from_closes(
        [
            2.0
            + (-0.0012 if declining else 0.0005) * index
            + 0.14 * math.sin(index / 12)
            + 0.045 * math.sin(index / 3)
            for index in range(384)
        ]
    )


def spot_candles() -> tuple[Candle, ...]:
    """Two declared synthetic lower wicks exercise the static stop path."""
    bars = list(wave_candles())
    for index in (64, 364):
        bars[index] = replace(bars[index], l=round(bars[index].l * 0.94, 8))
    return tuple(bars)


def liquidation_candles() -> tuple[Candle, ...]:
    """Synthetic capacity and a drop, not a claim about an actual market."""
    closes = [2.0] * 200
    closes.extend(2.0 - 0.0075 * (index + 1) for index in range(20))
    closes.extend([1.85] * 20)
    closes.extend([1.90, 1.90, 1.84])
    closes.extend(1.84 + 0.003 * math.sin(index / 5) for index in range(77))
    return candles_from_closes(closes, volume=8_000_000.0)


def strategy(
    *,
    name: str,
    notional: float,
    short: bool = False,
    liquidation: bool = False,
    trail_pct: float = 5.0,
    target_r: float = 2.0,
) -> Strategy:
    condition = {
        "left": {"price": "close"},
        "op": "crossesBelow" if short else "crossesAbove",
        "right": {"ind": "sma", "period": 20},
    }
    document: Document = {
        "schema": "strategy/v1",
        "name": name,
        "version": "1.0.0",
        "baseTimeframe": BASE_TIMEFRAME.value,
        "entry": condition,
        "exit": {
            "left": {"price": "close"},
            "op": "crossesAbove" if short else "crossesBelow",
            "right": {"ind": "sma", "period": 40},
        },
        "stops": {
            "stopLoss": {"type": "percent", "pct": 50 if liquidation else 3},
            "takeProfit": {"type": "rMultiple", "r": target_r},
            "trailing": None if liquidation else {"type": "percent", "pct": trail_pct},
            "maxHoldBars": 96,
        },
        "sizing": {"type": "fixedUsd", "usd": notional},
    }
    if short:
        document["entry"] = {"left": {"price": "close"}, "op": ">", "right": 1_000_000_000.0}
        document["shortEntry"] = condition
    return Strategy.model_validate(document)


def scenario_risk(*, name: str, leverage: float = 1, short: bool = False) -> RiskConfig:
    """Explicit synthetic test assumptions, not the shipped conservative preset."""
    return RiskConfig(
        profile=name,
        market_mode=MarketMode.SPOT if leverage == 1 else MarketMode.MARGIN,
        max_leverage=leverage,
        allow_short=short,
        risk_per_trade_pct=1.0,
        max_open_stop_risk_pct=100.0,
        daily_loss_limit_pct=100.0,
        weekly_loss_limit_pct=100.0,
        max_drawdown_pct=100.0,
        max_gross_exposure_pct=100.0,
        max_symbol_notional_pct=100.0,
        max_correlated_group_risk_pct=100.0,
        max_positions=1,
        borrow_rate_bps_per_day=10.0,
    )


def scenarios() -> tuple[Scenario, ...]:
    definitions = (
        ("spot", 1.0, 6_000.0),
        ("margin", 3.0, 24_000.0),
        ("short", 3.0, 24_000.0),
        ("liquidation", 15.0, 150_000.0),
    )
    return tuple(
        Scenario(
            run_id=f"run-replay-{name}",
            pool_id=f"synthetic-replay-{name}",
            label=f"Synthetic replay: {name}",
            candles=(
                liquidation_candles()
                if name == "liquidation"
                else spot_candles()
                if name == "spot"
                else wave_candles(declining=name == "short")
            ),
            strategy=strategy(
                name=f"Synthetic replay: {name}",
                notional=notional,
                short=name == "short",
                liquidation=name == "liquidation",
                trail_pct=2.0 if name == "margin" else 5.0,
                target_r=6.0 if name == "margin" else 2.0,
            ),
            risk=scenario_risk(
                name=f"synthetic-replay-{name}", leverage=leverage, short=name == "short"
            ),
        )
        for name, leverage, notional in definitions
    )


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_artifact(
    connection: sqlite3.Connection, scenario: Scenario, outcome: RunOutcome
) -> tuple[Document, list[Document], Document]:
    store = RunStore(connection)
    stored = store.get(scenario.run_id)
    require(stored is not None, f"{scenario.run_id}: no stored run")
    if stored is None:
        raise ValueError("the stored run disappeared")
    require(stored.manifest == outcome.manifest, "the store changed the canonical manifest")
    require(stored.result == outcome.payload, "the store changed the canonical result")
    require(
        stored.risk_events
        == tuple(event.document(run_id=scenario.run_id) for event in outcome.risk_events),
        "the store changed the engine risk log",
    )
    connection.execute("BEGIN")
    try:
        source = read_inputs(connection, outcome.manifest)
        require(source.candles[scenario.pool_id] == scenario.candles, "source candles changed")
        replay = ReplayStore(connection)
        descriptor = replay.descriptor(scenario.run_id)
        require(descriptor["status"] == "ready", f"replay unavailable: {descriptor['reason']}")
        require(descriptor["data_origin"] == "synthetic", "synthetic provenance was lost")
        require(descriptor["trace_origin"] == "recorded", "the engine trace was not recorded")
        require(
            descriptor["source_binding"]
            == source_binding(stored.manifest, stored.result, stored.risk_events),
            "the sidecar is not bound to the stored source documents",
        )
        chunks = [
            replay.frames(
                scenario.run_id,
                artifact_hash=descriptor["artifact_hash"],
                start=chunk["start_frame"],
            )
            for chunk in descriptor["chunks"]
        ]
    finally:
        connection.execute("ROLLBACK")
    frames = [frame for chunk in chunks for frame in chunk["frames"]]
    events = [event for chunk in chunks for event in chunk["events"]]
    verify_trace(scenario, outcome, frames, events)
    risk_document = {
        "fixture": PROVENANCE,
        "run_id": scenario.run_id,
        "state": outcome.result.risk_state.value,
        "events": list(stored.risk_events),
    }
    return descriptor, chunks, risk_document


def verify_trace(
    scenario: Scenario, outcome: RunOutcome, frames: list[Document], events: list[Document]
) -> None:
    payload = outcome.payload
    require(len(frames) == len(scenario.candles), "a candle frame was omitted")
    for frame, point in zip(frames, payload["equity"], strict=True):
        require(frame["ts"] == point["ts"], "equity timestamp drift")
        for key in ("cash_usd", "position_usd", "equity_usd"):
            require(
                frame["account"][key] == point[key], f"frame {frame['frame_index']}: {key} drift"
            )
    final = frames[-1]["account"]
    metrics = payload["metrics"]
    for key in ("fees_usd", "slippage_usd", "financing_usd", "max_drawdown_fraction"):
        require(final[key] == metrics[key], f"terminal {key} drift")
    require(final["equity_usd"] == metrics["final_equity_usd"], "terminal equity drift")
    require(final["completed_trades"] == metrics["trade_count"], "terminal trade count drift")
    require(final["risk_state"] == outcome.result.risk_state.value, "terminal risk state drift")
    require(not frames[-1]["positions"], "terminal position was not closed")
    exits = [event for event in events if event["kind"] in {"exit", "liquidation"}]
    require(
        [event["evidence"]["trade"] for event in exits] == payload["trades"], "trade trace drift"
    )
    risk = [event["evidence"]["risk_event"] for event in events if event["kind"] == "riskState"]
    require(
        risk
        == [
            {
                key: value
                for key, value in event.document(run_id=None).items()
                if key not in {"run_id", "session_id"}
            }
            for event in outcome.risk_events
        ],
        "risk trace drift",
    )
    require(bool(exits), f"{scenario.run_id}: the scenario produced no trades")
    if scenario.run_id == "run-replay-spot":
        require(all(frame["account"]["cash_usd"] >= 0 for frame in frames), "spot borrowed cash")
        require(final["financing_usd"] == 0, "spot paid synthetic borrow interest")
    else:
        require(final["financing_usd"] > 0, "the margin scenario did not borrow")
    if scenario.run_id == "run-replay-short":
        require(
            all(trade["side"] == "short" for trade in payload["trades"]), "short fixture went long"
        )
    if scenario.run_id == "run-replay-liquidation":
        require(any(event["kind"] == "liquidation" for event in exits), "no actual liquidation")


def summary(scenario: Scenario, outcome: RunOutcome) -> Document:
    metrics = outcome.payload["metrics"]
    return {
        "id": scenario.run_id,
        "label": scenario.label,
        "created_at": outcome.manifest.started_at,
        "strategy_name": scenario.strategy.name,
        "strategy_version": scenario.strategy.version,
        "direction": "short" if scenario.strategy.short_entry is not None else "long",
        "leverage": scenario.risk.max_leverage,
        "universe_id": None,
        "universe_hash": outcome.manifest.universe_hash,
        "result_hash": outcome.manifest.result_hash,
        "total_return": metrics["total_return"],
        "max_drawdown_fraction": metrics["max_drawdown_fraction"],
        "out_of_sample_return": next(
            segment["total_return"]
            for segment in outcome.payload["splits"]["segments"]
            if segment["name"] == "outOfSample"
        ),
        "liquidation_count": metrics["liquidation_count"],
        "anchored": False,
        "anchor_signature": None,
        "status": "succeeded",
    }


def legacy_hashes() -> dict[str, str]:
    return {
        name: hashlib.sha256((ROOT / "web" / "fixtures" / name).read_bytes()).hexdigest()
        for name in LEGACY_FILES
    }


def main() -> None:
    before = legacy_hashes()
    documents: dict[Path, Document] = {}
    summaries = []
    exit_reasons = set()
    temporary_root = (
        Path(os.environ["LOCALAPPDATA"]) / "Temp" / "opencode" if os.name == "nt" else None
    )
    with tempfile.TemporaryDirectory(prefix="synthetic-replay-", dir=temporary_root) as directory:
        connection = connect(Path(directory) / "replay-fixtures.sqlite")
        try:
            cache = CandleCache(connection, clock=lambda: GENERATED_AT)
            for scenario in scenarios():
                cache.upsert_candles(scenario.pool_id, BASE_TIMEFRAME, scenario.candles)
                outcome = single_pool_run(
                    strategy=scenario.strategy,
                    pool_id=scenario.pool_id,
                    candles=scenario.candles,
                    store=FixtureRunStore(connection, scenario.run_id),
                    initial_equity_usd=INITIAL_EQUITY_USD,
                    costs=CostModel(),
                    risk=scenario.risk,
                    multipliers=(),
                    label=scenario.label,
                    clock=lambda: GENERATED_AT,
                    code_state=(None, True),
                    nonce=scenario.run_id,
                    record_replay=True,
                    data_origin="synthetic",
                )
                descriptor, chunks, risk = read_artifact(connection, scenario, outcome)
                target = Path(scenario.run_id)
                # The run envelope is parsed by the same strict client schema as a
                # live run, so provenance lives in runs-list.json and the
                # descriptor instead of a fixture-only key the client would drop.
                documents[target / "run.json"] = {
                    "run_id": scenario.run_id,
                    "manifest": outcome.manifest.model_dump(mode="json"),
                    "result": outcome.payload,
                }
                documents[target / "descriptor.json"] = descriptor
                documents[target / "risk-events.json"] = risk
                for chunk_index, chunk in enumerate(chunks):
                    documents[target / f"chunk-{chunk_index}.json"] = chunk
                summaries.append(summary(scenario, outcome))
                exit_reasons.update(trade.exit_reason.value for trade in outcome.result.trades)
                print(
                    f"{scenario.run_id}: {descriptor['frame_count']} frames, "
                    f"{descriptor['event_count']} events, {len(chunks)} chunks, "
                    f"{outcome.result.metrics.trade_count} trades; "
                    f"result {outcome.manifest.result_hash[:12]}"
                )
        finally:
            connection.close()
    documents[Path("runs-list.json")] = {"fixture": PROVENANCE, "runs": summaries}
    require(
        {"stopLoss", "takeProfit", "trailingStop", "liquidation"} <= exit_reasons,
        f"synthetic scenarios missed an execution path: {sorted(exit_reasons)}",
    )
    encoded = {
        name: (canonical_json(document) + "\n").encode() for name, document in documents.items()
    }
    require(
        all(len(text) <= MAX_FILE_BYTES for text in encoded.values()), "a fixture exceeds 2 MiB"
    )
    require(before == legacy_hashes(), "a legacy fixture changed during generation")
    written = 0
    for name, text in encoded.items():
        path = OUTPUT / name
        if path.exists() and path.read_bytes() == text:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text)
        written += 1
    for scenario in scenarios():
        for path in (OUTPUT / scenario.run_id).glob("chunk-*.json"):
            if path.stem.removeprefix("chunk-").isdigit() and path.relative_to(OUTPUT) not in encoded:
                path.unlink()
    require(before == legacy_hashes(), "a legacy fixture changed during publication")
    print(
        f"Validated {len(encoded)} synthetic files; wrote {written}, "
        f"kept {len(encoded) - written} byte-identical. "
        f"Total {sum(map(len, encoded.values())):,} bytes; "
        f"largest {max(map(len, encoded.values())):,} bytes. No network requests."
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as error:
        raise SystemExit(f"Replay fixture generation failed: {error}") from error
