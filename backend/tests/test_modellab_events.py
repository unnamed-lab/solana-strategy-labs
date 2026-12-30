from __future__ import annotations

from typing import Any

import pytest

from strategy_lab.engine.costs import CostModel, SlippageModel
from strategy_lab.engine.loop import BacktestConfig, run_backtest
from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.event_splits import split_events
from strategy_lab.modellab.events import (
    CostProfile,
    average_uniqueness,
    haircut_grid_returns,
    label_events,
)
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy import schema
from strategy_lab.strategy.schema import Strategy, parse_strategy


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


def _short_strategy() -> Strategy:
    return Strategy.model_validate(
        {
            "name": "synthetic short event",
            "version": "1.0.0",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 1_000.0},
            "shortEntry": {"left": {"price": "close"}, "op": "<", "right": 95.0},
            "stops": {
                "stopLoss": {"type": "percent", "pct": 50.0},
                "maxHoldBars": 100,
            },
            "sizing": {"type": "pctEquity", "pct": 10.0},
        }
    )


def _exit_strategy() -> Strategy:
    return Strategy.model_validate(
        {
            "name": "synthetic event exit",
            "version": "1.0.0",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 105.0},
            "exit": {"left": {"price": "close"}, "op": "<", "right": 105.0},
            "stops": {"stopLoss": {"type": "percent", "pct": 50}, "maxHoldBars": 100},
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
    assert base[0].t1_ts == candles[3].ts + 900
    assert pessimistic[0].status == "open_at_end"
    assert pessimistic[0].net_return is None


def test_intrabar_event_is_purged_when_its_candle_closes_at_the_split() -> None:
    # given a signal whose target is touched intrabar on the final train candle
    candles = _bars(
        [
            (100.0, 107.0, 99.0, 106.0),
            (100.0, 101.0, 99.0, 100.0),
            (100.0, 100.5, 99.5, 100.0),
            (100.0, 115.0, 99.0, 105.0),
            (105.0, 106.0, 104.0, 105.0),
        ]
    )
    events = label_events(
        _strategy(maxHoldBars=100),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs()),
    )
    split = split_events(events, cuts=(3_600, 7_200))

    # when / then the bar's signal-dependent outcome is not available before close
    assert events[0].t1_ts == 3_600
    assert split.train == ()
    assert split.dropped_purged == 1


def test_scheduled_exit_outcome_is_known_at_the_fill_open() -> None:
    # given an exit signal at one close and a fill at the following open
    candles = _bars(
        [
            (100.0, 107.0, 99.0, 106.0),
            (106.0, 107.0, 103.0, 104.0),
            (110.0, 111.0, 109.0, 110.0),
        ]
    )

    # when / then label knowledge begins at the executed open, not its later close
    event = label_events(
        _exit_strategy(),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs()),
    )[0]
    assert event.exit_reason == "exitRule"
    assert event.t1_index == 2
    assert event.t1_ts == candles[2].ts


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


def test_pessimistic_long_entry_price_is_adverse() -> None:
    # given a long entry at the next open with 100 bps of additional pessimism
    candles = _bars(
        [
            (100.0, 107.0, 99.0, 106.0),
            (100.0, 101.0, 99.0, 100.0),
            (100.0, 101.0, 99.0, 100.0),
        ]
    )

    # when
    events = label_events(
        _strategy(takeProfit=None, maxHoldBars=100),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs(), pessimistic_bps=100.0),
    )

    # then the long pays 1% more than its reference open
    assert events[0].entry_price == 101.0


def test_pessimistic_short_entry_price_is_adverse() -> None:
    # given a short entry at the next open with 100 bps of additional pessimism
    candles = _bars(
        [
            (100.0, 101.0, 90.0, 94.0),
            (100.0, 101.0, 99.0, 100.0),
            (100.0, 101.0, 99.0, 100.0),
        ]
    )

    # when
    events = label_events(
        _short_strategy(),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs(), pessimistic_bps=100.0),
    )

    # then the short receives 1% less than its reference open
    assert [(event.side, event.entry_price) for event in events] == [("short", 99.0)]


