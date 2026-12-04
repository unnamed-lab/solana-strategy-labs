from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from strategy_lab import cli
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle, PoolMeta, Timeframe
from strategy_lab.store import connect


@pytest.fixture
def cli_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    """Point the command at a temporary database, never the real one."""
    settings = Settings(
        db_path=tmp_path / "universe.sqlite",
        cache_dir=tmp_path / "cache",
    )
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    return settings


def seed_pool(settings: Settings, *, created_at: int, with_candles: bool = False) -> None:
    connection = connect(settings.db_file)
    try:
        cache = CandleCache(connection)
        cache.upsert_pool(
            PoolMeta(
                pool_id="ADDRESS1",
                network="solana",
                address="ADDRESS1",
                api_pool_id="solana_1",
                dex="raydium",
                created_at=created_at,
                name="BONK / SOL",
                base_symbol="BONK",
                quote_symbol="SOL",
                reserve_usd=50_000.0,
                volume_h24_usd=1_200.0,
            )
        )
        if with_candles:
            stamp = ((int(time.time()) // 900) - 1) * 900
            cache.upsert_candles(
                "ADDRESS1",
                Timeframe.M15,
                [Candle(ts=stamp, o=1.0, h=1.0, l=1.0, c=1.0, v=10.0)],
            )
    finally:
        connection.close()


def test_the_universe_command_plans_before_spending(
    cli_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    # given / when
    code = cli.main(["universe", "--days", "7"])

    # then
    output = capsys.readouterr().out
    assert code == 0
    assert "Estimated API calls: 10" in output
    assert "Analyst" in output
    assert "Dry run" in output


def test_offline_with_no_catalogue_says_so(
    cli_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    # given / when
    code = cli.main(["universe", "--offline"])

    # then
    assert code == 2
    assert "No cached pools" in capsys.readouterr().out


def test_offline_freezes_the_cached_catalogue_and_writes_the_document(
    cli_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # given
    now = int(time.time())
    seed_pool(cli_settings, created_at=now - 3_600)
    target = tmp_path / "out" / "universe.json"

    # when
    code = cli.main(
        [
            "universe",
            "--offline",
            "--after",
            str(now - 86_400),
            "--json",
            str(target),
        ]
    )

    # then
    output = capsys.readouterr().out
    assert code == 0
    assert "API calls this run: 0" in output
    assert "hash" in output
    document = json.loads(target.read_text(encoding="utf-8"))
    assert document["criteria"]["created_after"] == now - 86_400
    assert len(document["pools"]) == 1
    pool = document["pools"][0]
    assert pool["pool_id"] == "ADDRESS1"
    assert pool["base_symbol"] == "BONK"
    assert pool["reserve_usd_seen"] == 50_000.0
    assert len(document["universe_hash"]) == 64


def test_offline_reports_activity_from_cached_bars(
    cli_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    now = int(time.time())
    seed_pool(cli_settings, created_at=now - 3_600, with_candles=True)

    # when
    code = cli.main(["universe", "--offline", "--after", str(now - 86_400)])

    # then
    output = capsys.readouterr().out
    assert code == 0
    assert "1 alive, 0 dead, 0 with no cached candles" in output
    assert "Dead share of known pools: 0.0%" in output


def test_a_window_that_excludes_everything_explains_why(
    cli_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    now = int(time.time())
    seed_pool(cli_settings, created_at=now - 10 * 86_400)

    # when
    code = cli.main(["universe", "--offline", "--after", str(now - 86_400)])

    # then
    output = capsys.readouterr().out
    assert code == 1
    assert "No pool matched the criteria" in output
    assert "1 outside the window" in output
