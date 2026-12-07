from __future__ import annotations

from datetime import UTC, datetime

import pytest

from strategy_lab.ingest.models import PoolMeta
from strategy_lab.ingest.pools import (
    MAX_PAGES,
    DiscoveryError,
    discovery_params,
    discovery_plan,
    parse_pool_page,
    select_pools,
)
from strategy_lab.ingest.universes import UniverseCriteria

SOL = "So11111111111111111111111111111111111111112"


def iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def resource(
    index: int,
    *,
    created_at: int | None = 1_700_000_000,
    reserve: str | None = "50000.5",
    volume: str | None = "1234.5",
    dex: str | None = "raydium",
    address: str | None = None,
) -> dict[str, object]:
    attributes: dict[str, object] = {
        "address": address or f"POOL{index}",
        "name": f"TOK{index} / SOL",
        "pool_created_at": iso(created_at) if created_at is not None else None,
        "reserve_in_usd": reserve,
        "volume_usd": {"h24": volume},
    }
    return {
        "id": f"solana_{index}",
        "type": "pool",
        "attributes": attributes,
        "relationships": {
            "base_token": {"data": {"id": f"BASE{index}", "type": "token"}},
            "quote_token": {"data": {"id": SOL, "type": "token"}},
            "dex": {"data": {"id": dex, "type": "dex"}} if dex else None,
        },
    }


def page(
    items: list[dict[str, object]],
    *,
    tokens: list[tuple[str, str]] | None = None,
) -> dict[str, object]:
    included = [
        {"id": token_id, "type": "token", "attributes": {"symbol": symbol}}
        for token_id, symbol in (tokens or [])
    ]
    return {"data": items, "included": included}


def pool(
    pool_id: str,
    *,
    created_at: int | None,
    dex: str | None = "raydium",
    reserve: float | None = 10_000.0,
) -> PoolMeta:
    return PoolMeta(
        pool_id=pool_id,
        network="solana",
        address=pool_id,
        dex=dex,
        created_at=created_at,
        reserve_usd=reserve,
    )


def test_a_page_maps_onto_pool_metadata() -> None:
    # given
    payload = page(
        [resource(1, created_at=1_700_000_000, reserve="50000.5", volume="1234.5")],
        tokens=[("BASE1", "TOK1"), (SOL, "SOL")],
    )

    # when
    parsed = parse_pool_page(payload)

    # then
    assert not parsed.skipped
    assert len(parsed.pools) == 1
    meta = parsed.pools[0]
    assert meta.pool_id == "POOL1"
    assert meta.address == "POOL1"
    assert meta.api_pool_id == "solana_1"
    assert meta.network == "solana"
    assert meta.dex == "raydium"
    assert meta.base_token == "BASE1"
    assert meta.quote_token == SOL
    assert meta.base_symbol == "TOK1"
    assert meta.quote_symbol == "SOL"
    assert meta.name == "TOK1 / SOL"
    assert meta.created_at == 1_700_000_000
    assert meta.reserve_usd == 50_000.5
    assert meta.volume_h24_usd == 1_234.5


def test_a_pool_without_an_address_is_reported_not_repaired() -> None:
    # given
    broken = resource(1)
    attributes = broken["attributes"]
    assert isinstance(attributes, dict)
    attributes.pop("address")
    payload = page([broken, resource(2)], tokens=[("BASE2", "TOK2")])

    # when
    parsed = parse_pool_page(payload)

    # then
    assert [meta.pool_id for meta in parsed.pools] == ["POOL2"]
    assert len(parsed.skipped) == 1
    assert "address" in parsed.skipped[0]
    assert parsed.size == 2


def test_a_payload_without_a_data_array_is_refused() -> None:
    # given
    payload = {"status": {"error_code": 10002}}

    # when / then
    with pytest.raises(DiscoveryError) as caught:
        parse_pool_page(payload)
    assert "data array" in str(caught.value)


def test_a_missing_timestamp_is_kept_as_unknown() -> None:
    # given
    payload = page([resource(1, created_at=None), resource(2, created_at=1_700_000_000)])

    # when
    parsed = parse_pool_page(payload)

    # then
    assert parsed.pools[0].created_at is None
    assert parsed.pools[1].created_at == 1_700_000_000


def test_a_repeated_pool_on_one_page_appears_once() -> None:
    # given
    payload = page([resource(1), resource(1)])

    # when
    parsed = parse_pool_page(payload)

    # then
    assert [meta.pool_id for meta in parsed.pools] == ["POOL1"]


def test_discovery_never_asks_the_api_to_filter_on_liquidity_or_volume() -> None:
    # given
    criteria = UniverseCriteria(
        dexes=("raydium", "orca"),
        min_liquidity_usd_seen=25_000.0,
        max_pools=40,
    )

    # when
    params = discovery_params(criteria, 2, now=1_800_000_000)

    # then
    assert params == {
        "networks": "solana",
        "sort": "pool_created_at_desc",
        "page": 2,
        "include": "base_token,quote_token",
        "dexes": "raydium,orca",
    }
    assert "reserve_in_usd_min" not in params
    assert "h24_volume_usd_min" not in params
    assert "pool_created_hour_min" not in params
    assert "pool_created_hour_max" not in params


def test_a_creation_window_is_sent_as_an_age_band_rounded_inward() -> None:
    # given: 90 to 60 days before now, with half-hour offsets that cannot be sent
    now = 1_800_000_000
    criteria = UniverseCriteria(
        created_after=now - 90 * 86_400 + 1_800,
        created_before=now - 60 * 86_400 - 1_800,
    )

    # when
    params = discovery_params(criteria, 1, now=now)

    # then: each edge loses at most the partial hour, never gains one
    assert params["pool_created_hour_min"] == 60 * 24 + 1
    assert params["pool_created_hour_max"] == 90 * 24 - 1


