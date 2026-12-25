# mypy: disable-error-code="import-untyped"
# scikit-learn ships no py.typed marker and is an optional extra; see models.py.
# mypy: disable-error-code="import-untyped"
# scikit-learn ships no py.typed marker and is an optional extra; see models.py.
"""Pooled multi-asset training over stored coin/pool bars (ML-03max).

Samples from every asset share one feature definition built from causal
registry outputs, normalised into scale-free derived features (returns,
ratios to moving averages, ATR/price, Donchian position) so one model can
span assets with different price levels. Splits are joint-time cuts: the
same calendar boundaries purge and embargo every asset, so no training
label window reaches across a boundary in any asset. Selection uses the
validation segment only; the test segment is reported once, after which
calibration fitted on validation is also reported on that same test.

This module reads only the local cache. Fetching lives in `fetch.py`.
"""

from __future__ import annotations

import hashlib
import json
import math
import pickle
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from strategy_lab.config import Settings
from strategy_lab.engine.costs import CostModel, SlippageModel
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle
from strategy_lab.markets.store import MarketStore
from strategy_lab.modellab.baselines import evaluate_baselines
from strategy_lab.modellab.executor import run_next_training_job
from strategy_lab.modellab.features import FeatureSpec, build_features
from strategy_lab.modellab.fetch import select_training_assets
from strategy_lab.modellab.labels import forward_labels
from strategy_lab.modellab.store import (
    create_experiment,
    enqueue_job,
)
from strategy_lab.modellab.store import (
    initialise as initialise_modellab,
)
from strategy_lab.strategy.registry.base import ParamValue
from strategy_lab.timeframes import Timeframe

__all__ = [
    "COST_BPS",
    "HOURLY_HORIZONS",
    "POOL_HORIZONS",
    "PRIMARY_HOURLY_HORIZON",
    "PRIMARY_POOL_HORIZON",
    "PooledSamples",
    "build_asset_features",
    "build_pooled_samples",
    "run_max_training",
    "time_split_indices",
    "train_candidates",
]

COST_BPS = 70.0  # 30bps fee x2 sides + 5bps base slippage x2 sides, stated explicitly
HOURLY_HORIZONS = (4, 24, 168)
PRIMARY_HOURLY_HORIZON = 24
POOL_HORIZONS = (16, 96)
PRIMARY_POOL_HORIZON = 96
SEED = 7


def _spec(indicator: str, output: str, **params: ParamValue) -> FeatureSpec:
    return FeatureSpec(indicator=indicator, output=output, params=tuple(sorted(params.items())))


# Positional raw specs; derived columns below reference these positions.
RAW_SPECS: tuple[FeatureSpec, ...] = (
    _spec("returns", "value", period=1),
    _spec("returns", "value", period=4),
    _spec("returns", "value", period=12),
    _spec("returns", "value", period=24),
    _spec("returns", "value", period=72),
    _spec("roc", "value", period=12),
    _spec("roc", "value", period=24),
    _spec("rsi", "value", period=7),
    _spec("rsi", "value", period=14),
    _spec("rsi", "value", period=28),
    _spec("stoch", "k", period=14),
    _spec("stoch", "d", period=14),
    _spec("adx", "adx", period=14),
    _spec("adx", "plus_di", period=14),
    _spec("adx", "minus_di", period=14),
    _spec("realised_vol", "value", period=20),
    _spec("realised_vol", "value", period=72),
    _spec("atr", "value", period=14),
    _spec("ema", "value", period=5),
    _spec("ema", "value", period=20),
    _spec("ema", "value", period=50),
    _spec("ema", "value", period=200),
    _spec("macd", "histogram", fast=12, slow=26, signal=9),
    _spec("macd", "line", fast=12, slow=26, signal=9),
    _spec("bollinger_pos", "pos", period=20),
    _spec("donchian", "upper", period=20),
    _spec("donchian", "lower", period=20),
    _spec("ema_slope", "pct", period=20),
)

DERIVED_NAMES = (
    "returns_1",
    "returns_4",
    "returns_12",
    "returns_24",
    "returns_72",
    "roc_12",
    "roc_24",
    "rsi_7",
    "rsi_14",
    "rsi_28",
    "stoch_k",
    "stoch_d",
    "adx",
    "adx_diff",
    "realised_vol_20",
    "realised_vol_72",
    "atr_pct",
    "close_vs_ema20",
    "close_vs_ema50",
    "ema5_vs_ema20",
    "ema20_vs_ema50",
    "ema50_vs_ema200",
    "macd_hist_pct",
    "macd_line_pct",
    "bollinger_pos",
    "donchian_pos",
    "ema_slope_20",
)

