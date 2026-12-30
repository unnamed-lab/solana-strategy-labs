from __future__ import annotations

import json
import math
from typing import Any

import pytest

from strategy_lab.modellab.evaluation import evaluate_probabilities


def test_perfect_probabilities_score_well_in_every_dimension() -> None:
    # given hand-scored probabilities that separate the classes cleanly
    report = evaluate_probabilities(
        [0, 0, 1, 1],
        [0.1, 0.2, 0.8, 0.9],
        ["asset-a"] * 4,
        minimum_group_n=2,
    )

    # when / then discrimination, scoring, threshold metrics and calibration agree
    overall = report.overall
    assert overall.auc == 1.0
    assert overall.brier == pytest.approx(0.025)
    assert overall.prevalence_brier == pytest.approx(0.25)
    assert overall.log_loss == pytest.approx(0.16425203349, abs=1e-9)
    assert overall.prevalence_log_loss == pytest.approx(math.log(2))
    assert overall.precision == 1.0
    assert overall.recall == 1.0
    assert overall.accuracy == 1.0
    assert overall.expected_calibration_error == pytest.approx(0.15)
    assert [
        (
            item.bin_index,
            item.low,
            item.high,
            item.n,
            item.mean_predicted,
            item.observed_rate,
        )
        for item in overall.calibration
    ] == pytest.approx(
        [
            (1, 0.1, 0.2, 1, 0.1, 0.0),
            (2, 0.2, 0.3, 1, 0.2, 0.0),
            (8, 0.8, 0.9, 1, 0.8, 1.0),
            (9, 0.9, 1.0, 1, 0.9, 1.0),
        ]
    )
    assert overall.meets_minimum_n is True


@pytest.mark.parametrize(
    ("probabilities", "expected_auc"),
    [
        ([0.9, 0.8, 0.2, 0.1], 0.0),
        ([0.5, 0.5, 0.5, 0.5], 0.5),
        ([0.1, 0.5, 0.5, 0.9], 0.875),
    ],
)
def test_auc_handles_reversed_and_tied_probabilities(
    probabilities: list[float], expected_auc: float
) -> None:
    # given reversed or fully tied scores for the same two-class outcomes
    report = evaluate_probabilities([0, 0, 1, 1], probabilities, ["asset-a"] * 4, minimum_group_n=2)

    # when / then the rank statistic follows the hand-derived value
    assert report.overall.auc == expected_auc


def test_threshold_includes_probability_of_one_half() -> None:
    # given both probabilities exactly on the reporting threshold
    overall = evaluate_probabilities([0, 1], [0.5, 0.5], ["asset-a"] * 2, minimum_group_n=2).overall

    # when / then both count as positive predictions
    assert overall.precision == 0.5
    assert overall.recall == 1.0
    assert overall.accuracy == 0.5


def test_extreme_probabilities_and_prevalence_stay_finite() -> None:
    # given perfect extremes, fully crossed extremes, and single-class prevalence
    perfect = evaluate_probabilities([0, 1], [0.0, 1.0], ["asset-a"] * 2, minimum_group_n=2).overall
    crossed = evaluate_probabilities([0, 1], [1.0, 0.0], ["asset-a"] * 2, minimum_group_n=2).overall
    all_positive = evaluate_probabilities(
        [1, 1], [0.5, 0.5], ["asset-a"] * 2, minimum_group_n=2
    ).overall

    # when / then clipping keeps every score finite and hand-checkable
    assert perfect.brier == 0.0
    assert perfect.log_loss == pytest.approx(0.0, abs=1e-12)
    assert perfect.prevalence_log_loss == pytest.approx(math.log(2))
    assert [(item.bin_index, item.n) for item in crossed.calibration] == [(0, 1), (9, 1)]
    assert crossed.brier == 1.0
    assert crossed.log_loss == pytest.approx(34.538776394910684, abs=1e-3)
    assert crossed.expected_calibration_error == 1.0
    assert all_positive.prevalence_log_loss == pytest.approx(0.0, abs=1e-12)
    assert all_positive.log_loss == pytest.approx(math.log(2))


