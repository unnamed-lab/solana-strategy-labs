"""Synthetic labels are independent evidence, not detector input or market proof."""

from __future__ import annotations

import inspect
from dataclasses import replace

import pytest

from strategy_lab.synthetic.catalogue import coverage
from strategy_lab.synthetic.evaluation import evaluate, prefix_audit, recognise
from strategy_lab.synthetic.generator import generate_dataset
from strategy_lab.synthetic.models import GenerationConfig, ScenarioName


@pytest.mark.parametrize("scenario", ["clean", "noisy", "failed"])
def test_production_breakout_matches_independent_construction(scenario: ScenarioName) -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario=scenario))
    # #when
    result = evaluate(recognise(dataset.candles, 900), dataset.truth)
    # #then
    assert (result["positive_cases"], result["true_positive"], result["false_negative"]) == (
        1,
        1,
        0,
    )


@pytest.mark.parametrize("scenario", ["near_miss", "unconfirmed"])
def test_no_breakout_is_not_a_missed_formation(scenario: ScenarioName) -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario=scenario))
    # #when
    result = evaluate(recognise(dataset.candles, 900), dataset.truth)
    # #then
    assert (result["negative_cases"], result["true_negative"], result["false_negative"]) == (
        1,
        1,
        0,
    )


@pytest.mark.parametrize("scenario", ["ambiguous", "insufficient"])
def test_ambiguous_truth_has_no_binary_denominator(scenario: ScenarioName) -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused", scenario=scenario))
    # #when
    result = evaluate(recognise(dataset.candles, 900), dataset.truth)
    # #then
    assert (result["ambiguous_cases"], result["precision"], result["recall"]) == (1, None, None)


def test_recognition_has_no_label_or_scenario_parameter() -> None:
    # #given
    signature = inspect.signature(recognise)
    # #when / #then
    assert tuple(signature.parameters) == ("candles", "seconds")


def test_all_unlabelled_predictions_remain_unscored() -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    predictions = recognise(dataset.candles, 900)
    # #when
    result = evaluate(predictions, ())
    # #then
    assert (result["false_positive"], result["unscored_predictions"]) == (
        0,
        sum(event.state == "breakout" for event in predictions.events),
    )


def test_timing_mismatch_counts_a_false_prediction_and_missed_target() -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    predictions = recognise(dataset.candles, 900)
    breakout_index = dataset.truth[0].breakout_index
    assert breakout_index is not None
    truth = replace(dataset.truth[0], breakout_index=breakout_index - 3)
    # #when
    result = evaluate(predictions, (truth,))
    # #then
    assert (
        result["true_positive"],
        result["false_positive"],
        result["false_negative"],
        result["f1"],
    ) == (0, 1, 1, 0.0)


def test_wrong_anchors_do_not_pass_on_timing_alone() -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    truth = replace(
        dataset.truth[0],
        anchor_prices=tuple(price * 1.1 for price in dataset.truth[0].anchor_prices),
    )
    # #when
    result = evaluate(recognise(dataset.candles, 900), (truth,))
    # #then
    assert result["cases"][0]["verdict"] == "incorrect_geometry"


def test_a_valid_geometry_match_is_not_lost_to_a_closer_incorrect_prediction() -> None:
    # #given competing predictions inside the timing tolerance
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    predictions = recognise(dataset.candles, 900)
    expected = dataset.truth[0].breakout_index
    valid = next(
        event
        for event in predictions.events
        if event.state == "breakout" and event.candle_index == expected
    )
    wrong_anchor = replace(valid.boundary.first, index=valid.boundary.first.index + 10)
    wrong = replace(
        valid, id="incorrect-closer", boundary=replace(valid.boundary, first=wrong_anchor)
    )
    later = replace(
        valid,
        id="correct-later",
        candle_index=valid.candle_index + 1,
        boundary_price=valid.boundary.at(valid.candle_ts + 900),
    )
    # #when
    result = evaluate(replace(predictions, events=(wrong, later)), dataset.truth)
    # #then
    assert (result["true_positive"], result["false_positive"], result["false_negative"]) == (
        1,
        1,
        0,
    )


def test_a_prediction_is_not_counted_twice() -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    # #when
    result = evaluate(
        recognise(dataset.candles, 900), (dataset.truth[0], replace(dataset.truth[0], id="other"))
    )
    # #then
    assert (result["true_positive"], result["false_negative"]) == (1, 1)


