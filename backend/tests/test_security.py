"""Rate limits, response headers, and the refusals that keep the demo standing.

The limiter is tested on its own clock, so the window arithmetic is pinned without
sleeping, and through the app, so the wiring is pinned too. The limits are per
client address and per path, which is the honest granularity of a process-local
window: a second worker would double them, and the runbook says one service.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from strategy_lab.api.security import (
    LIMITS,
    SECURITY_HEADERS,
    RateLimiter,
    _rule,
    client_key,
    hsts_header,
)


class Clock:
    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# The window ---------------------------------------------------------------


def test_a_limit_allows_exactly_that_many_requests() -> None:
    # given
    clock = Clock()
    limiter = RateLimiter(clock=clock)

    # when
    results = [limiter.hit("k", limit=3, window_seconds=60) for _ in range(3)]
    blocked = limiter.hit("k", limit=3, window_seconds=60)

    # then
    assert [allowed for allowed, _ in results] == [True, True, True]
    assert blocked[0] is False
    assert blocked[1] > 0


def test_the_window_slides_rather_than_draining_at_once() -> None:
    # given
    clock = Clock()
    limiter = RateLimiter(clock=clock)
    limiter.hit("k", limit=2, window_seconds=60)
    clock.advance(30)
    limiter.hit("k", limit=2, window_seconds=60)

    # when
    blocked = limiter.hit("k", limit=2, window_seconds=60)
    clock.advance(31)
    after_one_expires = limiter.hit("k", limit=2, window_seconds=60)

    # then
    assert blocked[0] is False
    assert after_one_expires[0] is True


def test_two_keys_do_not_share_a_budget() -> None:
    # given
    clock = Clock()
    limiter = RateLimiter(clock=clock)
    limiter.hit("a", limit=1, window_seconds=60)

    # when
    other = limiter.hit("b", limit=1, window_seconds=60)

    # then
    assert other[0] is True


def test_the_retry_after_is_the_time_until_the_oldest_hit_expires() -> None:
    # given
    clock = Clock()
    limiter = RateLimiter(clock=clock)
    limiter.hit("k", limit=1, window_seconds=60)
    clock.advance(20)

    # when
    allowed, retry_after = limiter.hit("k", limit=1, window_seconds=60)

    # then
    assert allowed is False
    assert 39 <= retry_after <= 41


# The table ----------------------------------------------------------------


def test_the_expensive_routes_are_the_tightest() -> None:
    # given
    run_limit = _rule("POST", "/api/runs")
    read_limit = _rule("GET", "/api/runs")

    # when
    paper_limit = _rule("POST", "/api/paper/sessions")
    verify_limit = _rule("GET", "/api/anchor/verify/abc")

    # then
    assert run_limit[1] == 6
    assert paper_limit[1] == 6
    assert verify_limit[1] == 10
    assert read_limit[1] > run_limit[1]
    assert run_limit[0] == "POST /api/runs"


def test_a_write_with_no_specific_rule_still_has_one() -> None:
    # given
    # when
    template, limit, window = _rule("POST", "/api/something/new")

    # then
    assert template == "WRITE"
    assert (limit, window) == (30, 60)


def test_every_pattern_can_be_parsed() -> None:
    # given
    # when
    names = [pattern for pattern, _, _ in LIMITS]

    # then
    assert "DEFAULT" in names
    assert all(" " in name for name in names if name not in {"WRITE", "DEFAULT"})


# The middleware -----------------------------------------------------------


def test_a_rate_limited_request_gets_the_error_envelope_with_retry_after(
    api_client: TestClient, seeded: None
) -> None:
    # given
    body = {
        "strategy": {
            "name": "limited",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 90.0},
            "exit": {"left": {"price": "close"}, "op": ">", "right": 1000.0},
            "stops": {"maxHoldBars": 100},
            "sizing": {"type": "fixedUsd", "usd": 1010.0},
        },
        "pool_ids": ["no-such-pool"],
    }

    # when
    responses = [api_client.post("/api/runs", json=body) for _ in range(8)]

    # then
    limited = [response for response in responses if response.status_code == 429]
    assert limited, "the seventh and eighth attempt must be refused"
    assert limited[0].json()["error"]["code"] == "rate_limited"
    assert int(limited[0].headers["retry-after"]) > 0


def test_reading_is_not_limited_by_the_write_budget(api_client: TestClient) -> None:
    # given
    # when
    responses = [api_client.get("/api/health") for _ in range(12)]

    # then
    assert all(response.status_code == 200 for response in responses)


def test_every_response_carries_the_security_headers(api_client: TestClient) -> None:
    # given
    # when
    response = api_client.get("/api/health")

    # then
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value
    assert response.headers["cache-control"] == "no-store"


def test_hsts_is_absent_over_plain_http(api_client: TestClient) -> None:
    # given
    # when
    response = api_client.get("/api/health")

    # then
    assert "strict-transport-security" not in response.headers


def test_hsts_is_one_year_when_the_origin_is_https() -> None:
    # given
    # when
    header = hsts_header(secure=True)

    # then
    assert header["Strict-Transport-Security"].startswith("max-age=31536000")


def test_a_failure_body_carries_no_path_or_traceback(api_client: TestClient) -> None:
    # given
    # when
    response = api_client.get("/api/runs/run_missing")

    # then
    body = response.text
    assert "Traceback" not in body
    assert "backend" not in body
    assert "sqlite" not in body.lower()


def test_the_client_key_ignores_a_forwarded_header_unless_told(
    api_client: TestClient,
) -> None:
    # given
    from starlette.requests import Request

    scope = {
        "type": "http",
        "headers": [(b"x-forwarded-for", b"203.0.113.9")],
        "client": ("127.0.0.1", 5000),
    }

    # when
    request = Request(scope)
    direct = client_key(request, trust_proxy=False)
    forwarded = client_key(request, trust_proxy=True)

    # then
    assert direct == "127.0.0.1"
    assert forwarded == "203.0.113.9"


@pytest.fixture
def seeded() -> None:
    """The rate-limit tests do not need data; the route refuses the pool anyway."""
    return None


def test_a_rotating_id_does_not_get_a_fresh_bucket() -> None:
    """The counter keys on the template, so ids cannot buy extra recomputes."""
    # given
    first = _rule("GET", "/api/runs/run_aaaaaaaaaaaaaaaa/reproduce")
    second = _rule("GET", "/api/runs/run_bbbbbbbbbbbbbbbb/reproduce")

    # when
    third = _rule("POST", "/api/paper/sessions/paper_cccccccccccccccc/verify")

    # then
    assert first == second
    assert first[0] == "GET /api/runs/{id}/reproduce"
    assert third[1] == 10


def test_an_oversized_body_is_refused_before_it_is_parsed(api_client: TestClient) -> None:
    # given
    huge = {"strategy": "x" * (300 * 1024)}

    # when
    response = api_client.post("/api/runs", json=huge)

    # then
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_a_run_cannot_name_more_than_ten_pools(api_client: TestClient) -> None:
    # given
    body = {
        "strategy": {
            "name": "too many pools",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 90.0},
            "exit": {"left": {"price": "close"}, "op": ">", "right": 1000.0},
            "stops": {"maxHoldBars": 100},
            "sizing": {"type": "fixedUsd", "usd": 1010.0},
        },
        "pool_ids": [f"pool-{index}" for index in range(11)],
    }

    # when
    response = api_client.post("/api/runs", json=body)

    # then
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_an_infinite_threshold_is_refused() -> None:
    # given
    from strategy_lab.engine.costs import CostModel

    # when
    with pytest.raises(ValueError, match="finite"):
        CostModel(fee_bps=float("inf"))

    # then
    assert CostModel().fee_bps == 30.0


def test_an_infinite_risk_limit_is_refused() -> None:
    # given
    from strategy_lab.risk.config import RiskConfig

    # when
    with pytest.raises(ValueError, match="finite"):
        RiskConfig(daily_loss_limit_pct=float("nan"))

    # then
    assert RiskConfig().daily_loss_limit_pct == 1.5


def test_a_costs_document_with_an_infinite_fee_is_a_422(api_client: TestClient) -> None:
    # given
    # A client that sends raw text can put the non-standard `Infinity` literal on
    # the wire, and Python's json parser accepts it. That is the request to refuse.
    raw = (
        '{"strategy": {"name": "inf", "baseTimeframe": "15m",'
        ' "entry": {"left": {"price": "close"}, "op": ">", "right": 90.0},'
        ' "exit": {"left": {"price": "close"}, "op": ">", "right": 1000.0},'
        ' "stops": {"maxHoldBars": 100}, "sizing": {"type": "fixedUsd", "usd": 1010.0}},'
        ' "pool_ids": ["pool-1"], "costs": {"fee_bps": Infinity}}'
    )

    # when
    response = api_client.post(
        "/api/runs", content=raw, headers={"content-type": "application/json"}
    )

    # then
    assert response.status_code == 422
    assert response.json()["error"]["field_errors"][0]["path"] == "costs"


def test_a_deeply_nested_rule_tree_is_refused(api_client: TestClient) -> None:
    # given
    condition: dict[str, object] = {"left": {"price": "close"}, "op": ">", "right": 90.0}
    for _ in range(12):
        condition = {"all": [condition]}
    body = {
        "strategy": {
            "name": "deep",
            "baseTimeframe": "15m",
            "entry": condition,
            "exit": {"left": {"price": "close"}, "op": ">", "right": 1000.0},
            "stops": {"maxHoldBars": 100},
            "sizing": {"type": "fixedUsd", "usd": 1010.0},
        },
        "pool_ids": ["pool-1"],
    }

    # when
    response = api_client.post("/api/runs", json=body)

    # then
    assert response.status_code == 422
    # the model refuses at `strategy`, and the message names the path inside it
    assert any("entry" in error["message"] for error in response.json()["error"]["field_errors"])


def test_a_read_only_connection_does_not_create_the_database(tmp_path: Any) -> None:
    # given
    from strategy_lab.store import connect

    missing = tmp_path / "absent.sqlite"

    # when
    with pytest.raises(FileNotFoundError):
        connect(missing, read_only=True)

    # then
    assert not missing.exists()


def test_a_read_only_connection_refuses_a_write(api_client: TestClient, settings: Any) -> None:
    # given
    import sqlite3

    from strategy_lab.store import connect

    # create the database the way the service does at boot, then reopen it read-only
    connect(settings.db_file).close()
    connection = connect(settings.db_file, read_only=True)

    # when
    with pytest.raises(sqlite3.OperationalError):
        connection.execute("CREATE TABLE nope (id INTEGER)")

    # then
    connection.close()