# Executor-compatible (raw, scale-free outputs only) specs for per-asset records.
EXECUTOR_SPECS: tuple[FeatureSpec, ...] = (
    _spec("returns", "value", period=1),
    _spec("returns", "value", period=4),
    _spec("returns", "value", period=12),
    _spec("returns", "value", period=24),
    _spec("rsi", "value", period=14),
    _spec("stoch", "k", period=14),
    _spec("adx", "adx", period=14),
    _spec("realised_vol", "value", period=20),
    _spec("bollinger_pos", "pos", period=20),
    _spec("ema_slope", "pct", period=20),
)


@dataclass
class PooledSamples:
    feature_names: tuple[str, ...]
    asset_names: list[str]
    timestamps: list[int]
    rows: list[tuple[float, ...]]
    favourable: list[bool]
    forward_returns: list[float]
    horizon_bars: int
    step_seconds: int

    def __len__(self) -> int:
        return len(self.rows)


def build_asset_features(
    candles: Sequence[Candle], timeframe: Timeframe
) -> tuple[tuple[int, ...], tuple[tuple[float, ...], ...]]:
    """Derived scale-free rows aligned to matrix bar indices."""
    matrix = build_features(candles, RAW_SPECS, timeframe=timeframe)
    bar_indices: list[int] = []
    rows: list[tuple[float, ...]] = []
    for bar_index, raw in zip(matrix.bar_indices, matrix.rows, strict=True):
        close = candles[bar_index].c
        upper, lower = raw[25], raw[26]
        width = upper - lower
        if width <= 0 or close <= 0:
            continue
        derived = (
            raw[0],
            raw[1],
            raw[2],
            raw[3],
            raw[4],
            raw[5],
            raw[6],
            raw[7],
            raw[8],
            raw[9],
            raw[10],
            raw[11],
            raw[12],
            raw[13] - raw[14],
            raw[15],
            raw[16],
            raw[17] / close,
            close / raw[19] - 1.0,
            close / raw[20] - 1.0,
            raw[18] / raw[19] - 1.0,
            raw[19] / raw[20] - 1.0,
            raw[20] / raw[21] - 1.0,
            raw[22] / close,
            raw[23] / close,
            raw[24],
            (close - lower) / width,
            raw[27],
        )
        if not all(math.isfinite(value) for value in derived):
            continue
        bar_indices.append(bar_index)
        rows.append(tuple(float(v) for v in derived))
    return tuple(bar_indices), tuple(rows)


def build_pooled_samples(
    asset_bars: Mapping[str, Sequence[Candle]],
    *,
    timeframe: Timeframe,
    horizons: Sequence[int],
    cost_bps: float = COST_BPS,
) -> dict[int, PooledSamples]:
    """Concatenated per-asset samples per horizon, grouped by asset."""
    pooled: dict[int, PooledSamples] = {
        horizon: PooledSamples(
            feature_names=DERIVED_NAMES,
            asset_names=[],
            timestamps=[],
            rows=[],
            favourable=[],
            forward_returns=[],
            horizon_bars=horizon,
            step_seconds=timeframe.seconds,
        )
        for horizon in horizons
    }
    for asset_name, candles in asset_bars.items():
        if len(candles) < 300:
            continue
        bar_indices, feature_rows = build_asset_features(candles, timeframe)
        row_by_index = dict(zip(bar_indices, feature_rows, strict=True))
        for horizon in horizons:
            labels = forward_labels(candles, horizon_bars=horizon, round_trip_cost_bps=cost_bps)
            label_by_index = {
                index: (flag, ret)
                for index, flag, ret in zip(
                    labels.bar_indices, labels.favourable, labels.forward_returns, strict=True
                )
            }
            target = pooled[horizon]
            for bar_index in bar_indices:
                labelled = label_by_index.get(bar_index)
                row = row_by_index[bar_index]
                if labelled is None:
                    continue
                target.asset_names.append(asset_name)
                target.timestamps.append(int(candles[bar_index].ts))
                target.rows.append(row)
                target.favourable.append(labelled[0])
                target.forward_returns.append(labelled[1])
    return {horizon: samples for horizon, samples in pooled.items() if samples.rows}


