from __future__ import annotations

import random

import pytest

from strategy_lab.modellab.artifact import LinearArtifact
from strategy_lab.modellab.fit import fit_logistic, oof_calibration

pytest.importorskip("sklearn")


def _data(seed: int = 3, n: int = 400) -> tuple[list[list[float]], list[int]]:
    rng = random.Random(seed)  # noqa: S311 - seeded synthetic fixture
    rows: list[list[float]] = []
    targets: list[int] = []
    for _ in range(n):
        x0 = rng.gauss(0.0, 1.0)
        x1 = rng.gauss(0.0, 1.0)
        rows.append([x0, x1])
        targets.append(1 if x0 + 0.5 * x1 + rng.gauss(0.0, 0.5) > 0 else 0)
    return rows, targets


def test_json_round_trip_predicts_identically_without_pickle() -> None:
    # given a fitted unweighted logistic model
    rows, targets = _data()
    artifact = fit_logistic(rows, targets, feature_names=["x0", "x1"], seed=1)

    # when serialised and reloaded
    restored = LinearArtifact.from_json(artifact.to_json())

    # then predictions match exactly and re-serialisation is stable
    for row in rows[:25]:
        assert restored.predict_proba(row) == pytest.approx(artifact.predict_proba(row))
    assert restored.to_json() == artifact.to_json()


def test_fit_uses_no_class_weights_so_prevalence_is_preserved() -> None:
    # given imbalanced targets (about 20% positive by construction below)
    rng = random.Random(11)  # noqa: S311 - seeded synthetic fixture
    rows: list[list[float]] = []
    targets: list[int] = []
    for _ in range(600):
        x0 = rng.gauss(0.0, 1.0)
        rows.append([x0])
        threshold = 0.85 if rng.random() < 0.8 else -0.2
        targets.append(1 if x0 > threshold else 0)
    prevalence = sum(targets) / len(targets)
    assert prevalence < 0.4

    # when / then mean predicted probability tracks prevalence, not 0.5
    artifact = fit_logistic(rows, targets, feature_names=["x0"], seed=2)
    mean_prob = sum(artifact.predict_proba(r) for r in rows) / len(rows)
    assert abs(mean_prob - prevalence) < 0.08


def test_oof_calibration_fits_sigmoid_inside_training_only() -> None:
    # given time-ordered rows with a planted signal
    rows, targets = _data(seed=5, n=500)

    # when
    artifact, report = oof_calibration(
        rows, targets, feature_names=["x0", "x1"], seed=4, force=True
    )

    # then a calibrator is attached and OOF Brier does not worsen
    assert artifact.calibrator is not None
    assert report.brier_before is not None and report.brier_after is not None
    assert report.brier_after <= report.brier_before + 1e-9
    assert report.oof_n > 100


def test_artifact_rejects_unknown_schema() -> None:
    # given a foreign document
    # when / then
    with pytest.raises(ValueError, match="unsupported artifact schema"):
        LinearArtifact.from_document({"schema": "pickle-blob"})
