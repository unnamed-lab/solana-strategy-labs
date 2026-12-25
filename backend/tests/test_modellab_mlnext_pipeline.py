from __future__ import annotations

import random

import pytest

from strategy_lab.modellab.fit import fit_logistic
from strategy_lab.modellab.verdict import (
    block_bootstrap_ci,
    evaluate_verdict,
    filter_value,
    random_veto_percentile,
)

pytest.importorskip("sklearn")


def _auc(scores: list[float], targets: list[int]) -> float:
    positives = [s for s, y in zip(scores, targets, strict=True) if y == 1]
    negatives = [s for s, y in zip(scores, targets, strict=True) if y == 0]
    if not positives or not negatives:
        return 0.5
    wins = 0.0
    for p in positives:
        for n in negatives:
            wins += 1.0 if p > n else 0.5 if p == n else 0.0
    return wins / (len(positives) * len(negatives))


def _split(
    rows: list[list[float]], targets: list[int]
) -> tuple[list[list[float]], list[int], list[list[float]], list[int]]:
    cut = int(len(rows) * 0.7)
    return rows[:cut], targets[:cut], rows[cut:], targets[cut:]


def test_noise_labels_yield_auc_near_half_and_no_candidate_verdicts() -> None:
    # given features independent of labels, over several seeds
    verdicts: list[str] = []
    for seed in range(6):
        rng = random.Random(100 + seed)  # noqa: S311 - seeded synthetic fixture
        rows = [[rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0)] for _ in range(300)]
        targets = [rng.randrange(2) for _ in range(300)]
        train_x, train_y, test_x, test_y = _split(rows, targets)
        artifact = fit_logistic(train_x, train_y, feature_names=["a", "b"], seed=seed)
        scores = [artifact.predict_proba(r) for r in test_x]
        auc = _auc(scores, test_y)
        assert 0.3 < auc < 0.7
        keep = [s >= 0.5 for s in scores]
        returns = [0.01 if y else -0.01 for y in test_y]
        diffs = [r for r, k in zip(returns, keep, strict=True) if k]
        ci = block_bootstrap_ci(diffs, seed=seed, draws=200) if len(diffs) >= 4 else (0.0, 0.0)
        record = evaluate_verdict(
            paired_differences=diffs or [0.0],
            all_returns=returns,
            keep=keep,
            ci=ci,
            random_veto_pct=random_veto_percentile(returns, keep, seed=seed, draws=200),
            noise_passed=False,
            pessimistic_passed=True,
        )
        verdicts.append(record.verdict)

    # then noise never earns candidate status through this judge
    assert "candidate" not in verdicts
    assert "confirmed" not in verdicts


def test_planted_edge_is_detected_and_beats_random_veto() -> None:
    # given a real planted signal: returns follow the feature with small noise
    rng = random.Random(42)  # noqa: S311 - seeded synthetic fixture
    rows: list[list[float]] = []
    targets: list[int] = []
    returns_up: list[float] = []
    for _ in range(600):
        signal = rng.gauss(0.0, 1.0)
        rows.append([signal, rng.gauss(0.0, 1.0)])
        favourable = signal + rng.gauss(0.0, 0.6) > 0
        targets.append(1 if favourable else 0)
        returns_up.append(0.02 if favourable else -0.015)
    train_x, train_y, test_x, _ = _split(rows, targets)
    test_returns = returns_up[int(len(rows) * 0.7) :]
    artifact = fit_logistic(train_x, train_y, feature_names=["signal", "noise"], seed=3)
    scores = [artifact.predict_proba(r) for r in test_x]
    test_targets = [1 if r > 0 else 0 for r in test_returns]
    auc = _auc(scores, test_targets)
    keep = [s >= 0.5 for s in scores]

    # when / then discrimination and money value both clear the bar
    assert auc > 0.75
    assert filter_value(test_returns, keep) > 0
    percentile = random_veto_percentile(test_returns, keep, seed=5, draws=500)
    assert percentile >= 0.95
