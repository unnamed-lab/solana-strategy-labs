"""Runnable fixed-v1 price-action hypothesis. Synthetic bars are not market evidence."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, replace

import pytest
from pydantic import ValidationError

from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.loop import BacktestConfig, run_backtest
from strategy_lab.engine.replay import ReplayRecorder, canonical_json
from strategy_lab.engine.reproduce import reproduce_run
from strategy_lab.engine.runner import single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle, PoolMeta
from strategy_lab.paper.fold import fold_session
from strategy_lab.paper.models import PaperConfig, PaperSession, PaperStatus
from strategy_lab.price_action import DetectorConfig, detect_trendline_breakouts
from strategy_lab.price_action.runtime import RESISTANCE_BREAKOUT, breakout_series
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.compile import compile_strategy
from strategy_lab.strategy.registry import get, implementation_for, resolve_params
from strategy_lab.strategy.registry.probe import causality_mismatches
from strategy_lab.strategy.schema import IndicatorRef, Strategy
from strategy_lab.timeframes import Timeframe


def synthetic_bars(frame: Timeframe = Timeframe.M15) -> list[Candle]:
    highs = (10, 11, 14, 11, 10, 11, 13, 11, 10, 12, 13, 14, 15, 16, 17, 16, 15, 14, 13, 12)
    return [
        Candle(
            index * frame.seconds,
            float(high - 1),
            float(high),
            float(high - 2),
            float(high - 1),
            1_000_000.0,
        )
        for index, high in enumerate(highs)
    ]


def hypothesis(frame: Timeframe = Timeframe.M15) -> Strategy:
    return Strategy.model_validate(
        {
            "name": "Resistance breakout hypothesis (synthetic test)",
            "baseTimeframe": frame.value,
            "entry": {"left": {"ind": RESISTANCE_BREAKOUT}, "op": ">", "right": 0.5},
            "stops": {"maxHoldBars": 2},
            "sizing": {"type": "fixedUsd", "usd": 100},
        }
    )


@pytest.mark.parametrize("frame", [Timeframe.M15, Timeframe.H1])
def test_registry_outputs_match_the_real_detector_on_two_native_timeframes(
    frame: Timeframe,
) -> None:
    # given
    bars = synthetic_bars(frame)
    expected = detect_trendline_breakouts(bars, frame.seconds, DetectorConfig())
    # when
    actual = compile_strategy(hypothesis(frame), bars).indicator_series(
        IndicatorRef(ind=RESISTANCE_BREAKOUT)
    )
    # then
    assert actual == list(expected.breakout)


def test_known_answer_breakout_is_nonzero_only_on_bar_eleven() -> None:
    # given / when
    values = breakout_series(synthetic_bars(), {}, timeframe=Timeframe.M15)["breakout"]
    # then
    assert values == [None] * 4 + [0.0] * 7 + [1.0] + [0.0] * 8


def test_known_answer_does_not_trigger_on_structural_confirmation() -> None:
    # given / when
    compiled = compile_strategy(hypothesis(), synthetic_bars())
    # then
    assert (compiled.entry_at(8), compiled.entry_at(11)) == (False, True)


def test_native_pattern_rejects_a_coarser_operand_before_execution() -> None:
    # given
    document = json.loads(hypothesis().canonical())
    document["entry"]["left"]["tf"] = "1h"
    # when / then
    with pytest.raises(ValidationError, match=r"native.*execution timeframe"):
        Strategy.model_validate(document)


def test_versioned_fixed_configuration_does_not_accept_indicator_parameter_aliases() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="does not take period"):
        resolve_params(get(RESISTANCE_BREAKOUT), {"period": 1})


def test_direct_adapter_refuses_silently_ignored_configuration() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="fixed versioned configuration"):
        breakout_series(synthetic_bars(), {"pivot_span": 1}, timeframe=Timeframe.M15)


def test_price_action_causality_probe_is_not_a_vacuous_zero_series() -> None:
    # given
    bars = synthetic_bars()
    assert 1.0 in breakout_series(bars, {}, timeframe=Timeframe.M15)["breakout"]
    # when / then
    assert causality_mismatches(get(RESISTANCE_BREAKOUT), bars, timeframe=Timeframe.M15) == []


@pytest.mark.parametrize("cut", [4, 8, 11, 12, 15])
def test_prefix_signal_values_do_not_change_when_future_candles_arrive(cut: int) -> None:
    # given
    bars = synthetic_bars()
    full = breakout_series(bars, {}, timeframe=Timeframe.M15)["breakout"]
    # when / then
    assert breakout_series(bars[:cut], {}, timeframe=Timeframe.M15)["breakout"] == full[:cut]


def test_gap_ends_the_formation_instead_of_forward_filling_it() -> None:
    # given
    bars = [
        replace(bar, ts=bar.ts + (900 if index >= 9 else 0))
        for index, bar in enumerate(synthetic_bars())
    ]
    # when / then
    assert 1.0 not in breakout_series(bars, {}, timeframe=Timeframe.M15)["breakout"]


def test_warmup_cannot_trigger_a_negated_rule() -> None:
    # given
    document = json.loads(hypothesis().canonical())
    document["entry"] = {"not": document["entry"]}
    # when
    compiled = compile_strategy(Strategy.model_validate(document), synthetic_bars())
    # then
    assert compiled.entry_at(2) is None


def test_pattern_strategy_enters_at_the_next_open_not_the_breakout_close() -> None:
    # given
    bars = synthetic_bars()
    # when
    result = run_backtest(hypothesis(), bars, pool_id="synthetic")
    # then
    assert [(trade.entry_index, trade.entry_ts) for trade in result.trades] == [(12, bars[12].ts)]


def test_entry_uses_existing_costs_rather_than_the_raw_open() -> None:
    # given
    bars = synthetic_bars()
    # when
    result = run_backtest(hypothesis(), bars, pool_id="synthetic")
    # then
    assert result.trades[0].entry_price > bars[12].o and result.metrics.fees_usd > 0


def test_a_last_bar_trigger_has_no_invented_next_open_fill() -> None:
    # given / when
    result = run_backtest(hypothesis(), synthetic_bars()[:12], pool_id="synthetic")
    # then
    assert result.trades == ()


def test_recording_the_pattern_signal_does_not_change_results() -> None:
    # given
    bars, strategy = synthetic_bars(), hypothesis()
    expected = run_backtest(strategy, bars, pool_id="synthetic")
    # when
    recorder = ReplayRecorder()
    recorded = run_backtest(strategy, bars, pool_id="synthetic", recorder=recorder)
    # then
    assert asdict(recorded) == asdict(expected)


def test_repeat_pattern_replay_is_byte_identical() -> None:
    # given / when
    documents = []
    for _ in range(2):
        recorder = ReplayRecorder()
        run_backtest(hypothesis(), synthetic_bars(), pool_id="synthetic", recorder=recorder)
        documents.append(canonical_json(recorder.document()))
    # then
    assert documents[0] == documents[1]


def test_replay_publishes_the_signal_only_at_its_actual_candle_close() -> None:
    # given
    recorder = ReplayRecorder()
    # when
    run_backtest(hypothesis(), synthetic_bars(), pool_id="synthetic", recorder=recorder)
    samples = [frame["indicator_values"][0] for frame in recorder.document()["frames"]]
    # then
    assert [
        (index, sample["known_at_ts"])
        for index, sample in enumerate(samples)
        if sample["value"] == 1.0
    ] == [(11, 12 * 900)]


def test_paper_batch_refold_matches_backtest_trades_and_equity() -> None:
    # given
    strategy, bars, risk, costs = hypothesis(), synthetic_bars(), RiskConfig(), CostModel()
    session = PaperSession(
        id="synthetic-price-action",
        status=PaperStatus.RUNNING,
        config=PaperConfig(
            strategy=strategy,
            risk=risk,
            costs=costs,
            allocation=AllocationConfig(),
            initial_equity_usd=10_000,
            pools=("synthetic",),
            symbols={},
        ),
        created_at=0,
        started_at=0,
        last_tick_at=None,
        paused_at=None,
        killed_at=None,
        kill_at_ts=None,
    )
    expected = run_backtest(
        strategy, bars, pool_id="synthetic", config=BacktestConfig(risk=risk, costs=costs)
    )
    # when
    actual = fold_session(session, {"synthetic": bars})
    # then
    assert (actual.trades, actual.equity) == (
        tuple(asdict(trade) for trade in expected.trades),
        tuple(asdict(point) for point in expected.equity),
    )


def test_stored_pattern_backtest_reproduces_exactly(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # given
    bars = synthetic_bars()
    cache.upsert_pool(PoolMeta(pool_id="synthetic", network="solana", address="synthetic"))
    cache.upsert_candles("synthetic", Timeframe.M15, bars)
    store = RunStore(connection)
    result = single_pool_run(
        strategy=hypothesis(),
        pool_id="synthetic",
        candles=bars,
        store=store,
        data_origin="synthetic",
    )
    # when
    report = reproduce_run(result.run_id, store=store, cache=cache)
    # then
    assert report.ok and report.stored_hash == report.recomputed_hash


def test_legacy_strategy_canonical_hash_is_unchanged() -> None:
    # given
    strategy = Strategy.model_validate(
        {
            "name": "Legacy hash oracle",
            "baseTimeframe": "15m",
            "entry": {"left": {"ind": "ema", "period": 20}, "op": ">", "right": 0},
            "sizing": {"type": "pctEquity", "pct": 10},
            "stops": {"maxHoldBars": 96},
        }
    )
    # when / then
    assert (
        strategy.strategy_hash()
        == "0b3c89c0f33ca4b98cf1800ae8193767e6f9f8901c07533163ab58c73d9c08c1"
    )


def test_registry_admits_only_an_actual_callable_not_a_catalogue_stub() -> None:
    # given
    spec = get(RESISTANCE_BREAKOUT)
    # when / then
    assert (
        implementation_for(spec).batch(synthetic_bars(), {}, timeframe=Timeframe.M15)["breakout"][
            11
        ]
        == 1.0
    )
