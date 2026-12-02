"""Pacing, concurrency and retry policy for the CoinGecko client.

The limiter reserves a slot under a lock and sleeps outside it, so concurrent
callers queue fairly instead of serialising on a held lock.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


class TokenBucket:
    """Evenly spaced call slots at a fixed rate, with no burst above the rate."""

    def __init__(
        self,
        rate_per_minute: int,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if rate_per_minute <= 0:
            raise ValueError("rate_per_minute must be positive")
        self._interval = 60.0 / rate_per_minute
        self._clock = clock
        self._sleep = sleep
        self._next_slot = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> float:
        """Wait for a slot. Returns how long it waited, in seconds."""
        async with self._lock:
            now = self._clock()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self._interval
        wait = slot - now
        if wait > 0:
            await self._sleep(wait)
        return max(0.0, wait)


class RetryPolicy:
    """Exponential backoff with jitter, honouring Retry-After.

    Only 429 and 5xx are retried. Any other 4xx is a caller error and is raised
    immediately, because retrying it just burns quota.
    """

    def __init__(
        self,
        *,
        max_attempts: int = 5,
        base_delay: float = 0.5,
        max_delay: float = 30.0,
        jitter: Callable[[float, float], float] = random.uniform,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self.max_attempts = max_attempts
        self._base = base_delay
        self._max = max_delay
        self._jitter = jitter
        self._sleep = sleep

    def is_retryable(self, status: int) -> bool:
        return status == 429 or 500 <= status < 600

    def delay_for(self, attempt: int, *, retry_after: float | None = None) -> float:
        if retry_after is not None:
            return min(self._max, max(0.0, retry_after))
        raw = self._base * (2 ** (attempt - 1))
        capped = min(self._max, raw)
        # Full jitter up to the cap: spreads retries after a shared outage.
        return self._jitter(0.0, capped)

    async def wait(self, attempt: int, *, retry_after: float | None = None) -> float:
        delay = self.delay_for(attempt, retry_after=retry_after)
        await self._sleep(delay)
        return delay


def parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    try:
        seconds = float(value.strip())
    except ValueError:
        return None
    return seconds if seconds >= 0 else None
