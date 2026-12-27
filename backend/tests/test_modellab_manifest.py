from __future__ import annotations

import pytest

from strategy_lab.modellab.manifest import (
    ManifestError,
    ManifestWindow,
    build_hourly_manifest,
    power_preflight,
)

HOUR = 3_600
DAY = 86_400
ASSETS = ("bitcoin", "ethereum")
FIRST_START = 1_798_761_600


def _window(name: str, start: int) -> ManifestWindow:
    return ManifestWindow(
        name=name,
        score_start=start,
        score_end=start + 120 * DAY,
        warmup_hours=24,
        settlement_hours=24,
        embargo_hours=25,
    )


def test_manifest_rejects_overlapping_scored_or_requested_windows() -> None:
    # given two proposed windows whose warm-up and settlement requests overlap
    first = _window("development", FIRST_START)
    second = _window("confirmation", FIRST_START + 120 * DAY + 12 * HOUR)

    # when / then the manifest refuses a design that can reuse calendar bars
    with pytest.raises(ManifestError, match="overlap"):
        build_hourly_manifest(
            assets=ASSETS,
            windows=(first, second),
            coverage={},
            max_attempts=100,
            max_credits=100,
        )


def test_manifest_chunks_only_cache_missing_ranges_and_declares_lineage() -> None:
    # given one cached first month and a two-window request with a 31-day cap
    first = _window("development", FIRST_START)
    second = _window("confirmation", FIRST_START + 200 * DAY)
    requested_start = FIRST_START - 24 * HOUR
    cached_end = requested_start + 31 * DAY
    coverage = {asset: ((requested_start, cached_end),) for asset in ASSETS}

    # when
    manifest = build_hourly_manifest(
        assets=ASSETS,
        windows=(first, second),
        coverage=coverage,
        max_attempts=100,
        max_credits=100,
    )

    # then cache hits are excluded, chunks are aligned and the result is hashed
    assert manifest.cold_calls == 16
    assert manifest.incremental_calls == 14
    assert all(request.start % HOUR == 0 for request in manifest.requests)
    assert all(request.end % HOUR == 0 for request in manifest.requests)
    assert len(manifest.manifest_hash) == 64
    assert manifest.document()["schema"] == "ml-request-manifest/v1"


def test_manifest_is_deterministic_and_rejects_attempt_or_credit_overruns() -> None:
    # given the same frozen design and cache coverage twice
    first = _window("development", FIRST_START)
    second = _window("confirmation", FIRST_START + 200 * DAY)

    # when / then identical inputs produce identical manifests
    one = build_hourly_manifest(
        assets=ASSETS,
        windows=(first, second),
        coverage={},
        max_attempts=100,
        max_credits=100,
    )
    two = build_hourly_manifest(
        assets=ASSETS,
        windows=(first, second),
        coverage={},
        max_attempts=100,
        max_credits=100,
    )
    assert one.document() == two.document()
    assert one.manifest_hash == two.manifest_hash

    with pytest.raises(ManifestError, match="attempt cap"):
        build_hourly_manifest(
            assets=ASSETS,
            windows=(first, second),
            coverage={},
            max_attempts=one.incremental_calls - 1,
            max_credits=100,
        )
    with pytest.raises(ManifestError, match="credit cap"):
        build_hourly_manifest(
            assets=ASSETS,
            windows=(first, second),
            coverage={},
            max_attempts=100,
            max_credits=one.incremental_calls - 1,
        )


def test_power_preflight_rejects_underpowered_design_before_market_data() -> None:
    # given a plan with too few blocks and a detectable effect above the limit
    result = power_preflight(
        closed_kept=100,
        vetoed_opportunities=30,
        effective_observations=100,
        calendar_blocks=20,
        paired_sd_bps=500.0,
    )

    # when / then the request cannot be opened
    assert not result.eligible
    assert any("calendar blocks" in reason for reason in result.reasons)
    assert "MDE" in " ".join(result.reasons)


def test_power_preflight_accepts_declared_floors_and_reports_mde() -> None:
    # given a sufficiently sized, low-variance design
    result = power_preflight(
        closed_kept=120,
        vetoed_opportunities=40,
        effective_observations=400,
        calendar_blocks=40,
        paired_sd_bps=50.0,
    )

    # when / then the manifest may proceed to explicit owner approval
    assert result.eligible
    assert result.reasons == ()
    assert result.mde_bps <= 10.0
