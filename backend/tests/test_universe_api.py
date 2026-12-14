"""Cache-only public discovery reads, with synthetic stored snapshots."""

from __future__ import annotations

from fastapi.testclient import TestClient

from strategy_lab.config import Settings
from strategy_lab.ingest.universe_store import UniverseStore
from strategy_lab.store import connect
from test_universe_discovery import ADDRESS, NOW, parsed, synthetic_pool


def test_public_catalogue_reads_timestamped_snapshot_without_provider_call(
    api_client: TestClient,
    settings: Settings,
) -> None:
    # given
    connection = connect(settings.db_file)
    store = UniverseStore(connection)
    store.initialise()
    store.save_page("top", parsed([synthetic_pool()]), page=1, observed_at=NOW)
    connection.close()
    # when
    response = api_client.get("/api/universe/discovery?dataset=top")
    # then
    assert response.status_code == 200
    assert response.json()["pools"][0]["pool_id"] == ADDRESS
    assert response.json()["cache_only"] is True
    connection = connect(settings.db_file)
    assert connection.execute("SELECT COUNT(*) FROM api_ledger").fetchone()[0] == 0
    connection.close()


def test_missing_import_is_explicitly_unavailable(api_client: TestClient) -> None:
    # given / when
    response = api_client.get("/api/universe/discovery?dataset=trending")
    # then
    assert response.status_code == 200
    assert (response.json()["available"], response.json()["summary"]) == (False, None)


def test_detail_resolves_exact_address_and_never_falls_back(
    api_client: TestClient,
    settings: Settings,
) -> None:
    # given
    connection = connect(settings.db_file)
    store = UniverseStore(connection)
    store.initialise()
    store.save_page("top", parsed([synthetic_pool()]), page=1, observed_at=NOW)
    connection.close()
    # when / then
    assert api_client.get(f"/api/universe/pools/{ADDRESS}").json()["pool"]["address"] == ADDRESS
    assert (
        api_client.get(
            "/api/universe/pools/EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        ).status_code
        == 404
    )


def test_invalid_identity_is_refused_before_database_lookup(api_client: TestClient) -> None:
    # given / when / then
    assert api_client.get("/api/universe/pools/not-a-solana-address").status_code == 422


def test_unknown_discovery_mode_is_refused(api_client: TestClient) -> None:
    # given / when / then
    assert api_client.get("/api/universe/discovery?dataset=arbitrary-url").status_code == 422
