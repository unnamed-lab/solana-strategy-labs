from __future__ import annotations

from pathlib import Path

import pytest

from helpers import make_manifest
from strategy_lab.engine.costs import CostModel, SlippageModel
from strategy_lab.engine.manifest import (
    Manifest,
    ManifestError,
    cost_model_document,
    cost_model_from_document,
    git_state,
    hash_document,
    risk_config_document,
    risk_config_from_document,
)
from strategy_lab.risk.config import DEFAULT_LADDER, AmbiguousBarPolicy, RiskConfig


def test_a_cost_model_round_trips_through_its_document() -> None:
    # given
    costs = CostModel(
        fee_bps=25.0,
        slippage_model=SlippageModel.CPMM_LIQUIDITY,
        liquidity_usd=250_000.0,
        dead_pool_haircut=0.1,
    )

    # when
    restored = cost_model_from_document(cost_model_document(costs))

    # then
    assert restored == costs


def test_a_risk_config_round_trips_including_the_drawdown_ladder() -> None:
    # given
    risk = RiskConfig(max_positions=2, ambiguous_bar_policy=AmbiguousBarPolicy.TARGET_FIRST)

    # when
    restored = risk_config_from_document(risk_config_document(risk))

    # then
    assert restored == risk
    assert restored.drawdown_ladder == DEFAULT_LADDER
    assert restored.ambiguous_bar_policy is AmbiguousBarPolicy.TARGET_FIRST


def test_an_unknown_slippage_model_is_reported_rather_than_guessed() -> None:
    # given
    document = cost_model_document(CostModel())
    document["slippage_model"] = "something-else"

    # when / then
    with pytest.raises(ManifestError, match="cost model"):
        cost_model_from_document(document)


def test_the_manifest_hash_ignores_timings_and_call_counts() -> None:
    # given: the same inputs run twice, once slower and with a retry
    first = make_manifest(started_at=1_700_000_000, finished_at=1_700_000_002, api_calls=3)
    second = make_manifest(started_at=1_700_000_500, finished_at=1_700_000_590, api_calls=11)

    # when / then
    assert first.manifest_hash() == second.manifest_hash()
    assert "api_calls" not in first.identity()
    assert "finished_at" not in first.identity()


def test_the_manifest_hash_changes_with_the_result() -> None:
    # given
    first = make_manifest(result_hash="d" * 64)
    second = make_manifest(result_hash="f" * 64)

    # when / then
    assert first.manifest_hash() != second.manifest_hash()


def test_the_manifest_hash_changes_with_the_candle_bytes() -> None:
    # given
    first = make_manifest(candle_hashes={"pool-1:15m": "c" * 64})
    second = make_manifest(candle_hashes={"pool-1:15m": "9" * 64})

    # when / then
    assert first.manifest_hash() != second.manifest_hash()


def test_a_manifest_reads_back_from_its_stored_json() -> None:
    # given
    manifest = make_manifest()

    # when
    restored = Manifest.from_json(manifest.stored_json())

    # then
    assert restored == manifest
    assert restored.manifest_hash() == manifest.manifest_hash()


def test_an_unreadable_manifest_raises_rather_than_returning_a_partial_object() -> None:
    # given / when / then
    with pytest.raises(ManifestError, match="unreadable"):
        Manifest.from_json("{ not json")


def test_a_working_tree_without_git_is_recorded_as_dirty(tmp_path: Path) -> None:
    # given: a directory that is not a repository
    # when
    commit, dirty = git_state(tmp_path)

    # then: the run cannot claim a commit, and says so
    assert commit is None
    assert dirty is True


def test_an_unreadable_working_tree_status_cannot_claim_a_clean_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #given a readable HEAD but a failed or timed-out status command
    monkeypatch.setattr(
        "strategy_lab.engine.manifest._git_output",
        lambda _directory, *args: "a" * 40 if args == ("rev-parse", "HEAD") else None,
    )
    # #when / #then
    assert git_state() == (None, True)


def test_the_document_hash_is_stable_across_key_order() -> None:
    # given
    first = {"b": 2, "a": [1, 2]}
    second = {"a": [1, 2], "b": 2}

    # when / then
    assert hash_document(first) == hash_document(second)