@pytest.mark.skipif(not hasattr(schema, "StrategyV2"), reason="Requires the direction-first schema")
@pytest.mark.parametrize(
    ("high", "reason", "price"), [(101.0, "exitRule", 102.0), (106.0, "stopLoss", 105.0)]
)
def test_short_only_events_use_the_short_sides_stops_and_exit(
    high: float, reason: str, price: float
) -> None:
    # given a short-only strategy with no shared stops or exit
    strategy = parse_strategy(
        {
            "schema": "strategy/v2",
            "name": "synthetic short event",
            "baseTimeframe": "15m",
            "direction": "short",
            "short": {
                "entry": {"left": {"price": "close"}, "op": "<", "right": 95.0},
                "exit": {"left": {"price": "close"}, "op": ">", "right": 98.0},
                "stops": {"stopLoss": {"type": "percent", "pct": 5.0}},
                "sizing": {"type": "fixedUsd", "usd": 1_000.0},
            },
        }
    )
    candles = _bars(
        [
            (100.0, 101.0, 90.0, 94.0),
            (100.0, high, 99.0, 100.0),
            (102.0, 103.0, 99.0, 100.0),
        ]
    )

    # when
    events = label_events(
        strategy, candles, instrument_id="synthetic", profile=CostProfile(costs=_free_costs())
    )

    # then a stop closes intrabar, otherwise the exit rule covers at the next open
    assert [(e.side, e.exit_reason, e.exit_price) for e in events] == [("short", reason, price)]


@pytest.mark.skipif(not hasattr(schema, "StrategyV2"), reason="Requires the direction-first schema")
def test_opposite_signals_keep_their_own_exits_and_strategy_identity() -> None:
    # given a short signal, then a short exit and long signal on the same close
    strategy = parse_strategy(
        {
            "schema": "strategy/v2",
            "name": "synthetic opposite signals",
            "baseTimeframe": "15m",
            "direction": "both",
            "sizing": {"type": "fixedUsd", "usd": 1_000.0},
            "long": {
                "entry": {"left": {"price": "close"}, "op": ">", "right": 98.0},
                "exit": {"left": {"price": "close"}, "op": ">", "right": 120.0},
                "stops": {"stopLoss": {"type": "percent", "pct": 2.0}},
            },
            "short": {
                "entry": {"left": {"price": "close"}, "op": "<", "right": 95.0},
                "exit": {"left": {"price": "close"}, "op": ">", "right": 98.0},
                "stops": {"stopLoss": {"type": "percent", "pct": 5.0}},
            },
        }
    )
    bars = _bars([(100, 101, 90, 94), (100, 103, 99, 99), (100, 101, 97, 100)])
    digest = strategy.strategy_hash()

    # when
    events = label_events(
        strategy, bars, instrument_id="synthetic", profile=CostProfile(costs=_free_costs())
    )

    # then the 3% excursion misses the short stop but hits the long stop
    assert [(e.event_id, e.exit_reason, e.exit_price) for e in events] == [
        (f"synthetic:short:0:{digest[:8]}", "exitRule", 100.0),
        (f"synthetic:long:1:{digest[:8]}", "stopLoss", 98.0),
    ]
    assert all(e.strategy_hash == digest for e in events)


def test_exit_fee_is_charged_on_the_executed_notional() -> None:
    # given an exit with a slippage-adjusted sale price and a notional fee
    candles = _bars(
        [
            (100.0, 107.0, 99.0, 106.0),
            (100.0, 105.0, 99.0, 104.0),
            (110.0, 111.0, 109.0, 110.0),
            (110.0, 111.0, 109.0, 110.0),
        ]
    )
    costs = CostModel(
        fee_bps=100.0,
        network_fee_usd=2.0,
        slippage_model=SlippageModel.REFERENCE_PRICE,
        base_slippage_bps=100.0,
    )

    # when
    events = label_events(
        _exit_strategy(),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=costs),
    )

    # then entry and exit fees use the actual fill prices, not the references
    event = events[0]
    assert event.exit_price == 108.9
    expected_entry_fee = 1_000.0 * 0.01 + 2.0
    executed_exit_notional = (1_000.0 / 101.0) * 108.9
    expected_exit_fee = executed_exit_notional * 0.01 + 2.0
    assert event.fees_usd == pytest.approx(expected_entry_fee + expected_exit_fee)


def test_exit_uses_the_previous_completed_bars_volume_for_pricing() -> None:
    # given a low prior-turnover exit bar followed by a high-volume execution bar
    candles = [
        Candle(ts=0, o=100.0, h=107.0, l=99.0, c=106.0, v=100_000.0),
        Candle(ts=900, o=100.0, h=105.0, l=99.0, c=104.0, v=50_000.0),
        Candle(ts=1_800, o=110.0, h=111.0, l=109.0, c=110.0, v=100_000.0),
        Candle(ts=2_700, o=110.0, h=111.0, l=109.0, c=110.0, v=100_000.0),
    ]
    costs = CostModel(
        fee_bps=0.0,
        network_fee_usd=0.0,
        slippage_model=SlippageModel.VOLUME_PARTICIPATION,
        base_slippage_bps=0.0,
        impact_bps=100.0,
    )

    # when
    event = label_events(
        _exit_strategy(),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=costs),
    )[0]

    # then the exit price uses 50,000 USD of prior turnover, not current volume
    quantity = 1_000.0 / 100.01
    reference_exit_notional = quantity * 110.0
    expected_exit_bps = 100.0 * reference_exit_notional / 50_000.0
    expected_exit = 110.0 * (1.0 - expected_exit_bps / 10_000.0)
    assert event.exit_price == pytest.approx(expected_exit)