def time_split_indices(
    samples: PooledSamples,
    *,
    embargo_seconds: int = 172_800,
) -> tuple[dict[str, list[int]], dict[str, Any]]:
    """Joint-time train/validation/test indices with label purge plus embargo."""
    if not samples.timestamps:
        raise ValueError("Cannot split empty pooled samples")
    ordered = sorted(samples.timestamps)
    first, last = ordered[0], ordered[-1]
    span = last - first
    boundary1 = first + int(span * 0.6)
    boundary2 = first + int(span * 0.8)
    horizon_seconds = samples.horizon_bars * samples.step_seconds
    split: dict[str, list[int]] = {"train": [], "validation": [], "test": []}
    for index, ts in enumerate(samples.timestamps):
        label_end = ts + horizon_seconds + samples.step_seconds
        if label_end <= boundary1:
            split["train"].append(index)
        elif ts >= boundary1 + embargo_seconds and label_end <= boundary2:
            split["validation"].append(index)
        elif ts >= boundary2 + embargo_seconds:
            split["test"].append(index)
    for name, indices in split.items():
        if not indices:
            raise ValueError(f"Pooled split produced an empty {name} segment")
    document = {
        "trainEndExclusiveBound": boundary1,
        "testStartBound": boundary2,
        "embargoSeconds": embargo_seconds,
        "horizonBars": samples.horizon_bars,
        "counts": {name: len(indices) for name, indices in split.items()},
    }
    return split, document


def _metrics(y_true: Sequence[int], probabilities: Sequence[float]) -> dict[str, Any]:
    from sklearn.metrics import log_loss, roc_auc_score

    n = len(y_true)
    prevalence = sum(y_true) / n if n else 0.0
    brier = sum((p - y) ** 2 for y, p in zip(y_true, probabilities, strict=True)) / n if n else 0.0
    prevalence_brier = sum((prevalence - y) ** 2 for y in y_true) / n if n else 0.0
    predicted = [1 if p >= 0.5 else 0 for p in probabilities]
    accuracy = sum(1 for y, g in zip(y_true, predicted, strict=True) if y == g) / n if n else 0.0
    result: dict[str, Any] = {
        "n": n,
        "prevalence": prevalence,
        "accuracy": accuracy,
        "brier": brier,
        "prevalenceBrier": prevalence_brier,
        "logLoss": float(log_loss(y_true, probabilities, labels=[0, 1])) if n else None,
        "auc": None,
    }
    if len(set(y_true)) == 2 and n:
        result["auc"] = float(roc_auc_score(y_true, probabilities))
    return result


def _factories(seed: int) -> dict[str, Any]:
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    def logistic(c: float, balanced: bool) -> Any:
        return Pipeline(
            [
                ("scale", StandardScaler()),
                (
                    "model",
                    LogisticRegression(
                        max_iter=1000,
                        C=c,
                        class_weight="balanced" if balanced else None,
                        random_state=seed,
                    ),
                ),
            ]
        )

    def hgb(leaves: int, iters: int, lr: float) -> Any:
        return HistGradientBoostingClassifier(
            learning_rate=lr,
            max_iter=iters,
            max_leaf_nodes=leaves,
            min_samples_leaf=40,
            l2_regularization=0.1,
            random_state=seed,
        )

    return {
        "logistic": lambda: logistic(1.0, False),
        "logistic_balanced": lambda: logistic(1.0, True),
        "logistic_c01": lambda: logistic(0.1, False),
        "hgb": lambda: hgb(31, 300, 0.06),
        "hgb_shallow": lambda: hgb(15, 200, 0.05),
        "forest": lambda: RandomForestClassifier(
            n_estimators=200, min_samples_leaf=5, n_jobs=-1, random_state=seed
        ),
    }


@dataclass
class CandidateRun:
    name: str
    estimator: Any
    validation: dict[str, Any]
    test: dict[str, Any]


def _xy(samples: PooledSamples, indices: Sequence[int]) -> tuple[Any, Any]:
    import numpy as np

    matrix = np.asarray([samples.rows[i] for i in indices], dtype=float)
    targets = np.asarray([samples.favourable[i] for i in indices], dtype=int)
    return matrix, targets


