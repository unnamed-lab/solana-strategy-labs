"""Canonical instrument identity and coverage-derived capabilities.

Dataset v2 fields live here so adapters and API surfaces derive the same
capability facts. A capability is only ever derived from stored, validated
coverage: catalogue identity alone proves discoverability, nothing more.
"""

from __future__ import annotations

REVISION_HORIZON_SECONDS = 2 * 86_400
LONG_CACHE_MAX_AGE_SECONDS = 31_536_000
SHORT_CACHE_MAX_AGE_SECONDS = 300


def pool_instrument_id(pool_id: str) -> str:
    """Provider-independent identity for a GeckoTerminal pool instrument."""
    bare = pool_id.removeprefix("solana_")
    return f"pool:coingecko:solana:{bare}"


def coin_instrument_id_v2(coin_id: str) -> str:
    """Provider-independent identity for a CoinGecko coin instrument."""
    return f"crypto:coingecko:{coin_id}"


def capabilities_for(
    *,
    intervals_present: list[str],
    intervals_complete: list[str],
    volume_available: bool,
    short_model: str,
) -> dict[str, object]:
    """Derive capability facts from validated stored coverage.

    `short_model` is one of `none`, `margin_borrow` (executable modelled
    borrowing against a real venue-shaped series) or
    `hypothetical_reference` (labelled modelled mode, never executable).
    Paper and live capability stay false until a feed and venue exist.
    """
    present = list(dict.fromkeys(intervals_present))
    complete = [value for value in dict.fromkeys(intervals_complete) if value in present]
    return {
        "discoverable": True,
        "reference_chartable": bool(present),
        "candlestick_intervals": present,
        "backtestable_intervals": complete,
        "volume_available": bool(volume_available),
        "short_model": short_model,
        "short_executable": short_model == "margin_borrow",
        "paper_capable": False,
        "live_eligible": False,
    }


def coin_cache_max_age(end: int, now: int) -> int:
    """Raw-response cache age for a coin OHLC range ending at `end`.

    CoinGecko may revise values for up to two days after each bar, so ranges
    whose end sits inside the revision horizon get a short cache age.
    """
    if end + REVISION_HORIZON_SECONDS > now:
        return SHORT_CACHE_MAX_AGE_SECONDS
    return LONG_CACHE_MAX_AGE_SECONDS