def test_participation_limited_entry_is_recorded_as_unfilled() -> None:
    # given a fixed event notional larger than the model's 5% entry capacity
    candles = [
        Candle(ts=0, o=100.0, h=107.0, l=99.0, c=106.0, v=10_000.0),
        Candle(ts=900, o=100.0, h=101.0, l=99.0, c=100.0, v=100_000.0),
        Candle(ts=1_800, o=100.0, h=101.0, l=99.0, c=100.0, v=100_000.0),
    ]
    costs = CostModel(
        fee_bps=30.0,
        network_fee_usd=0.02,
        slippage_model=SlippageModel.VOLUME_PARTICIPATION,
        base_slippage_bps=5.0,
        impact_bps=100.0,
        max_participation=0.05,
    )

    # when / then the signal is preserved as an unfilled opportunity
    event = label_events(
        _strategy(takeProfit=None, maxHoldBars=100),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=costs),
    )[0]
    assert event.status == "unfilled"
    assert event.entry_price is None
    assert event.net_return is None
    assert event.fees_usd == 0.0


def test_gap_before_entry_does_not_use_stale_signal_bar_volume() -> None:
    # given high signal-bar volume but a missing adjacent 15-minute interval
    candles = [
        Candle(ts=0, o=100.0, h=107.0, l=99.0, c=106.0, v=100_000.0),
        Candle(ts=1_800, o=100.0, h=101.0, l=99.0, c=100.0, v=100_000.0),
    ]
    costs = CostModel(
        fee_bps=30.0,
        network_fee_usd=0.02,
        slippage_model=SlippageModel.VOLUME_PARTICIPATION,
        base_slippage_bps=5.0,
        impact_bps=100.0,
        max_participation=0.05,
    )

    # when / then a gap creates no executable fill using stale turnover
    event = label_events(
        _strategy(takeProfit=None, maxHoldBars=100),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=costs),
    )[0]
    assert event.status == "unfilled"
    assert event.entry_price is None


def test_unfilled_exit_remains_open_and_can_close_on_a_later_bar() -> None:
    # given a scheduled exit that first lacks prior turnover, then has capacity
    candles = [
        Candle(ts=0, o=100.0, h=107.0, l=99.0, c=106.0, v=100_000.0),
        Candle(ts=900, o=100.0, h=101.0, l=99.0, c=100.0, v=0.0),
        Candle(ts=1_800, o=110.0, h=111.0, l=109.0, c=110.0, v=100_000.0),
        Candle(ts=2_700, o=110.0, h=111.0, l=109.0, c=110.0, v=100_000.0),
    ]
    costs = CostModel(
        fee_bps=0.0,
        network_fee_usd=0.0,
        slippage_model=SlippageModel.VOLUME_PARTICIPATION,
        base_slippage_bps=0.0,
        impact_bps=100.0,
        max_participation=0.05,
    )

    # when / then failed liquidity leaves the event open for a later execution
    event = label_events(
        _strategy(takeProfit=None, maxHoldBars=1),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=costs),
    )[0]
    assert event.status == "closed"
    assert event.exit_reason == "maxHold"
    assert event.t1_index == 3


def test_full_terminal_loss_is_a_write_off_without_an_exit_fee() -> None:
    # given a long position still open at the end of a pool declared dead
    candles = _series([100.0 + i for i in range(20)])

    # when
    events = label_events(
        _strategy(takeProfit=None, maxHoldBars=100_000),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs()),
        terminal_haircut=1.0,
    )

    # then the position is written off as a total loss, not sold at zero
    event = events[-1]
    assert event.status == "died"
    assert event.exit_reason == "poolWrittenOff"
    assert event.exit_price is None
    assert event.net_return == -1.0
    assert event.fees_usd == 0.0
    grid = haircut_grid_returns([event], base_haircut=1.0, profile=CostProfile(costs=_free_costs()))
    assert grid[1.0] == (-1.0,)
    relabelled = label_events(
        _strategy(takeProfit=None, maxHoldBars=100_000),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=_free_costs()),
        terminal_haircut=0.5,
    )
    matching = next(item for item in relabelled if item.event_id == event.event_id)
    assert grid[0.5] == (matching.net_return,)


