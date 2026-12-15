"""Private forward paper API: auth, CSRF, ownership, idempotency and quota."""

from __future__ import annotations

import json
from contextlib import closing
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from forward_fixture import END, MARKET, NOW, POOL, STEP, document
from forward_fixture import seed as seed_cache
from helpers import signed_in_client, trending_bars
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Timeframe
from strategy_lab.ingest.provenance import record_candle_provenance
from strategy_lab.store import connect
from strategy_lab.strategy.saved import SavedStrategy, SavedStrategyStore

ORIGIN = "http://localhost:3000"


@pytest.fixture(autouse=True)
def forward_clock(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> dict[str, int]:
    clock = {"now": NOW}
    monkeypatch.setattr("strategy_lab.api.paper._now", lambda: clock["now"])
    monkeypatch.setattr(settings, "paper_market_json", json.dumps(MARKET))
    return clock


def seeded_saved(settings: Settings, client: TestClient) -> SavedStrategy:
    address = signed_in_client(client)
    with closing(connect(settings.db_file, check_same_thread=False)) as db:
        seed_cache(db)
        return SavedStrategyStore(db).create(f"wallet:{address}", document(), now=END)


def csrf_headers(client: TestClient) -> dict[str, str]:
    response = client.get("/api/strategies/session")
    assert response.status_code == 200, response.text
    return {"Origin": ORIGIN, "X-Strategy-CSRF": str(response.json()["csrf_token"])}


def start_body(saved: SavedStrategy) -> dict[str, Any]:
    return {
        "saved_id": saved.id,
        "revision": saved.revision,
        "pool_id": POOL,
        "initial_equity_usd": 1234.5,
    }


def test_start_retry_detail_and_advance(
    api_client: TestClient, settings: Settings, forward_clock: dict[str, int]
) -> None:
    # given a signed-in owner with a saved revision and a verified market
    saved = seeded_saved(settings, api_client)
    headers = {**csrf_headers(api_client), "Idempotency-Key": "start-1"}
    # when the same start is retried with the same key
    first = api_client.post("/api/paper/forward-sessions", json=start_body(saved), headers=headers)
    retry = api_client.post("/api/paper/forward-sessions", json=start_body(saved), headers=headers)
    # then one session exists and both receipts agree
    assert first.status_code == 200, first.text
    assert retry.json() == first.json()
    sid = str(first.json()["session_id"])
    listed = api_client.get("/api/paper/forward-sessions").json()["sessions"]
    assert [row["id"] for row in listed] == [sid]
    detail = api_client.get(f"/api/paper/forward-sessions/{sid}").json()
    assert detail["simulation_only"] is True
    assert detail["account"]["cash_usd"] == 1234.5
    assert detail["saved_revision"] == saved.revision
    # when settled post-start bars arrive in the cache and advance runs
    source = trending_bars()
    bars = [replace(source[i % len(source)], ts=END + STEP * (i + 1)) for i in range(20)]
    with closing(connect(settings.db_file, check_same_thread=False)) as db:
        CandleCache(db).upsert_candles(POOL, Timeframe.M15, bars)
        record_candle_provenance(
            db, POOL, Timeframe.M15, bars, source="coingecko", observed_at=END + 22 * STEP
        )
    forward_clock["now"] = END + 22 * STEP + 15
    advanced = api_client.post(
        f"/api/paper/forward-sessions/{sid}/advance", headers=csrf_headers(api_client)
    )
    # then the cursor moved and one closed trade is readable
    assert advanced.status_code == 200, advanced.text
    assert advanced.json()["last_processed_ts"] == END + 20 * STEP
    trades = api_client.get(f"/api/paper/forward-sessions/{sid}/trades").json()["trades"]
    assert len(trades) == 1 and trades[0]["entry_ts"] == END + 3 * STEP


def test_start_requires_sign_in_csrf_and_quota(
    api_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given a saved strategy for a signed-in owner
    saved = seeded_saved(settings, api_client)
    key = {"Idempotency-Key": "start-1"}
    # when no CSRF token is supplied
    refused = api_client.post("/api/paper/forward-sessions", json=start_body(saved), headers=key)
    assert refused.status_code == 403
    # when the daily start allowance is exhausted
    monkeypatch.setattr(settings, "paper_daily_starts", 0)
    limited = api_client.post(
        "/api/paper/forward-sessions",
        json=start_body(saved),
        headers={**csrf_headers(api_client), **key},
    )
    assert limited.status_code == 429


def test_start_without_sign_in_is_refused(api_client: TestClient, settings: Settings) -> None:
    # given cache evidence but no wallet session
    with closing(connect(settings.db_file, check_same_thread=False)) as db:
        saved = seed_cache(db)
    # when / then
    response = api_client.post(
        "/api/paper/forward-sessions",
        json=start_body(saved),
        headers={"Origin": ORIGIN, "X-Strategy-CSRF": "x", "Idempotency-Key": "start-1"},
    )
    assert response.status_code in {401, 403}


def test_other_wallet_cannot_read_or_control(api_client: TestClient, settings: Settings) -> None:
    # given one owner's session
    saved = seeded_saved(settings, api_client)
    headers = {**csrf_headers(api_client), "Idempotency-Key": "start-1"}
    started = api_client.post(
        "/api/paper/forward-sessions", json=start_body(saved), headers=headers
    )
    sid = str(started.json()["session_id"])
    # when another wallet signs in on the same client
    signed_in_client(api_client)
    # then reads and controls are unavailable, not merely forbidden with detail
    assert api_client.get(f"/api/paper/forward-sessions/{sid}").status_code == 404
    assert api_client.get("/api/paper/forward-sessions").json()["sessions"] == []
    controlled = api_client.post(
        f"/api/paper/forward-sessions/{sid}/controls",
        json={"action": "pause", "revision": 1},
        headers={**csrf_headers(api_client), "Idempotency-Key": "pause-1"},
    )
    assert controlled.status_code == 404


def test_control_is_versioned(api_client: TestClient, settings: Settings) -> None:
    # given a running session
    saved = seeded_saved(settings, api_client)
    headers = {**csrf_headers(api_client), "Idempotency-Key": "start-1"}
    sid = str(
        api_client.post(
            "/api/paper/forward-sessions", json=start_body(saved), headers=headers
        ).json()["session_id"]
    )
    # when pausing with the current revision, then repeating with a stale one
    paused = api_client.post(
        f"/api/paper/forward-sessions/{sid}/controls",
        json={"action": "pause", "revision": 1},
        headers={**csrf_headers(api_client), "Idempotency-Key": "pause-1"},
    )
    stale = api_client.post(
        f"/api/paper/forward-sessions/{sid}/controls",
        json={"action": "pause", "revision": 1},
        headers={**csrf_headers(api_client), "Idempotency-Key": "pause-2"},
    )
    # then the first transition wins and the stale revision conflicts
    assert paused.json() == {"session_id": sid, "status": "paused", "revision": 2}
    assert stale.status_code == 409
