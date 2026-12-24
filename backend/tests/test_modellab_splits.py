from __future__ import annotations

import pytest

from strategy_lab.modellab.splits import (
    ChronologicalSplit,
    Segment,
    assert_leakage_free,
    chronological_split,
    walk_forward,
)


def test_the_default_split_is_sixty_twenty_twenty_with_the_tail_purged() -> None:
    # given / when
    split = chronological_split(100)

    # then
    assert (split.train.start, split.train.end) == (0, 59)
    assert (split.validation.start, split.validation.end) == (60, 79)
    assert (split.test.start, split.test.end) == (80, 99)


def test_no_training_label_reaches_the_validation_segment() -> None:
    # given
    split = chronological_split(100, horizon_bars=4, embargo_bars=3)

    # then: every train label window ends before the raw boundary at bar 60
    assert split.train.end == 56
    assert split.train.end + split.horizon_bars <= 60
    assert split.validation.start == 63


def test_the_embargo_bars_belong_to_no_segment() -> None:
    # given / when
    split = chronological_split(100, embargo_bars=5)

    # then
    covered = {index for segment in split.segments for index in range(segment.start, segment.end)}
    assert set(range(60, 65)).isdisjoint(covered)
    assert set(range(80, 85)).isdisjoint(covered)


def test_samples_without_a_complete_label_at_the_tail_are_dropped() -> None:
    # given / when: horizon 10, so the last usable sample is bar 89
    split = chronological_split(100, horizon_bars=10)

    # then
    assert split.test.end == 90
    assert split.test.end + split.horizon_bars == split.total_bars


def test_the_split_is_deterministic_and_documents_itself() -> None:
    # given / when / then
    first = chronological_split(97, horizon_bars=2, embargo_bars=1)
    second = chronological_split(97, horizon_bars=2, embargo_bars=1)
    assert first == second
    document = first.document()
    assert document["kind"] == "chronological"
    assert document["segments"] == [
        {"name": "train", "start": 0, "end": 56, "size": 56},
        {"name": "validation", "start": 59, "end": 75, "size": 16},
        {"name": "test", "start": 78, "end": 95, "size": 17},
    ]


def test_a_share_outside_zero_and_one_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="validation share"):
        chronological_split(100, train_share=0.6, validation_share=0.0)
    with pytest.raises(ValueError, match="test share"):
        chronological_split(100, train_share=0.6, validation_share=0.5)
    with pytest.raises(ValueError, match="train share"):
        chronological_split(100, train_share=0.0)


def test_a_label_without_a_future_bar_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="horizon_bars must be at least 1"):
        chronological_split(100, horizon_bars=0)
    with pytest.raises(ValueError, match="embargo_bars must not be negative"):
        chronological_split(100, embargo_bars=-1)


def test_a_series_too_short_after_purge_is_refused_by_segment() -> None:
    # given / when / then: horizon 60 eats the whole 60-bar train share
    with pytest.raises(ValueError, match="train segment has no usable samples"):
        chronological_split(100, horizon_bars=60)


def test_walk_forward_steps_an_expanding_window() -> None:
    # given / when
    folds = walk_forward(100, train_bars=40, test_bars=10, horizon_bars=2, embargo_bars=1)

    # then
    assert len(folds) == 5
    assert (folds[0].train.start, folds[0].train.end) == (0, 38)
    assert (folds[0].test.start, folds[0].test.end) == (41, 51)
    assert (folds[-1].train.start, folds[-1].train.end) == (0, 78)
    assert (folds[-1].test.start, folds[-1].test.end) == (81, 91)
    for fold in folds:
        assert fold.test.start - fold.train.end >= 3
        assert fold.test.end + 2 <= 100


def test_walk_forward_refuses_when_no_complete_fold_fits() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="no complete walk-forward fold"):
        walk_forward(50, train_bars=40, test_bars=10)


def test_a_hand_built_leaking_split_is_refused() -> None:
    # given: adjacent segments with a one-bar horizon leak the boundary bar
    split = ChronologicalSplit(
        segments=(
            Segment(name="train", start=0, end=60),
            Segment(name="validation", start=60, end=80),
            Segment(name="test", start=80, end=99),
        ),
        total_bars=100,
        horizon_bars=1,
        embargo_bars=0,
    )

    # when / then
    with pytest.raises(ValueError, match="below the purge plus embargo"):
        assert_leakage_free(split)
