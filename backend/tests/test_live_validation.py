"""The live validation workflow itself is tested on labelled synthetic candles."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from helpers import simple_strategy, trending_bars
from strategy_lab.ingest.live_validation import validate_frozen_run, validate_snapshot
from strategy_lab.ingest.models import Candle


def synthetic_bars() -> list[Candle]:
    seed = trending_bars()
    return [replace(seed[index % len(seed)], ts=index * 900) for index in range(80)]


def test_frozen_validation_checks_indicators_engine_reproduce_and_replay(tmp_path: Path) -> None:
    # given
    bars = synthetic_bars()
    # when
    report = validate_frozen_run(
        bars=bars,
        pool_id="synthetic-pool",
        connection_path=tmp_path / "validation.sqlite",
        strategy=simple_strategy(),
        data_origin="synthetic",
    )
    # then
    assert (report["candles"], report["replay_frames"], report["reproduce"]) == (80, 80, True)


@pytest.mark.parametrize("field,value", [("h", 0.1), ("v", -1), ("ts", 1), ("c", float("nan"))])
def test_invalid_snapshot_is_refused_without_repair(field: str, value: float) -> None:
    # given
    bars = synthetic_bars()
    if field == "h":
        bars[2] = replace(bars[2], h=value)
    elif field == "v":
        bars[2] = replace(bars[2], v=value)
    elif field == "ts":
        bars[2] = replace(bars[2], ts=int(value))
    else:
        bars[2] = replace(bars[2], c=value)
    # when / then
    with pytest.raises(ValueError, match="checks"):
        validate_snapshot(bars)


def test_duplicate_snapshot_time_is_refused() -> None:
    # given
    bars = synthetic_bars()
    bars[2] = bars[1]
    # when / then
    with pytest.raises(ValueError, match="checks"):
        validate_snapshot(bars)
