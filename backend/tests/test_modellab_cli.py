from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from strategy_lab.modellab import __main__ as model_lab_cli


def test_train_does_not_run_the_legacy_trainer_without_acknowledgement(
    monkeypatch: Any,
) -> None:
    # given an operator request without the historical-path acknowledgement
    called = False

    def train(*_args: object, **_kwargs: object) -> dict[str, object]:
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())
    monkeypatch.setattr(model_lab_cli, "_train", train)

    # when / then the CLI refuses before reaching the trainer
    assert model_lab_cli.main(["train"]) != 0
    assert called is False


def test_all_requires_legacy_ack_before_starting_any_fetch(monkeypatch: Any) -> None:
    # given a combined request that authorises fetch but not legacy training
    fetched = False

    async def fetch(*_args: object, **_kwargs: object) -> dict[str, object]:
        nonlocal fetched
        fetched = True
        return {}

    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())
    monkeypatch.setattr(model_lab_cli, "_fetch", fetch)

    # when / then the training gate refuses before fetch can spend a call
    assert model_lab_cli.main(["all", "--yes"]) != 0
    assert fetched is False


def test_explicit_legacy_flag_reaches_only_the_reproduction_path(monkeypatch: Any) -> None:
    # given an explicit historical reproduction acknowledgement
    seen: list[bool] = []

    def train(
        _settings: object,
        _out: object,
        *,
        allow_legacy_forward_labels: bool = False,
    ) -> dict[str, object]:
        seen.append(allow_legacy_forward_labels)
        return {"historicalReproduction": True}

    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())
    monkeypatch.setattr(model_lab_cli, "_train", train)

    # when / then the explicit flag is passed, without running the trainer
    assert model_lab_cli.main(["train", "--allow-legacy-forward-labels"]) == 0
    assert seen == [True]


def test_manifest_command_is_offline_and_emits_manifest_and_power(
    monkeypatch: Any, tmp_path: Path, capsys: Any
) -> None:
    # given a complete offline manifest specification
    start = 1_798_761_600
    config = {
        "assets": ["bitcoin", "ethereum"],
        "windows": [
            {
                "name": "development",
                "scoreStart": start,
                "scoreEnd": start + 120 * 86_400,
                "warmupHours": 24,
                "settlementHours": 24,
                "embargoHours": 25,
            },
            {
                "name": "confirmation",
                "scoreStart": start + 200 * 86_400,
                "scoreEnd": start + 320 * 86_400,
                "warmupHours": 24,
                "settlementHours": 24,
                "embargoHours": 25,
            },
        ],
        "coverage": {"bitcoin": [[start - 86_400, start + 30 * 86_400]]},
        "maxAttempts": 100,
        "maxCredits": 100,
        "power": {
            "closedKept": 120,
            "vetoedOpportunities": 40,
            "effectiveObservations": 400,
            "calendarBlocks": 40,
            "pairedSdBps": 50.0,
        },
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then the command produces only offline JSON
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["manifest"]["schema"] == "ml-request-manifest/v1"
    assert output["manifest"]["incrementalCalls"] == 15
    assert output["power"]["eligible"] is True
