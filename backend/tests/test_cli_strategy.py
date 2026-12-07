from __future__ import annotations

import json
from pathlib import Path

import pytest

from strategy_lab.cli import main

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = REPO_ROOT / "fixtures" / "strategies" / "ema-trend-pullback.json"


def test_the_committed_example_validates(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # given / when
    code = main(["strategy", "check", str(EXAMPLE)])

    # then
    output = capsys.readouterr().out
    assert code == 0
    assert "EMA trend with RSI pullback" in output
    assert "1h" in output
    assert "strategy hash:" in output


def test_every_committed_strategy_fixture_validates(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # given
    fixtures = sorted((REPO_ROOT / "fixtures" / "strategies").glob("*.json"))
    assert fixtures

    # when / then
    for path in fixtures:
        code = main(["strategy", "check", str(path)])
        captured = capsys.readouterr()
        assert code == 0, f"{path.name}: {captured.out}{captured.err}"


def test_a_broken_strategy_reports_its_field_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    payload["entry"]["all"][0]["left"]["period"] = 0
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps(payload), encoding="utf-8")

    # when
    code = main(["strategy", "check", str(broken)])

    # then
    output = capsys.readouterr().out
    assert code == 1
    assert "entry.all[0].left.period" in output


def test_a_missing_file_is_reported_without_a_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    missing = tmp_path / "absent.json"

    # when
    code = main(["strategy", "check", str(missing)])

    # then
    assert code == 2
    assert "No such file" in capsys.readouterr().out
