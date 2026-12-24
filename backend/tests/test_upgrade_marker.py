"""PostgreSQL marker progression for the additive access schema."""

from __future__ import annotations

import pytest

from strategy_lab.upgrade import postgres_marker_next


def test_marker_two_upgrades_to_three() -> None:
    # given / when / then
    assert postgres_marker_next(("1",)) == "3"
    assert postgres_marker_next(("2",)) == "3"


def test_marker_three_is_current() -> None:
    # given / when / then
    assert postgres_marker_next(("3",)) is None


@pytest.mark.parametrize("current", [None, ("0",), ("4",), ("v2",)])
def test_unknown_marker_is_refused(current: tuple[str] | None) -> None:
    # given / when / then
    with pytest.raises(ValueError):
        postgres_marker_next(current)
