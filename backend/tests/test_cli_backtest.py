from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest

from helpers import simple_strategy, trending_bars, write_strategy
from strategy_lab import cli
from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import PoolMeta, Timeframe
from strategy_lab.store import connect

RUN_ID = re.compile(r"run_[0-9a-f]{16}")


@pytest.mark.parametrize(
    "command", ["seed", "universe", "budget", "strategy", "backtest", "reproduce"]
)
def test_every_command_renders_its_help(command: str, capsys: pytest.CaptureFixture[str]) -> None:
    # given / when
    with pytest.raises(SystemExit) as stopped:
        cli.main([command, "--help"])

    # then: a percent sign in a help string must be escaped, or argparse
    # treats it as a format specifier and the command refuses to describe itself
    assert stopped.value.code == 0
    assert "usage:" in capsys.readouterr().out


@pytest.fixture
def cli_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    settings = Settings(db_path=tmp_path / "runs.sqlite", cache_dir=tmp_path / "cache")
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    return settings


def seed_candles(settings: Settings, pool_id: str = "POOL1") -> None:
    connection = connect(settings.db_file)
    try:
        cache = CandleCache(connection)
        cache.upsert_pool(PoolMeta(pool_id=pool_id, network="solana", address=pool_id))
        cache.upsert_candles(pool_id, Timeframe.M15, trending_bars())
    finally:
        connection.close()


def test_a_backtest_is_stored_and_reproduced_end_to_end(
    cli_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # given
    seed_candles(cli_settings)
    strategy_path = write_strategy(tmp_path, simple_strategy())
    report = tmp_path / "out" / "run.json"
    trades = tmp_path / "out" / "trades.csv"

    # when
    code = cli.main(
        [
            "backtest",
            "--strategy",
            str(strategy_path),
            "--pool",
            "POOL1",
            "--json",
            str(report),
            "--csv",
            str(trades),
        ]
    )

    # then
    output = capsys.readouterr().out
    assert code == 0
    assert "Run stored as run_" in output
    assert "1 trades" in output
    document = json.loads(report.read_text(encoding="utf-8"))
    assert document["manifest"]["result_hash"] == document["result"]["result_hash"]
    assert document["manifest"]["candle_hashes"]["POOL1:15m"]
    assert document["manifest"]["window_start"] == 0
    lines = trades.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0].startswith("pool_id,side,entry_ts")
    assert len(lines) == 2

    # when
    match = RUN_ID.search(output)
    assert match is not None
    replay = cli.main(["reproduce", match.group(0)])

    # then
    assert replay == 0
    assert "Reproduced exactly" in capsys.readouterr().out


