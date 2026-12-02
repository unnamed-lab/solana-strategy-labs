"""Interval arithmetic for API coverage tracking.

A pool has no trades in some intervals, so "fetched" and "has rows" are
different facts. Coverage is therefore tracked from the fetch log, not from the
candles table: refetching a covered-but-empty range would waste calls forever.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from strategy_lab.ingest.models import Interval


def merge(intervals: Iterable[Interval]) -> list[Interval]:
    """Merge overlapping or touching intervals into a sorted, disjoint list."""
    ordered = sorted(intervals, key=lambda item: (item.start, item.end))
    merged: list[Interval] = []
    for item in ordered:
        if not merged or item.start > merged[-1].end:
            merged.append(Interval(item.start, item.end))
            continue
        previous = merged[-1]
        merged[-1] = Interval(previous.start, max(previous.end, item.end))
    return merged


def subtract(requested: Interval, covered: Sequence[Interval]) -> list[Interval]:
    """Return the parts of `requested` not covered by `covered`."""
    if requested.end <= requested.start:
        return []

    remaining: list[Interval] = []
    cursor = requested.start
    for item in merge(covered):
        if item.end <= cursor:
            continue
        if item.start >= requested.end:
            break
        if item.start > cursor:
            remaining.append(Interval(cursor, min(item.start, requested.end)))
        cursor = max(cursor, item.end)
        if cursor >= requested.end:
            break
    if cursor < requested.end:
        remaining.append(Interval(cursor, requested.end))
    return remaining


def bar_count(interval: Interval, step_seconds: int) -> int:
    """Number of bars of `step_seconds` whose open time falls inside the interval."""
    if interval.end <= interval.start or step_seconds <= 0:
        return 0
    return (interval.end - interval.start) // step_seconds