def train_candidates(
    samples: PooledSamples,
    split: Mapping[str, Sequence[int]],
    *,
    seed: int = SEED,
    names: Sequence[str] | None = None,
) -> list[CandidateRun]:
    """Fit every candidate on train only; score validation and (once) test."""

    factories = _factories(seed)
    selected_names = list(names) if names else list(factories)
    x_train, y_train = _xy(samples, split["train"])
    if len(set(y_train.tolist())) < 2:
        raise ValueError("Pooled training segment has a single class")
    x_val, y_val = _xy(samples, split["validation"])
    x_test, y_test = _xy(samples, split["test"])
    runs: list[CandidateRun] = []
    for name in selected_names:
        estimator = factories[name]()
        estimator.fit(x_train, y_train)
        val_p = [float(v) for v in estimator.predict_proba(x_val)[:, 1]]
        test_p = [float(v) for v in estimator.predict_proba(x_test)[:, 1]]
        runs.append(
            CandidateRun(
                name=name,
                estimator=estimator,
                validation=_metrics([int(v) for v in y_val], val_p),
                test=_metrics([int(v) for v in y_test], test_p),
            )
        )
        print(
            f"[train] {name} valBrier={runs[-1].validation['brier']:.4f} "
            f"testBrier={runs[-1].test['brier']:.4f} testAuc={runs[-1].test['auc']}",
            flush=True,
        )
    return runs


def _bins(
    y_true: Sequence[int], probabilities: Sequence[float], bins: int = 5
) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for index in range(bins):
        low, high = index / bins, (index + 1) / bins
        members = [
            (y, p)
            for y, p in zip(y_true, probabilities, strict=True)
            if low <= p < high or (index == bins - 1 and p == 1.0)
        ]
        if members:
            output.append(
                {
                    "bin": index,
                    "n": len(members),
                    "meanPredicted": sum(p for _, p in members) / len(members),
                    "observedRate": sum(y for y, _ in members) / len(members),
                }
            )
    return output


def _economic(
    samples: PooledSamples,
    indices: Sequence[int],
    probabilities: Sequence[float],
    threshold: float,
    returns_override: Sequence[float] | None = None,
) -> dict[str, Any]:
    by_asset: dict[str, list[tuple[int, float, float]]] = {}
    for position, sample_index in enumerate(indices):
        by_asset.setdefault(samples.asset_names[sample_index], []).append(
            (
                samples.timestamps[sample_index],
                probabilities[position],
                returns_override[position]
                if returns_override is not None
                else samples.forward_returns[sample_index],
            )
        )
    trades: list[float] = []
    horizon_seconds = samples.horizon_bars * samples.step_seconds
    for series in by_asset.values():
        next_allowed = -1
        for ts, prob, ret in sorted(series):
            if prob >= threshold and ts >= next_allowed:
                trades.append(ret)
                next_allowed = ts + horizon_seconds + samples.step_seconds
    if not trades:
        return {
            "threshold": threshold,
            "trades": 0,
            "meanReturn": None,
            "hitRate": None,
            "sumReturn": 0.0,
        }
    return {
        "threshold": threshold,
        "trades": len(trades),
        "meanReturn": sum(trades) / len(trades),
        "hitRate": sum(1 for r in trades if r > 0) / len(trades),
        "sumReturn": sum(trades),
    }


def _choose_threshold(
    samples: PooledSamples,
    indices: Sequence[int],
    probabilities: Sequence[float],
    returns_override: Sequence[float] | None = None,
) -> tuple[float, dict[str, Any]]:
    best_threshold, best = 0.5, _economic(samples, indices, probabilities, 0.5, returns_override)
    for threshold in (0.55, 0.6, 0.65, 0.7):
        candidate = _economic(samples, indices, probabilities, threshold, returns_override)
        if candidate["trades"] >= 50 and (
            best["meanReturn"] is None
            or (candidate["meanReturn"] or -2) > (best["meanReturn"] or -2)
        ):
            best_threshold, best = threshold, candidate
    return best_threshold, best


def _regime_map(
    asset_bars: Mapping[str, Sequence[Candle]], timeframe: Timeframe
) -> dict[tuple[str, int], str]:
    from strategy_lab.modellab.regime import classify_series

    labels: dict[tuple[str, int], str] = {}
    for asset_name, bars in asset_bars.items():
        try:
            series = classify_series(bars, timeframe=timeframe)
        except ValueError:
            continue
        for bar_index, regime in series:
            labels[(asset_name, int(bars[bar_index].ts))] = regime
    return labels


