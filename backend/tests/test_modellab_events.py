from __future__ import annotations

from typing import Any

from strategy_lab.engine.costs import CostModel, SlippageModel
from strategy_lab.engine.loop import BacktestConfig, run_backtest
from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.events import CostProfile, average_uniqueness, label_events
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.schema import Strategy


def _series(closes: list[float]) -> list[Candle]:
    bars: list[Candle] = []
    previous = closes[0]
    for index, close in enumerate(closes):
        bars.append(
            Candle(
                ts=index * 900,
                o=previous,
                h=max(previous, close) + 0.5,
                l=min(previous, close) - 0.5,
                c=close,
                v=1_000_000.0,
            )
        )
        previous = close
    return bars


def _bars(rows: list[tuple[float, float, float, float]]) -> list[Candle]:
    return [
        Candle(ts=i * 900, o=open_, h=high, l=low, c=close, v=1_000_000.0)
        for i, (open_, high, low, close) in enumerate(rows)
    ]


def _free_costs() -> CostModel:
    return CostModel(
        fee_bps=0.0,
        network_fee_usd=0.0,
        slippage_model=SlippageModel.REFERENCE_PRICE,
        base_slippage_bps=0.0,
    )


def _strategy(**stops_override: Any) -> Strategy:
    stops: dict[str, Any] = {
        "stopLoss": {"type": "percent", "pct": 50},
        "takeProfit": {"type": "percent", "pct": 10},
        "maxHoldBars": 5,
    }
    stops.update(stops_override)
    return Strategy.model_validate(
        {
            "name": "mlnext synthetic",
            "version": "1.0.0",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 105.0},
            "stops": stops,
            "sizing": {"type": "pctEquity", "pct": 10.0},
        }
    )


def test_every_signal_is_labelled_independently_of_portfolio_state() -> None:
    # given a rising series where signals fire on consecutive bars
    candles = _series([100.0 + i for i in range(20)])
    profile = CostProfile(costs=_free_costs())

    # when
    events = label_events(_strategy(), candles, instrument_id="synthetic", profile=profile)

    # then several overlapping events exist, which a flat-only engine could never take
    assert len(events) >= 3
    assert all(e.entry_ts == e.t0_ts + 900 for e in events)
    closed = [e for e in events if e.status == "closed"]
    assert closed
    for event in closed:
        assert event.net_return is not None
        assert abs(event.net_return - (event.exit_price / event.entry_price - 1.0)) < 1e-9  # type: ignore[operator]


def test_wick_target_fills_in_base_profile_but_not_pessimistic() -> None:
    # given entry at 100, 10% target at 110, and a wick to 115 closing at 105
    candles = _bars(
        [
            (100.0, 101.0, 99.0, 100.0),
            (100.0, 101.0, 99.0, 110.0),
            (100.0, 100.5, 99.5, 100.0),
            (100.0, 115.0, 99.0, 105.0),
            (105.0, 106.0, 104.0, 105.0),
            (105.0, 106.0, 104.0, 105.0),
        ]
    )
    strategy = _strategy(maxHoldBars=100)
    base = label_events(
        strategy, candles, instrument_id="synthetic", profile=CostProfile(costs=_free_costs())
    )
    pessimistic = label_events(
        strategy,
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs(), trade_through_targets=True),
    )

    # then the base profile takes the wick profit; pessimistic requires a close beyond
    assert base[0].exit_reason == "takeProfit"
    assert base[0].t1_ts == candles[3].ts
    assert pessimistic[0].status == "open_at_end"
    assert pessimistic[0].net_return is None


def test_dying_pool_events_close_at_haircut_instead_of_vanishing() -> None:
    # given a series ending with positions open and declared pool death
    candles = _series([100.0 + i for i in range(20)])
    strategy = _strategy(takeProfit=None, maxHoldBars=100_000)

    # when
    events = label_events(
        strategy,
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs()),
        terminal_haircut=0.5,
    )

    # then the last event is a labelled died outcome at half the last close
    died = [e for e in events if e.status == "died"]
    assert died
    last = died[-1]
    assert last.exit_reason == "poolEnded"
    assert last.exit_price is not None
    assert abs(last.exit_price - candles[-1].c * 0.5) < 1e-9
    assert last.net_return is not None


def test_open_events_without_terminal_evidence_are_unlabelled() -> None:
    # given the same series with no death declaration
    candles = _series([100.0 + i for i in range(20)])
    strategy = _strategy(takeProfit=None, maxHoldBars=100_000)

    # when / then
    events = label_events(
        strategy,
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs()),
    )
    assert events[-1].status == "open_at_end"
    assert events[-1].net_return is None
    assert not events[-1].labelled


def test_event_matches_engine_trade_for_the_signal_it_took() -> None:
    # given one entry signal, then a fall through the exit rule, zero costs
    candles = _bars(
        [
            (100.0, 101.0, 99.0, 106.0),
            (106.0, 107.0, 105.0, 104.0),
            (104.0, 105.0, 103.0, 104.0),
            (104.0, 105.0, 103.0, 104.0),
            (104.0, 105.0, 103.0, 104.0),
            (104.0, 105.0, 103.0, 104.0),
            (104.0, 105.0, 103.0, 104.0),
        ]
    )
    strategy = Strategy.model_validate(
        {
            "name": "mlnext parity",
            "version": "1.0.0",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 105.0},
            "exit": {"left": {"price": "close"}, "op": "<", "right": 105.0},
            "stops": {"stopLoss": {"type": "percent", "pct": 50}, "maxHoldBars": 100},
            "sizing": {"type": "pctEquity", "pct": 10.0},
        }
    )
    costs = _free_costs()

    # when both paths run the same signal at the same 1,000 USD notional
    events = label_events(
        strategy,
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=costs),
        notional_usd=1_000.0,
    )
    result = run_backtest(
        strategy,
        list(candles),
        pool_id="synthetic",
        config=BacktestConfig(costs=costs, risk=RiskConfig()),
    )

    # then the single engine trade and the single event agree on prices and PnL
    assert len(events) == 1
    assert len(result.trades) == 1
    trade = result.trades[0]
    event = events[0]
    assert event.entry_price == trade.entry_price
    assert event.exit_price == trade.exit_price
    assert event.net_return is not None
    assert abs(event.net_return * 1_000.0 - trade.pnl_usd) < 1e-6


def test_average_uniqueness_weights_overlap_below_one() -> None:
    # given overlapping events from consecutive signals
    candles = _series([100.0 + i for i in range(30)])
    events = label_events(
        _strategy(),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs()),
    )

    # when / then
    weights = average_uniqueness(events)
    assert len(weights) == len(events)
    labelled_weights = [w for w, e in zip(weights, events, strict=True) if e.labelled]
    assert all(0.0 < w <= 1.0 for w in labelled_weights)
    assert all(w == 0.0 for w, e in zip(weights, events, strict=True) if not e.labelled)
    assert sum(weights) < len(labelled_weights)