def test_a_discovery_id_finds_the_candles_keyed_by_address(
    cli_settings: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # given: discovery hands out `solana_<address>` as the pool id while the
    # cache keys candles by the bare address
    seed_candles(cli_settings, "ADDRESS1")
    strategy_path = write_strategy(tmp_path, simple_strategy())

    # when
    code = cli.main(["backtest", "--strategy", str(strategy_path), "--pool", "solana_ADDRESS1"])

    # then
    assert code == 0
    assert "Run stored as run_" in capsys.readouterr().out


def test_a_changed_cache_stops_a_replay_with_a_named_reason(
    cli_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # given
    seed_candles(cli_settings)
    strategy_path = write_strategy(tmp_path, simple_strategy())
    cli.main(["backtest", "--strategy", str(strategy_path), "--pool", "POOL1"])
    run_id = RUN_ID.search(capsys.readouterr().out)
    assert run_id is not None
    connection = connect(cli_settings.db_file)
    try:
        connection.execute("UPDATE candles SET v = v + 1.0 WHERE pool_id = 'POOL1' AND tf = '15m'")
    finally:
        connection.close()

    # when
    code = cli.main(["reproduce", run_id.group(0)])

    # then
    output = capsys.readouterr().out
    assert code == 2
    assert "not the ones this run used" in output
    assert "candle hash" in output


def test_two_pools_run_on_one_cash_account_and_replay(
    cli_settings: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # given: two pools with the same bars, so both signal on the same close
    seed_candles(cli_settings, "POOL1")
    seed_candles(cli_settings, "POOL2")
    strategy_path = write_strategy(tmp_path, simple_strategy())
    report = tmp_path / "portfolio.json"

    # when
    code = cli.main(
        [
            "backtest",
            "--strategy",
            str(strategy_path),
            "--pool",
            "POOL1",
            "--pool",
            "POOL2",
            "--json",
            str(report),
        ]
    )

    # then
    output = capsys.readouterr().out
    assert code == 0
    assert "2 pools" in output
    document = json.loads(report.read_text(encoding="utf-8"))
    assert set(document["manifest"]["candle_hashes"]) == {"POOL1:15m", "POOL2:15m"}
    assert document["manifest"]["allocation"]["mode"] == "portfolio"
    assert document["result"]["splits"]["holdout_evaluations"] >= 0
    assert [row["multiplier"] for row in document["result"]["cost_sensitivity"]["runs"]] == [
        1.0,
        2.0,
    ]

    # when
    match = RUN_ID.search(output)
    assert match is not None
    replay = cli.main(["reproduce", match.group(0)])

    # then
    assert replay == 0
    assert "Reproduced exactly" in capsys.readouterr().out


def test_an_unknown_pool_says_how_to_seed_it(
    cli_settings: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    strategy_path = write_strategy(tmp_path, simple_strategy())

    # when
    code = cli.main(["backtest", "--strategy", str(strategy_path), "--pool", "MISSING"])

    # then
    output = capsys.readouterr().out
    assert code == 2
    assert "No cached pool matches MISSING" in output
    assert "pnpm seed --pool MISSING" in output


def test_a_window_with_no_bars_refuses_rather_than_running_on_nothing(
    cli_settings: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    seed_candles(cli_settings)
    strategy_path = write_strategy(tmp_path, simple_strategy())

    # when
    code = cli.main(
        [
            "backtest",
            "--strategy",
            str(strategy_path),
            "--pool",
            "POOL1",
            "--start",
            "9000000",
        ]
    )

    # then
    output = capsys.readouterr().out
    assert code == 2
    assert "No cached 15m bars" in output
    assert "Nothing was computed" in output


def test_an_invalid_strategy_file_is_reported_by_field(
    cli_settings: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    broken = tmp_path / "broken.json"
    broken.write_text('{"name": "x", "baseTimeframe": "15m"}', encoding="utf-8")

    # when
    code = cli.main(["backtest", "--strategy", str(broken), "--pool", "POOL1"])

    # then
    output = capsys.readouterr().out
    assert code == 1
    assert "problem(s)" in output


def test_a_replay_of_an_unknown_run_exits_two(
    cli_settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    # given / when
    code = cli.main(["reproduce", "run_missing"])

    # then
    assert code == 2
    assert "No run with id run_missing" in capsys.readouterr().out


def test_the_run_row_carries_the_manifest_and_the_trades(
    cli_settings: Settings, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    seed_candles(cli_settings)
    strategy_path = write_strategy(tmp_path, simple_strategy())

    # when
    cli.main(["backtest", "--strategy", str(strategy_path), "--pool", "POOL1"])

    # then
    connection = connect(cli_settings.db_file)
    try:
        row = connection.execute("SELECT manifest_json, status FROM runs").fetchone()
        assert row is not None
        assert row["status"] == "complete"
        assert "engine_version" in json.loads(row["manifest_json"])
        trades = connection.execute(
            "SELECT COUNT(*) AS n FROM trades WHERE run_id = (SELECT id FROM runs LIMIT 1)"
        ).fetchone()
        assert trades is not None
        assert int(trades["n"]) == 1
    finally:
        connection.close()


def test_a_run_id_is_never_reused(
    cli_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # given: the same strategy and the same bars, twice in the same second
    seed_candles(cli_settings)
    strategy_path = write_strategy(tmp_path, simple_strategy())

    # when
    first = cli.main(["backtest", "--strategy", str(strategy_path), "--pool", "POOL1"])
    second = cli.main(["backtest", "--strategy", str(strategy_path), "--pool", "POOL1"])

    # then
    assert (first, second) == (0, 0)
    connection: sqlite3.Connection = connect(cli_settings.db_file)
    try:
        total = connection.execute("SELECT COUNT(*) AS n FROM runs").fetchone()
        assert total is not None
        assert int(total["n"]) == 2
    finally:
        connection.close()
