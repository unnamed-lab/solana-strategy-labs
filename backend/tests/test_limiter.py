from __future__ import annotations

import pytest

from strategy_lab.ingest.limiter import RetryPolicy, TokenBucket, parse_retry_after


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


async def test_first_call_waits_nothing_and_later_calls_are_spaced() -> None:
    # given
    clock = FakeClock()
    bucket = TokenBucket(60, clock=clock, sleep=clock.sleep)

    # when
    first = await bucket.acquire()
    second = await bucket.acquire()
    third = await bucket.acquire()

    # then
    assert first == 0.0
    assert second == pytest.approx(1.0)
    assert third == pytest.approx(1.0)
    assert clock.now == pytest.approx(2.0)


async def test_bucket_refills_after_idle_time() -> None:
    # given
    clock = FakeClock()
    bucket = TokenBucket(60, clock=clock, sleep=clock.sleep)
    await bucket.acquire()

    # when
    clock.now += 5.0
    wait = await bucket.acquire()

    # then
    assert wait == 0.0


def test_invalid_rate_is_rejected() -> None:
    # given / when / then
    with pytest.raises(ValueError):
        TokenBucket(0)


def test_retry_is_limited_to_rate_limits_and_server_errors() -> None:
    # given
    policy = RetryPolicy()

    # when / then
    assert policy.is_retryable(429)
    assert policy.is_retryable(500)
    assert policy.is_retryable(503)
    assert not policy.is_retryable(400)
    assert not policy.is_retryable(404)


def test_backoff_grows_and_is_capped() -> None:
    # given
    policy = RetryPolicy(base_delay=1.0, max_delay=8.0, jitter=lambda low, high: high)

    # when
    delays = [policy.delay_for(attempt) for attempt in range(1, 6)]

    # then
    assert delays == [1.0, 2.0, 4.0, 8.0, 8.0]


def test_retry_after_header_wins_over_backoff() -> None:
    # given
    policy = RetryPolicy(base_delay=1.0, max_delay=30.0, jitter=lambda low, high: high)

    # when
    delay = policy.delay_for(1, retry_after=7.5)

    # then
    assert delay == 7.5


def test_retry_after_is_capped_by_max_delay() -> None:
    # given
    policy = RetryPolicy(base_delay=1.0, max_delay=10.0)

    # when
    delay = policy.delay_for(1, retry_after=600.0)

    # then
    assert delay == 10.0


@pytest.mark.parametrize(
    ("header", "expected"),
    [("5", 5.0), (" 12 ", 12.0), ("-1", None), ("soon", None), (None, None)],
)
def test_retry_after_parsing(header: str | None, expected: float | None) -> None:
    # given / when
    parsed = parse_retry_after(header)

    # then
    assert parsed == expected
