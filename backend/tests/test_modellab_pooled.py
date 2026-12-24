from __future__ import annotations

import math

import pytest

sklearn = pytest.importorskip("sklearn")

from strategy_lab.ingest.models import Candle  # noqa: E402
from strategy_lab.modellab.fetch import chunk_ranges  # noqa: E402
from strategy_lab.modellab.pooled import (  # noqa: E402
    DERIVED_NAMES,
    build_asset_features,
    build_pooled_samples,
    time_split_indices,
    train_candidates,
)
from strategy_lab.timeframes import Timeframe  # noqa: E402


def _candles(closes: list[float]) -> list[Candle]:
    bars: list[Candle] = []
    previous = closes[0]
    for index, close in enumerate(closes):
        bars.append(
            Candle(
                ts=index * 3600,
                o=previous,
                h=max(previous, close) + 0.25,
                l=min(previous, close) - 0.25,
                c=close,
                v=0.0,
            )
        )
        previous = close
    return bars


def _wave(count: int = 900, phase: float = 0.0) -> list[Candle]:
    closes = [
        100.0 * (1.0 + 0.08 * math.sin(index / 11.0 + phase)) + ((index * 37) % 5 - 2) * 0.02
        for index in range(count)
    ]
    return _candles(closes)


def test_chunk_ranges_are_aligned_and_bounded() -> None:
    # given / when
    chunks = chunk_ranges(0, 90 * 86_400, 3600, 31 * 86_400)

    # then
    assert len(chunks) == 3
    assert chunks[0][0] == 0 and chunks[-1][1] == 90 * 86_400
    assert all(end - start <= 31 * 86_400 for start, end in chunks)
    with pytest.raises(ValueError, match="aligned"):
        chunk_ranges(1, 7200, 3600, 86_400)


def test_derived_features_are_causal() -> None:
    # given: mutating only the final bar must not change earlier rows
    candles = _wave(320)
    mutated = list(candles)
    last = mutated[-1]
    mutated[-1] = Candle(ts=last.ts, o=last.o, h=last.h + 5, l=last.l, c=last.c + 4, v=0.0)

    # when
    base_indices, base_rows = build_asset_features(candles, Timeframe.H1)
    new_indices, new_rows = build_asset_features(mutated, Timeframe.H1)

    # then
    shared = min(len(base_rows), len(new_rows)) - 1
    assert base_indices[:shared] == new_indices[:shared]
    assert base_rows[:shared] == new_rows[:shared]
    assert len(DERIVED_NAMES) == 27


def test_pooled_samples_and_joint_time_split_never_leak_labels() -> None:
    # given
    asset_bars = {"coin:a": _wave(900, phase=0.0), "coin:b": _wave(900, phase=1.7)}

    # when
    pooled = build_pooled_samples(asset_bars, timeframe=Timeframe.H1, horizons=(4,))
    samples = pooled[4]
    split, document = time_split_indices(samples, embargo_seconds=7200)

    # then
    assert len(samples) > 1000
    boundary1 = int(document["trainEndExclusiveBound"])  # type: ignore[arg-type]
    boundary2 = int(document["testStartBound"])  # type: ignore[arg-type]
    for index in split["train"]:
        assert samples.timestamps[index] + 5 * 3600 <= boundary1
    for index in split["validation"]:
        assert samples.timestamps[index] >= boundary1 + 7200
        assert samples.timestamps[index] + 5 * 3600 <= boundary2
    for index in split["test"]:
        assert samples.timestamps[index] >= boundary2 + 7200


def test_candidates_train_and_report_all_segments() -> None:
    # given
    asset_bars = {"coin:a": _wave(900, phase=0.0), "coin:b": _wave(900, phase=1.7)}
    pooled = build_pooled_samples(asset_bars, timeframe=Timeframe.H1, horizons=(4,))
    samples = pooled[4]
    split, _document = time_split_indices(samples, embargo_seconds=7200)

    # when
    runs = train_candidates(samples, split, seed=7, names=["logistic", "hgb"])

    # then
    assert [run.name for run in runs] == ["logistic", "hgb"]
    for run in runs:
        assert run.validation["n"] > 50
        assert run.test["n"] > 50
        assert 0.0 <= float(run.test["brier"]) <= 1.0
