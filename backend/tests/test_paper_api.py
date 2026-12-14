"""The paper session routes and the worker that keeps them current.

Two claims are tested here and nowhere else: a session can be created from the
cache and read back with a real account in it, and a restart cannot duplicate a
bar or change the replay hash. Everything else about the fold is pinned in
`test_paper_tick.py` and `test_kill_switch.py`.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from contextlib import closing
from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from helpers import bar as helper_bar
from helpers import signed_in_client, simple_strategy, trending_bars
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.models import Candle, PoolMeta, Timeframe
from strategy_lab.ingest.universes import Universe, UniverseCriteria
from strategy_lab.paper import PaperStore
from strategy_lab.paper.fold import replay_hash
from strategy_lab.paper.service import pause_session, verify_session
from strategy_lab.paper.sync import sync_session
from strategy_lab.store import connect
from strategy_lab.worker import tick_all

STEP = 900
POOL = "paper-pool-address"
UNIVERSE_ID = "paper-universe"
BASE = 19_600 * 86_400
NOW = BASE + 20 * STEP + 15


@pytest.fixture(autouse=True)
def paper_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    # Only the paper clock uses this synthetic date. SIWS has its own expiry clock.
    monkeypatch.setattr("strategy_lab.api.paper._now", lambda: NOW)


def recent_bars() -> list[Candle]:
    return [helper_bar(row.ts + BASE, row.o, row.h, row.l, row.c, row.v) for row in trending_bars()]


def seed(settings: Settings, *, pool: str = POOL, bars: list[Candle] | None = None) -> None:
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        cache = CandleCache(connection)
        cache.upsert_pool(
            PoolMeta(
                pool_id=pool,
                network="solana",
                address=pool,
                dex="raydium",
                base_token="synthetic-base",
                quote_token="synthetic-quote",
                created_at=BASE,
                name="Synthetic / USD",
                base_symbol="SYN",
                quote_symbol="USD",
                reserve_usd=120_000.0,
                volume_h24_usd=48_000.0,
            )
        )
        cache.upsert_candles(pool, Timeframe.M15, bars if bars is not None else recent_bars())
        cache.save_universe(
            Universe(
                id=UNIVERSE_ID,
                criteria=UniverseCriteria(),
                pool_ids=(pool,),
                universe_hash="a" * 64,
                created_at=BASE,
            )
        )
    finally:
        connection.close()


def body(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "strategy": json.loads(simple_strategy().canonical()),
        "direction": "long",
        "leverage": 1.0,
        "margin_mode": "cross",
        "universe_id": UNIVERSE_ID,
        "initial_equity_usd": 10_000.0,
    }
    payload.update(overrides)
    return payload


def create(client: TestClient, **overrides: Any) -> str:
    """Sign in first: a session belongs to a wallet."""
    signed_in_client(client)
    response = client.post("/api/paper/sessions", json=body(**overrides))
    assert response.status_code == 200, response.text
    session_id = response.json()["session_id"]
    assert isinstance(session_id, str)
    return session_id


class StubClient:
    """A client that fetches nothing and reports no calls.

    The bars it would have fetched are put into the cache by the test, so the
    sync path is exercised without a network and the test still proves that the
    worker copies what the cache holds into the session's snapshot.
    """

    async def fetch_pool_ohlcv(self, *args: object, **kwargs: object) -> object:
        return SimpleNamespace(api_calls=0)


@pytest.fixture
def seeded(settings: Settings) -> Iterator[Settings]:
    seed(settings)
    yield settings


def test_create_returns_a_running_session(api_client: TestClient, seeded: Settings) -> None:
    # given
    signed_in_client(api_client)

    # when
    response = api_client.post("/api/paper/sessions", json=body())

    # then
    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_the_document_describes_the_account_and_the_feed(
    api_client: TestClient, seeded: Settings
) -> None:
    # given
    session_id = create(api_client)

    # when
    document = api_client.get("/api/paper/sessions/current").json()

    # then
    assert document["id"] == session_id
    assert document["feed"]["status"] == "fresh"
    assert document["feed"]["last_bar_ts"] == BASE + 19 * STEP
    assert document["pools"] == [POOL]
    assert document["initial_equity_usd"] == 10_000.0
    assert document["funding"]["model"] == "none"
    assert "financing_accrued_usd" in document


def test_the_document_reports_an_open_position_when_one_is_held(
    api_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given: bar seven would sell the inventory, but is one second short of settlement
    seed(settings, bars=recent_bars()[:7])
    monkeypatch.setattr("strategy_lab.api.paper._now", lambda: BASE + 7 * STEP + 14)
    created = create(api_client)

    # when
    document = api_client.get("/api/paper/sessions/current").json()

    # then
    assert document["id"] == created
    assert document["feed"]["last_bar_ts"] == BASE + 5 * STEP
    assert document["positions"][0]["entry_ts"] == BASE + 2 * STEP
    assert _bar_count(settings, created) == 6


def test_no_session_starts_from_a_forming_candle(
    api_client: TestClient, settings: Settings
) -> None:
    # given
    seed(settings, bars=[helper_bar(BASE + 20 * STEP, 10.0, 10.0, 10.0, 10.0)])
    signed_in_client(api_client)

    # when
    response = api_client.post("/api/paper/sessions", json=body())

    # then
    assert response.status_code == 422
    with closing(connect(settings.db_file)) as db:
        assert PaperStore(db).recent() == []


def test_a_pool_with_no_cached_bars_is_refused(api_client: TestClient, settings: Settings) -> None:
    # given
    # nothing seeded, but a signed-in wallet
    signed_in_client(api_client)

    # when
    response = api_client.post("/api/paper/sessions", json=body())

    # then
    assert response.status_code in {404, 422}
    assert response.json()["error"]["code"] in {"no_data", "not_found"}


def test_both_a_universe_and_a_pool_list_is_refused(
    api_client: TestClient, seeded: Settings
) -> None:
    # given
    signed_in_client(api_client)
    payload = body(pool_ids=[POOL])

    # when
    response = api_client.post("/api/paper/sessions", json=payload)

    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_pause_and_resume_move_the_status(api_client: TestClient, seeded: Settings) -> None:
    # given
    session_id = create(api_client)

    # when
    paused = api_client.post(f"/api/paper/sessions/{session_id}/pause").json()
    resumed = api_client.post(f"/api/paper/sessions/{session_id}/resume").json()

    # then
    assert paused["status"] == "paused"
    assert resumed["status"] == "running"


def test_pause_is_refused_on_a_killed_session(api_client: TestClient, seeded: Settings) -> None:
    # given
    session_id = create(api_client)
    api_client.post(f"/api/paper/sessions/{session_id}/kill")

    # when
    response = api_client.post(f"/api/paper/sessions/{session_id}/pause")

    # then
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "wrong_state"


def test_kill_is_terminal_and_logged(api_client: TestClient, seeded: Settings) -> None:
    # given
    session_id = create(api_client)

    # when
    killed = api_client.post(f"/api/paper/sessions/{session_id}/kill").json()
    events = api_client.get("/api/paper/sessions/current/events").json()["events"]

    # then
    assert killed["status"] == "killed"
    assert any(event["message"] == "session killed" for event in events)


def test_the_event_log_shows_the_entries_and_exits(
    api_client: TestClient, seeded: Settings
) -> None:
    # given
    create(api_client)

    # when
    events = api_client.get("/api/paper/sessions/current/events").json()["events"]

    # then
    kinds = {event["kind"] for event in events}
    assert "system" in kinds
    assert kinds & {"entry", "exit"}


def test_verify_matches_on_an_untouched_session(api_client: TestClient, seeded: Settings) -> None:
    # given
    session_id = create(api_client)

    # when
    report = api_client.post(f"/api/paper/sessions/{session_id}/verify").json()

    # then
    assert report["verified"] is True
    assert report["first_difference"] is None
    assert report["bars"] > 0


def test_verify_reports_a_changed_stored_trade(
    api_client: TestClient, settings: Settings, seeded: Settings
) -> None:
    # given
    session_id = create(api_client)
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        row = connection.execute(
            "SELECT payload_json FROM paper_trades WHERE session_id = ? ORDER BY seq LIMIT 1",
            (session_id,),
        ).fetchone()
        assert row is not None
        payload = json.loads(str(row["payload_json"]))
        payload["pnl_usd"] = float(payload["pnl_usd"]) + 1.0
        connection.execute(
            "UPDATE paper_trades SET payload_json = ? WHERE session_id = ? AND seq = 0",
            (json.dumps(payload), session_id),
        )
    finally:
        connection.close()

    # when
    report = api_client.post(f"/api/paper/sessions/{session_id}/verify").json()

    # then
    assert report["verified"] is False
    assert report["first_difference"] is not None


def test_a_restart_does_not_duplicate_a_bar(
    api_client: TestClient, settings: Settings, seeded: Settings
) -> None:
    # given
    session_id = create(api_client)
    bars_before = _bar_count(settings, session_id)
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        store = PaperStore(connection)
        session = store.get(session_id)
        assert session is not None
        first = verify_session(store, session, now=NOW)
    finally:
        connection.close()

    # when
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        store = PaperStore(connection)
        session = store.get(session_id)
        assert session is not None
        second = verify_session(store, session, now=NOW)
    finally:
        connection.close()

    # then
    assert first.verified is True
    assert second.verified is True
    assert _bar_count(settings, session_id) == bars_before


def test_the_worker_ingests_bars_that_closed_after_the_start(
    api_client: TestClient, settings: Settings, seeded: Settings
) -> None:
    # given
    session_id = create(api_client)
    before = _bar_count(settings, session_id)
    extra = [helper_bar(BASE + 20 * STEP, 9.5, 9.5, 9.5, 9.5)]
    seed(settings, bars=recent_bars() + extra)
    # the extra bar is settled once the bar after it has closed
    settled_at = BASE + 20 * STEP + 2 * STEP

    # when
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        store = PaperStore(connection)
        cache = CandleCache(connection)
        batch = _run_worker(store=store, cache=cache, now=settled_at, session_id=session_id)
    finally:
        connection.close()

    # then
    assert batch["new_bars"] == 1
    assert _bar_count(settings, session_id) == before + 1


def _run_worker(
    *, store: PaperStore, cache: CandleCache, now: int, session_id: str
) -> dict[str, Any]:
    import asyncio

    batch = asyncio.run(
        tick_all(
            store=store,
            cache=cache,
            client=cast(CoinGeckoClient, StubClient()),
            now=now,
            limit=10,
        )
    )
    entry = next(tick for tick in batch.ticks if tick.session_id == session_id)
    return {"new_bars": entry.synced.new_bars, "error": entry.error}


def _bar_count(settings: Settings, session_id: str) -> int:
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        return PaperStore(connection).bar_count(session_id)
    finally:
        connection.close()


def test_worker_preserves_the_closed_trade_after_pause_restart_and_cache_correction(
    api_client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given: the seventh bar would fill an exit. The cache already has the next bar.
    now = BASE + 7 * STEP - 16
    monkeypatch.setattr("strategy_lab.api.paper._now", lambda: now)
    seed(settings, bars=recent_bars()[:8])
    sid = create(api_client)
    path = f"/api/paper/sessions/{sid}"
    with closing(connect(settings.db_file)) as db:
        store = PaperStore(db)
        cache = CandleCache(db)
        before = store.read_equity(sid)
        for offset, close in ((0, 11.0), (30, 9.9)):
            db.execute(
                "UPDATE candles SET c = ? WHERE pool_id = ? AND tf = '15m' AND ts = ?",
                (close, POOL, BASE + 6 * STEP),
            )
            assert _run_worker(store=store, cache=cache, now=now + offset, session_id=sid) == {
                "new_bars": 0,
                "error": None,
            }
            assert store.read_trades(sid) == []
            assert store.read_equity(sid) == before
        now += 31
        assert _run_worker(store=store, cache=cache, now=now, session_id=sid) == {
            "new_bars": 1,
            "error": None,
        }
        (trade,) = store.read_trades(sid)
        assert store.read_bars(sid)[POOL][-1] == recent_bars()[6]
        assert trade["exit_ts"] == BASE + 6 * STEP
        marks = store.read_equity(sid)
        # Simulate an operator replacing the shared cache, not the frozen session.
        db.execute(
            "UPDATE candles SET o = 10 WHERE pool_id = ? AND tf = '15m' AND ts = ?",
            (POOL, trade["exit_ts"]),
        )

    # when: the worker restarts with no in-memory state and the session is paused
    assert api_client.post(f"{path}/pause").json()["status"] == "paused"
    now += STEP
    with closing(connect(settings.db_file)) as db:
        store = PaperStore(db)
        cache = CandleCache(db)
        assert asyncio.run(tick_all(store=store, cache=cache, client=None, now=now)).ticks == ()
        assert store.read_equity(sid) == marks
        assert api_client.post(f"{path}/resume").json()["status"] == "running"
        for count in (1, 0):
            assert _run_worker(store=store, cache=cache, now=now, session_id=sid) == {
                "new_bars": count,
                "error": None,
            }

        # then: one more mark, the original fills and one recorded discrepancy
        assert store.read_trades(sid) == [trade]
        assert store.read_equity(sid) == [*marks, {**marks[-1], "ts": BASE + 7 * STEP}]
        # The two-interval age threshold is crossed during settlement grace.
        # Check only warnings about the correction, not earlier stale-feed notices.
        (notice,) = [
            event
            for event in store.read_events(sid)
            if event["kind"] == "feed" and event["ts"] == now
        ]
        assert notice["ts"] == now
        assert json.loads(notice["detail"])["candle_ts"] == trade["exit_ts"]
    assert api_client.post(f"{path}/verify").json()["verified"]


async def test_pause_during_fetch_keeps_the_verified_snapshot(
    api_client: TestClient, settings: Settings, seeded: Settings
) -> None:
    # given
    sid = create(api_client)
    seed(settings, bars=[helper_bar(BASE + 20 * STEP, 10.0, 10.0, 10.0, 10.0)])
    with closing(connect(settings.db_file)) as db:
        store = PaperStore(db)
        running = store.get(sid)
        assert running is not None and verify_session(store, running, now=NOW).verified

        class PausingFeed(StubClient):
            async def fetch_pool_ohlcv(self, *args: object, **kwargs: object) -> object:
                assert running is not None
                pause_session(store, running, now=NOW + STEP)
                return SimpleNamespace(api_calls=0)

        # when
        batch = await tick_all(
            store=store,
            cache=CandleCache(db),
            client=cast(CoinGeckoClient, PausingFeed()),
            now=NOW + STEP,
        )

        # then
        assert batch.new_bars == 0 and not batch.ticks[0].synced.failed
        assert store.bar_count(sid) == 20
        badge = store.get_replay(sid)
        assert badge is not None and badge["verified"]


def test_the_replay_hash_covers_trades_equity_and_risk() -> None:
    # given
    trades = [{"pool_id": "a", "pnl_usd": 1.0}]
    equity = [{"ts": 1, "equity_usd": 2.0}]

    # when
    first = replay_hash(trades, equity, [])
    second = replay_hash(trades, equity, [{"rule": "dailyLoss"}])

    # then
    assert first != second


def test_a_three_pool_session_survives_a_restart(
    api_client: TestClient, settings: Settings
) -> None:
    """The acceptance test from AGENTS 8.9, at the size the demo runs."""
    # given
    pools = ["pool-one", "pool-two", "pool-three"]
    for index, pool in enumerate(pools):
        seed(settings, pool=pool, bars=recent_bars())
        del index
    signed_in_client(api_client)
    response = api_client.post(
        "/api/paper/sessions",
        json=body(pool_ids=pools, universe_id=None),
    )
    assert response.status_code == 200, response.text
    session_id = response.json()["session_id"]
    bars_before = _bar_count(settings, session_id)

    # when
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        store = PaperStore(connection)
        cache = CandleCache(connection)
        first = _run_worker(store=store, cache=cache, now=NOW, session_id=session_id)
    finally:
        connection.close()
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        store = PaperStore(connection)
        session = store.get(session_id)
        assert session is not None
        report = verify_session(store, session, now=NOW)
    finally:
        connection.close()

    # then
    assert first["error"] is None
    assert _bar_count(settings, session_id) == bars_before
    assert report.verified is True
    assert report.first_difference is None
    assert report.bars > 0


def test_a_forming_bar_is_never_ingested(
    api_client: TestClient, settings: Settings, seeded: Settings
) -> None:
    """The bar that has not closed yet must never reach the fold."""
    # given
    session_id = create(api_client)
    before = _bar_count(settings, session_id)
    forming_ts = BASE + 20 * STEP
    seed(settings, bars=[*recent_bars(), helper_bar(forming_ts, 9.5, 9.5, 9.5, 9.5)])

    # when
    connection = connect(settings.db_file, check_same_thread=False)
    try:
        store = PaperStore(connection)
        cache = CandleCache(connection)
        session = store.get(session_id)
        assert session is not None
        summary = asyncio.run(
            sync_session(
                store,
                session,
                client=cast(CoinGeckoClient, StubClient()),
                cache=cache,
                # sixty seconds into the bar, so it cannot have closed
                now=forming_ts + 60,
            )
        )
    finally:
        connection.close()

    # then
    assert summary.new_bars == 0
    assert _bar_count(settings, session_id) == before


def test_a_gap_stays_a_gap(api_client: TestClient, settings: Settings) -> None:
    """A pool that stopped trading for an hour is a hole, not a filled bar."""
    # given
    gapped = [bar for index, bar in enumerate(recent_bars()) if index not in {8, 9, 10, 11}]
    seed(settings, bars=gapped)
    signed_in_client(api_client)
    response = api_client.post(
        "/api/paper/sessions",
        json=body(pool_ids=[POOL], universe_id=None),
    )
    assert response.status_code == 200, response.text
    session_id = response.json()["session_id"]

    # when
    report = api_client.post(f"/api/paper/sessions/{session_id}/verify").json()

    # then
    assert _bar_count(settings, session_id) == len(gapped)
    assert report["verified"] is True


def test_starting_a_session_needs_a_wallet(api_client: TestClient, seeded: Settings) -> None:
    # given
    # when
    response = api_client.post("/api/paper/sessions", json=body())

    # then
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "signed_out"


def test_another_wallet_cannot_kill_a_session(api_client: TestClient, seeded: Settings) -> None:
    """The kill switch is terminal, so it cannot be public."""
    # given
    session_id = create(api_client)
    api_client.delete("/api/auth/session")
    signed_in_client(api_client)

    # when
    response = api_client.post(f"/api/paper/sessions/{session_id}/kill")

    # then
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_your_session"


def test_a_wallet_cannot_start_two_live_sessions(api_client: TestClient, seeded: Settings) -> None:
    # given
    signed_in_client(api_client)
    first = api_client.post("/api/paper/sessions", json=body()).json()["session_id"]

    # when
    response = api_client.post("/api/paper/sessions", json=body())

    # then
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "session_exists"
    assert first in response.json()["error"]["message"]
