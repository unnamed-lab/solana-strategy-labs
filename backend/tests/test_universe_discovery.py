"""Synthetic provider documents. No external request is made by this suite."""

from __future__ import annotations

import sqlite3

import pytest

from strategy_lab.ingest.universe_models import DiscoveryPage, parse_discovery_page
from strategy_lab.ingest.universe_store import UniverseStore

ADDRESS = "So11111111111111111111111111111111111111112"
OTHER = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
NOW = 1_800_000_000


def synthetic_pool(address: str = ADDRESS) -> dict[str, object]:
    return {
        "id": f"solana_{address}",
        "type": "pool",
        "attributes": {
            "address": address,
            "name": "Synthetic / USD",
            "pool_created_at": "2025-01-01T00:00:00Z",
            "base_token_price_usd": "2.5",
            "price_change_percentage": {"h24": "-1.25"},
            "volume_usd": {"h24": "100"},
            "reserve_in_usd": "500",
            "transactions": {"h24": {"buys": 2, "sells": 3}},
        },
        "relationships": {
            "base_token": {"data": {"id": f"solana_{ADDRESS}", "type": "token"}},
            "quote_token": {"data": {"id": f"solana_{OTHER}", "type": "token"}},
            "dex": {"data": {"id": "synthetic-dex", "type": "dex"}},
        },
    }


def parsed(items: list[object], *, observed_at: int = NOW) -> DiscoveryPage:
    return parse_discovery_page({"data": items, "included": []}, observed_at=observed_at)


def test_normalises_network_identity_without_using_the_symbol() -> None:
    # given / when
    page = parsed([synthetic_pool()])
    # then
    assert page.pools[0].model_dump(mode="json") == {
        "id": f"solana:{ADDRESS}",
        "pool_id": ADDRESS,
        "network": "solana",
        "address": ADDRESS,
        "name": "Synthetic / USD",
        "dex_id": "synthetic-dex",
        "dex_name": None,
        "base_token": {"address": ADDRESS, "symbol": None, "name": None, "image_url": None},
        "quote_token": {"address": OTHER, "symbol": None, "name": None, "image_url": None},
        "created_at": 1_735_689_600,
        "price_usd": 2.5,
        "change_h24_pct": -1.25,
        "volume_h24_usd": 100.0,
        "liquidity_usd": 500.0,
        "buys_h24": 2,
        "sells_h24": 3,
        "observed_at": NOW,
        "issues": [],
    }


@pytest.mark.parametrize("value", [None, "", "NaN", "Infinity", "-1", True, {}])
def test_missing_or_malformed_liquidity_is_unavailable_not_zero(value: object) -> None:
    # given
    item = synthetic_pool()
    attributes = item["attributes"]
    assert isinstance(attributes, dict)
    attributes["reserve_in_usd"] = value
    # when / then
    assert parsed([item]).pools[0].liquidity_usd is None


def test_explicit_zero_volume_is_preserved() -> None:
    # given
    item = synthetic_pool()
    attributes = item["attributes"]
    assert isinstance(attributes, dict)
    attributes["volume_usd"] = {"h24": "0"}
    # when / then
    assert parsed([item]).pools[0].volume_h24_usd == 0


def test_deduplicates_pool_addresses_and_reports_invalid_rows() -> None:
    # given / when
    page = parsed([synthetic_pool(), synthetic_pool(), {"id": "wrong"}])
    # then
    assert (len(page.pools), page.skipped) == (1, 1)


def test_mismatched_network_id_is_not_promoted_to_solana() -> None:
    # given
    item = synthetic_pool()
    item["id"] = f"eth_{ADDRESS}"
    # when / then
    assert parsed([item]).skipped == 1


def test_missing_data_array_is_a_contract_error() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="data array"):
        parse_discovery_page({}, observed_at=NOW)


def test_successfully_empty_list_is_not_an_unavailable_request() -> None:
    # given / when / then
    assert parsed([]).pools == ()


