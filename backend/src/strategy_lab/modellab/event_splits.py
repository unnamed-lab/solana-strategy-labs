"""Calendar splits for events, purged by actual exit time `t1` (ML-NEXT R1).

Engine exits vary in length, so a fixed sample-count purge cannot prove
that a training label never reaches into the next segment. These splits
cut on the calendar: an event belongs to the segment containing its
signal time `t0`, and a training event is dropped outright when its exit
`t1` reaches the next segment's start minus the embargo. Unlabelled
events (`open_at_end`) belong to no segment. Joint-time across assets:
one cut set applies to every instrument in the batch.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from strategy_lab.modellab.events import Event

__all__ = [
    "EventSplit",
    "assert_event_leakage_free",
    "split_events",
]


@dataclass(frozen=True, slots=True)
class EventSplit:
    """Event positions per segment, cuts in epoch seconds."""

    cuts: tuple[int, ...]
    embargo_seconds: int
    train: tuple[int, ...]
    validation: tuple[int, ...]
    test: tuple[int, ...]
    dropped_unlabelled: int
    dropped_purged: int

    def document(self) -> dict[str, object]:
        return {
            "kind": "event-calendar",
            "cuts": list(self.cuts),
            "embargoSeconds": self.embargo_seconds,
            "train": len(self.train),
            "validation": len(self.validation),
            "test": len(self.test),
            "droppedUnlabelled": self.dropped_unlabelled,
            "droppedPurged": self.dropped_purged,
        }


def _segment_of(ts: int, cuts: tuple[int, ...]) -> int:
    segment = 0
    for cut in cuts:
        if ts >= cut:
            segment += 1
    return segment


def split_events(
    events: Sequence[Event],
    *,
    cuts: tuple[int, ...],
    embargo_seconds: int = 0,
) -> EventSplit:
    """Assign labelled events to train/validation/test by `t0`, purge by `t1`."""
    if len(cuts) != 2 or cuts[0] >= cuts[1]:
        raise ValueError("Event splits need exactly two increasing cuts")
    if embargo_seconds < 0:
        raise ValueError("embargo_seconds must not be negative")
    ordered = sorted(range(len(events)), key=lambda i: (events[i].t0_ts, events[i].event_id))
    train: list[int] = []
    validation: list[int] = []
    test: list[int] = []
    dropped_unlabelled = 0
    dropped_purged = 0
    boundaries = (cuts[0], cuts[1], None)
    for position in ordered:
        event = events[position]
        if not event.labelled or event.t1_ts is None:
            dropped_unlabelled += 1
            continue
        segment = _segment_of(event.t0_ts, cuts)
        boundary = boundaries[segment]
        if boundary is not None and event.t1_ts >= boundary - embargo_seconds:
            dropped_purged += 1
            continue
        if segment == 0:
            train.append(position)
        elif segment == 1:
            validation.append(position)
        else:
            test.append(position)
    split = EventSplit(
        cuts=cuts,
        embargo_seconds=embargo_seconds,
        train=tuple(train),
        validation=tuple(validation),
        test=tuple(test),
        dropped_unlabelled=dropped_unlabelled,
        dropped_purged=dropped_purged,
    )
    assert_event_leakage_free(events, split)
    return split


def assert_event_leakage_free(events: Sequence[Event], split: EventSplit) -> None:
    """Refuse any split whose training labels reach a later segment."""
    segments = (split.train, split.validation, split.test)
    starts = (None, split.cuts[0], split.cuts[1])
    for segment_index, positions in enumerate(segments):
        boundary = starts[segment_index]
        next_boundary: int | None = (
            split.cuts[segment_index] if segment_index < len(split.cuts) else None
        )
        del boundary
        if next_boundary is None:
            continue
        limit = next_boundary - split.embargo_seconds
        for position in positions:
            event = events[position]
            if event.t1_ts is None or event.t1_ts >= limit:
                raise ValueError(
                    f"event {event.event_id} exits at {event.t1_ts}, reaching the "
                    f"next segment boundary ({limit}); split is not leakage-free"
                )
            if segment_index == 0 and event.t0_ts >= split.cuts[0]:
                raise ValueError(f"train event {event.event_id} signals after the cut")
            if segment_index == 1 and event.t0_ts >= split.cuts[1]:
                raise ValueError(f"validation event {event.event_id} signals after the cut")
