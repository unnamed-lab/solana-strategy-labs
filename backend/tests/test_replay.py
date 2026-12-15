"""Synthetic observation oracles, pinned before instrumenting engine 0.8.0."""

from __future__ import annotations

import hashlib
import json
import socket
import sqlite3
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import pytest

from helpers import bar, simple_strategy, trending_bars
from strategy_lab.engine.allocate import AllocationConfig, AllocationPolicy
from strategy_lab.engine.loop import (
    BacktestConfig,
    BacktestResult,
    PoolSpec,
    run_backtest,
    run_compiled,
    run_portfolio,
)
from strategy_lab.engine.replay import ReplayRecorder, canonical_json
from strategy_lab.engine.types import ExitReason
from strategy_lab.ingest.models import Candle
from strategy_lab.risk.config import AmbiguousBarPolicy, RiskConfig, RiskState
from strategy_lab.strategy.compile import compile_strategy
from strategy_lab.strategy.schema import Strategy
from test_compile import bars_from_closes
from test_loop import above, frictionless_config, golden_bars, golden_config, golden_strategy
from test_loop import strategy as make_strategy
from test_margin import falling_bars, long_strategy, margin_config, rising_bars, short_strategy
from test_risk_states import HALT_CONFIG, halt_strategy, loss_then_flat_bars


@dataclass(frozen=True)
class Scenario:
    strategy: Strategy
    pools: tuple[PoolSpec, ...]
    config: BacktestConfig
    portfolio: bool = False


def scenarios() -> dict[str, Scenario]:
    liquidation = rising_bars()
    liquidation[3] = bar(2_700, 10.0, 10.1, 6.0, 6.2)
    liquidation[4:] = [bar(index * 900, 6.2, 6.3, 6.1, 6.2) for index in range(4, 10)]
    return {
        "spot-golden": Scenario(
            golden_strategy(), (PoolSpec("pool-1", tuple(golden_bars())),), golden_config()
        ),
        "spot-pool-ended": Scenario(
            golden_strategy(), (PoolSpec("pool-1", tuple(golden_bars()[:5])),), golden_config()
        ),
        "margin-long-borrow": Scenario(
            long_strategy(usd=4_000),
            (PoolSpec("pool-1", tuple(rising_bars())),),
            margin_config(borrow_rate_bps_per_day=10),
        ),
        "margin-short-borrow": Scenario(
            short_strategy(),
            (PoolSpec("pool-1", tuple(falling_bars())),),
            margin_config(borrow_rate_bps_per_day=10),
        ),
        "margin-liquidation": Scenario(
            long_strategy(usd=4_000),
            (PoolSpec("pool-1", tuple(liquidation)),),
            margin_config(liquidation_fee_bps=50),
        ),
        "portfolio-gaps": Scenario(
            simple_strategy(),
            (
                PoolSpec("pool-a", tuple(trending_bars())),
                PoolSpec("pool-b", tuple(trending_bars()[::2])),
            ),
            golden_config(),
            portfolio=True,
        ),
    }


def unobserved(case: Scenario) -> BacktestResult:
    if case.portfolio:
        return run_portfolio(case.strategy, case.pools, config=case.config)
    pool = case.pools[0]
    return run_backtest(case.strategy, list(pool.candles), pool_id=pool.pool_id, config=case.config)


