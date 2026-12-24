"""Leakage-resistant sample splits for Model Lab experiments.

The backtest engine splits one continuous run (`engine/splits.py`): a
position opened in training is still open in validation, and that is correct
for a run. Labelled samples are a different object. A sample at bar ``i``
carries features known at bar ``i`` close and a label computed from a future
horizon (bars ``i + 1`` to ``i + horizon``). A training sample whose label
window reaches the validation segment has trained on validation outcomes,
and no holdout number computed afterwards means anything.

Splits here therefore work on sample indices and are stricter than the
minimum overlap purge:

- chronological order only; samples are never shuffled,
- purge: the ``horizon`` samples before a boundary are dropped from the
  earlier segment, so no training label uses a bar at or after the next
  segment's raw boundary,
- embargo: a further ``embargo`` bars after each boundary belong to no
  segment, so serial correlation just past the cut cannot carry the answer
  across it,
- tail: samples whose label window runs past the end of the series have no
  label and are dropped, never fabricated.

Pure and deterministic: bar counts in, index ranges out. No I/O, clock or
randomness, matching the engine purity rule. Segment sizes carry no
statistical promise; the experiment layer reports sample counts and flags
small ones, as the engine flags segments under 30 trades.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

__all__ = [
    "SEGMENT_NAMES",
    "ChronologicalSplit",
    "Segment",
    "WalkForwardFold",
    "assert_leakage_free",
    "chronological_split",
    "walk_forward",
]

SEGMENT_NAMES = ("train", "validation", "test")


@dataclass(frozen=True, slots=True)
class Segment:
    """One half-open range of sample indices, ``[start, end)``."""

    name: str
    start: int
    end: int

    @property
    def size(self) -> int:
        return self.end - self.start

    def document(self) -> dict[str, str | int]:
        return {"name": self.name, "start": self.start, "end": self.end, "size": self.size}


@dataclass(frozen=True, slots=True)
class ChronologicalSplit:
    """Train, validation and an untouched test segment over one series."""

    segments: tuple[Segment, Segment, Segment]
    total_bars: int
    horizon_bars: int
    embargo_bars: int

    @property
    def train(self) -> Segment:
        return self.segments[0]

    @property
    def validation(self) -> Segment:
        return self.segments[1]

    @property
    def test(self) -> Segment:
        return self.segments[2]

    def document(self) -> dict[str, object]:
        return {
            "kind": "chronological",
            "totalBars": self.total_bars,
            "horizonBars": self.horizon_bars,
            "embargoBars": self.embargo_bars,
            "segments": [segment.document() for segment in self.segments],
        }


@dataclass(frozen=True, slots=True)
class WalkForwardFold:
    """One expanding-window fold; the test window is never trained on."""

    train: Segment
    test: Segment

    def document(self) -> dict[str, object]:
        return {"train": self.train.document(), "test": self.test.document()}


def _check_counts(total_bars: int, horizon_bars: int, embargo_bars: int) -> None:
    if total_bars < 1:
        raise ValueError("total_bars must be at least 1")
    if horizon_bars < 1:
        raise ValueError("horizon_bars must be at least 1: a label needs a future bar")
    if embargo_bars < 0:
        raise ValueError("embargo_bars must not be negative")


def _segment_at(name: str, first_sample: int, end_exclusive: int) -> Segment:
    result = Segment(name=name, start=first_sample, end=end_exclusive)
    if result.size < 1:
        raise ValueError(
            f"the {name} segment has no usable samples after purge and embargo; "
            "the series is too short for these settings"
        )
    return result


def chronological_split(
    total_bars: int,
    *,
    train_share: float = 0.6,
    validation_share: float = 0.2,
    horizon_bars: int = 1,
    embargo_bars: int = 0,
) -> ChronologicalSplit:
    """Split sample indices chronologically, purging labels at each boundary.

    The test segment is the final holdout. It exists to be reported on, not
    tuned against: selection belongs to the validation segment.
    """
    _check_counts(total_bars, horizon_bars, embargo_bars)
    shares = (train_share, validation_share, 1.0 - train_share - validation_share)
    for name, share in zip(SEGMENT_NAMES, shares, strict=True):
        if not math.isfinite(share) or not 0.0 < share < 1.0:
            raise ValueError(f"the {name} share must be above 0 and below 1")
    if abs(sum(shares) - 1.0) > 1e-9:  # guarded by construction; kept explicit
        raise ValueError("split shares must sum to 1")

    train_raw_end = int(total_bars * train_share)
    validation_raw_end = train_raw_end + int(total_bars * validation_share)
    label_last_end = total_bars - horizon_bars

    train = _segment_at("train", 0, train_raw_end - horizon_bars)
    validation = _segment_at(
        "validation",
        train_raw_end + embargo_bars,
        validation_raw_end - horizon_bars,
    )
    test = _segment_at(
        "test",
        validation_raw_end + embargo_bars,
        label_last_end,
    )
    split = ChronologicalSplit(
        segments=(train, validation, test),
        total_bars=total_bars,
        horizon_bars=horizon_bars,
        embargo_bars=embargo_bars,
    )
    assert_leakage_free(split)
    return split


def walk_forward(
    total_bars: int,
    *,
    train_bars: int,
    test_bars: int,
    step_bars: int | None = None,
    horizon_bars: int = 1,
    embargo_bars: int = 0,
) -> tuple[WalkForwardFold, ...]:
    """Expanding-window folds with the same purge and embargo discipline.

    Each fold trains on ``[0, train_end - horizon)`` and tests on a full
    ``test_bars`` window whose labels complete inside the series. Folds step
    the raw train end forward by ``step_bars`` (the test width by default)
    and stop when a full test window no longer fits.
    """
    _check_counts(total_bars, horizon_bars, embargo_bars)
    step = test_bars if step_bars is None else step_bars
    for name, value in (
        ("train_bars", train_bars),
        ("test_bars", test_bars),
        ("step_bars", step),
    ):
        if value < 1:
            raise ValueError(f"{name} must be at least 1")

    folds: list[WalkForwardFold] = []
    train_raw_end = train_bars
    while True:
        train = _segment_at("train", 0, train_raw_end - horizon_bars)
        test_start = train_raw_end + embargo_bars
        test_end = test_start + test_bars
        if test_end > total_bars - horizon_bars:
            break
        fold = WalkForwardFold(
            train=train,
            test=Segment(name="test", start=test_start, end=test_end),
        )
        _check_pair(fold.train, fold.test, horizon_bars, embargo_bars)
        folds.append(fold)
        train_raw_end += step

    if not folds:
        raise ValueError(
            "no complete walk-forward fold fits this series; "
            "lengthen the series or shorten the windows"
        )
    return tuple(folds)


def _check_pair(
    earlier: Segment,
    later: Segment,
    horizon_bars: int,
    embargo_bars: int,
) -> None:
    if earlier.start < 0 or later.end <= later.start or earlier.end <= earlier.start:
        raise ValueError("segments must be non-empty and start at or after bar 0")
    if later.start < earlier.end:
        raise ValueError(
            f"the {later.name} segment starts at sample {later.start}, before the "
            f"{earlier.name} segment ends at {earlier.end}: samples overlap"
        )
    gap = later.start - earlier.end
    if gap < horizon_bars + embargo_bars:
        raise ValueError(
            f"gap between the {earlier.name} and {later.name} segments is {gap} bars, "
            f"below the purge plus embargo of {horizon_bars + embargo_bars}"
        )


def assert_leakage_free(split: ChronologicalSplit) -> None:
    """Refuse a hand-built split whose labels could cross a boundary."""
    train, validation, test = split.segments
    _check_pair(train, validation, split.horizon_bars, split.embargo_bars)
    _check_pair(validation, test, split.horizon_bars, split.embargo_bars)
    if test.end + split.horizon_bars > split.total_bars:
        raise ValueError("test samples near the end have incomplete labels")
    if train.start != 0:
        raise ValueError("the train segment must start at the first sample")
