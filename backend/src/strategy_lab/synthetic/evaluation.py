"""Post-detection scoring. Hidden construction labels never enter recognition."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from strategy_lab.ingest.models import Candle
from strategy_lab.price_action.detector import detect_trendline_breakouts
from strategy_lab.price_action.models import DetectionResult, DetectorConfig, PatternEvent
from strategy_lab.synthetic.models import TruthCase

EVALUATION_VERSION = "resistance-benchmark/1.0.1"
TIMING_TOLERANCE_BARS = 1
RELATIVE_PRICE_TOLERANCE = 0.0025


def recognise(candles: Sequence[Candle], seconds: int) -> DetectionResult:
    """The production entry point accepts no scenario ID, label or expected anchor."""
    return detect_trendline_breakouts(candles, seconds, DetectorConfig())


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _geometry(event: PatternEvent, case: TruthCase) -> dict[str, Any]:
    actual = (event.boundary.first, event.boundary.second)
    expected = tuple(zip(case.anchor_indices, case.anchor_prices, strict=True))
    if len(expected) != 2:
        return {
            "relative_boundary_error": None,
            "anchor_precision": None,
            "anchor_recall": None,
            "slope_correct": None,
        }
    errors = [
        abs(pivot.price - price) / price for pivot, (_, price) in zip(actual, expected, strict=True)
    ]
    correct = sum(
        abs(pivot.index - index) <= TIMING_TOLERANCE_BARS
        and abs(pivot.price - price) / price <= RELATIVE_PRICE_TOLERANCE
        for pivot, (index, price) in zip(actual, expected, strict=True)
    )
    predicted_slope = actual[1].price - actual[0].price
    expected_slope = expected[1][1] - expected[0][1]
    # Geometry is measured against independently constructed anchors, not pixels.
    first_index, first_price = expected[0]
    second_index, second_price = expected[1]
    expected_at_event = first_price + (second_price - first_price) * (
        event.candle_index - first_index
    ) / (second_index - first_index)
    return {
        "relative_boundary_error": abs(event.boundary_price - expected_at_event)
        / max(abs(expected_at_event), 1e-12),
        "anchor_price_error_mean": sum(errors) / len(errors),
        "anchor_precision": correct / 2,
        "anchor_recall": correct / 2,
        "slope_correct": (predicted_slope > 0) - (predicted_slope < 0)
        == (expected_slope > 0) - (expected_slope < 0),
    }


def evaluate(predictions: DetectionResult, truth: Sequence[TruthCase]) -> dict[str, Any]:
    """Score breakout events within curated windows; background is unlabelled.

    One prediction can match at most one case. Ambiguous cases are excluded from
    binary denominators. A valid untriggered boundary is not a missed breakout.
    Failed follow-through remains a true historical breakout, never relabelled.
    """
    breakouts = [event for event in predictions.events if event.state == "breakout"]
    consumed: set[str] = set()
    rows: list[dict[str, Any]] = []
    tp = fp = fn = tn = positive = negative = ambiguous = 0
    timing_errors: list[int] = []
    boundary_errors: list[float] = []
    for case in truth:
        available = [
            event
            for event in breakouts
            if event.id not in consumed and case.start_index <= event.candle_index <= case.end_index
        ]
        expected_index = case.breakout_index
        acceptable = [
            event
            for event in available
            if expected_index is not None
            and abs(event.candle_index - expected_index) <= TIMING_TOLERANCE_BARS
            and _geometry(event, case)["anchor_recall"] == 1.0
            and _geometry(event, case)["relative_boundary_error"] is not None
            and _geometry(event, case)["relative_boundary_error"] <= RELATIVE_PRICE_TOLERANCE
        ]
        match = min(
            acceptable or available,
            key=lambda event: abs(
                event.candle_index
                - (expected_index if expected_index is not None else case.end_index)
            ),
            default=None,
        )
        geometry = _geometry(match, case) if match is not None else None
        delay = (
            match.candle_index - expected_index if match and expected_index is not None else None
        )
        if case.polarity == "ambiguous":
            ambiguous += 1
            verdict = "indeterminate"
        elif expected_index is not None:
            positive += 1
            if match is None:
                fn += 1
                verdict = "false_negative"
            else:
                consumed.add(match.id)
                timing_errors.append(delay if delay is not None else 0)
                error = geometry["relative_boundary_error"] if geometry else None
                if error is not None:
                    boundary_errors.append(error)
                if delay is not None and abs(delay) > TIMING_TOLERANCE_BARS:
                    fp += 1
                    fn += 1
                    verdict = "incorrect_timing"
                elif geometry and (
                    geometry["anchor_recall"] != 1.0
                    or error is None
                    or error > RELATIVE_PRICE_TOLERANCE
                ):
                    fp += 1
                    fn += 1
                    verdict = "incorrect_geometry"
                else:
                    tp += 1
                    verdict = "true_positive"
        else:
            negative += 1
            if match is None:
                tn += 1
                verdict = "true_negative"
            else:
                fp += 1
                consumed.add(match.id)
                verdict = "false_positive"
        rows.append(
            {
                "scenario_id": case.id,
                "scenario": case.scenario,
                "polarity": case.polarity,
                "verdict": verdict,
                "prediction_id": match.id if match else None,
                "expected_breakout_index": expected_index,
                "actual_breakout_index": match.candle_index if match else None,
                "timing_error_bars": delay,
                "geometry": geometry,
                "rejection_requirement": case.expected_rejection,
            }
        )
    labelled_extra = [
        event
        for event in breakouts
        if event.id not in consumed
        and any(
            case.polarity != "ambiguous"
            and case.start_index <= event.candle_index <= case.end_index
            for case in truth
        )
    ]
    fp += len(labelled_extra)
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    return {
        "version": EVALUATION_VERSION,
        "target": "Close breakout of flat/descending resistance; not catalogue-wide recognition",
        "positive_cases": positive,
        "negative_cases": negative,
        "ambiguous_cases": ambiguous,
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,
        "precision": precision,
        "recall": recall,
        "f1": (2 * precision * recall / (precision + recall) if precision + recall else 0.0)
        if precision is not None and recall is not None
        else None,
        "false_positive_rate": _ratio(
            sum(row["verdict"] == "false_positive" for row in rows), negative
        ),
        "miss_rate": _ratio(fn, positive),
        "unscored_predictions": sum(
            event.id not in consumed and event not in labelled_extra for event in breakouts
        ),
        "boundary_error_mean": sum(boundary_errors) / len(boundary_errors)
        if boundary_errors
        else None,
        "geometry_samples": len(boundary_errors),
        "timing_error_abs_mean_bars": sum(abs(value) for value in timing_errors)
        / len(timing_errors)
        if timing_errors
        else None,
        "timing_samples": len(timing_errors),
        "premature_detections": sum(value < -TIMING_TOLERANCE_BARS for value in timing_errors),
        "classification_score": None,
        "geometric_fit_score": None,
        "calibration": None,
        "confidence_note": (
            "No classifier or calibrated probability. "
            "Two defining anchors do not establish fit quality."
        ),
        "matching_policy": {
            "time_tolerance_bars": TIMING_TOLERANCE_BARS,
            "relative_price_tolerance": RELATIVE_PRICE_TOLERANCE,
            "scope": (
                "Curated windows only. Unlabelled background and ambiguous cases are indeterminate."
            ),
        },
        "cases": rows,
    }


def prefix_audit(
    candles: Sequence[Candle], seconds: int, full: DetectionResult, *, limit: int = 32
) -> dict[str, Any]:
    """Compare bounded prefixes with the production batch walk, not future labels."""
    if not candles:
        return {
            "checked_prefixes": 0,
            "violations": 0,
            "exhaustive": True,
            "incremental_engine": False,
            "first_difference_index": None,
        }
    count = min(max(2, limit), len(candles))
    indices = sorted(
        {round(index * (len(candles) - 1) / max(1, count - 1)) for index in range(count)}
    )
    differences: list[int] = []
    for index in indices:
        prefix = recognise(candles[: index + 1], seconds)
        expected_events = tuple(event for event in full.events if event.candle_index <= index)
        expected_pivots = tuple(pivot for pivot in full.pivots if pivot.confirmed_index <= index)
        if (
            prefix.events != expected_events
            or prefix.pivots != expected_pivots
            or prefix.resistance != full.resistance[: index + 1]
            or prefix.breakout != full.breakout[: index + 1]
        ):
            differences.append(index)
    return {
        "checked_prefixes": len(indices),
        "violations": len(differences),
        "exhaustive": len(indices) == len(candles),
        "incremental_engine": False,
        "first_difference_index": differences[0] if differences else None,
        "method": (
            "Production batch recomputation at evenly spaced prefixes. "
            "Not an incremental state machine."
        ),
    }


def prediction_document(result: DetectionResult) -> dict[str, Any]:
    return {
        "detector_version": result.detector_version,
        "config_fingerprint": result.config_fingerprint,
        "pivots": [asdict(pivot) for pivot in result.pivots],
        "events": [asdict(event) for event in result.events],
    }