def test_undefined_metrics_are_none_instead_of_invented_values() -> None:
    # given a single-class group and a group with no positive predictions
    single_class = evaluate_probabilities(
        [1, 1], [0.9, 0.9], ["asset-a"] * 2, minimum_group_n=2
    ).overall
    no_positive = evaluate_probabilities(
        [0, 0], [0.1, 0.2], ["asset-a"] * 2, minimum_group_n=2
    ).overall

    # when / then absent denominators stay undefined
    assert single_class.auc is None
    assert single_class.prevalence_brier == 0.0
    assert no_positive.precision is None
    assert no_positive.recall is None


def test_groups_are_reported_separately_and_deterministically() -> None:
    # given one perfectly ranked asset and one reversed asset
    report = evaluate_probabilities(
        [0, 0, 1, 1, 0, 0, 1, 1],
        [0.9, 0.8, 0.2, 0.1, 0.1, 0.2, 0.8, 0.9],
        ["asset-b"] * 4 + ["asset-a"] * 4,
        minimum_group_n=2,
    )

    # when / then groups are sorted and the pooled score hides neither failure
    assert [group.group for group in report.groups] == ["asset-a", "asset-b"]
    assert report.groups[0].auc == 1.0
    assert report.groups[1].auc == 0.0
    assert report.overall.auc == pytest.approx(0.5)
    document = report.document()
    assert document["minimumGroupN"] == 2
    assert json.loads(json.dumps(document, allow_nan=False)) == document


def test_group_below_the_minimum_n_is_flagged_not_hidden() -> None:
    # given a group smaller than the reporting floor decided by the caller
    report = evaluate_probabilities([0, 1], [0.25, 0.75], ["tiny", "tiny"])

    # when / then the metrics exist but the sample-size flag says they are thin
    assert report.groups[0].n == 2
    assert report.groups[0].meets_minimum_n is False
    groups_document = report.document()["groups"]
    assert isinstance(groups_document, list)
    first_group = groups_document[0]
    assert isinstance(first_group, dict)
    assert first_group["meetsMinimumN"] is False


@pytest.mark.parametrize(
    ("outcomes", "probabilities", "groups", "kwargs"),
    [
        ([0, 1], [0.5], ["a"] * 2, {}),
        ([], [], [], {}),
        ([True, 0], [0.5, 0.5], ["a"] * 2, {}),
        ([2, 0], [0.5, 0.5], ["a"] * 2, {}),
        ([0, 1], [True, 0.5], ["a"] * 2, {}),
        ([0, 1], [math.nan, 0.5], ["a"] * 2, {}),
        ([0, 1], [math.inf, 0.5], ["a"] * 2, {}),
        ([0, 1], [-math.inf, 0.5], ["a"] * 2, {}),
        ([0.0, 1], [0.5, 0.5], ["a"] * 2, {}),
        ([0, 1], [-0.1, 0.5], ["a"] * 2, {}),
        ([0, 1], [1.1, 0.5], ["a"] * 2, {}),
        ([0, 1], [0.5, 0.5], ["a", " "], {}),
        ([0, 1], [0.5, 0.5], ["a", 2], {}),
        ([0, 1], [0.5, 0.5], ["a"] * 2, {"bins": 0}),
        ([0, 1], [0.5, 0.5], ["a"] * 2, {"bins": True}),
        ([0, 1], [0.5, 0.5], ["a"] * 2, {"bins": 2.5}),
        ([0, 1], [0.5, 0.5], ["a"] * 2, {"minimum_group_n": 0}),
        ([0, 1], [0.5, 0.5], ["a"] * 2, {"minimum_group_n": True}),
    ],
)
def test_invalid_probability_inputs_are_refused(
    outcomes: list[Any],
    probabilities: list[Any],
    groups: list[Any],
    kwargs: dict[str, Any],
) -> None:
    # given a malformed outcome, probability, group label or reporting setting
    with pytest.raises(ValueError):
        evaluate_probabilities(outcomes, probabilities, groups, **kwargs)