def test_store_current_snapshot_does_not_lower_research_maxima(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = UniverseStore(connection)
    store.initialise()
    store.save_page("top", parsed([synthetic_pool()]), page=1, observed_at=NOW)
    item = synthetic_pool()
    attributes = item["attributes"]
    assert isinstance(attributes, dict)
    attributes["reserve_in_usd"] = "10"
    # when
    store.save_page("top", parsed([item], observed_at=NOW + 1), page=1, observed_at=NOW + 1)
    result = store.catalogue("top", now=NOW + 1)
    historical = connection.execute(
        "SELECT meta_json FROM pools WHERE pool_id=?", (ADDRESS,)
    ).fetchone()
    # then
    assert result["pools"][0]["liquidity_usd"] == 10
    assert '"reserve_usd":500.0' in historical["meta_json"]


def test_summary_does_not_sum_missing_fields_as_zero(connection: sqlite3.Connection) -> None:
    # given
    store = UniverseStore(connection)
    store.initialise()
    item = synthetic_pool()
    attributes = item["attributes"]
    assert isinstance(attributes, dict)
    attributes.pop("volume_usd")
    attributes.pop("reserve_in_usd")
    store.save_page("top", parsed([item]), page=1, observed_at=NOW)
    # when / then
    assert store.catalogue("top", now=NOW)["summary"] == {
        "pools": 1,
        "active": 1,
        "inactive": 0,
        "unknown": 0,
        "volume_h24_usd": None,
        "volume_observations": 0,
        "liquidity_usd": None,
        "liquidity_observations": 0,
        "median_age_days": (NOW - 1_735_689_600) / 86400,
        "age_observations": 1,
    }


def test_old_snapshots_are_marked_stale_without_changing_activity_evidence(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = UniverseStore(connection)
    store.initialise()
    store.save_page("top", parsed([synthetic_pool()]), page=1, observed_at=NOW)
    # when
    result = store.catalogue("top", now=NOW + 301)
    # then
    assert (result["stale"], result["observed_at"], result["pools"][0]["status"]) == (
        True,
        NOW,
        "active",
    )


def test_unknown_history_never_becomes_dead(connection: sqlite3.Connection) -> None:
    # given
    store = UniverseStore(connection)
    store.initialise()
    item = synthetic_pool()
    attributes = item["attributes"]
    assert isinstance(attributes, dict)
    attributes.pop("transactions")
    attributes.pop("volume_usd")
    store.save_page("top", parsed([item]), page=1, observed_at=NOW)
    # when / then
    assert store.catalogue("top", now=NOW)["pools"][0]["status"] == "unknown"


def test_empty_uninitialised_cache_has_no_market_totals(connection: sqlite3.Connection) -> None:
    # given / when
    result = UniverseStore(connection).catalogue("top", now=NOW)
    # then
    assert (result["available"], result["observed_at"], result["summary"]) == (False, None, None)


@pytest.mark.parametrize(
    "url", ["https://[invalid", "javascript:alert(1)", "https://user:pass@example.test/icon"]
)
def test_invalid_optional_image_does_not_discard_valid_pool(url: str) -> None:
    # given
    payload = {
        "data": [synthetic_pool()],
        "included": [
            {
                "id": f"solana_{ADDRESS}",
                "type": "token",
                "attributes": {"address": ADDRESS, "image_url": url},
            }
        ],
    }
    # when / then
    assert parse_discovery_page(payload, observed_at=NOW).pools[0].base_token.image_url is None


def test_contradictory_token_metadata_cannot_relabel_base_mint() -> None:
    # given
    payload = {
        "data": [synthetic_pool()],
        "included": [
            {
                "id": f"solana_{ADDRESS}",
                "type": "token",
                "attributes": {"address": OTHER, "symbol": "WRONG"},
            }
        ],
    }
    # when / then
    assert parse_discovery_page(payload, observed_at=NOW).pools[0].base_token.address == ADDRESS
    assert parse_discovery_page(payload, observed_at=NOW).pools[0].base_token.symbol is None


def test_empty_page_retains_actual_provider_observation_time() -> None:
    # given / when / then
    assert parsed([]).observed_at == NOW


def test_latest_quote_is_shared_by_list_detail_and_totals(connection: sqlite3.Connection) -> None:
    # given: later detail data for a member of a stale ranking
    store = UniverseStore(connection)
    store.initialise()
    page = parsed([synthetic_pool()])
    store.save_page("top", page, page=1, observed_at=NOW)
    store.save_pool(page.pools[0].model_copy(update={"observed_at": NOW + 15, "liquidity_usd": 5}))
    # when
    result = store.catalogue("top", now=NOW + 30)
    # then
    assert (result["summary"]["liquidity_usd"], result["pools"][0]["observed_at"]) == (5, NOW + 15)


def test_search_import_and_overlapping_feeds_are_searchable_once(
    connection: sqlite3.Connection,
) -> None:
    # given
    store = UniverseStore(connection)
    store.initialise()
    for key in ("trending", "search:synthetic"):
        store.save_page(key, parsed([synthetic_pool()]), page=1, observed_at=NOW)
    # when
    result = store.catalogue("catalogue", now=NOW)
    # then
    assert [pool["address"] for pool in result["pools"]] == [ADDRESS]


@pytest.mark.parametrize(
    "created,expected", [(NOW - 86400, "inactive"), (NOW - 1, "unknown"), (None, "unknown")]
)
def test_inactivity_requires_a_complete_day_of_evidence(created: int | None, expected: str) -> None:
    # given
    pool = (
        parsed([synthetic_pool()])
        .pools[0]
        .model_copy(
            update={
                "volume_h24_usd": 0,
                "buys_h24": 0,
                "sells_h24": 0,
                "created_at": created,
            }
        )
    )
    # when / then
    assert UniverseStore.public_pool(pool, now=NOW)["status"] == expected
