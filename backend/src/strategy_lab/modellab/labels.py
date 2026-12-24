"""Forward-outcome labels for signal-quality samples (ML-03b).

A label at bar ``i`` answers one fixed question: entering at the next
bar's open and exiting at the close ``horizon_bars`` later, net of a
stated round-trip cost, was the outcome favourable? Features may only use
bars up to ``i`` close; the label window is future by construction and
the ML-01 splits purge it at segment boundaries. Samples whose horizon
runs past the series end have no label and are excluded, never filled.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.features import FeatureMatrix

__all__ = [
    "AlignedSamples",
    "ForwardLabels",
    "align_samples",
    "forward_labels",
]


@dataclass(frozen=True, slots=True)
class ForwardLabels:
    bar_indices: tuple[int, ...]
    favourable: tuple[bool, ...]
    forward_returns: tuple[float, ...]
    horizon_bars: int
    round_trip_cost_bps: float

    def document(self) -> dict[str, object]:
        return {
            "horizonBars": self.horizon_bars,
            "roundTripCostBps": self.round_trip_cost_bps,
            "labelled": len(self.bar_indices),
            "favourableRate": (
                sum(self.favourable) / len(self.favourable) if self.favourable else None
            ),
        }


def forward_labels(
    candles: Sequence[Candle],
    *,
    horizon_bars: int,
    round_trip_cost_bps: float,
) -> ForwardLabels:
    """Net forward returns from next open to horizon close, per decision bar."""
    if horizon_bars < 1:
        raise ValueError("horizon_bars must be at least 1")
    if not math.isfinite(round_trip_cost_bps) or round_trip_cost_bps < 0:
        raise ValueError("round_trip_cost_bps must be finite and not negative")
    if len(candles) <= horizon_bars:
        raise ValueError("Series is too short for even one complete label horizon")
    cost = round_trip_cost_bps / 10_000.0
    indices: list[int] = []
    favourable: list[bool] = []
    returns: list[float] = []
    for index in range(len(candles) - horizon_bars):
        entry = candles[index + 1].o
        exit_price = candles[index + horizon_bars].c
        if (
            entry <= 0
            or exit_price <= 0
            or not math.isfinite(entry)
            or not math.isfinite(exit_price)
        ):
            raise ValueError("Labels refuse non-positive or non-finite entry/exit prices")
        net = exit_price / entry - 1.0 - cost
        indices.append(index)
        returns.append(net)
        favourable.append(net > 0)
    return ForwardLabels(
        bar_indices=tuple(indices),
        favourable=tuple(favourable),
        forward_returns=tuple(returns),
        horizon_bars=horizon_bars,
        round_trip_cost_bps=round_trip_cost_bps,
    )


@dataclass(frozen=True, slots=True)
class AlignedSamples:
    """Feature rows joined to labels by bar index, in chronological order."""

    feature_names: tuple[str, ...]
    bar_indices: tuple[int, ...]
    rows: tuple[tuple[float, ...], ...]
    favourable: tuple[bool, ...]
    forward_returns: tuple[float, ...]
    horizon_bars: int
    round_trip_cost_bps: float

    def __len__(self) -> int:
        return len(self.rows)

    def document(self) -> dict[str, object]:
        return {
            "features": list(self.feature_names),
            "samples": len(self.rows),
            "horizonBars": self.horizon_bars,
            "roundTripCostBps": self.round_trip_cost_bps,
            "favourableRate": (
                sum(self.favourable) / len(self.favourable) if self.favourable else None
            ),
        }


def align_samples(matrix: FeatureMatrix, labels: ForwardLabels) -> AlignedSamples:
    """Intersect feature rows with labelled bars. Warm-up and tail drop out."""
    label_by_index = {
        index: (flag, ret)
        for index, flag, ret in zip(
            labels.bar_indices, labels.favourable, labels.forward_returns, strict=True
        )
    }
    bar_indices: list[int] = []
    rows: list[tuple[float, ...]] = []
    favourable: list[bool] = []
    returns: list[float] = []
    for bar_index, row in zip(matrix.bar_indices, matrix.rows, strict=True):
        labelled = label_by_index.get(bar_index)
        if labelled is None:
            continue
        bar_indices.append(bar_index)
        rows.append(row)
        favourable.append(labelled[0])
        returns.append(labelled[1])
    if not rows:
        raise ValueError("No sample has both valid features and a complete label")
    return AlignedSamples(
        feature_names=matrix.names,
        bar_indices=tuple(bar_indices),
        rows=tuple(rows),
        favourable=tuple(favourable),
        forward_returns=tuple(returns),
        horizon_bars=labels.horizon_bars,
        round_trip_cost_bps=labels.round_trip_cost_bps,
    )