def test_the_age_band_never_reaches_outside_the_window() -> None:
    # given: a window whose edges sit mid-hour, which is what a live run looks like
    now = 1_800_000_123
    criteria = UniverseCriteria(
        created_after=now - 20 * 86_400 - 2_000,
        created_before=now - 10 * 86_400 + 3_000,
    )

    # when
    params = discovery_params(criteria, 1, now=now)

    # then: the newest and oldest pool the API may return are both inside the window.
    # Rounding outward here is what let a live capped run spend its whole page budget
    # on the partial hour beyond the newest edge and select nothing.
    newest = now - int(params["pool_created_hour_min"]) * 3_600
    oldest = now - int(params["pool_created_hour_max"]) * 3_600
    assert criteria.created_before is not None
    assert criteria.created_after is not None
    assert newest <= criteria.created_before
    assert oldest >= criteria.created_after


def test_a_window_narrower_than_an_hour_is_refused_before_a_call() -> None:
    # given: fifteen minutes of creation time, which no whole-hour band can express
    now = 1_800_000_123
    criteria = UniverseCriteria(created_after=now - 900, created_before=now - 300)

    # when / then
    with pytest.raises(DiscoveryError, match="one-hour resolution"):
        discovery_params(criteria, 1, now=now)
    with pytest.raises(DiscoveryError, match="one-hour resolution"):
        discovery_plan(criteria, now=now)


def test_an_open_ended_window_sends_only_the_bound_it_has() -> None:
    # given
    now = 1_800_000_000

    # when
    recent = discovery_params(UniverseCriteria(created_after=now - 86_400), 1, now=now)
    old = discovery_params(UniverseCriteria(created_before=now - 86_400), 1, now=now)

    # then
    assert recent["pool_created_hour_max"] == 24
    assert "pool_created_hour_min" not in recent
    assert old["pool_created_hour_min"] == 24
    assert "pool_created_hour_max" not in old


def test_a_page_below_one_is_refused() -> None:
    # given
    criteria = UniverseCriteria()

    # when / then
    with pytest.raises(ValueError):
        discovery_params(criteria, 0, now=1_800_000_000)


def test_the_plan_counts_pages_before_spending_anything() -> None:
    # given
    criteria = UniverseCriteria(max_pools=200)

    # when
    plan = discovery_plan(criteria, now=1_800_000_000)

    # then
    assert plan.pages == 10 and plan.calls == 10
    assert plan.required_plan == "Analyst"
    assert "died" in plan.note


def test_the_plan_respects_a_smaller_cap_and_the_page_ceiling() -> None:
    now = 1_800_000_000
    assert discovery_plan(UniverseCriteria(max_pools=20), now=now).calls == 1
    assert discovery_plan(UniverseCriteria(max_pools=25), now=now).calls == 2
    assert discovery_plan(UniverseCriteria(max_pools=1_000), now=now).pages == MAX_PAGES


def test_the_window_is_half_open_and_unknown_dates_are_excluded() -> None:
    # given
    pools = [
        pool("a", created_at=99),
        pool("b", created_at=100),
        pool("c", created_at=199),
        pool("d", created_at=200),
        pool("e", created_at=None),
    ]
    criteria = UniverseCriteria(created_after=100, created_before=200)

    # when
    selection = select_pools(pools, criteria)

    # then
    assert [meta.pool_id for meta in selection.pools] == ["c", "b"]
    assert selection.excluded_created_outside_window == 2
    assert selection.excluded_unknown_created_at == 1


def test_without_a_window_a_pool_with_no_date_is_kept() -> None:
    # given
    pools = [pool("a", created_at=None), pool("b", created_at=5)]
    criteria = UniverseCriteria()

    # when
    selection = select_pools(pools, criteria)

    # then
    assert {meta.pool_id for meta in selection.pools} == {"a", "b"}
    assert selection.excluded_unknown_created_at == 0


def test_the_reserve_floor_uses_the_best_reserve_ever_seen() -> None:
    # given
    pools = [
        pool("rich", created_at=10, reserve=60_000.0),
        pool("thin", created_at=9, reserve=500.0),
        pool("unknown", created_at=8, reserve=None),
    ]
    criteria = UniverseCriteria(min_liquidity_usd_seen=25_000.0)

    # when
    selection = select_pools(pools, criteria)

    # then
    assert [meta.pool_id for meta in selection.pools] == ["rich"]
    assert selection.excluded_liquidity == 2


def test_the_dex_filter_ignores_case_and_counts_the_rest() -> None:
    # given
    pools = [
        pool("a", created_at=3, dex="Raydium"),
        pool("b", created_at=2, dex="orca"),
        pool("c", created_at=1, dex=None),
    ]

    # when
    selection = select_pools(pools, UniverseCriteria(dexes=("raydium",)))

    # then
    assert [meta.pool_id for meta in selection.pools] == ["a"]
    assert selection.excluded_dex == 2


def test_the_cap_keeps_the_newest_pools_and_counts_the_rest() -> None:
    # given
    pools = [pool("old", created_at=1), pool("mid", created_at=2), pool("new", created_at=3)]
    criteria = UniverseCriteria(max_pools=2)

    # when
    selection = select_pools(pools, criteria)

    # then
    assert [meta.pool_id for meta in selection.pools] == ["new", "mid"]
    assert selection.dropped_by_cap == 1
    assert selection.considered == 3