def test_empty_results_do_not_invent_defined_scores() -> None:
    # #given / #when
    result = evaluate(recognise((), 900), ())
    # #then
    assert (
        result["precision"],
        result["recall"],
        result["f1"],
        result["classification_score"],
        result["geometric_fit_score"],
    ) == (None, None, None, None, None)


def test_a_negative_window_with_breakout_has_defined_false_positive_rate() -> None:
    # #given a deliberately incorrect detector outcome for a labelled negative
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    negative = replace(dataset.truth[0], polarity="negative", breakout_index=None)
    # #when
    result = evaluate(recognise(dataset.candles, 900), (negative,))
    # #then
    assert (
        result["false_positive"],
        result["false_positive_rate"],
        result["cases"][0]["verdict"],
    ) == (1, 1.0, "false_positive")


def test_ambiguous_window_never_counts_a_breakout_as_false_positive() -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    ambiguous = replace(dataset.truth[0], polarity="ambiguous")
    predictions = recognise(dataset.candles, 900)
    labelled = replace(
        predictions,
        events=tuple(
            event
            for event in predictions.events
            if ambiguous.start_index <= event.candle_index <= ambiguous.end_index
        ),
    )
    # #when
    result = evaluate(labelled, (ambiguous,))
    # #then
    assert (
        result["false_positive"],
        result["unscored_predictions"],
        result["cases"][0]["verdict"],
    ) == (0, 1, "indeterminate")


def test_extra_breakout_is_counted_once_in_a_labelled_window() -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    predictions = recognise(dataset.candles, 900)
    breakout = next(
        event
        for event in predictions.events
        if event.state == "breakout" and event.candle_index == dataset.truth[0].breakout_index
    )
    duplicate = replace(breakout, id="extra-breakout")
    # #when
    result = evaluate(replace(predictions, events=(breakout, duplicate)), dataset.truth)
    # #then
    assert (result["true_positive"], result["false_positive"], result["unscored_predictions"]) == (
        1,
        1,
        0,
    )


def test_geometry_and_timing_metrics_use_matched_samples() -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    # #when
    result = evaluate(recognise(dataset.candles, 900), dataset.truth)
    # #then
    assert (
        result["boundary_error_mean"],
        result["geometry_samples"],
        result["timing_error_abs_mean_bars"],
        result["timing_samples"],
        result["miss_rate"],
        result["premature_detections"],
    ) == (0.0, 1, 0.0, 1, 0.0, 0)


def test_empty_prefix_audit_is_exhaustive_without_claiming_incremental_execution() -> None:
    # #given / #when
    result = prefix_audit((), 900, recognise((), 900))
    # #then
    assert (
        result["checked_prefixes"],
        result["violations"],
        result["exhaustive"],
        result["incremental_engine"],
    ) == (0, 0, True, False)


def test_a_small_prefix_audit_is_exhaustive() -> None:
    # #given
    bars = generate_dataset(GenerationConfig(mode="focused")).candles[:12]
    # #when
    result = prefix_audit(bars, 900, recognise(bars, 900))
    # #then
    assert (result["checked_prefixes"], result["exhaustive"], result["violations"]) == (12, True, 0)


def test_prefix_audit_checks_production_recomputation() -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    # #when
    result = prefix_audit(dataset.candles, 900, recognise(dataset.candles, 900))
    # #then
    assert (
        result["violations"],
        result["checked_prefixes"],
        result["exhaustive"],
        result["incremental_engine"],
    ) == (0, 32, False, False)


def test_prefix_audit_detects_an_injected_mismatch() -> None:
    # #given
    dataset = generate_dataset(GenerationConfig(mode="focused"))
    full = recognise(dataset.candles, 900)
    wrong = replace(full, breakout=(1.0,) * len(full.breakout))
    # #when
    result = prefix_audit(dataset.candles, 900, wrong)
    # #then
    assert result["first_difference_index"] == 0


def test_coverage_is_the_actual_specification_catalogue() -> None:
    # #given / #when
    result = coverage()
    # #then
    assert (
        result["total"],
        result["fully_supported"],
        result["partial"],
        len({row["id"] for row in result["patterns"]}),
    ) == (154, 0, 3, 154)
