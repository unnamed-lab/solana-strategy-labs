"""Data-only linear model artifacts (ML-NEXT R2): JSON in, dot product out.

Replaces pickle for the logistic family. An artifact carries scaler
statistics, coefficients, intercept, an optional sigmoid calibrator on the
logit, and the decision threshold. Anything that cannot be represented
this way does not ship through this path. Documents are schema-checked on
load and size-bounded by construction (one row of numbers per feature).
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass

__all__ = ["ARTIFACT_SCHEMA", "LinearArtifact"]

ARTIFACT_SCHEMA = "ml-linear/v1"
_MAX_FEATURES = 512


@dataclass(frozen=True, slots=True)
class LinearArtifact:
    feature_names: tuple[str, ...]
    means: tuple[float, ...]
    scales: tuple[float, ...]
    coefficients: tuple[float, ...]
    intercept: float
    calibrator: tuple[float, float] | None = None
    threshold: float = 0.5

    def __post_init__(self) -> None:
        widths = {
            len(self.feature_names),
            len(self.means),
            len(self.scales),
            len(self.coefficients),
        }
        if len(widths) != 1 or not self.feature_names:
            raise ValueError("artifact vectors must be non-empty and equal width")
        if len(self.feature_names) > _MAX_FEATURES:
            raise ValueError("artifact exceeds the feature bound")
        numbers = [
            *self.means,
            *self.scales,
            *self.coefficients,
            self.intercept,
            self.threshold,
        ] + (list(self.calibrator) if self.calibrator is not None else [])
        if not all(math.isfinite(float(v)) for v in numbers):
            raise ValueError("artifact numbers must be finite")
        if any(scale == 0 for scale in self.scales):
            raise ValueError("artifact scales must be non-zero")
        if not 0.0 < self.threshold < 1.0:
            raise ValueError("artifact threshold must be above 0 and below 1")

    def document(self) -> dict[str, object]:
        return {
            "schema": ARTIFACT_SCHEMA,
            "family": "logistic-json",
            "features": list(self.feature_names),
            "means": list(self.means),
            "scales": list(self.scales),
            "coefficients": list(self.coefficients),
            "intercept": self.intercept,
            "calibrator": (
                {"a": self.calibrator[0], "b": self.calibrator[1]}
                if self.calibrator is not None
                else None
            ),
            "threshold": self.threshold,
        }

    def to_json(self) -> str:
        return json.dumps(self.document(), sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_document(cls, document: dict[str, object]) -> LinearArtifact:
        if document.get("schema") != ARTIFACT_SCHEMA:
            raise ValueError(f"unsupported artifact schema {document.get('schema')!r}")
        calibrator_raw = document.get("calibrator")
        calibrator: tuple[float, float] | None = None
        if calibrator_raw is not None:
            if not isinstance(calibrator_raw, dict):
                raise ValueError("artifact calibrator must be an object")
            calibrator = (float(str(calibrator_raw["a"])), float(str(calibrator_raw["b"])))
        return cls(
            feature_names=tuple(str(v) for v in _list(document, "features")),
            means=tuple(float(str(v)) for v in _list(document, "means")),
            scales=tuple(float(str(v)) for v in _list(document, "scales")),
            coefficients=tuple(float(str(v)) for v in _list(document, "coefficients")),
            intercept=float(str(document["intercept"])),
            calibrator=calibrator,
            threshold=float(str(document.get("threshold", 0.5))),
        )

    @classmethod
    def from_json(cls, text: str) -> LinearArtifact:
        parsed: object = json.loads(text)
        if not isinstance(parsed, dict):
            raise ValueError("artifact JSON must be an object")
        return cls.from_document(parsed)

    def predict_proba(self, row: Sequence[float]) -> float:
        if len(row) != len(self.feature_names):
            raise ValueError("row width does not match artifact features")
        logit = self.intercept
        for value, mean, scale, coef in zip(
            row, self.means, self.scales, self.coefficients, strict=True
        ):
            if not math.isfinite(value):
                raise ValueError("feature values must be finite")
            logit += coef * ((value - mean) / scale)
        if self.calibrator is not None:
            a, b = self.calibrator
            logit = a * logit + b
        if logit >= 0:
            return 1.0 / (1.0 + math.exp(-logit))
        exp_logit = math.exp(logit)
        return exp_logit / (1.0 + exp_logit)

    def predict(self, row: Sequence[float]) -> bool:
        return self.predict_proba(row) >= self.threshold


def _list(document: dict[str, object], key: str) -> list[object]:
    value = document[key]
    if not isinstance(value, list):
        raise ValueError(f"artifact field {key} must be a list")
    return value
