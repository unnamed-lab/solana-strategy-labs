"""Synthetic deterministic dataset boundaries, never live provider evidence."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from helpers import trending_bars
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.datasets import (
    DatasetWindow,
    describe_dataset,
    history_chunks,
    month_window,
)
from strategy_lab.ingest.models import Interval
from strategy_lab.ingest.provenance import record_candle_provenance
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe
from test_api import POOL, _body
from test_api import client as client
from test_api import seeded as seeded


def test_calendar_months_clamp_day_and_exclude_forming_bar() -> None:
    # given
    now = int(datetime(2026, 8, 31, 12, 30, tzinfo=UTC).timestamp())
    # when
    window = month_window(6, Timeframe.H1, now=now)
    # then
    assert (
        datetime.fromtimestamp(window.start, UTC).isoformat(),
        datetime.fromtimestamp(window.end, UTC).isoformat(),
    ) == ("2026-02-28T12:00:00+00:00", "2026-08-31T12:00:00+00:00")


def test_year_plan_is_contiguous_bounded_and_preserves_requested_end() -> None:
    # given
    window = DatasetWindow(start=0, end=365 * 86400)
    # when
    chunks = history_chunks(window)
    # then
    assert chunks == (
        Interval(0, 180 * 86400),
        Interval(180 * 86400, 360 * 86400),
        Interval(360 * 86400, 365 * 86400),
    )


@pytest.mark.parametrize("months", [1, 5, 13, True])
def test_unsupported_months_are_refused(months: int) -> None:
    # given / when / then
    with pytest.raises(ValueError, match="calendar months"):
        month_window(months, Timeframe.H1, now=1796976000)


def evidence(settings: Settings) -> DatasetWindow:
    bars = trending_bars()
    bars += [replace(bars[-1], ts=index * 900) for index in range(len(bars), 80)]
    window = DatasetWindow(start=bars[0].ts, end=bars[-1].ts + 900)
    connection = connect(settings.db_file)
    try:
        cache = CandleCache(connection)
        cache.upsert_candles(POOL, Timeframe.M15, bars)
        cache.record_fetch(POOL, Timeframe.M15, Interval(window.start, window.end), rows=len(bars))
        record_candle_provenance(
            connection, POOL, Timeframe.M15, bars, source="coingecko", observed_at=window.end + 15
        )
    finally:
        connection.close()
    return window


def test_unattested_candles_cannot_run_as_verified_data(client: TestClient) -> None:
    # given
    bars = trending_bars()
    # when
    response = client.post(
        "/api/runs",
        json=_body(
            dataset={
                "start": bars[0].ts,
                "end": bars[-1].ts + 900,
            }
        ),
    )
    # then
    assert response.json()["error"]["code"] == "unverified_history"


def test_preview_carries_matching_fingerprint_and_backend_indicators(
    client: TestClient,
    seeded: Settings,
) -> None:
    # given
    window = evidence(seeded)
    studies = json.dumps({"name": "ema", "params": {"period": 3}})
    # when
    response = client.get(
        f"/api/pools/{POOL}/dataset",
        params={
            "start": window.start,
            "end": window.end,
            "timeframe": "15m",
            "studies": studies,
        },
    )
    # then
    body = response.json()
    assert (
        body["dataset"]["provider"],
        body["dataset"]["coverage_complete"],
        body["indicators"][0]["values"][:3],
    ) == ("coingecko", True, [None, None, pytest.approx(29.9 / 3)])


def test_changed_fingerprint_refuses_before_writing_run(
    client: TestClient, seeded: Settings
) -> None:
    # given
    window = evidence(seeded)
    # when
    response = client.post(
        "/api/runs",
        json=_body(
            dataset={
                **window.model_dump(),
                "fingerprint": "0" * 64,
            }
        ),
    )
    # then
    assert response.json()["error"]["code"] == "dataset_changed"


def test_frozen_dataset_survives_shared_cache_mutation_and_reproduces(
    client: TestClient,
    seeded: Settings,
) -> None:
    # given
    window = evidence(seeded)
    response = client.post("/api/runs", json=_body(dataset=window.model_dump()))
    assert response.status_code == 200, response.text
    run_id = response.json()["run_id"]
    original = client.get(f"/api/runs/{run_id}/dataset").json()
    connection = connect(seeded.db_file)
    connection.execute("UPDATE candles SET c = c + 0.01 WHERE pool_id = ?", (POOL,))
    connection.close()
    # when
    frozen = client.get(f"/api/runs/{run_id}/dataset").json()
    replay = client.post(f"/api/runs/{run_id}/reproduce")
    # then
    assert frozen == original and replay.json()["match"] is True


def test_complete_fetch_log_cannot_hide_an_unflagged_interior_gap(
    client: TestClient, seeded: Settings
) -> None:
    # given a fetched period with both boundaries but a skipped interval
    window = evidence(seeded)
    connection = connect(seeded.db_file)
    try:
        connection.execute("DELETE FROM candle_provenance WHERE pool_id=? AND ts=?", (POOL, 9000))
        connection.execute("DELETE FROM candles WHERE pool_id=? AND ts=?", (POOL, 9000))
    finally:
        connection.close()
    # when
    response = client.post("/api/runs", json=_body(dataset=window.model_dump()))
    # then
    assert response.status_code == 422 and response.json()["error"]["code"] == "history_quality"


def test_partial_range_is_not_silently_shortened(client: TestClient, seeded: Settings) -> None:
    # given
    window = evidence(seeded)
    # when
    response = client.post(
        "/api/runs",
        json=_body(
            dataset={
                "start": window.start,
                "end": window.end + 900,
            }
        ),
    )
    # then
    assert response.json()["error"]["code"] == "partial_history"


def test_unfetched_trailing_history_names_the_stale_end_without_shortening(
    client: TestClient, seeded: Settings
) -> None:
    # #given verified synthetic test evidence ending before the requested end
    window = evidence(seeded)
    # #when
    response = client.get(
        f"/api/pools/{POOL}/dataset",
        params={"start": window.start, "end": window.end + 900, "timeframe": "15m"},
    )
    # #then
    dataset = response.json()["dataset"]
    assert (
        dataset["requested_end"],
        dataset["actual_end"],
        dataset["coverage_complete"],
        any("cache ends before the requested end" in warning for warning in dataset["warnings"]),
    ) == (window.end + 900, window.end, False, True)


def test_two_verified_candles_are_insufficient(client: TestClient, seeded: Settings) -> None:
    # given
    window = evidence(seeded)
    # when
    response = client.post(
        "/api/runs",
        json=_body(
            dataset={
                "start": window.start,
                "end": window.start + 1800,
            }
        ),
    )
    # then
    assert response.json()["error"]["code"] == "insufficient_history"


@pytest.mark.parametrize(
    "study",
    [
        "null",
        "[]",
        '{"name":"ema","params":{"period":14},"component":["bad"]}',
        json.dumps({"name": "bbands", "params": {"period": 14, "deviations": 10**400}}),
        '{"name":"ema","params":{"period":14},"component":"missing"}',
    ],
)
def test_malformed_studies_are_refused_not_server_errors(client: TestClient, study: str) -> None:
    # given
    bars = trending_bars()
    # when
    response = client.get(
        f"/api/pools/{POOL}/dataset",
        params={
            "start": bars[0].ts,
            "end": bars[-1].ts + 900,
            "timeframe": "15m",
            "studies": study,
        },
    )
    # then
    assert (response.status_code, response.json()["error"]["code"]) == (422, "invalid_indicator")


def test_source_evidence_mutation_changes_preview_identity(seeded: Settings) -> None:
    # given
    window = evidence(seeded)
    connection = connect(seeded.db_file)
    try:
        before, _ = describe_dataset(connection, POOL, Timeframe.M15, window, now=window.end + 15)
        connection.execute("UPDATE candle_provenance SET source = 'fixture'")
        # when
        after, _ = describe_dataset(connection, POOL, Timeframe.M15, window, now=window.end + 15)
    finally:
        connection.close()
    # then
    assert before["fingerprint"] != after["fingerprint"]


def test_unwarmed_entry_rules_are_not_a_zero_trade_research_result(
    client: TestClient, seeded: Settings
) -> None:
    # #given
    window = evidence(seeded)
    body = _body(dataset=window.model_dump())
    body["strategy"]["entry"] = {
        "all": [{"left": {"ind": "ema", "tf": "15m", "period": 200}, "op": ">", "right": 0}]
    }
    # #when
    response = client.post("/api/runs", json=body)
    # #then
    assert response.json()["error"]["code"] == "insufficient_warmup"


def test_new_run_persists_net_pnl_and_dex(client: TestClient, seeded: Settings) -> None:
    # #given
    window = evidence(seeded)
    # #when
    response = client.post("/api/runs", json=_body(dataset=window.model_dump()))
    run = client.get(f"/api/runs/{response.json()['run_id']}").json()
    # #then
    assert (
        run["result"]["net_pnl_usd"],
        "dex" in run["manifest"]["validation"]["datasets"][POOL],
    ) == (run["result"]["metrics"]["final_equity_usd"] - run["result"]["initial_equity_usd"], True)
