from __future__ import annotations

import json
import sqlite3
from dataclasses import replace

import pytest

from helpers import simple_strategy, trending_bars
from strategy_lab.engine.costs import CostModel, OrderRejected, SlippageModel
from strategy_lab.engine.loop import BacktestConfig, BacktestResult, run_backtest
from strategy_lab.engine.manifest import cost_model_document, cost_model_from_document
from strategy_lab.engine.reproduce import reproduce_run
from strategy_lab.engine.runner import single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.engine.sensitivity import cost_sensitivity, sensitivity_document
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import PoolMeta, Timeframe


def test_scaling_doubles_every_per_unit_cost() -> None:
    # given
    costs = CostModel(fee_bps=30.0, network_fee_usd=0.02, base_slippage_bps=5.0, impact_bps=100.0)

    # when
    doubled = costs.scaled(2.0)

    # then
    assert doubled.fee_bps == 60.0
    assert doubled.network_fee_usd == pytest.approx(0.04)
    assert doubled.base_slippage_bps == 10.0
    assert doubled.impact_bps == 200.0


def test_scaling_leaves_structural_limits_alone() -> None:
    # given: the cap decides which orders exist, not what they cost
    costs = CostModel(max_participation=0.05, dead_pool_haircut=0.1, liquidity_usd=50_000.0)

    # when
    doubled = costs.scaled(2.0)

    # then
    assert doubled.max_participation == 0.05
    assert doubled.dead_pool_haircut == 0.1
    assert doubled.liquidity_usd == 50_000.0


def test_a_non_positive_multiplier_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="positive"):
        CostModel().scaled(0.0)


def test_cpmm_stress_doubles_the_whole_quote_without_changing_capacity() -> None:
    # #given a $500 quote-in order against a $50,000 quote reserve, plus 5 bps
    costs = CostModel(
        slippage_model=SlippageModel.CPMM_LIQUIDITY, liquidity_usd=100_000, impact_bps=0
    )
    # #when the volume model's coefficient is zero, CPMM impact still applies
    doubled = costs.scaled(2)
    # #then
    assert costs.entry_slippage_bps(500, 20_000) == pytest.approx(105)
    assert doubled.entry_slippage_bps(500, 20_000) == pytest.approx(210)
    assert doubled.buy_price(100, 500, 20_000) == pytest.approx(102.10)
    assert doubled.entry_fill_notional(8_000, 20_000) == 5_000
    with pytest.raises(OrderRejected):
        doubled.entry_slippage_bps(5_001, 20_000)


@pytest.mark.parametrize("side", ["sale", "cover"])
@pytest.mark.parametrize("multiplier", [0.5, 2.0, 3.0])
def test_cpmm_stress_scales_the_adverse_price_move_at_fixed_quantity(
    side: str, multiplier: float
) -> None:
    # #given each side's actual 1x quote, including its own reserve curve
    costs = CostModel(
        slippage_model=SlippageModel.CPMM_LIQUIDITY, liquidity_usd=2_000, base_slippage_bps=0
    )
    stressed = costs.scaled(multiplier)
    # #when the same one-token order is priced against the same reference and reserves
    if side == "sale":
        baseline = 100 - costs.sell_price(100, 100, 10_000)
        move = 100 - stressed.sell_price(100, 100, 10_000)
    else:
        baseline = costs.cover_price(100, 100, 10_000) - 100
        move = stressed.cover_price(100, 100, 10_000) - 100
    # #then no change to liquidity or order size can stand in for a cost multiplier
    assert baseline > 0
    assert move == pytest.approx(multiplier * baseline)


def test_chained_stress_preserves_the_cpmm_factor_in_a_saved_cost_model() -> None:
    # #given compounded cost assumptions chosen as the baseline of a new experiment
    costs = CostModel(slippage_model=SlippageModel.CPMM_LIQUIDITY, liquidity_usd=100_000)
    # #when
    restored = cost_model_from_document(cost_model_document(costs.scaled(2).scaled(1.5)))
    # #then a round trip cannot silently drop impact or add a default to legacy documents
    assert restored.entry_slippage_bps(500, 20_000) == pytest.approx(315)
    assert "cpmm_impact_multiplier" not in cost_model_document(costs)


def test_stress_cannot_turn_a_cpmm_sale_into_negative_proceeds() -> None:
    # #given a 5% sale whose stressed adverse move exceeds the price
    costs = CostModel(slippage_model=SlippageModel.CPMM_LIQUIDITY, liquidity_usd=2_000)
    # #when / #then
    with pytest.raises(OrderRejected):
        costs.scaled(12).sell_price(100, 100, 10_000)


def _run(costs: CostModel) -> BacktestResult:
    return run_backtest(
        simple_strategy(),
        trending_bars(),
        pool_id="pool-1",
        config=BacktestConfig(costs=costs),
    )


def _stored_cpmm_run(
    connection: sqlite3.Connection, cache: CandleCache, multipliers: tuple[float, ...] = (1.0, 2.0)
) -> tuple[RunStore, str]:
    bars = trending_bars()
    cache.upsert_pool(PoolMeta(pool_id="pool-1", network="solana", address="pool-1"))
    cache.upsert_candles("pool-1", Timeframe.M15, bars)
    store = RunStore(connection)
    outcome = single_pool_run(
        strategy=simple_strategy(),
        pool_id="pool-1",
        candles=bars,
        store=store,
        costs=CostModel(slippage_model=SlippageModel.CPMM_LIQUIDITY, liquidity_usd=100_000),
        multipliers=multipliers,
        code_state=("e" * 40, False),
    )
    return store, outcome.run_id


