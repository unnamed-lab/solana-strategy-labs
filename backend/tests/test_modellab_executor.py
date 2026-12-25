from __future__ import annotations

import hashlib
import math
import sqlite3
from pathlib import Path

import pytest

sklearn = pytest.importorskip("sklearn")

from strategy_lab.ingest.cache import CandleCache  # noqa: E402
from strategy_lab.ingest.models import Candle  # noqa: E402
from strategy_lab.modellab.build import build_dataset_from_cache  # noqa: E402
from strategy_lab.modellab.executor import run_next_training_job  # noqa: E402
from strategy_lab.modellab.store import (  # noqa: E402
    ExperimentState,
    create_experiment,
    enqueue_job,
    get_experiment,
    initialise,
    list_models,
)
from strategy_lab.store import connect  # noqa: E402
from strategy_lab.timeframes import Timeframe  # noqa: E402

NOW = 1_700_100_000
START = NOW - NOW % 900


def _wave_bars(count: int = 500) -> list[Candle]:
    closes = [
        100.0 + 8.0 * math.sin(index / 9.0) + ((index * 37) % 5 - 2) * 0.05
        for index in range(count)
    ]
    bars: list[Candle] = []
    previous = closes[0]
    for index, close in enumerate(closes):
        bars.append(
            Candle(
                ts=START + index * 900,
                o=previous,
                h=max(previous, close) + 0.25,
                l=min(previous, close) - 0.25,
                c=close,
                v=100_000.0,
            )
        )
        previous = close
    return bars


def _seeded(
    tmp_path: Path, *, document: dict[str, object] | None = None
) -> tuple[sqlite3.Connection, str]:
    connection = connect(tmp_path / "lab.sqlite")
    initialise(connection)
    bars = _wave_bars()
    CandleCache(connection).upsert_candles("pool-1", Timeframe.M15, bars)
    built = build_dataset_from_cache(
        connection,
        instrument_id="pool-1",
        kind="pool",
        provider="coingecko",
        timeframe=Timeframe.M15,
        window_start=START,
        window_end=START + len(bars) * 900,
        now=NOW,
    )
    experiment_document: dict[str, object] = document or {
        "family": "signal-quality",
        "features": [
            {"indicator": "ema", "output": "value", "params": {"period": 5}},
            {"indicator": "rsi", "output": "value", "params": {"period": 14}},
            {"indicator": "returns", "output": "value", "params": {"period": 1}},
        ],
        "horizonBars": 4,
        "roundTripCostBps": 60,
        "seed": 7,
    }
    experiment_id = create_experiment(
        connection,
        owner="owner-a",
        dataset_hash=built.snapshot.dataset_hash,
        document=experiment_document,
        nonce="exp-1",
        now=NOW,
    )
    enqueue_job(
        connection,
        owner="owner-a",
        experiment_id=experiment_id,
        work={"family": "signal-quality"},
        nonce="job-1",
        deadline=NOW + 3600,
        now=NOW,
    )
    return connection, experiment_id


def test_a_claimed_job_trains_registers_and_stores_its_artifact(tmp_path: Path) -> None:
    # given
    connection, experiment_id = _seeded(tmp_path)

    # when
    outcome = run_next_training_job(connection, models_dir=tmp_path / "models", now=NOW + 10)

    # then
    assert outcome.status == "completed"
    assert outcome.model_id is not None
    record = get_experiment(connection, "owner-a", experiment_id)
    assert record is not None and record.state is ExperimentState.COMPLETED
    assert record.metrics is not None and "segments" in record.metrics
    models = list_models(connection, "owner-a", "signal-quality")
    assert len(models) == 1
    artifact_path = Path(models[0].artifact_ref)
    assert artifact_path.is_file()
    assert artifact_path.suffix == ".json"
    assert hashlib.sha256(artifact_path.read_bytes()).hexdigest() == models[0].artifact_hash
    from strategy_lab.modellab.artifact import LinearArtifact

    restored = LinearArtifact.from_json(artifact_path.read_text(encoding="utf-8"))
    assert record.metrics is not None
    assert list(restored.feature_names) == record.metrics["features"]


def test_a_changed_cache_fails_the_job_instead_of_training(tmp_path: Path) -> None:
    # given: one stored close moves inside its valid range after the snapshot
    connection, experiment_id = _seeded(tmp_path)
    connection.execute(
        "UPDATE candles SET c = c - 0.1 WHERE pool_id = 'pool-1' AND ts = ?",
        (START + 900,),
    )
    connection.commit()

    # when
    outcome = run_next_training_job(connection, models_dir=tmp_path / "models", now=NOW + 10)

    # then
    assert outcome.status == "failed"
    assert outcome.reason is not None and "hash mismatch" in outcome.reason
    record = get_experiment(connection, "owner-a", experiment_id)
    assert record is not None and record.state is ExperimentState.FAILED
    assert list_models(connection, "owner-a", "signal-quality") == ()


def test_an_unknown_feature_fails_the_job_with_a_plain_reason(tmp_path: Path) -> None:
    # given
    connection, experiment_id = _seeded(
        tmp_path,
        document={
            "family": "signal-quality",
            "features": [{"indicator": "nope", "output": "value", "params": {}}],
            "horizonBars": 4,
            "roundTripCostBps": 60,
            "seed": 7,
        },
    )

    # when
    outcome = run_next_training_job(connection, models_dir=tmp_path / "models", now=NOW + 10)

    # then
    assert outcome.status == "failed"
    record = get_experiment(connection, "owner-a", experiment_id)
    assert record is not None and record.failure_reason


def test_no_queued_job_is_idle(tmp_path: Path) -> None:
    # given
    connection = connect(tmp_path / "lab.sqlite")

    # when / then
    outcome = run_next_training_job(connection, models_dir=tmp_path / "models", now=NOW)
    assert outcome.status == "idle"
