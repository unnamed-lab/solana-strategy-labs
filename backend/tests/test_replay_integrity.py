"""Replay publication verifies engine facts and refuses bounded capture safely."""

from __future__ import annotations

import copy
import json
import sqlite3
from dataclasses import asdict
from typing import Any

import pytest

from helpers import make_manifest, simple_strategy, trending_bars
from strategy_lab.engine import loop as execution
from strategy_lab.engine import replay
from strategy_lab.engine.manifest import Manifest
from strategy_lab.engine.replay import ReplayRecorder
from strategy_lab.engine.replay_inputs import ReplayInputs, capture_inputs
from strategy_lab.engine.replaystore import ReplayError, ReplayStore, prepare_artifact
from strategy_lab.engine.report import result_payload
from strategy_lab.engine.runner import single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.client import candle_checksum
from strategy_lab.strategy.compile import CompiledStrategy
from test_replay import Scenario, observed, scenarios, unobserved

RUN_ID = "run_integrity"


def authoritative_case(
    case: Scenario,
) -> tuple[Manifest, dict[str, Any], ReplayInputs, dict[str, Any], list[dict[str, object]]]:
    result, trace = observed(case)
    manifest = make_manifest(
        engine_version=result.engine_version,
        strategy_document=case.strategy.canonical(),
        strategy_hash=result.strategy_hash,
        result_hash=result.result_hash(),
        risk=case.config.risk,
        costs=case.config.costs,
        initial_equity_usd=result.initial_equity_usd,
        candle_hashes={f"{pool.pool_id}:15m": candle_checksum(pool.candles) for pool in case.pools},
    )
    source = capture_inputs(manifest, {pool.pool_id: pool.candles for pool in case.pools})
    risk = [event.document(run_id=RUN_ID) for event in result.risk_events]
    return manifest, result_payload(result), source, trace, risk


@pytest.mark.parametrize("name", list(scenarios()))
def test_authoritative_observations_pass_semantic_parity(name: str) -> None:
    # given
    manifest, payload, source, trace, risk = authoritative_case(scenarios()[name])

    # when
    artifact = prepare_artifact(RUN_ID, manifest, payload, risk, trace=trace, inputs=source)

    # then
    assert artifact.descriptor["status"] == "ready"


def test_intermediate_inventory_must_match_the_marked_account() -> None:
    # #given
    manifest, payload, source, trace, risk = authoritative_case(scenarios()["spot-golden"])
    # #when
    trace["frames"][3]["positions"][0]["quantity"] *= 2
    # #then
    with pytest.raises(ReplayError, match="resultMismatch"):
        prepare_artifact(RUN_ID, manifest, payload, risk, trace=trace, inputs=source)


@pytest.mark.parametrize("corruption", ["trade", "price", "omission", "side", "reason"])
def test_exit_evidence_must_equal_the_exact_stored_trade(corruption: str) -> None:
    # given
    manifest, payload, source, trace, risk = authoritative_case(scenarios()["spot-golden"])
    exit_ = next(event for event in trace["events"] if event["kind"] == "exit")
    if corruption == "trade":
        exit_["evidence"]["trade"]["pnl_usd"] = 999999.0
    elif corruption == "price":
        exit_["price"] += 1
    elif corruption == "omission":
        exit_["kind"] = "signal"
    elif corruption == "side":
        exit_["side"] = "short"
    else:
        exit_["detail"] = "takeProfit"

    # when / then
    with pytest.raises(ReplayError, match="resultMismatch"):
        prepare_artifact(RUN_ID, manifest, payload, risk, trace=trace, inputs=source)


@pytest.mark.parametrize(
    "field",
    [
        "completed_trades",
        "wins",
        "losses",
        "liquidations",
        "realised_pnl_usd",
        "unrealised_pnl_usd",
        "fees_usd",
        "slippage_usd",
        "financing_usd",
        "return_fraction",
        "drawdown_fraction",
        "max_drawdown_fraction",
    ],
)
@pytest.mark.parametrize("index", [2, -1])
def test_cursor_and_terminal_metrics_cannot_disagree_with_recorded_facts(
    field: str, index: int
) -> None:
    # given
    manifest, payload, source, trace, risk = authoritative_case(scenarios()["spot-golden"])
    trace["frames"][index]["account"][field] += 1

    # when / then
    with pytest.raises(ReplayError, match="resultMismatch"):
        prepare_artifact(RUN_ID, manifest, payload, risk, trace=trace, inputs=source)


@pytest.mark.parametrize(
    "metric", ["fees_usd", "trade_count", "profit_factor", "time_in_market", "max_drawdown_bars"]
)
def test_full_stored_metrics_are_checked_with_the_existing_metrics_oracle(metric: str) -> None:
    # given: these fields are outside the legacy result hash
    manifest, payload, source, trace, risk = authoritative_case(scenarios()["spot-golden"])
    payload["metrics"][metric] = 12345

    # when / then
    with pytest.raises(ReplayError, match="resultMismatch"):
        prepare_artifact(RUN_ID, manifest, payload, risk, trace=trace, inputs=source)