def test_dead_pool_with_no_executable_terminal_volume_stays_unlabelled() -> None:
    # given a declared death whose last open interval has no prior trading volume
    candles = [
        Candle(ts=0, o=100.0, h=107.0, l=99.0, c=106.0, v=100_000.0),
        Candle(ts=900, o=100.0, h=101.0, l=99.0, c=100.0, v=0.0),
        Candle(ts=1_800, o=100.0, h=101.0, l=99.0, c=100.0, v=0.0),
    ]
    costs = CostModel(
        fee_bps=0.0,
        network_fee_usd=0.0,
        slippage_model=SlippageModel.VOLUME_PARTICIPATION,
        base_slippage_bps=0.0,
        impact_bps=100.0,
        max_participation=0.05,
    )

    # when / then known terminal evidence without executable liquidity is censored
    event = label_events(
        _strategy(takeProfit=None, maxHoldBars=100),
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=costs),
        terminal_haircut=0.5,
    )[0]
    assert event.status == "died"
    assert event.exit_reason == "poolEndedUnfilled"
    assert event.t1_ts == candles[-1].ts + 900
    assert event.net_return is None
    assert not event.labelled
    assert haircut_grid_returns([event], base_haircut=0.5, profile=CostProfile(costs=costs))[
        0.5
    ] == (None,)


def test_haircut_grid_reprices_slippage_and_exit_fees_for_each_haircut() -> None:
    # given a terminal event whose different exit prices change execution costs
    candles = _series([100.0 + index for index in range(20)])
    profile = CostProfile(
        costs=CostModel(
            fee_bps=100.0,
            network_fee_usd=2.0,
            slippage_model=SlippageModel.REFERENCE_PRICE,
            base_slippage_bps=100.0,
        ),
        pessimistic_bps=25.0,
    )
    base = label_events(
        _strategy(takeProfit=None, maxHoldBars=100_000),
        candles,
        instrument_id="synthetic",
        profile=profile,
        terminal_haircut=0.25,
    )

    # when
    grid = haircut_grid_returns(
        base, base_haircut=0.25, grid=(0.0, 0.25, 0.5, 0.75, 1.0), profile=profile
    )

    # then each scenario exactly matches relabelling with its own execution fee
    for haircut, grid_returns in grid.items():
        replay = label_events(
            _strategy(takeProfit=None, maxHoldBars=100_000),
            candles,
            instrument_id="synthetic",
            profile=profile,
            terminal_haircut=haircut,
        )
        assert grid_returns == tuple(event.net_return for event in replay)


def test_haircut_grid_refuses_a_different_cost_profile() -> None:
    # given terminal labels recorded with one fee/slippage contract
    candles = _series([100.0 + index for index in range(20)])
    recorded = CostProfile(costs=_free_costs())
    events = label_events(
        _strategy(takeProfit=None, maxHoldBars=100_000),
        candles,
        instrument_id="synthetic",
        profile=recorded,
        terminal_haircut=0.5,
    )
    changed = CostProfile(costs=CostModel(fee_bps=25.0, network_fee_usd=0.0))

    # when / then repricing cannot silently change the event's recorded assumptions
    with pytest.raises(ValueError, match="cost profile does not match"):
        haircut_grid_returns(events, base_haircut=0.5, profile=changed)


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


def test_event_matches_engine_costs_for_the_signal_it_took() -> None:
    # given one entry/exit signal and the shared engine's non-zero cost model
    candles = _bars(
        [
            (100.0, 107.0, 99.0, 106.0),
            (106.0, 107.0, 103.0, 104.0),
            (104.0, 105.0, 103.0, 104.0),
            (104.0, 105.0, 103.0, 104.0),
            (104.0, 105.0, 103.0, 104.0),
            (104.0, 105.0, 103.0, 104.0),
        ]
    )
    strategy = _exit_strategy()
    costs = CostModel(
        fee_bps=30.0,
        network_fee_usd=0.02,
        slippage_model=SlippageModel.REFERENCE_PRICE,
        base_slippage_bps=5.0,
    )

    # when both paths run the same signal
    event = label_events(
        strategy,
        candles,
        instrument_id="synthetic",
        profile=CostProfile(costs=costs),
    )[0]
    result = run_backtest(
        strategy,
        candles,
        pool_id="synthetic",
        config=BacktestConfig(costs=costs, risk=RiskConfig()),
    )

    # then entries, exits, fees and net PnL use the same executed fills
    assert len(result.trades) == 1
    trade = result.trades[0]
    assert event.entry_price == pytest.approx(trade.entry_price)
    assert event.exit_price == pytest.approx(trade.exit_price)
    assert event.fees_usd == pytest.approx(trade.fees_usd)
    assert event.net_return is not None
    assert event.net_return * 1_000.0 == pytest.approx(trade.pnl_usd)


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