def _evaluate_horizon(
    samples: PooledSamples,
    split: dict[str, list[int]],
    split_doc: Mapping[str, Any],
    *,
    seed: int,
    names: Sequence[str] | None,
    label: str,
    regime_labels: Mapping[tuple[str, int], str] | None = None,
) -> dict[str, Any]:
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.frozen import FrozenEstimator

    print(f"[train] {label} horizon={samples.horizon_bars} rows={len(samples)}", flush=True)
    runs = train_candidates(samples, split, seed=seed, names=names)
    selected = min(runs, key=lambda run: float(run.validation["brier"]))
    # sklearn >= 1.6 removed cv="prefit"; a FrozenEstimator carries the
    # train-fitted model into calibrator fitting on validation only.
    calibrator = CalibratedClassifierCV(FrozenEstimator(selected.estimator), method="sigmoid")
    x_val, y_val = _xy(samples, split["validation"])
    x_test, y_test = _xy(samples, split["test"])
    calibrator.fit(x_val, y_val)
    calibrated_p = [float(v) for v in calibrator.predict_proba(x_test)[:, 1]]
    calibrated_test = _metrics([int(v) for v in y_test], calibrated_p)
    raw_val_p = [float(v) for v in selected.estimator.predict_proba(x_val)[:, 1]]
    threshold, val_econ = _choose_threshold(samples, split["validation"], raw_val_p)
    raw_test_p = [float(v) for v in selected.estimator.predict_proba(x_test)[:, 1]]
    test_econ = _economic(samples, split["test"], raw_test_p, threshold)
    # Short side evaluated separately: p_short = 1 - p_long, and a short's net
    # return is -(long gross) - cost = -(long net) - 2*cost.
    cost_frac = COST_BPS / 10_000.0
    short_val_p = [1.0 - p for p in raw_val_p]
    short_val_returns = [-samples.forward_returns[i] - 2 * cost_frac for i in split["validation"]]
    short_threshold, short_val_econ = _choose_threshold(
        samples, split["validation"], short_val_p, short_val_returns
    )
    short_test_p = [1.0 - p for p in raw_test_p]
    short_test_returns = [-samples.forward_returns[i] - 2 * cost_frac for i in split["test"]]
    test_econ_short = _economic(
        samples, split["test"], short_test_p, short_threshold, short_test_returns
    )
    test_positions = {sample_index: pos for pos, sample_index in enumerate(split["test"])}
    regime_breakdown: list[dict[str, Any]] = []
    if regime_labels is not None:
        grouped: dict[str, list[int]] = {}
        for sample_index in split["test"]:
            key = (
                samples.asset_names[sample_index],
                samples.timestamps[sample_index],
            )
            grouped.setdefault(regime_labels.get(key, "unknown"), []).append(sample_index)
        for regime, idx in sorted(grouped.items()):
            probs = [calibrated_p[test_positions[i]] for i in idx]
            regime_breakdown.append(
                {
                    "regime": regime,
                    **_metrics([int(samples.favourable[i]) for i in idx], probs),
                    "meanForwardReturn": sum(samples.forward_returns[i] for i in idx) / len(idx),
                }
            )
    per_asset: list[dict[str, Any]] = []
    test_positions = {sample_index: pos for pos, sample_index in enumerate(split["test"])}
    for asset in sorted(set(samples.asset_names)):
        idx = [i for i in split["test"] if samples.asset_names[i] == asset]
        if not idx:
            continue
        probs = [calibrated_p[test_positions[i]] for i in idx]
        entry = {"asset": asset, **_metrics([int(samples.favourable[i]) for i in idx], probs)}
        per_asset.append(entry)
    artifact = pickle.dumps(calibrator, protocol=4)
    artifact_hash = hashlib.sha256(artifact).hexdigest()
    return {
        "label": label,
        "horizonBars": samples.horizon_bars,
        "split": dict(split_doc),
        "candidates": [
            {"name": run.name, "validation": run.validation, "test": run.test} for run in runs
        ],
        "selected": selected.name,
        "selectedValidationBeatsPrevalence": bool(
            selected.validation["brier"] < selected.validation["prevalenceBrier"]
        ),
        "calibratedTest": calibrated_test,
        "testCalibration": _bins([int(v) for v in y_test], calibrated_p),
        "threshold": threshold,
        "validationEconomic": val_econ,
        "testEconomic": test_econ,
        "shortThreshold": short_threshold,
        "validationEconomicShort": short_val_econ,
        "testEconomicShort": test_econ_short,
        "regimeBreakdown": regime_breakdown,
        "perAssetTest": per_asset,
        "artifact": {"hash": artifact_hash, "bytes": len(artifact)},
        "_artifactBytes": artifact,
        "_estimator": calibrator,
    }