@pytest.mark.parametrize("corruption", ["trace", "stored", "omission", "state"])
def test_recorded_risk_interventions_and_frame_state_match_the_exact_risk_log(
    corruption: str,
) -> None:
    # given
    manifest, payload, source, trace, risk = authoritative_case(scenarios()["margin-liquidation"])
    event = next(event for event in trace["events"] if event["kind"] == "riskState")
    if corruption == "trace":
        event["evidence"]["risk_event"]["observed"] = 12345
    elif corruption == "stored":
        risk[0]["detail"] = "changed stored risk intervention"
    elif corruption == "omission":
        event["kind"] = "signal"
    else:
        trace["frames"][-1]["account"]["risk_state"] = "KILLED"

    # when / then
    with pytest.raises(ReplayError, match="resultMismatch"):
        prepare_artifact(RUN_ID, manifest, payload, risk, trace=trace, inputs=source)


def test_failed_parity_does_not_publish_any_run_or_sidecar(connection: sqlite3.Connection) -> None:
    # given
    manifest, payload, source, trace, risk = authoritative_case(scenarios()["spot-golden"])
    trace["frames"][-1]["account"]["fees_usd"] += 1

    # when
    with pytest.raises(ReplayError, match="resultMismatch"):
        RunStore(connection).save(
            RUN_ID, manifest, payload, risk_events=risk, replay_trace=trace, replay_source=source
        )

    # then
    assert connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0


@pytest.mark.parametrize("limit", ["MAX_EVENTS", "MAX_FRAMES", "MAX_DECODED_BYTES"])
@pytest.mark.parametrize("name", ["spot-golden", "margin-liquidation", "portfolio-gaps"])
def test_capture_overflow_discards_all_trace_data_without_changing_the_fold(
    monkeypatch: pytest.MonkeyPatch, limit: str, name: str
) -> None:
    # given
    case = scenarios()[name]
    expected = unobserved(case)
    monkeypatch.setattr(replay, limit, 2048 if limit == "MAX_DECODED_BYTES" else 2)

    # when
    recorder = ReplayRecorder()
    from strategy_lab.engine.loop import run_backtest, run_portfolio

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

    # then
    assert (asdict(result), recorder.unavailable_reason, recorder._retained_bytes) == (
        asdict(expected),
        "tooLarge",
        0,
    )
    assert (recorder._frames, recorder._events, recorder._indicators, recorder._current) == (
        [],
        [],
        {},
        None,
    )
    with pytest.raises(ValueError, match="oversized"):
        recorder.document()


def test_overflow_stops_indicator_sampling_and_does_not_restart_the_engine(
    connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given: the first frame exhausts its event budget before chart sampling
    monkeypatch.setattr(replay, "MAX_EVENTS", 1)

    def forbidden(_self: CompiledStrategy, _index: int) -> list[dict[str, Any]]:
        raise AssertionError("an exhausted recorder sampled indicators")

    monkeypatch.setattr(CompiledStrategy, "replay_indicators", forbidden)
    calls: list[bool] = []

    def tracked(*args: Any, **kwargs: Any) -> execution.BacktestResult:
        calls.append(kwargs.get("recorder") is not None)
        return execution.run_backtest(*args, **kwargs)

    monkeypatch.setattr("strategy_lab.engine.runner.run_backtest", tracked)

    # when
    outcome = single_pool_run(
        strategy=simple_strategy(),
        candles=trending_bars(),
        pool_id="pool",
        store=RunStore(connection),
        code_state=("e" * 40, False),
        multipliers=(),
    )
    connection.execute("BEGIN")
    try:
        info = ReplayStore(connection).descriptor(outcome.run_id)
    finally:
        connection.execute("ROLLBACK")

    # then
    assert (info["status"], info["reason"], len(outcome.result.equity)) == (
        "unavailable",
        "tooLarge",
        20,
    )
    assert calls == [True]


@pytest.mark.parametrize("version", ["engine", "recorder"])
def test_incompatible_capture_versions_fail_closed_without_reconstruction(
    version: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    manifest, payload, source, trace, risk = authoritative_case(scenarios()["spot-golden"])
    if version == "engine":
        manifest = manifest.model_copy(update={"engine_version": "0.7.0"})
    else:
        trace["recorder_version"] = "unknown"

    def forbidden(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("preparing an incompatible trace executed an engine")

    for name in ("run_backtest", "run_compiled", "run_portfolio"):
        monkeypatch.setattr(execution, name, forbidden)

    # when
    artifact = prepare_artifact(RUN_ID, manifest, payload, risk, trace=trace, inputs=source)

    # then
    assert (artifact.descriptor["status"], artifact.descriptor["reason"], artifact.chunks) == (
        "unavailable",
        "engineUnsupported",
        (),
    )


def test_stored_event_identity_is_source_bound_stable_and_does_not_mutate_the_capture() -> None:
    # given
    manifest, payload, source, trace, risk = authoritative_case(scenarios()["spot-golden"])
    original = copy.deepcopy(trace)

    # when
    first = prepare_artifact(RUN_ID, manifest, payload, risk, trace=trace, inputs=source)
    repeated = prepare_artifact(RUN_ID, manifest, payload, risk, trace=trace, inputs=source)
    other = prepare_artifact(
        RUN_ID,
        manifest.model_copy(update={"code_commit": "f" * 40}),
        payload,
        risk,
        trace=trace,
        inputs=source,
    )
    first_ids = [event["id"] for event in json.loads(first.chunks[0].text)["events"]]
    other_ids = [event["id"] for event in json.loads(other.chunks[0].text)["events"]]

    # then
    assert (first == repeated, first_ids != other_ids, trace == original) == (True, True, True)
