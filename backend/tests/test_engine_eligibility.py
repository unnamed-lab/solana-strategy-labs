"""Forward-session entry eligibility inside the shared engine."""

from dataclasses import replace
from typing import Any

import pytest

from strategy_lab.engine.decisions import TerminalReason
from test_loop import golden_bars, golden_config, golden_strategy, run


def test_signals_before_eligibility_do_not_arm_entries() -> None:
    # #given the golden run, whose first signal closes at ts 900
    baseline = run(golden_strategy(), golden_bars())
    assert baseline.trades[0].entry_ts == 1800

    # #when entries only become eligible at the bar opening at 1800
    result = run(
        golden_strategy(),
        golden_bars(),
        replace(golden_config(), entries_from_ts=1800),
    )

    # #then the ts 1800 close arms the entry and fills at the next open
    assert result.trades[0].entry_ts == 2700
    assert all(decision.ts >= 2700 for decision in result.decisions)
    assert result.trades[0].exit_ts == baseline.trades[0].exit_ts


def test_a_blocked_window_refuses_signals_but_keeps_the_refusal_on_record() -> None:
    # #given a suspension covering the closes at 1800 and 2700
    result = run(
        golden_strategy(),
        golden_bars(),
        replace(golden_config(), entry_blocked_windows=((1800, 3600),)),
    )

    # #then entries arm only at the 2700 close (3600 is outside) and fill at 3600
    assert result.trades[0].entry_ts == 3600
    assert TerminalReason.SKIPPED_HALTED in {intent.reason for intent in result.intents}


def test_a_pending_entry_filling_inside_a_blocked_window_is_dropped() -> None:
    # #given the fill bar at 1800 missing and a suspension during the gap
    bars = [bar for bar in golden_bars() if bar.ts != 1800]
    result = run(
        golden_strategy(),
        bars,
        replace(golden_config(), entry_blocked_windows=((1900, 2700),)),
    )

    # #then the armed entry cannot fill at 2700; the next close fills at 3600
    assert result.trades[0].entry_ts == 3600


def test_blocked_windows_never_stop_an_exit() -> None:
    # #given a suspension covering the exit signal close at 4500
    result = run(
        golden_strategy(),
        golden_bars(),
        replace(golden_config(), entry_blocked_windows=((4500, 5400),)),
    )

    # #then the golden round trip is unchanged
    assert [(trade.entry_ts, trade.exit_ts) for trade in result.trades] == [(1800, 5400)]


@pytest.mark.parametrize(
    "changes",
    [
        {"entries_from_ts": 0},
        {"entries_from_ts": -900},
        {"entry_blocked_windows": ((1800, 1800),)},
        {"entry_blocked_windows": ((2700, 1800),)},
        {"entry_blocked_windows": ((0, 900), (450, 1800))},
        {"entry_blocked_windows": ((1800, 3600), (900, 1800))},
    ],
)
def test_invalid_eligibility_inputs_are_refused(changes: dict[str, Any]) -> None:
    # #given / #when / #then
    with pytest.raises(ValueError):
        replace(golden_config(), **changes).__post_init__()
