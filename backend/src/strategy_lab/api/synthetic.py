"""Bounded stateless synthetic experiments, isolated from all real cache writes."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, model_validator

from strategy_lab.api.errors import ApiError
from strategy_lab.price_action.formations import FormationConfig, detect_formations
from strategy_lab.price_action.models import DetectorConfig
from strategy_lab.resample import resample
from strategy_lab.synthetic.catalogue import coverage
from strategy_lab.synthetic.evaluation import (
    EVALUATION_VERSION,
    evaluate,
    prediction_document,
    prefix_audit,
    recognise,
)
from strategy_lab.synthetic.generator import generate_dataset
from strategy_lab.synthetic.models import GenerationConfig, TimeframeName
from strategy_lab.timeframes import Timeframe

router = APIRouter(prefix="/api/synthetic", tags=["synthetic"])


class ExperimentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: GenerationConfig
    detect: bool = False
    audit: bool = False
    derived_timeframe: TimeframeName | None = None
    formation_config: FormationConfig = FormationConfig()

    @model_validator(mode="after")
    def audit_requires_detection(self) -> ExperimentRequest:
        if self.audit and not self.detect:
            raise ValueError("Run detection before requesting a prefix audit.")
        return self


@router.get("/coverage")
def get_coverage() -> dict[str, Any]:
    return coverage()


@router.post("/experiment")
def experiment(request: ExperimentRequest) -> dict[str, Any]:
    try:
        dataset = generate_dataset(request.config)
        base = Timeframe.parse(request.config.timeframe)
        frame = Timeframe.parse(request.derived_timeframe) if request.derived_timeframe else base
        if not frame.resamples_from(base):
            raise ValueError("Derived timeframe must be a whole coarser multiple of the base.")
        bars = dataset.candles
        derived = frame is not base
        if derived:
            series = resample(bars, base, frame)
            bars = tuple(
                bar for bar in series.candles if series.counts[bar.ts] == series.expected_per_bucket
            )
        predictions = recognise(bars, frame.seconds) if request.detect else None
        if not bars:
            raise ValueError("No complete candles at this timeframe. Choose a finer interval.")
        formations = (
            detect_formations(bars, frame.seconds, request.formation_config)
            if request.detect
            else None
        )
        catalogue = coverage()
        generation_manifest = dataset.manifest
        if derived:
            generation_manifest = {
                "name": request.config.name,
                "generator_version": dataset.manifest["generator_version"],
                "config": request.config.model_dump(),
                "bars": len(bars),
                "base_provenance": {
                    key: dataset.manifest[key]
                    for key in ("config", "bars", "candle_hash", "truth_hash", "dataset_hash")
                },
                "truth_status": "No ground-truth labels for the derived timeframe.",
            }
        display_candle_hash = hashlib.sha256(
            json.dumps(
                [asdict(bar) for bar in bars],
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode()
        ).hexdigest()
        manifest = {
            **generation_manifest,
            "seed": request.config.seed,
            "catalogue_version": catalogue["version"],
            "catalogue_hash": catalogue["hash"],
            "display_timeframe": frame.value,
            "display_candle_count": len(bars),
            "display_candle_hash": display_candle_hash,
            "evaluation_version": EVALUATION_VERSION,
            "detector_version": predictions.detector_version if predictions else None,
            "detector_parameters": DetectorConfig().model_dump(),
            "ml_model_version": None,
            "formation_version": formations["version"] if formations else None,
            "formation_parameters": request.formation_config.model_dump(),
        }
        return {
            "schema": "synthetic-experiment/v1",
            "manifest": manifest,
            "candles": [asdict(bar) for bar in bars],
            "ground_truth": [asdict(case) for case in dataset.truth] if not derived else [],
            "predictions": prediction_document(predictions) if predictions else None,
            "formations": formations,
            "evaluation": evaluate(predictions, dataset.truth)
            if predictions and not derived
            else None,
            "audit": prefix_audit(bars, frame.seconds, predictions)
            if predictions and request.audit
            else None,
            "coverage": catalogue,
            "limitations": [
                "Synthetic tests do not establish real-market recognition or profitability.",
                (
                    "Only the production resistance detector is evaluated; "
                    "experimental candle formations are separate and unscored."
                ),
                "Geometric quality is not calibrated. Retests use at most 12 later closes.",
                (
                    "Derived candles share the base path; base-timeframe truth "
                    "does not automatically label derived patterns."
                )
                if derived
                else "Background detections are indeterminate outside curated truth windows.",
            ],
        }
    except ValueError as exc:
        raise ApiError(422, "synthetic_invalid", str(exc)) from exc