def baseline(case: Scenario, *, oracle_version: str | None = None) -> dict[str, Any]:
    result = unobserved(case)
    if oracle_version is not None:
        result = replace(result, engine_version=oracle_version)
    complete = json.dumps(asdict(result), sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {
        "complete_dataclass_sha256": hashlib.sha256(complete.encode("utf-8")).hexdigest(),
        "result_hash": result.result_hash(),
        "metrics": asdict(result.metrics),
    }


@pytest.mark.parametrize("name", list(scenarios()))
def test_versioned_result_and_legacy_metric_parity(name: str) -> None:
    # given: the complete dataclass digest and metrics captured before replay edits
    document = json.loads((Path(__file__).parent / "fixtures/replay-baseline.json").read_text())

    # when
    actual = baseline(scenarios()[name])
    # The hash now covers terminal evidence and inventory. Preserve the 0.8.0
    # capture, plus a separate complete 0.9.0 oracle for all six cases.
    oracle = json.loads((Path(__file__).parent / "fixtures/replay-090.json").read_text())[name]
    assert [actual["result_hash"], actual["complete_dataclass_sha256"]] == oracle
    previous = document["scenarios"][name]["metrics"]
    if name in {"spot-pool-ended", "portfolio-gaps"}:
        assert previous["forced_exit_count"] == 1 and actual["metrics"]["forced_exit_count"] == 0
        assert actual["metrics"]["trade_count"] == previous["trade_count"] - 1
    else:
        assert actual["metrics"] == previous


def observed(case: Scenario) -> tuple[BacktestResult, dict[str, Any]]:
    recorder = ReplayRecorder()
    if case.portfolio:
        result = run_portfolio(case.strategy, case.pools, config=case.config, recorder=recorder)
    else:
        pool = case.pools[0]
        result = run_backtest(
            case.strategy,
            list(pool.candles),
            pool_id=pool.pool_id,
            config=case.config,
            recorder=recorder,
        )
    return result, recorder.document()


def single(
    strategy: Strategy, candles: list[Candle], config: BacktestConfig | None = None
) -> Scenario:
    return Scenario(
        strategy, (PoolSpec("pool-1", tuple(candles)),), config or frictionless_config()
    )


def events(
    document: dict[str, Any], kind: str, *, phase: str | None = None
) -> list[dict[str, Any]]:
    return [
        event
        for event in document["events"]
        if event["kind"] == kind and (phase is None or event["phase"] == phase)
    ]


@pytest.mark.parametrize("name", list(scenarios()))
def test_recording_does_not_change_any_result_field_or_hash(name: str) -> None:
    # given
    case = scenarios()[name]
    original = unobserved(case)

    # when
    recorded, _document = observed(case)

    # then: includes metrics, risk events/state, allocation, ledgers and open positions
    assert (asdict(recorded), recorded.result_hash()) == (asdict(original), original.result_hash())


@pytest.mark.parametrize("name", list(scenarios()))
def test_repeat_capture_is_byte_identical(name: str) -> None:
    # given / when
    _first, first = observed(scenarios()[name])
    _second, second = observed(scenarios()[name])

    # then
    assert canonical_json(first) == canonical_json(second)


@pytest.mark.parametrize("name", list(scenarios()))
def test_every_frame_is_the_exact_authoritative_account_mark(name: str) -> None:
    # given / when
    result, document = observed(scenarios()[name])

    # then
    assert [
        {
            "ts": frame["ts"],
            **{key: frame["account"][key] for key in ("cash_usd", "position_usd", "equity_usd")},
        }
        for frame in document["frames"]
    ] == [asdict(point) for point in result.equity]


@pytest.mark.parametrize("name", list(scenarios()))
def test_terminal_snapshot_matches_closed_trade_metrics(name: str) -> None:
    # given / when
    result, document = observed(scenarios()[name])
    final = document["frames"][-1]["account"]
    fields = {
        "equity_usd": result.metrics.final_equity_usd,
        "realised_pnl_usd": sum(trade.pnl_usd for trade in result.trades),
        "return_fraction": result.metrics.total_return,
        "max_drawdown_fraction": result.metrics.max_drawdown_fraction,
        "fees_usd": result.metrics.fees_usd,
        "slippage_usd": result.metrics.slippage_usd,
        "financing_usd": result.metrics.financing_usd,
        "completed_trades": result.metrics.trade_count,
        "wins": result.metrics.winning_trades,
        "losses": result.metrics.losing_trades,
        "liquidations": result.metrics.liquidation_count,
        "risk_state": result.risk_state.value,
    }

    # then
    assert {key: final[key] for key in fields} == fields


@pytest.mark.parametrize("name", list(scenarios()))
def test_complete_trade_details_are_recorded_only_at_the_actual_exit(name: str) -> None:
    # given / when
    result, document = observed(scenarios()[name])
    exits = [event for event in document["events"] if event["kind"] in {"exit", "liquidation"}]
    completed = sorted(
        (event["evidence"]["trade"] for event in exits),
        key=lambda trade: (
            trade["exit_ts"],
            trade["pool_id"],
            trade["entry_ts"],
            trade["entry_index"],
        ),
    )

    # then
    assert completed == [asdict(trade) for trade in result.trades]


def test_signal_and_actual_fills_keep_separate_coordinates() -> None:
    # given / when
    _result, document = observed(scenarios()["spot-golden"])
    entry = events(document, "entry")[0]
    exit_ = events(document, "exit")[0]

    # then: the legacy exit ledger's proposal coordinates are not its execution clock
    assert {
        "signal": entry["evidence"]["signal"],
        "entry": (entry["ts"], entry["candle_index"]),
        "exit_proposal": exit_["evidence"]["proposal"],
        "exit_execution": exit_["evidence"]["execution"],
        "exit": (exit_["ts"], exit_["candle_index"]),
        "ordered": entry["evidence"]["signal"]["seq"] < entry["seq"] < exit_["seq"],
    } == {
        "signal": {
            "seq": entry["evidence"]["signal"]["seq"],
            "ts": 900,
            "candle_index": 1,
            "known_at_ts": 1800,
        },
        "entry": (1800, 2),
        "exit_proposal": {"ts": 4500, "candle_index": 5},
        "exit_execution": {"ts": 5400, "candle_index": 6},
        "exit": (5400, 6),
        "ordered": True,
    }


def test_an_early_frame_contains_no_future_trade_or_exit_costs() -> None:
    # given / when
    _result, document = observed(scenarios()["spot-golden"])
    frame = document["frames"][2]
    reached = document["events"][: frame["event_end"]]

    # then
    assert {
        "fees": frame["account"]["fees_usd"],
        "completed": frame["account"]["completed_trades"],
        "realised": frame["account"]["realised_pnl_usd"],
        "trades": [event for event in reached if "trade" in event["evidence"]],
        "pnls": [event["pnl_usd"] for event in reached if event["pnl_usd"] is not None],
    } == {"fees": 10.1, "completed": 0, "realised": 0, "trades": [], "pnls": []}


def test_event_sequences_and_frame_ranges_are_a_complete_partition() -> None:
    # given / when
    _result, document = observed(scenarios()["portfolio-gaps"])
    reached: list[int] = []
    for frame in document["frames"]:
        in_frame = document["events"][frame["event_start"] : frame["event_end"]]
        assert all(
            event["frame_index"] == frame["frame_index"] and event["ts"] == frame["ts"]
            for event in in_frame
        )
        reached.extend(event["seq"] for event in in_frame)

    # then
    assert reached == list(range(len(document["events"])))


def test_backwards_snapshots_keep_positions_and_costs_from_that_frame() -> None:
    # given: the recorder has completed the entire run
    result, document = observed(scenarios()["margin-short-borrow"])
    frames = document["frames"]
    first = canonical_json(frames[2])

    # when: inspect arbitrarily backwards after reaching the final empty position list
    selected = [frames[index] for index in (9, 2, 7, 3, 2)]

    # then: no undo arithmetic, final fee/financing lookup or engine rerun is needed
    assert (
        canonical_json(selected[-1]),
        len(selected[0]["positions"]),
        selected[-1]["positions"][0]["mark_ts"],
        selected[-1]["account"]["financing_usd"] < result.metrics.financing_usd,
    ) == (first, 0, 1800, True)


@pytest.mark.parametrize("name", ["margin-long-borrow", "margin-short-borrow", "portfolio-gaps"])
def test_open_position_equity_reconciles_without_double_counting_slippage(name: str) -> None:
    # given / when
    result, document = observed(scenarios()[name])

    # then
    for frame in document["frames"]:
        account = frame["account"]
        expected = (
            result.initial_equity_usd
            + account["realised_pnl_usd"]
            + account["unrealised_pnl_usd"]
            - sum(
                position["entry_fees_usd"] + position["financing_usd"]
                for position in frame["positions"]
            )
        )
        assert account["equity_usd"] == pytest.approx(expected)


@pytest.mark.parametrize(
    "policy,reason,price",
    [
        (AmbiguousBarPolicy.STOP_FIRST, "stopLoss", 98.0),
        (AmbiguousBarPolicy.TARGET_FIRST, "takeProfit", 102.0),
    ],
)
def test_same_bar_entry_and_collision_exit_follow_the_stored_policy(
    policy: AmbiguousBarPolicy, reason: str, price: float
) -> None:
    # given: the entry candle touches both levels
    strategy = make_strategy(
        above(0),
        stops={
            "stopLoss": {"type": "percent", "pct": 2},
            "takeProfit": {"type": "percent", "pct": 2},
        },
    )
    case = single(
        strategy,
        [bar(0, 100, 100, 100, 100), bar(900, 100, 103, 97, 100)],
        BacktestConfig(
            costs=frictionless_config().costs, risk=RiskConfig(ambiguous_bar_policy=policy)
        ),
    )

    # when
    result, document = observed(case)
    fill = events(document, "entry")[0]
    exit_ = events(document, "exit")[0]

    # then
    assert (
        asdict(result),
        fill["frame_index"],
        exit_["frame_index"],
        fill["seq"] < exit_["seq"],
        exit_["position_id"] == fill["position_id"],
        exit_["detail"],
        exit_["price"],
        exit_["evidence"]["policy"],
        document["frames"][-1]["positions"],
    ) == (asdict(unobserved(case)), 1, 1, True, True, reason, price, policy.value, [])


@pytest.mark.parametrize("short", [False, True])
def test_trailing_records_each_side_candidate_and_never_applies_it_retroactively(
    short: bool,
) -> None:
    # given: the entry bar crosses its new trailing candidate but not the old stop
    payload = {
        "name": "synthetic trailing",
        "baseTimeframe": "15m",
        "entry": above(1000) if short else above(0),
        "stops": {
            "stopLoss": {"type": "percent", "pct": 20},
            "trailing": {"type": "percent", "pct": 5},
        },
        "sizing": {"type": "fixedUsd", "usd": 1000},
    }
    if short:
        payload["shortEntry"] = above(0)
    rows = (
        [(100, 100, 100, 100), (100, 101, 90, 92), (92, 94, 85, 88), (99, 102, 98, 100)]
        if short
        else [(100, 100, 100, 100), (100, 110, 99, 108), (108, 115, 105, 112), (100, 101, 98, 99)]
    )
    case = single(
        Strategy.model_validate(payload),
        [bar(index * 900, *row) for index, row in enumerate(rows)],
        margin_config() if short else frictionless_config(),
    )

    # when
    result, document = observed(case)
    updates = events(document, "stopUpdated", phase="trailing")
    candidates = [94.5, 89.25] if short else [104.5, 109.25]

    # then
    assert (
        asdict(result),
        [event["evidence"]["candidate"] for event in updates],
        [event["evidence"]["after"] for event in updates],
        result.trades[0].exit_index,
        result.trades[0].exit_reason,
        result.trades[0].exit_price,
    ) == (
        asdict(unobserved(case)),
        candidates,
        candidates,
        3,
        ExitReason.TRAILING_STOP,
        99.0 if short else 100.0,
    )


@pytest.mark.parametrize("before_stop", [True, False])
def test_liquidation_observes_the_actual_order_and_maintenance_inputs(before_stop: bool) -> None:
    # given: both a stop and maintenance are breached by the crash candle
    payload = long_strategy(usd=4000).model_dump(by_alias=True, mode="json", exclude_none=True)
    payload["stops"] = {"stopLoss": {"type": "percent", "pct": 2}}
    candles = rising_bars()
    candles[2] = bar(1800, 10.4, 10.6, 10.3, 10.5)
    candles[3] = bar(2700, 10.0, 10.1, 6.0, 6.2)
    case = single(
        Strategy.model_validate(payload),
        candles,
        margin_config(liquidation_before_stop=before_stop),
    )

    # when
    result, document = observed(case)
    closed = next(event for event in document["events"] if event["kind"] in {"exit", "liquidation"})

    # then
    assert (
        asdict(result),
        closed["kind"],
        closed["price"],
        closed["evidence"].get("equity_at_extreme_usd", 0)
        < closed["evidence"].get("maintenance_usd", 1),
    ) == (
        asdict(unobserved(case)),
        "liquidation" if before_stop else "exit",
        6.0 if before_stop else 10.0,
        True,
    )


def test_financing_events_use_the_accrual_delta_and_not_eventual_trade_totals() -> None:
    # given / when
    _result, document = observed(scenarios()["margin-long-borrow"])
    accruals = events(document, "financing")

    # then: no charge at the bar on whose open the position already exited
    assert (
        [event["candle_index"] for event in accruals],
        [event["evidence"]["cost_usd"] for event in accruals],
    ) == ([2, 3, 4], [pytest.approx(2000 * 0.001 * 900 / 86400)] * 3)


@pytest.mark.parametrize("volume,reason", [(0, "noBarVolume"), (10, "belowMinNotional")])
def test_entry_refusals_keep_the_original_decision_and_no_phantom_costs(
    volume: int, reason: str
) -> None:
    # given
    case = single(
        make_strategy(above(0)),
        [bar(0, 100, 100, 100, 100, v=volume), bar(900, 100, 100, 100, 100)],
    )

    # when
    result, document = observed(case)
    refusals = events(document, "riskRejected")

    # then
    assert (
        asdict(result),
        refusals[-1]["evidence"]["decision"]["reason"],
        document["frames"][-1]["account"]["fees_usd"],
        document["frames"][-1]["account"]["equity_usd"],
    ) == (asdict(unobserved(case)), reason, 0, case.config.initial_equity_usd)


def test_halt_interventions_are_copied_exactly_and_precede_refused_close_signals() -> None:
    # given
    case = single(
        halt_strategy(),
        loss_then_flat_bars(),
        BacktestConfig(costs=frictionless_config().costs, risk=HALT_CONFIG),
    )

    # when
    result, document = observed(case)
    risk = events(document, "riskState")
    refused = [
        event
        for event in events(document, "riskRejected")
        if event["evidence"].get("reason") == "skippedHalted"
    ]

    # then
    assert (
        asdict(result),
        [event["evidence"]["risk_event"] for event in risk],
        bool(refused),
        risk[0]["seq"] < refused[0]["seq"],
    ) == (asdict(unobserved(case)), [asdict(event) for event in result.risk_events], True, True)


def test_portfolio_frames_use_local_indices_and_last_known_marks_across_gaps() -> None:
    # given / when
    case = scenarios()["portfolio-gaps"]
    bars = trending_bars()
    # A contiguous signal and fill, followed by a missing interval.
    delayed = PoolSpec("pool-b", tuple(bars[i] for i in (0, 2, 3, 4, 6)))
    _result, document = observed(replace(case, pools=(case.pools[0], delayed)))
    frame = document["frames"][5]
    position = next(item for item in frame["positions"] if item["pool_id"] == "pool-b")
    entry = next(item for item in events(document, "entry") if item["pool_id"] == "pool-b")

    # then: a global frame does not create a tradable candle for the missing pool
    assert (
        [item["pool_id"] for item in frame["active_candles"]],
        position["mark_ts"],
        position["mark_price"],
        entry["frame_index"],
        entry["candle_index"],
        entry["evidence"]["signal"]["ts"],
    ) == (["pool-a"], 3600, 11.8, 3, 2, 1800)


def test_portfolio_allocation_order_is_observed_not_replaced_by_pool_sorting() -> None:
    # given: equalWeight deliberately prefers z over a, with only one slot
    pools = [PoolSpec(pool, tuple(trending_bars())) for pool in ("pool-z", "pool-a", "pool-b")]
    config = BacktestConfig(risk=RiskConfig(max_positions=1))
    allocation = AllocationConfig(policy=AllocationPolicy.EQUAL_WEIGHT)
    recorder = ReplayRecorder()
    original = run_portfolio(simple_strategy(), pools, config=config, allocation=allocation)

    # when
    result = run_portfolio(
        simple_strategy(), pools, config=config, allocation=allocation, recorder=recorder
    )
    document = recorder.document()
    decisions = events(document, "riskCheck", phase="allocation")

    # then: the third candidate is explicitly not asked once the limit bound
    assert (
        asdict(result),
        [event["pool_id"] for event in decisions[:3]],
        decisions[2]["evidence"]["status"],
    ) == (asdict(original), ["pool-z", "pool-a", "pool-b"], "notEvaluated")


def test_window_end_keeps_the_unfilled_signal_exit_and_inventory() -> None:
    # given: the exit signals on the very last close
    case = single(make_strategy(above(0), exit_=above(0)), bars_from_closes([100, 100]))

    # when
    result, document = observed(case)
    unfilled = next(
        event
        for event in events(document, "pending")
        if event["evidence"].get("status") == "unfilledNoBar"
    )
    # then
    assert asdict(result) == asdict(unobserved(case))
    assert unfilled["intent_id"] == result.intents[-1].intent_id
    assert not events(document, "exit") and not result.trades
    assert document["frames"][-1]["positions"][0]["quantity"] == result.open_positions[0].quantity


def test_rule_evidence_preserves_not_undefined_and_unread_operands() -> None:
    # given
    compiled = compile_strategy(
        make_strategy({"not": {"left": {"ind": "sma", "period": 3}, "op": ">", "right": 0}}),
        bars_from_closes([1, 2, 3]),
    )
    evidence: list[dict[str, Any]] = []

    # when
    outcome = compiled.entry_at(0, evidence=evidence)

    # then: not(undefined) is undefined; the right operand was never read
    assert (
        outcome,
        [(item["path"], item["status"]) for item in evidence],
        [(item["role"], item["status"]) for item in evidence[1]["operands"]],
    ) == (
        None,
        [("entry", "undefined"), ("entry.not", "undefined")],
        [("left", "undefined"), ("right", "notEvaluated")],
    )


def test_short_circuited_branches_are_described_without_evaluating_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # given
    compiled = compile_strategy(
        make_strategy(
            {
                "all": [
                    above(1000),
                    {
                        "not": {
                            "left": {"ind": "sma", "period": 3},
                            "op": "crossesAbove",
                            "right": 0,
                        }
                    },
                ]
            }
        ),
        bars_from_closes([1, 2, 3]),
    )
    original = compiled.evaluator.value
    reads: list[tuple[Any, int]] = []

    def read(operand: Any, index: int) -> float | None:
        reads.append((operand, index))
        return original(operand, index)

    monkeypatch.setattr(compiled.evaluator, "value", read)
    compiled.entry_at(1)
    expected_reads = list(reads)
    reads.clear()
    evidence: list[dict[str, Any]] = []

    # when
    outcome = compiled.entry_at(1, evidence=evidence)

    # then
    assert (outcome, reads, [(item["path"], item["status"]) for item in evidence]) == (
        False,
        expected_reads,
        [
            ("entry", "false"),
            ("entry.all[0]", "false"),
            ("entry.all[1]", "notEvaluated"),
            ("entry.all[1].not", "notEvaluated"),
        ],
    )


def test_cross_evidence_includes_current_previous_and_lagged_source_coordinates() -> None:
    # given
    compiled = compile_strategy(
        make_strategy(
            {
                "left": {"ind": "sma", "period": 2},
                "op": "crossesAbove",
                "right": {"ind": "sma", "period": 3},
                "lag": 1,
            }
        ),
        bars_from_closes([3, 2, 1, 2, 3, 4, 5]),
    )
    evidence: list[dict[str, Any]] = []

    # when
    outcome = compiled.entry_at(5, evidence=evidence)

    # then
    assert (
        outcome,
        evidence[0]["path"],
        evidence[0]["lag"],
        [
            (
                item["role"],
                item["phase"],
                item["index"],
                item["value"],
                item["source"]["known_at_ts"],
            )
            for item in evidence[0]["operands"]
        ],
    ) == (
        True,
        "entry",
        1,
        [
            ("left", "current", 4, 2.5, 4500),
            ("right", "current", 4, 2, 4500),
            ("left", "previous", 3, 1.5, 3600),
            ("right", "previous", 3, 5 / 3, 3600),
        ],
    )


def test_indicator_samples_preserve_warmup_and_incomplete_coarser_buckets() -> None:
    # given: one complete hour, then a missing 15-minute candle in the next hour
    candles = [
        candle for candle in bars_from_closes([10, 11, 12, 13, 20, 21, 22, 23]) if candle.ts != 4500
    ]
    strategy = make_strategy(
        {"left": {"ind": "ema", "tf": "1h", "period": 1}, "op": ">", "right": 1000}
    )

    # when
    _result, document = observed(single(strategy, candles))
    samples = [frame["indicator_values"][0] for frame in document["frames"]]

    # then: the last value becomes null, never a carried-forward thirteen
    assert (
        [sample["value"] for sample in samples],
        [sample["known_at_ts"] for sample in samples],
        len(document["indicators"]),
    ) == ([None, None, None, 13, 13, 13, None], [900, 1800, 2700, 3600, 3600, 3600, 7200], 1)


def test_equal_length_future_changes_cannot_change_revealed_evidence_or_snapshots() -> None:
    # given: change the future, rather than truncating and inventing a pool-end exit
    strategy = make_strategy(
        {"left": {"ind": "ema", "period": 2}, "op": ">", "right": 10},
        exit_=above(12),
        stops={"trailing": {"type": "atr", "tf": "15m", "period": 2, "mult": 3}},
    )
    candles = golden_bars()
    changed = candles[:5] + [bar(index * 900, 90, 100, 80, 95) for index in range(5, len(candles))]

    # when
    _result, first = observed(single(strategy, candles))
    _changed, second = observed(single(strategy, changed))
    end = first["frames"][4]["event_end"]

    # then
    assert (first["frames"][:5], first["events"][:end], first["indicators"]) == (
        second["frames"][:5],
        second["events"][:end],
        second["indicators"],
    )


def test_exported_documents_and_input_evidence_are_detached() -> None:
    # given
    recorder = ReplayRecorder()
    compiled = compile_strategy(golden_strategy(), golden_bars())
    run_compiled(compiled, pool_id="pool-1", config=golden_config(), recorder=recorder)
    original = recorder.canonical()

    # when
    exported = recorder.document()
    exported["frames"][2]["positions"][0]["entry_price"] = -100
    exported["events"][0]["evidence"]["injected"] = True
    exported["frames"].clear()

    # then
    assert recorder.canonical() == original


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf"), {1: 2}, object()])
def test_canonical_emitter_refuses_non_finite_or_non_json_values(bad: Any) -> None:
    # given / when / then
    with pytest.raises((ValueError, TypeError)):
        canonical_json({"evidence": [bad]})


def test_an_incomplete_frame_cannot_be_exported() -> None:
    # given
    recorder = ReplayRecorder()
    recorder.start(initial_equity_usd=1000)
    recorder.begin_frame(ts=0, timeframe_seconds=900, active=[("pool-1", bar(0, 1, 1, 1, 1), 0)])

    # when / then
    with pytest.raises(ValueError, match="incomplete"):
        recorder.document()


def test_a_recorder_cannot_accidentally_mix_two_engine_runs() -> None:
    # given
    recorder = ReplayRecorder()
    compiled = compile_strategy(golden_strategy(), golden_bars())
    run_compiled(compiled, pool_id="pool-1", config=golden_config(), recorder=recorder)

    # when / then
    with pytest.raises(ValueError, match="reused"):
        run_compiled(compiled, pool_id="pool-1", config=golden_config(), recorder=recorder)


def test_empty_input_produces_an_empty_trace_without_making_up_frames() -> None:
    # given / when
    _result, document = observed(single(golden_strategy(), []))

    # then
    assert document == {"schema": "replay-trace/v1", "events": [], "frames": [], "indicators": []}


def test_valid_no_trades_input_keeps_every_real_candle() -> None:
    # given / when
    result, document = observed(single(make_strategy(above(1000)), golden_bars()))

    # then
    assert (
        result.trades,
        len(document["frames"]),
        [frame["account"]["completed_trades"] for frame in document["frames"]],
    ) == ((), 20, [0] * 20)


def test_observed_engine_has_no_runtime_io(monkeypatch: pytest.MonkeyPatch) -> None:
    # given: compile before blocking imports and filesystem access
    compiled = compile_strategy(golden_strategy(), golden_bars())
    recorder = ReplayRecorder()

    def forbidden(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("the engine attempted runtime I/O")

    # when
    with monkeypatch.context() as blocked:
        blocked.setattr("builtins.open", forbidden)
        blocked.setattr(socket, "socket", forbidden)
        blocked.setattr(sqlite3, "connect", forbidden)
        result = run_compiled(compiled, pool_id="pool-1", config=golden_config(), recorder=recorder)
        document = recorder.document()

    # then
    assert len(document["frames"]) == len(result.equity) == 20


def test_pending_signals_are_complete_snapshots_across_a_pool_gap() -> None:
    # given / when
    _result, document = observed(scenarios()["portfolio-gaps"])
    pending = document["frames"][3]["pending_signals"]

    # then: pool B's bar at 1800 armed an entry which has not yet seen its next local open
    assert [(item["pool_id"], item["action"], item["signal"]["ts"]) for item in pending] == [
        ("pool-b", "entry", 1800)
    ]


def test_a_gapped_pending_entry_cannot_fill_after_another_pool_halts_the_account() -> None:
    # given: a stale pending entry formerly filled after a halt
    candles = loss_then_flat_bars()
    delayed = [bar(candles[index].ts, 100, 100, 100, 100) for index in (0, 2, 3, 4, 5, 6)]
    case = Scenario(
        halt_strategy(),
        (PoolSpec("pool-a", tuple(candles)), PoolSpec("pool-b", tuple(delayed))),
        BacktestConfig(costs=frictionless_config().costs, risk=HALT_CONFIG),
        portfolio=True,
    )

    # when
    result, document = observed(case)
    refused = next(e for e in events(document, "riskRejected") if e["pool_id"] == "pool-b")
    assert not [e for e in events(document, "entry") if e["pool_id"] == "pool-b"]
    before = document["frames"][1]

    # then: no prior adjacent turnover, so there is no executable capacity
    assert (
        asdict(result),
        before["account"]["risk_state"],
        refused["ts"],
        refused["evidence"]["signal"]["ts"],
    ) == (asdict(unobserved(case)), RiskState.DAY_HALTED.value, candles[2].ts, candles[0].ts)


def test_missing_bar_liquidation_waits_for_a_real_price_and_prior_capacity() -> None:
    # given: pool B has no crash candle; its next bar recovers enough for maintenance
    case = scenarios()["margin-liquidation"]
    delayed = tuple(bar(index * 900, 10.4, 10.5, 10.3, 10.4) for index in (0, 1, 2, 4, 5))
    config = margin_config(max_leverage=5)
    portfolio = Scenario(
        long_strategy(usd=2000),
        (case.pools[0], PoolSpec("pool-b", delayed)),
        config,
        portfolio=True,
    )

    # when
    result, document = observed(portfolio)
    maintenance = [
        event
        for event in events(document, "riskCheck", phase="liquidation")
        if event["evidence"]["breached"]
    ]

    # then: the first returning bar has no prior capacity. The outstanding
    # cross-margin liquidation can only execute on the following bar.
    assert [(t.pool_id, t.exit_ts) for t in result.trades] == [("pool-1", 2700), ("pool-b", 4500)]
    assert (
        asdict(result),
        [event["pool_id"] for event in events(document, "liquidation")],
        [position["pool_id"] for position in document["frames"][3]["positions"]],
        [item["active"] for item in maintenance[0]["evidence"]["positions"]],
    ) == (asdict(unobserved(portfolio)), ["pool-1", "pool-b"], ["pool-b"], [True, False])


def test_kill_drops_a_pending_entry_without_adding_a_fill_or_cost() -> None:
    # given: an entry armed at 900 and killed at its intended 1800 fill
    config = BacktestConfig(costs=frictionless_config().costs, kill_at_ts=1800)
    case = single(golden_strategy(), golden_bars(), config)

    # when
    result, document = observed(case)
    dropped = [
        event
        for event in events(document, "pending", phase="kill")
        if event["evidence"]["status"] == "droppedKilled"
    ]

    # then
    assert (
        asdict(result),
        len(dropped),
        events(document, "entry"),
        document["frames"][-1]["account"]["risk_state"],
        document["frames"][-1]["account"]["fees_usd"],
    ) == (asdict(unobserved(case)), 1, [], "KILLED", 0)


def test_kill_closes_the_actual_position_at_the_open_and_keeps_its_identity() -> None:
    # given
    config = BacktestConfig(costs=frictionless_config().costs, kill_at_ts=3600)
    case = single(golden_strategy(), golden_bars(), config)

    # when
    result, document = observed(case)
    exit_ = events(document, "exit", phase="kill")[0]
    entry = events(document, "entry")[0]

    # then
    assert (asdict(result), exit_["position_id"], exit_["price"], exit_["detail"], exit_["ts"]) == (
        asdict(unobserved(case)),
        entry["position_id"],
        11,
        "riskHalt",
        3600,
    )


@pytest.mark.parametrize("close,wins,losses", [(100, 0, 0), (110, 1, 0), (90, 0, 1)])
def test_break_even_wins_and_losses_are_recognised_only_at_the_reached_exit(
    close: int, wins: int, losses: int
) -> None:
    # given
    candles = [replace(c, v=100_000) for c in bars_from_closes([100, 100, close])]
    case = single(make_strategy(above(0), exit_=above(0)), candles)

    # when
    result, document = observed(case)
    frames = document["frames"]

    # then
    assert (
        asdict(result),
        frames[1]["account"]["completed_trades"],
        frames[2]["account"]["completed_trades"],
        frames[2]["account"]["wins"],
        frames[2]["account"]["losses"],
    ) == (asdict(unobserved(case)), 0, 1, wins, losses)


def test_any_short_circuit_keeps_nested_not_and_between_branches_not_evaluated() -> None:
    # given
    compiled = compile_strategy(
        make_strategy(
            {
                "any": [
                    above(0),
                    {
                        "not": {
                            "left": {"price": "close"},
                            "op": "between",
                            "right": 5,
                            "upper": 10,
                        }
                    },
                ]
            }
        ),
        bars_from_closes([100, 100]),
    )
    evidence: list[dict[str, Any]] = []

    # when
    outcome = compiled.entry_at(0, evidence=evidence)

    # then
    assert (
        outcome,
        [(node["path"], node["status"]) for node in evidence],
        [item["status"] for item in evidence[-1]["operands"]],
    ) == (
        True,
        [
            ("entry", "true"),
            ("entry.any[0]", "true"),
            ("entry.any[1]", "notEvaluated"),
            ("entry.any[1].not", "notEvaluated"),
        ],
        ["notEvaluated"] * 3,
    )


def test_between_evidence_records_both_actual_bounds() -> None:
    # given
    compiled = compile_strategy(
        make_strategy({"left": {"price": "close"}, "op": "between", "right": 5, "upper": 10}),
        bars_from_closes([7, 8]),
    )
    evidence: list[dict[str, Any]] = []

    # when
    outcome = compiled.entry_at(0, evidence=evidence)

    # then
    assert (outcome, [(item["role"], item["value"]) for item in evidence[0]["operands"]]) == (
        True,
        [("left", 7), ("right", 5), ("upper", 10)],
    )


def test_a_lag_before_input_is_undefined_without_reading_a_future_operand() -> None:
    # given
    compiled = compile_strategy(make_strategy({**above(0), "lag": 2}), bars_from_closes([1, 2, 3]))
    evidence: list[dict[str, Any]] = []

    # when
    outcome = compiled.entry_at(0, evidence=evidence)

    # then
    assert (
        outcome,
        evidence[0]["status"],
        evidence[0]["reason"],
        [item["status"] for item in evidence[0]["operands"]],
    ) == (None, "undefined", "lag precedes the first supplied candle", ["notEvaluated"] * 2)