def _walk_forward(
    samples: PooledSamples,
    *,
    seed: int,
    family_names: Sequence[str],
) -> list[dict[str, Any]]:
    """Expanding yearly folds over the full span (selection folds, not test)."""
    if not samples.timestamps:
        return []
    factories = _factories(seed)
    ordered = sorted(samples.timestamps)
    first, last = ordered[0], ordered[-1]
    span = last - first
    horizon_seconds = samples.horizon_bars * samples.step_seconds
    folds: list[dict[str, Any]] = []
    for fold_index, fraction in enumerate((0.45, 0.6, 0.75)):
        cutoff = first + int(span * fraction)
        test_end_bound = first + int(span * (fraction + 0.15))
        train_idx = [
            i
            for i, ts in enumerate(samples.timestamps)
            if ts + horizon_seconds + samples.step_seconds <= cutoff
        ]
        test_idx = [
            i for i, ts in enumerate(samples.timestamps) if cutoff + 172_800 <= ts < test_end_bound
        ]
        if len(train_idx) < 1000 or len(test_idx) < 200:
            continue
        x_train, y_train = _xy(samples, train_idx)
        x_test, y_test = _xy(samples, test_idx)
        if len(set(y_train.tolist())) < 2 or len(set(y_test.tolist())) < 2:
            continue
        for name in family_names:
            estimator = factories[name]()
            estimator.fit(x_train, y_train)
            probs = [float(v) for v in estimator.predict_proba(x_test)[:, 1]]
            entry = {
                "fold": fold_index,
                "cutoff": cutoff,
                "family": name,
                **_metrics([int(v) for v in y_test], probs),
            }
            folds.append(entry)
            print(
                f"[walk] fold={fold_index} {name} brier={entry['brier']:.4f} auc={entry['auc']}",
                flush=True,
            )
    return folds


def _per_asset_refits(
    samples: PooledSamples,
    split: Mapping[str, Sequence[int]],
    *,
    family: str,
    seed: int,
) -> list[dict[str, Any]]:
    factories = _factories(seed)
    output: list[dict[str, Any]] = []
    for asset in sorted(set(samples.asset_names)):
        train_idx = [i for i in split["train"] if samples.asset_names[i] == asset]
        test_idx = [i for i in split["test"] if samples.asset_names[i] == asset]
        if len(train_idx) < 500 or len(test_idx) < 100:
            output.append({"asset": asset, "skipped": "insufficient samples"})
            continue
        x_train, y_train = _xy(samples, train_idx)
        x_test, y_test = _xy(samples, test_idx)
        if len(set(y_train.tolist())) < 2 or len(set(y_test.tolist())) < 2:
            output.append({"asset": asset, "skipped": "single class"})
            continue
        estimator = factories[family]()
        estimator.fit(x_train, y_train)
        probs = [float(v) for v in estimator.predict_proba(x_test)[:, 1]]
        output.append({"asset": asset, **_metrics([int(v) for v in y_test], probs)})
    return output


def _baselines_for_bars(
    asset_bars: Mapping[str, Sequence[Candle]], timeframe: Timeframe
) -> dict[str, Any]:
    costs = CostModel(slippage_model=SlippageModel.REFERENCE_PRICE)
    report: dict[str, Any] = {}
    for asset_name, bars in sorted(asset_bars.items()):
        if len(bars) < 400:
            report[asset_name] = {"skipped": "insufficient bars"}
            continue
        summaries = evaluate_baselines(bars, pool_id=asset_name, timeframe=timeframe, costs=costs)
        report[asset_name] = {
            summary.name: {
                "totalReturn": summary.total_return,
                "maxDrawdown": summary.max_drawdown_fraction,
                "trades": summary.trade_count,
                "fees": summary.fees_usd,
            }
            for summary in summaries
        }
        print(f"[baselines] {asset_name} done", flush=True)
    return report


