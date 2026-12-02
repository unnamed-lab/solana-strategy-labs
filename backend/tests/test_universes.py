from __future__ import annotations

import pytest

from strategy_lab.ingest.universes import (
    UniverseCriteria,
    compute_universe_hash,
    dead_fraction,
    make_universe,
    split_by_activity,
)


def test_universe_hash_ignores_input_order() -> None:
    # given
    criteria = UniverseCriteria()

    # when
    forward = compute_universe_hash(criteria, ["a", "b", "c"])
    backward = compute_universe_hash(criteria, ["c", "b", "a"])

    # then
    assert forward == backward


def test_universe_hash_changes_with_the_criteria() -> None:
    # given
    strict = UniverseCriteria(min_liquidity_usd_seen=50_000)
    loose = UniverseCriteria(min_liquidity_usd_seen=10_000)

    # when / then
    assert compute_universe_hash(strict, ["a"]) != compute_universe_hash(loose, ["a"])


def test_universe_hash_changes_when_a_pool_is_added() -> None:
    # given
    criteria = UniverseCriteria()

    # when / then
    assert compute_universe_hash(criteria, ["a"]) != compute_universe_hash(criteria, ["a", "b"])


def test_universe_deduplicates_and_sorts_pools() -> None:
    # given
    criteria = UniverseCriteria()

    # when
    universe = make_universe(criteria, ["b", "a", "b", "  a  "], created_at=1_000)

    # then
    assert universe.pool_ids == ("a", "b")
    assert universe.size == 2
    assert universe.created_at == 1_000


def test_universe_is_capped_by_max_pools() -> None:
    # given
    criteria = UniverseCriteria(max_pools=2)

    # when
    universe = make_universe(criteria, ["c", "b", "a"], created_at=0)

    # then
    assert universe.pool_ids == ("a", "b")


def test_empty_universe_is_rejected() -> None:
    # given / when / then
    with pytest.raises(ValueError):
        make_universe(UniverseCriteria(), ["   "])


def test_universe_id_is_a_prefix_of_the_hash() -> None:
    # given
    universe = make_universe(UniverseCriteria(), ["pool"], created_at=0)

    # when / then
    assert universe.universe_hash.startswith(universe.id)


def test_pools_that_still_trade_are_alive() -> None:
    # given
    now = 10 * 86_400
    last_bar = {"fresh": now - 3_600, "recent": now - 2 * 86_400, "stale": now - 30 * 86_400}

    # when
    split = split_by_activity(last_bar, now=now)

    # then
    assert split.alive == ("fresh", "recent")
    assert split.dead == ("stale",)
    assert split.unknown == ()


def test_pool_without_data_is_unknown_not_dead() -> None:
    # given
    split = split_by_activity({"empty": None}, now=1_000)

    # when / then
    assert split.unknown == ("empty",)
    assert split.dead == ()
    assert split.total == 1


def test_activity_window_is_configurable() -> None:
    # given
    now = 100 * 86_400
    last_bar = {"pool": now - 10 * 86_400}

    # when
    strict = split_by_activity(last_bar, now=now, active_within_days=7)
    loose = split_by_activity(last_bar, now=now, active_within_days=30)

    # then
    assert strict.dead == ("pool",)
    assert loose.alive == ("pool",)


def test_activity_window_must_be_positive() -> None:
    # given / when / then
    with pytest.raises(ValueError):
        split_by_activity({}, now=0, active_within_days=0)


def test_dead_fraction_ignores_unknown_pools() -> None:
    # given
    now = 10 * 86_400
    split = split_by_activity({"alive": now, "dead": now - 60 * 86_400, "unknown": None}, now=now)

    # when
    fraction = dead_fraction(split)

    # then
    assert fraction == 0.5


def test_dead_fraction_of_an_empty_split_is_zero() -> None:
    # given / when / then
    assert dead_fraction(split_by_activity({}, now=0)) == 0.0
