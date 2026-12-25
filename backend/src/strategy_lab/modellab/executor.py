"""Training-job executor: claim, verify, train, register (ML-03c).

One pass runs at most one claimed job. The dataset snapshot is recomputed
from current cache bars and must hash-match the stored snapshot before
training starts; a cache that changed underneath the snapshot fails the
job instead of training on different data. On success the experiment is
completed with the full metrics document and the artifact is registered
as a candidate model. On any failure the job and experiment are failed
with a plain reason and the previous champion is untouched.

Artifacts are written under the caller-supplied models directory named by
content hash. They are our own training output only; nothing here loads
an artifact back.
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.datasets import coin_id_of
from strategy_lab.modellab.artifact import LinearArtifact
from strategy_lab.modellab.datasets import DatasetKind, build_snapshot
from strategy_lab.modellab.features import FeatureSpec, build_features
from strategy_lab.modellab.fit import oof_calibration
from strategy_lab.modellab.labels import align_samples, forward_labels
from strategy_lab.modellab.splits import chronological_split
from strategy_lab.modellab.store import (
    claim_next_job,
    complete_job,
    fail_job,
    get_dataset,
    get_experiment,
    register_model,
)
from strategy_lab.strategy.registry.base import ParamValue
from strategy_lab.timeframes import Timeframe

__all__ = ["ExecutorOutcome", "run_next_training_job"]


@dataclass(frozen=True, slots=True)
class ExecutorOutcome:
    status: str
    job_id: str | None = None
    experiment_id: str | None = None
    model_id: str | None = None
    reason: str | None = None

    def document(self) -> dict[str, object]:
        return {
            "status": self.status,
            "jobId": self.job_id,
            "experimentId": self.experiment_id,
            "modelId": self.model_id,
            "reason": self.reason,
        }


def _specs_from_document(raw: object) -> tuple[FeatureSpec, ...]:
    if not isinstance(raw, list) or not raw:
        raise ValueError("Experiment document needs a non-empty features list")
    specs: list[FeatureSpec] = []
    for entry in raw:
        if not isinstance(entry, Mapping):
            raise ValueError("Each feature spec must be an object")
        params_raw = entry.get("params") or {}
        if not isinstance(params_raw, Mapping):
            raise ValueError("Feature spec params must be an object")
        params: list[tuple[str, ParamValue]] = []
        for key, value in params_raw.items():
            if not isinstance(value, (str, int, float, bool)):
                raise ValueError(f"Feature param {key!r} has an unsupported value type")
            params.append((str(key), value))
        output_raw = entry.get("output")
        specs.append(
            FeatureSpec(
                indicator=str(entry.get("indicator") or ""),
                output=None if output_raw is None else str(output_raw),
                params=tuple(sorted(params)),
            )
        )
    return tuple(specs)


def _int_field(document: Mapping[str, object], key: str, *, default: int) -> int:
    value = document.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Experiment field {key} must be an integer")
    return value


def _float_field(document: Mapping[str, object], key: str, *, default: float) -> float:
    value = document.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Experiment field {key} must be a number")
    return float(value)


def run_next_training_job(
    connection: sqlite3.Connection,
    *,
    models_dir: Path,
    now: int,
) -> ExecutorOutcome:
    """Claim and run one training job, or report idle when none is queued."""
    from strategy_lab.modellab.store import initialise

    initialise(connection)
    job = claim_next_job(connection, now=now)
    if job is None:
        return ExecutorOutcome(status="idle")
    try:
        experiment = get_experiment(connection, job.owner, job.experiment_id)
        if experiment is None:
            raise ValueError("Experiment disappeared before training started")
        document = experiment.document
        if document.get("family") != "signal-quality":
            raise ValueError("Unsupported experiment family for this executor")
        snapshot_doc = get_dataset(connection, experiment.dataset_hash)
        if snapshot_doc is None:
            raise ValueError("Dataset snapshot disappeared before training started")
        timeframe = Timeframe(str(snapshot_doc["timeframe"]))
        window_start = int(str(snapshot_doc["windowStart"]))
        window_end = int(str(snapshot_doc["windowEnd"]))
        kind = str(snapshot_doc["kind"])
        instrument_id = str(snapshot_doc["instrumentId"])
        cache = CandleCache(connection)
        snapshot_kind: DatasetKind
        if kind == "pool":
            snapshot_kind = "pool"
            bars = cache.read_candles(instrument_id, timeframe, start=window_start, end=window_end)
            volume_unit = "usd"
        elif kind == "asset":
            snapshot_kind = "asset"
            coin_id = coin_id_of(instrument_id)
            if coin_id is None:
                raise ValueError("Asset snapshot instrument is not in coin: form")
            bars = cache.read_coin_candles(coin_id, timeframe, start=window_start, end=window_end)
            volume_unit = "unavailable"
        else:
            raise ValueError(f"Snapshot kind {kind!r} is not trainable by this executor")
        rebuilt = build_snapshot(
            bars,
            instrument_id=instrument_id,
            kind=snapshot_kind,
            provider=str(snapshot_doc["provider"]),
            timeframe=timeframe,
            window_start=window_start,
            window_end=window_end,
            volume_unit=volume_unit,
        )
        if rebuilt.dataset_hash != experiment.dataset_hash:
            raise ValueError(
                "Dataset hash mismatch: cache bars changed since the snapshot was built"
            )
        specs = _specs_from_document(document.get("features"))
        matrix = build_features(bars, specs, timeframe=timeframe)
        horizon = _int_field(document, "horizonBars", default=4)
        cost_bps = _float_field(document, "roundTripCostBps", default=60.0)
        labels = forward_labels(bars, horizon_bars=horizon, round_trip_cost_bps=cost_bps)
        samples = align_samples(matrix, labels)
        split = chronological_split(
            len(samples),
            horizon_bars=horizon,
            embargo_bars=_int_field(document, "embargoBars", default=0),
        )
        # JSON linear artifact (ML-NEXT D12): unweighted fit on the train
        # segment only, sigmoid calibration from purged out-of-fold train
        # predictions. No pickle is written or loaded anywhere in this path.
        seed = _int_field(document, "seed", default=0)
        train_rows = [samples.rows[i] for i in range(split.train.start, split.train.end)]
        train_targets = [
            1 if samples.favourable[i] else 0 for i in range(split.train.start, split.train.end)
        ]
        artifact, calibration = oof_calibration(
            train_rows,
            train_targets,
            feature_names=samples.feature_names,
            seed=seed,
        )

        def segment_metrics(start: int, end: int) -> dict[str, object]:
            probs = [artifact.predict_proba(samples.rows[i]) for i in range(start, end)]
            targets = [1 if samples.favourable[i] else 0 for i in range(start, end)]
            n = len(targets)
            prevalence = sum(targets) / n if n else 0.0
            accuracy = (
                sum(1 for y, p in zip(targets, probs, strict=True) if (p >= 0.5) == bool(y)) / n
                if n
                else 0.0
            )
            brier = sum((p - y) ** 2 for y, p in zip(targets, probs, strict=True)) / n if n else 0.0
            return {
                "n": n,
                "prevalence": prevalence,
                "accuracy": accuracy,
                "brier": brier,
            }

        segments = {
            segment.name: segment_metrics(segment.start, segment.end) for segment in split.segments
        }
        artifact_bytes = artifact.to_json().encode("utf-8")
        artifact_hash = hashlib.sha256(artifact_bytes).hexdigest()
        models_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = models_dir / f"{artifact_hash}.json"
        artifact_path.write_bytes(artifact_bytes)
        restored = LinearArtifact.from_json(artifact_path.read_text(encoding="utf-8"))
        if restored.to_json() != artifact.to_json():
            raise ValueError("Written artifact does not round-trip to the trained model")
        result_document: dict[str, object] = {
            "family": "logistic-json",
            "seed": seed,
            "features": list(samples.feature_names),
            "split": split.document(),
            "labels": {
                "horizonBars": samples.horizon_bars,
                "roundTripCostBps": samples.round_trip_cost_bps,
            },
            "segments": segments,
            "calibration": calibration.document(),
            "artifactHash": artifact_hash,
        }
        complete_job(connection, job.job_id, metrics=result_document, now=now)
        model_id = register_model(
            connection,
            owner=job.owner,
            experiment_id=job.experiment_id,
            family="signal-quality",
            artifact_hash=artifact_hash,
            artifact_ref=str(artifact_path),
            evaluation={
                "segments": segments,
                "calibration": calibration.document(),
            },
            nonce=f"exec-{job.job_id}",
            now=now,
        )
        return ExecutorOutcome(
            status="completed",
            job_id=job.job_id,
            experiment_id=job.experiment_id,
            model_id=model_id,
        )
    except Exception as exc:
        reason = f"{type(exc).__name__}: {exc}"[:500]
        # Best effort: recording the failure must not mask the original error.
        with suppress(Exception):
            fail_job(connection, job.job_id, reason=reason, now=now)
        return ExecutorOutcome(
            status="failed",
            job_id=job.job_id,
            experiment_id=job.experiment_id,
            reason=reason,
        )