def _executor_per_asset(
    connection: Any,
    asset_bars: Mapping[str, Sequence[Candle]],
    *,
    timeframe: Timeframe,
    horizon: int,
    cost_bps: float,
    out_dir: Path,
    now: int,
) -> dict[str, Any]:
    from strategy_lab.modellab.build import build_dataset_from_cache

    results: dict[str, Any] = {}
    for asset_name, bars in sorted(asset_bars.items()):
        if len(bars) < 1000:
            results[asset_name] = {"skipped": "insufficient bars"}
            continue
        try:
            built = build_dataset_from_cache(
                connection,
                instrument_id=asset_name,
                kind="pool" if asset_name.startswith("pool:") else "asset",
                provider="coingecko",
                timeframe=timeframe,
                window_start=int(bars[0].ts),
                window_end=int(bars[-1].ts) + timeframe.seconds,
                now=now,
            )
            document: dict[str, Any] = {
                "family": "signal-quality",
                "features": [spec.document() for spec in EXECUTOR_SPECS],
                "horizonBars": horizon,
                "roundTripCostBps": cost_bps,
                "seed": SEED,
            }
            experiment_id = create_experiment(
                connection,
                owner="anonymous",
                dataset_hash=built.snapshot.dataset_hash,
                document=document,
                nonce=f"max-{asset_name}-{horizon}",
                now=now,
            )
            enqueue_job(
                connection,
                owner="anonymous",
                experiment_id=experiment_id,
                work={"maxTrain": True},
                nonce=f"max-job-{asset_name}-{horizon}",
                deadline=now + 7200,
                now=now,
            )
            outcome = run_next_training_job(connection, models_dir=out_dir / "executor", now=now)
            results[asset_name] = outcome.document()
        except Exception as exc:
            results[asset_name] = {
                "status": "failed",
                "reason": f"{type(exc).__name__}: {exc}"[:300],
            }
    return results


