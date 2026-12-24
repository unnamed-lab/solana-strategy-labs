"""Causal feature matrices from the shared indicator registry (ML-03b).

Features are registry batch outputs at bar close, exactly as the compiler
computes them for rule evaluation, so a model can never see a definition
the engine would compute differently. Rows exist only where every
requested output is valid; warm-up rows are dropped, never zero-padded.
Volume-input indicators refuse on series whose stored volume is the
zero sentinel (coin reference bars), because that zero is not data.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass

from strategy_lab.ingest.models import Candle
from strategy_lab.strategy.registry import base as registry
from strategy_lab.strategy.registry.base import ParamValue
from strategy_lab.timeframes import Timeframe

__all__ = [
    "FEATURE_MATRIX_SCHEMA",
    "FeatureMatrix",
    "FeatureSpec",
    "build_features",
]


FEATURE_MATRIX_SCHEMA = "ml-features/v1"


@dataclass(frozen=True, slots=True)
class FeatureSpec:
    """One registry output as a model feature."""

    indicator: str
    output: str | None = None
    params: tuple[tuple[str, ParamValue], ...] = ()

    def document(self) -> dict[str, object]:
        return {
            "indicator": self.indicator,
            "output": self.output,
            "params": dict(self.params),
        }

    @property
    def name(self) -> str:
        rendered = ",".join(f"{key}={value}" for key, value in sorted(self.params))
        output = self.output or ""
        return (
            f"{self.indicator}({rendered}).{output}" if output else f"{self.indicator}({rendered})"
        )


@dataclass(frozen=True, slots=True)
class FeatureMatrix:
    names: tuple[str, ...]
    bar_indices: tuple[int, ...]
    timestamps: tuple[int, ...]
    rows: tuple[tuple[float, ...], ...]
    specs: tuple[FeatureSpec, ...]

    def __len__(self) -> int:
        return len(self.rows)

    def document(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "schema": FEATURE_MATRIX_SCHEMA,
            "features": list(self.names),
            "specs": [spec.document() for spec in self.specs],
            "rows": len(self.rows),
            "matrixHash": _matrix_hash(self),
        }
        return payload


def _matrix_hash(matrix: FeatureMatrix) -> str:
    canonical = json.dumps(
        {
            "names": list(matrix.names),
            "rows": [list(row) for row in matrix.rows],
            "barIndices": list(matrix.bar_indices),
        },
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_features(
    candles: Sequence[Candle],
    specs: Sequence[FeatureSpec],
    *,
    timeframe: Timeframe,
) -> FeatureMatrix:
    """Evaluate registry features over candles, dropping invalid rows."""
    if not candles:
        raise ValueError("Features need at least one bar")
    if not specs:
        raise ValueError("Features need at least one spec")
    if not all(
        math.isfinite(v)
        for candle in candles
        for v in (candle.o, candle.h, candle.l, candle.c, candle.v)
    ):
        raise ValueError("Features refuse non-finite OHLCV values")

    columns: list[list[float | None]] = []
    names: list[str] = []
    resolved_specs: list[FeatureSpec] = []
    for spec in specs:
        indicator_spec = registry.get(spec.indicator)
        output = spec.output or indicator_spec.outputs[0]
        if output not in indicator_spec.outputs:
            raise ValueError(
                f"{spec.indicator} has no output {output!r}. "
                f"Available: {', '.join(indicator_spec.outputs)}"
            )
        if registry.InputField.VOLUME in indicator_spec.inputs and all(
            candle.v == 0 for candle in candles
        ):
            raise ValueError(
                f"{spec.indicator} reads volume, but this series carries the zero "
                "sentinel (provider volume unavailable); refusing invented features"
            )
        params = registry.resolve_params(indicator_spec, dict(spec.params))
        implementation = registry.implementation_for(indicator_spec)
        series_by_output = implementation.batch(candles, params, timeframe=timeframe)
        series = series_by_output.get(output)
        if series is None:
            raise ValueError(f"{spec.indicator} batch did not produce output {output!r}")
        values = list(series)
        if len(values) != len(candles):
            raise ValueError(
                f"{spec.indicator} returned {len(values)} values for {len(candles)} bars"
            )
        resolved_spec = FeatureSpec(
            indicator=spec.indicator,
            output=output,
            params=tuple(sorted(params.items())),
        )
        names.append(resolved_spec.name)
        resolved_specs.append(resolved_spec)
        columns.append(values)

    rows: list[tuple[float, ...]] = []
    bar_indices: list[int] = []
    timestamps: list[int] = []
    for index, candle in enumerate(candles):
        row: list[float] = []
        valid = True
        for column in columns:
            value = column[index]
            if value is None or not math.isfinite(value):
                valid = False
                break
            row.append(float(value))
        if valid:
            rows.append(tuple(row))
            bar_indices.append(index)
            timestamps.append(candle.ts)
    if not rows:
        raise ValueError("No bar has every requested feature valid; the series is inside warm-up")
    return FeatureMatrix(
        names=tuple(names),
        bar_indices=tuple(bar_indices),
        timestamps=tuple(timestamps),
        rows=tuple(rows),
        specs=tuple(resolved_specs),
    )
