"""Isolated research API with the existing synthetic Universe transport document."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.ingest.models import PoolMeta
from test_universe_discovery import ADDRESS, OTHER, synthetic_pool
from test_web_history import BODY, POOL, session

DISCOVERY = "/api/research/discovery"
SECOND = "B" * 43
MISMATCH = "C" * 43


@pytest.fixture
def requests(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    settings.coingecko_base_url = ""
    settings.coingecko_max_attempts = 1
    queries: list[str] = []

    async def transport(
        self: httpx.AsyncClient, request: httpx.Request, **kwargs: Any
    ) -> httpx.Response:
        assert request.url.path.endswith("/onchain/search/pools")
        assert request.url.params["network"] == "solana"
        q = request.url.params["query"]
        queries.append(q)
        if q == "refused":
            return httpx.Response(403, text="private")
        if q == "retry" and queries.count(q) == 1:
            return httpx.Response(503, text="private")
        pools = [] if q == "empty" else [synthetic_pool(POOL), synthetic_pool(SECOND)]
        return httpx.Response(200, json={"data": pools})

    monkeypatch.setattr(httpx.AsyncClient, "send", transport)
    return queries


@pytest.mark.parametrize(
    "query,expected",
    [
        (ADDRESS, [POOL, SECOND]),
        (OTHER, [POOL, SECOND]),
        (POOL, [POOL]),
        (MISMATCH, []),
        ("Synthetic", [POOL, SECOND]),
        ("USD", [POOL, SECOND]),
        ("empty", []),
    ],
)
def test_explicit_search_returns_exact_candidates_without_import(
    api_client: TestClient, requests: list[str], cache: CandleCache, query: str, expected: list[str]
) -> None:
    # given
    headers = session(api_client)
    assert api_client.get("/api/research/pools", params={"q": query}).json()["total"] == 0
    assert not requests
    # when
    first = api_client.post(DISCOVERY, json={"q": query}, headers=headers)
    second = api_client.post(DISCOVERY, json={"q": query}, headers=headers)
    # then
    assert first.status_code == second.status_code == 200
    assert [row["address"] for row in first.json()["pools"]] == expected
    assert requests == [query] and second.json()["cache_hit"] and not cache.pool_ids()
    for row in first.json()["pools"]:
        assert (row["base_token"]["address"], row["quote_token"]["address"]) == (ADDRESS, OTHER)


def test_discovery_auth_and_hourly_budget_precede_provider(
    api_client: TestClient, requests: list[str], settings: Settings, ledger: ApiLedger
) -> None:
    # given
    body = {"q": "Synthetic"}
    assert api_client.post(DISCOVERY, json=body).status_code == 403
    headers = session(api_client)
    settings.web_history_hourly_limit = 1
    # when
    assert api_client.post(DISCOVERY, json=body, headers=headers).status_code == 200
    assert api_client.post(DISCOVERY, json=body, headers=headers).json()["cache_hit"]
    denied = api_client.post(DISCOVERY, json={"q": "other"}, headers=headers)
    # then
    assert denied.status_code == 429 and ledger.budget_calls() == 1 and requests == ["Synthetic"]


def test_discovery_errors_distinguish_access_from_retry_and_offline(
    api_client: TestClient, requests: list[str], settings: Settings
) -> None:
    # given
    headers = session(api_client)
    # when
    results = [
        api_client.post(DISCOVERY, json={"q": q}, headers=headers)
        for q in ("refused", "retry", "retry")
    ]
    settings.coingecko_api_key = None
    offline = api_client.post(DISCOVERY, json={"q": "new"}, headers=headers)
    # then
    assert [r.status_code for r in results] == [403, 502, 200]
    assert offline.json()["error"]["code"] == "discovery_offline"
    assert all("private" not in r.text for r in results)


def test_cached_address_is_case_sensitive_and_explains_exclusion(
    api_client: TestClient, cache: CandleCache
) -> None:
    # given identical names, different mints
    for address, mint in [(POOL, ADDRESS), (SECOND, MISMATCH)]:
        cache.upsert_pool(
            PoolMeta(
                pool_id=address,
                address=address,
                network="solana",
                name="Synthetic / USD",
                base_token="solana_" + mint,
                quote_token=OTHER,
                volume_h24_usd=1,
            )
        )

    # when
    def query(q: str, **params: Any) -> dict[str, Any]:
        return dict(
            api_client.get(
                "/api/research/pools", params={"q": q, "verified_only": False, **params}
            ).json()
        )

    # then
    assert query("Synthetic")["total"] == 2
    assert query(ADDRESS)["pools"][0]["address"] == POOL
    assert query(ADDRESS.lower())["total"] == 0
    assert query(POOL.lower())["total"] == 0
    hidden = query(ADDRESS, min_volume_h24_usd_seen=1000)
    assert hidden["total"] == 0 and hidden["excluded"] == {"volume": 1}


def test_history_checks_selected_mint_before_fetching_candles(
    api_client: TestClient, cache: CandleCache, requests: list[str]
) -> None:
    # given
    cache.upsert_pool(PoolMeta(pool_id=POOL, address=POOL, network="solana", base_token=ADDRESS))
    # when
    response = api_client.post(
        "/api/research/history",
        json={**BODY, "base_mint": MISMATCH, "quote_mint": OTHER},
        headers=session(api_client),
    )
    # then
    assert response.status_code == 409 and not requests


def test_address_typo_does_not_fall_back_to_name_search(
    api_client: TestClient, requests: list[str]
) -> None:
    # given / when / then
    answer = api_client.post(DISCOVERY, json={"q": POOL.lower()}, headers=session(api_client))
    assert answer.status_code == 422 and not requests


def test_incomplete_mint_binding_is_refused(api_client: TestClient, requests: list[str]) -> None:
    # given / when / then
    answer = api_client.post(
        "/api/research/history", json={**BODY, "base_mint": ADDRESS}, headers=session(api_client)
    )
    assert answer.status_code == 422 and not requests


def test_cold_selection_rejects_contradictory_candle_pair(
    api_client: TestClient, cache: CandleCache, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given a detail response for the expected pool followed by a conflicting quote
    settings.coingecko_base_url = ""

    async def transport(
        self: httpx.AsyncClient, request: httpx.Request, **kwargs: Any
    ) -> httpx.Response:
        if request.url.path.endswith("/" + POOL):
            return httpx.Response(200, json={"data": synthetic_pool(POOL)})
        assert request.url.path.endswith(f"/{POOL}/ohlcv/minute")
        return httpx.Response(
            200,
            json={
                "meta": {"quote": {"address": MISMATCH}},
                "data": {"attributes": {"ohlcv_list": []}},
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "send", transport)
    # when
    body = {**BODY, "base_mint": ADDRESS, "quote_mint": OTHER}
    result = api_client.post("/api/research/history", json=body, headers=session(api_client))
    # then
    assert result.status_code == 502 and cache.pool_ids() == [POOL]