def run_max_training(
    connection: Any,
    settings: Settings,
    *,
    out_dir: Path,
    now: int | None = None,
    allow_legacy_forward_labels: bool = False,
) -> dict[str, Any]:
    """Train pooled coin-hourly and pool-15m models from cache. No provider calls.

    Legacy guard (ML-NEXT D3/D12): this path still uses forward-return
    labels, pickle artifacts and validation-fitted calibration. It is
    retained for historical reproduction only and refuses to run unless
    the caller explicitly acknowledges the legacy path.
    """
    if not allow_legacy_forward_labels:
        raise RuntimeError(
            "Legacy forward-label pooled trainer is stopped for promotion-grade "
            "work; pass allow_legacy_forward_labels=True only to reproduce "
            "historical Stage A results (see ML_03E_EXPANSION_DECISION.md)"
        )
    started = int(time.time()) if now is None else now
    initialise_modellab(connection)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = CandleCache(connection)
    market_store = MarketStore(connection)
    assets, _total = market_store.search(kind="crypto", limit=100)
    selected = select_training_assets(assets, snapshot_size=10)
    coin_bars: dict[str, list[Candle]] = {}
    for asset in selected:
        bars = cache.read_coin_candles(asset.provider_asset_id, Timeframe.H1)
        bars = [bar for bar in bars if bar.v == 0]
        if len(bars) >= 500:
            coin_bars[f"coin:{asset.provider_asset_id}"] = bars
    pool_rows = connection.execute(
        "SELECT pool_id, COUNT(*) AS n FROM candles WHERE tf='15m' "
        "GROUP BY pool_id ORDER BY n DESC LIMIT 6"
    ).fetchall()
    pool_bars: dict[str, list[Candle]] = {}
    for row in pool_rows:
        pool_id = str(row[0])
        bars = cache.read_candles(pool_id, Timeframe.M15)
        if len(bars) >= 5000:
            pool_bars[f"pool:{pool_id}"] = bars

    report: dict[str, Any] = {
        "generatedAt": started,
        "providerCallsMade": 0,
        "costBpsRoundTrip": COST_BPS,
        "features": list(DERIVED_NAMES),
        "coinAssets": {
            name: {"bars": len(bars), "first": int(bars[0].ts), "last": int(bars[-1].ts)}
            for name, bars in sorted(coin_bars.items())
        },
        "poolAssets": {
            name: {"bars": len(bars), "first": int(bars[0].ts), "last": int(bars[-1].ts)}
            for name, bars in sorted(pool_bars.items())
        },
        "hourly": {},
        "pools15m": {},
        "baselinesHourly": {},
        "executorPerAsset": {},
    }
    artifacts: dict[str, str] = {}

    if coin_bars:
        pooled = build_pooled_samples(coin_bars, timeframe=Timeframe.H1, horizons=HOURLY_HORIZONS)
        hourly_regimes = _regime_map(coin_bars, Timeframe.H1)
        for horizon, samples in sorted(pooled.items()):
            split, split_doc = time_split_indices(samples)
            names = (
                list(_factories(SEED)) if horizon == PRIMARY_HOURLY_HORIZON else ["logistic", "hgb"]
            )
            result = _evaluate_horizon(
                samples,
                split,
                split_doc,
                seed=SEED,
                names=names,
                label="coin-hourly",
                regime_labels=hourly_regimes if horizon == PRIMARY_HOURLY_HORIZON else None,
            )
            artifact_bytes = result.pop("_artifactBytes")
            result.pop("_estimator")
            path = out_dir / f"pooled-hourly-h{horizon}.pkl"
            path.write_bytes(artifact_bytes)
            result["artifact"]["path"] = str(path)
            artifacts[f"hourly-h{horizon}"] = str(path)
            if horizon == PRIMARY_HOURLY_HORIZON:
                result["walkForward"] = _walk_forward(
                    samples,
                    seed=SEED,
                    family_names=list(dict.fromkeys(["logistic", str(result["selected"])])),
                )
                result["perAssetRefits"] = _per_asset_refits(
                    samples, split, family=str(result["selected"]), seed=SEED
                )
            report["hourly"][str(horizon)] = result
        report["baselinesHourly"] = _baselines_for_bars(coin_bars, Timeframe.H1)
        report["executorPerAsset"] = _executor_per_asset(
            connection,
            coin_bars,
            timeframe=Timeframe.H1,
            horizon=PRIMARY_HOURLY_HORIZON,
            cost_bps=COST_BPS,
            out_dir=out_dir,
            now=started,
        )

    if pool_bars:
        pooled_pools = build_pooled_samples(
            pool_bars, timeframe=Timeframe.M15, horizons=POOL_HORIZONS
        )
        pool_regimes = _regime_map(pool_bars, Timeframe.M15)
        for horizon, samples in sorted(pooled_pools.items()):
            split, split_doc = time_split_indices(samples)
            names = (
                list(_factories(SEED)) if horizon == PRIMARY_POOL_HORIZON else ["logistic", "hgb"]
            )
            result = _evaluate_horizon(
                samples,
                split,
                split_doc,
                seed=SEED,
                names=names,
                label="pool-15m",
                regime_labels=pool_regimes if horizon == PRIMARY_POOL_HORIZON else None,
            )
            artifact_bytes = result.pop("_artifactBytes")
            result.pop("_estimator")
            path = out_dir / f"pooled-pool15m-h{horizon}.pkl"
            path.write_bytes(artifact_bytes)
            result["artifact"]["path"] = str(path)
            artifacts[f"pool15m-h{horizon}"] = str(path)
            report["pools15m"][str(horizon)] = result

    report["artifacts"] = artifacts
    report_path = out_dir / "report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )
    headline: dict[str, Any] = {"reportPath": str(report_path), "artifacts": artifacts}
    primary = report.get("hourly", {}).get(str(PRIMARY_HOURLY_HORIZON))
    if isinstance(primary, Mapping):
        headline["hourlyPrimary"] = {
            "selected": primary.get("selected"),
            "beatsPrevalenceValidation": primary.get("selectedValidationBeatsPrevalence"),
            "calibratedTest": primary.get("calibratedTest"),
            "testEconomic": primary.get("testEconomic"),
        }
    primary_pool = report.get("pools15m", {}).get(str(PRIMARY_POOL_HORIZON))
    if isinstance(primary_pool, Mapping):
        headline["poolPrimary"] = {
            "selected": primary_pool.get("selected"),
            "calibratedTest": primary_pool.get("calibratedTest"),
        }
    print(json.dumps(headline, indent=2, sort_keys=True, default=str), flush=True)
    return headline
