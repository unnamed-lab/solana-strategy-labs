"""Guest history requests, real cache and ledger with a synthetic provider."""

from __future__ import annotations

import sqlite3
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.ingest.models import Interval, PoolMeta, Timeframe
from test_client import ohlcv_body

POOL = "58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2"
PATH = "/api/research/history"
END = 1728000000
BODY = {"pool_id": POOL, "timeframe": "15m", "start": END - 100 * 900, "end": END}


def session(client: TestClient) -> dict[str, str]:
    token = client.get("/api/strategies/session").json()["csrf_token"]
    return {"origin": "http://localhost:3000", "x-strategy-csrf": token}


@pytest.fixture(autouse=True)
def offline_host(settings: Settings) -> None:
    settings.coingecko_base_url = ""


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch, cache: CandleCache) -> list[int]:
    cache.upsert_pool(PoolMeta(pool_id=POOL, network="solana", address=POOL))
    before: list[int] = []

    async def synthetic(
        self: httpx.AsyncClient, request: httpx.Request, **kwargs: Any
    ) -> httpx.Response:
        assert request.url.path.endswith(f"/{POOL}/ohlcv/minute")
        assert request.url.params["aggregate"] == "15"
        end = int(request.url.params["before_timestamp"])
        before.append(end)
        return httpx.Response(200, json=ohlcv_body(list(range(end - 1000 * 900, end, 900))))

    monkeypatch.setattr(httpx.AsyncClient, "send", synthetic)
    return before


def test_web_load_is_explicit_and_only_fetches_uncovered_ranges(
    api_client: TestClient, calls: list[int]
) -> None:
    # given / when
    headers = session(api_client)
    assert not calls
    first = api_client.post(PATH, json=BODY, headers=headers)
    second = api_client.post(PATH, json=BODY, headers=headers)
    extra = api_client.post(PATH, json={**BODY, "end": END + 900}, headers=headers)
    # then
    assert first.status_code == second.status_code == extra.status_code == 200
    assert first.json()["dataset"] == second.json()["dataset"]
    assert extra.json()["dataset"]["provider"] == "coingecko"
    assert extra.json()["dataset"]["candle_count"] == 101
    assert calls == [END, END + 900]


def test_web_load_requires_origin_and_session(api_client: TestClient, calls: list[int]) -> None:
    # given / when / then
    assert api_client.post(PATH, json=BODY).status_code == 403
    assert not calls


@pytest.mark.parametrize(
    "patch",
    [
        {"timeframe": "5m"},
        {"pool_id": "0x123"},
        {"end": END + 1},
        {"end": 4102444800},
        {"start": END - 367 * 86400},
    ],
)
def test_web_load_rejects_invalid_history_before_spending(
    api_client: TestClient, calls: list[int], patch: dict[str, object]
) -> None:
    # given / when / then
    response = api_client.post(PATH, json={**BODY, **patch}, headers=session(api_client))
    assert response.status_code == 422 and not calls


def test_coverage_and_provenance_commit_together(
    cache: CandleCache,
    ledger: ApiLedger,
    settings: Settings,
    connection: sqlite3.Connection,
    calls: list[int],
) -> None:
    import asyncio

    # given a failed evidence write after candle insertion
    connection.execute(
        "CREATE TRIGGER stop_test BEFORE INSERT ON candle_provenance "
        "BEGIN SELECT RAISE(ABORT, 'test'); END"
    )

    async def fetch() -> None:
        async with CoinGeckoClient(settings, cache, ledger) as client:
            await client.fetch_pool_ohlcv(POOL, Timeframe.M15, start=END - 900, end=END)

    # when
    with pytest.raises(sqlite3.IntegrityError):
        asyncio.run(fetch())
    # then
    assert not cache.read_candles(POOL, Timeframe.M15)
    assert (
        cache.missing(POOL, Timeframe.M15, Interval(END - 900, END)) and ledger.total_calls() == 1
    )


def test_budget_refusal_spends_nothing(
    api_client: TestClient, settings: Settings, calls: list[int]
) -> None:
    # given / when / then
    settings.coingecko_budget_soft = 0
    answer = api_client.post(PATH, json=BODY, headers=session(api_client))
    assert answer.status_code == 429 and not calls


def test_invalid_response_does_not_poison_verified_cache(
    api_client: TestClient, cache: CandleCache, monkeypatch: pytest.MonkeyPatch, calls: list[int]
) -> None:
    # given an invalid price range
    async def invalid(*args: Any, **kwargs: Any) -> httpx.Response:
        return httpx.Response(
            200, json={"data": {"attributes": {"ohlcv_list": [[END - 900, 2, 1, 1, 2, 10]]}}}
        )

    headers = session(api_client)
    # when
    with monkeypatch.context() as temporary:
        temporary.setattr(httpx.AsyncClient, "send", invalid)
        answer = api_client.post(PATH, json=BODY, headers=headers)
    # then
    assert answer.status_code == 502 and not cache.read_candles(POOL, Timeframe.M15)
    assert (
        api_client.post(PATH, json=BODY, headers=headers).json()["dataset"]["candle_count"] == 100
    )


def test_underfunded_window_is_refused_before_purchasing_any_pages(
    api_client: TestClient, settings: Settings, calls: list[int]
) -> None:
    # given a dense 1001 candle window and one request left
    settings.web_history_hourly_limit = 1
    # when
    answer = api_client.post(
        PATH, json={**BODY, "start": END - 1001 * 900}, headers=session(api_client)
    )
    # then
    assert answer.status_code == 429 and calls == []


def test_outage_is_not_recorded_as_empty_history(
    api_client: TestClient, cache: CandleCache, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    async def outage(*args: Any, **kwargs: Any) -> httpx.Response:
        return httpx.Response(403, json={"detail": "private upstream message"})

    monkeypatch.setattr(httpx.AsyncClient, "send", outage)
    # when
    answer = api_client.post(PATH, json=BODY, headers=session(api_client))
    # then
    assert answer.status_code == 502 and "private upstream" not in answer.text
    assert cache.missing(POOL, Timeframe.M15, Interval(END - 900, END))


@pytest.mark.parametrize("issue", ["duplicate", "out_of_order"])
def test_malformed_order_is_reported_before_normalisation(
    api_client: TestClient,
    cache: CandleCache,
    monkeypatch: pytest.MonkeyPatch,
    calls: list[int],
    issue: str,
) -> None:
    # given a provider page covering the requested range
    stamps = list(range(END - 100 * 900, END, 900))
    if issue == "duplicate":
        stamps[2] = stamps[1]
    else:
        stamps[2], stamps[3] = stamps[3], stamps[2]

    async def malformed(*args: Any, **kwargs: Any) -> httpx.Response:
        rows = [[ts, 1, 1, 1, 1, 100] for ts in stamps]
        return httpx.Response(200, json={"data": {"attributes": {"ohlcv_list": rows}}})

    monkeypatch.setattr(httpx.AsyncClient, "send", malformed)
    # when
    response = api_client.post(PATH, json=BODY, headers=session(api_client))
    # then
    assert response.status_code == 502 and response.json()["error"]["code"] == issue
    assert not cache.read_candles(POOL, Timeframe.M15)
