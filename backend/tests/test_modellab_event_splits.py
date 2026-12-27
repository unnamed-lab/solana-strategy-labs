from __future__ import annotations

import pytest

from strategy_lab.modellab.event_splits import (
    EventSplit,
    assert_event_leakage_free,
    split_events,
)
from strategy_lab.modellab.events import Event


def _event(event_id: str, t0: int, t1: int | None) -> Event:
    return Event(
        event_id=event_id,
        instrument_id="synthetic",
        strategy_hash="abc12345",
        side="long",
        t0_index=t0 // 900,
        t0_ts=t0,
        entry_index=t0 // 900 + 1,
        entry_ts=t0 + 900,
        t1_index=None if t1 is None else t1 // 900,
        t1_ts=t1,
        status="closed" if t1 is not None else "open_at_end",
        exit_reason=None if t1 is None else "maxHold",
        entry_price=100.0,
        exit_price=100.0 if t1 is not None else None,
        terminal_close_price=None,
        terminal_prior_volume_usd=None,
        terminal_haircut=None,
        notional_usd=1_000.0,
        net_return=0.0 if t1 is not None else None,
        r_multiple=None,
        fees_usd=0.0,
        cost_profile_hash="profile",
    )


def test_training_event_exiting_after_cut_minus_embargo_is_purged() -> None:
    # given cuts at 1000/2000 with 100s embargo: train limit is 900
    events = [
        _event("kept", 0, 800),
        _event("purged", 100, 950),
        _event("val", 1100, 1200),
        _event("test", 2100, 2200),
        _event("open", 300, None),
    ]

    # when
    split = split_events(events, cuts=(1000, 2000), embargo_seconds=100)

    # then
    assert [events[i].event_id for i in split.train] == ["kept"]
    assert [events[i].event_id for i in split.validation] == ["val"]
    assert [events[i].event_id for i in split.test] == ["test"]
    assert split.dropped_purged == 1
    assert split.dropped_unlabelled == 1


def test_hand_built_crossing_split_is_refused() -> None:
    # given a forged split whose train event exits inside validation
    events = [_event("crossing", 0, 1500), _event("val", 1100, 1200)]
    forged = EventSplit(
        cuts=(1000, 2000),
        embargo_seconds=0,
        train=(0,),
        validation=(1,),
        test=(),
        dropped_unlabelled=0,
        dropped_purged=0,
    )

    # when / then
    with pytest.raises(ValueError, match="not leakage-free"):
        assert_event_leakage_free(events, forged)


def test_variable_exit_lengths_purge_by_t1_not_fixed_horizon() -> None:
    # given two train signals: one exits quickly, one runs past the cut
    events = [
        _event("short", 0, 500),
        _event("long", 10, 5000),
        _event("val", 1100, 1200),
    ]

    # when
    split = split_events(events, cuts=(1000, 2000), embargo_seconds=0)

    # then only the event whose own exit respects the boundary survives
    assert [events[i].event_id for i in split.train] == ["short"]
    assert split.dropped_purged == 1