def test_new_cpmm_report_identifies_full_stress_and_reproduces(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # #given a stored run with a real round trip on synthetic candles
    store, run_id = _stored_cpmm_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    # #when
    report = reproduce_run(run_id, store=store, cache=cache)
    # #then
    base, stressed = stored.result["cost_sensitivity"]["runs"]
    assert base["trade_count"] == stressed["trade_count"] == 1
    assert base["result_hash"] == stored.manifest.result_hash
    assert stressed["slippage_usd"] > 1.8 * base["slippage_usd"]
    assert stored.manifest.validation["cost_sensitivity"]["version"] == 2
    assert report.ok and store.get(run_id) == stored


def test_legacy_cpmm_report_reproduces_with_its_original_impact_and_stays_immutable(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # #given the old 2x replay doubled fees and base slippage but left reserves' impact alone
    store, run_id = _stored_cpmm_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    costs = cost_model_from_document(stored.manifest.cost_model)
    old_double = replace(costs, fee_bps=60, network_fee_usd=0.04, base_slippage_bps=10)
    legacy = stored.manifest.model_copy(deep=True)
    legacy.validation["cost_sensitivity"].pop("version", None)
    rows = stored.result["cost_sensitivity"]["runs"]
    rows[1] = {**cost_sensitivity(_run, old_double, (1.0,))[0].document(), "multiplier": 2.0}
    connection.execute(
        "UPDATE runs SET manifest_json = ?, result_json = ? WHERE id = ?",
        (legacy.stored_json(), json.dumps(stored.result), run_id),
    )
    before = store.get(run_id)
    # #when
    report = reproduce_run(run_id, store=store, cache=cache)
    # #then
    assert report.ok and store.get(run_id) == before
    assert "legacy" in report.message.lower()


@pytest.mark.parametrize("version", [3, True, "2"])
def test_unknown_sensitivity_method_is_refused_before_recomputation(
    connection: sqlite3.Connection, cache: CandleCache, version: object
) -> None:
    # #given a manifest that cannot be interpreted by this build
    store, run_id = _stored_cpmm_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    stored.manifest.validation["cost_sensitivity"]["version"] = version
    connection.execute(
        "UPDATE runs SET manifest_json = ? WHERE id = ?", (stored.manifest.stored_json(), run_id)
    )
    # #when
    report = reproduce_run(run_id, store=store, cache=cache)
    # #then
    assert not report.ok and report.recomputed_hash is None and "sensitivity" in report.message


@pytest.mark.parametrize("missing", ["settings", "multipliers", "table"])
def test_reproduction_cannot_skip_missing_sensitivity_evidence(
    connection: sqlite3.Connection, cache: CandleCache, missing: str
) -> None:
    # #given a result with a matching execution hash but incomplete derived evidence
    store, run_id = _stored_cpmm_run(connection, cache)
    stored = store.get(run_id)
    assert stored is not None
    if missing == "settings":
        del stored.manifest.validation["cost_sensitivity"]
    elif missing == "multipliers":
        del stored.manifest.validation["cost_sensitivity"]["multipliers"]
    else:
        del stored.result["cost_sensitivity"]
    connection.execute(
        "UPDATE runs SET manifest_json = ?, result_json = ? WHERE id = ?",
        (stored.manifest.stored_json(), json.dumps(stored.result), run_id),
    )
    # #when
    report = reproduce_run(run_id, store=store, cache=cache)
    # #then
    assert not report.ok and "sensitivity" in report.message


def test_reproduction_respects_an_explicitly_empty_sensitivity_schedule(
    connection: sqlite3.Connection, cache: CandleCache
) -> None:
    # #given the caller opted out of additional engine passes
    store, run_id = _stored_cpmm_run(connection, cache, ())
    # #when
    report = reproduce_run(run_id, store=store, cache=cache)
    # #then an empty schedule must not be replaced by the default scenarios
    assert report.ok, report.message


def test_the_first_row_is_the_run_itself() -> None:
    # given
    costs = CostModel()
    base = _run(costs)

    # when
    rows = cost_sensitivity(_run, costs)

    # then: the 1x replay is a determinism check on the whole engine
    assert rows[0].multiplier == 1.0
    assert rows[0].result_hash == base.result_hash()


def test_higher_costs_never_improve_a_run_with_trades() -> None:
    # given
    costs = CostModel()

    # when
    rows = cost_sensitivity(_run, costs, (1.0, 2.0))

    # then
    assert rows[0].trade_count > 0
    assert rows[1].fees_usd >= rows[0].fees_usd
    assert rows[1].total_return < rows[0].total_return


def test_the_document_lists_the_multipliers_and_the_rows_in_order() -> None:
    # given / when
    rows = cost_sensitivity(_run, CostModel(), (1.0, 2.0, 3.0))
    document = sensitivity_document(rows)

    # then
    assert document["multipliers"] == [1.0, 2.0, 3.0]
    assert [row["multiplier"] for row in document["runs"]] == [1.0, 2.0, 3.0]
