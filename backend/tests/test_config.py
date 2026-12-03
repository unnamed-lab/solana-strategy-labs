from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr

from strategy_lab.config import MissingApiKey, Settings, find_repo_root


def test_missing_key_raises_a_message_with_a_next_step() -> None:
    # given
    settings = Settings(coingecko_api_key=None)

    # when / then
    assert not settings.has_api_key
    with pytest.raises(MissingApiKey) as caught:
        settings.require_api_key()
    assert ".env" in str(caught.value)


def test_blank_key_counts_as_missing() -> None:
    # given
    settings = Settings(coingecko_api_key=SecretStr("   "))

    # when / then
    assert not settings.has_api_key


def test_key_is_masked_in_repr() -> None:
    # given
    settings = Settings(coingecko_api_key=SecretStr("placeholder-super-secret"))

    # when
    rendered = repr(settings)

    # then
    assert "placeholder-super-secret" not in rendered


def test_key_is_returned_only_when_asked_for() -> None:
    # given
    settings = Settings(coingecko_api_key=SecretStr("placeholder-super-secret"))

    # when
    key = settings.require_api_key()

    # then
    assert key == "placeholder-super-secret"


def test_relative_paths_resolve_against_the_repository_root() -> None:
    # given
    settings = Settings(db_path=Path("data/x.sqlite"), cache_dir=Path(".cache"))

    # when
    root = find_repo_root()

    # then
    assert settings.db_file == root / "data" / "x.sqlite"
    assert settings.cache_path == root / ".cache"


def test_network_is_restricted_to_the_two_supported_values() -> None:
    # given / when / then
    with pytest.raises(ValueError):
        Settings(solana_network="testnet")


def test_defaults_are_conservative() -> None:
    # given
    settings = Settings()

    # when / then
    assert settings.coingecko_budget_soft < settings.coingecko_budget_hard
    assert settings.coingecko_max_rpm <= 500
    assert settings.solana_network == "devnet"
