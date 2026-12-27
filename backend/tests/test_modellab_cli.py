from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from strategy_lab.modellab import __main__ as model_lab_cli


def _valid_manifest_config() -> dict[str, Any]:
    start = 1_798_761_600
    return {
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


def _write_manifest_config(tmp_path: Path, config: dict[str, Any]) -> Path:
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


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
    path = _write_manifest_config(tmp_path, _valid_manifest_config())
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then the command produces only offline JSON
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 0
    first_output = capsys.readouterr().out
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 0
    second_output = capsys.readouterr().out
    assert first_output == second_output
    output = json.loads(first_output)
    assert output["manifest"]["schema"] == "ml-request-manifest/v1"
    assert output["manifest"]["incrementalCalls"] == 15
    assert output["power"]["eligible"] is True


def test_manifest_command_does_not_load_settings_or_enter_mutating_paths(
    monkeypatch: Any, tmp_path: Path, capsys: Any
) -> None:
    # given a valid manifest and fail-fast sentinels for all mutating paths
    path = _write_manifest_config(tmp_path, _valid_manifest_config())

    def fail(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("manifest command entered a non-offline path")

    monkeypatch.setattr(model_lab_cli, "get_settings", fail)
    monkeypatch.setattr(model_lab_cli, "connect", fail)
    monkeypatch.setattr(model_lab_cli, "CoinGeckoClient", fail)
    monkeypatch.setattr(model_lab_cli, "_fetch", fail)
    monkeypatch.setattr(model_lab_cli, "_train", fail)
    monkeypatch.setattr("strategy_lab.modellab.__main__.asyncio.run", fail)

    # when / then the manifest completes without touching settings, storage or provider code
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["manifest"]["incrementalCalls"] == 15


@pytest.mark.parametrize(
    ("location", "field", "value"),
    [
        ("window", "name", None),
        ("window", "scoreStart", 1_798_761_600.5),
        ("window", "scoreEnd", "1798761600"),
        ("window", "warmupHours", False),
        ("window", "settlementHours", 24.5),
        ("window", "embargoHours", "25"),
        ("power", "closedKept", 120.5),
        ("power", "vetoedOpportunities", "40"),
        ("power", "effectiveObservations", False),
        ("power", "calendarBlocks", None),
        ("power", "pairedSdBps", False),
        ("power", "mdeLimitBps", "10"),
    ],
)
def test_manifest_command_rejects_coercible_json_field_types(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
    location: str,
    field: str,
    value: object,
) -> None:
    # given a valid config with one field changed to a coercible but invalid JSON type
    config = _valid_manifest_config()
    target = config["windows"][0] if location == "window" else config["power"]
    assert isinstance(target, dict)
    target[field] = value
    path = _write_manifest_config(tmp_path, config)
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then the command refuses the config instead of silently changing its meaning
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Model Lab operator command failed" in captured.err


@pytest.mark.parametrize(
    ("location", "field"),
    [
        ("root", "credit_per_call"),
        ("window", "warmup_hours"),
        ("power", "paired_sd_bps"),
    ],
)
def test_manifest_command_rejects_unknown_review_fields(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
    location: str,
    field: str,
) -> None:
    # given a valid config with a typo or unrecognised field
    config = _valid_manifest_config()
    target = (
        config
        if location == "root"
        else config["windows"][0]
        if location == "window"
        else config["power"]
    )
    assert isinstance(target, dict)
    target[field] = 1
    path = _write_manifest_config(tmp_path, config)
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then the reviewed shape is refused instead of silently defaulting a field
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "unsupported" in captured.err


@pytest.mark.parametrize("invalid_document", ["[1, 2]", "{", "null"])
def test_manifest_command_rejects_malformed_or_non_object_json(
    monkeypatch: Any, tmp_path: Path, capsys: Any, invalid_document: str
) -> None:
    # given malformed or non-object JSON
    path = tmp_path / "manifest.json"
    path.write_text(invalid_document, encoding="utf-8")
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then no manifest is emitted
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Model Lab operator command failed" in captured.err


def test_manifest_command_rejects_missing_config_file(
    monkeypatch: Any, tmp_path: Path, capsys: Any
) -> None:
    # given a path that does not exist
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then no manifest is emitted
    assert model_lab_cli.main(["manifest", "--config", str(tmp_path / "missing.json")]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Model Lab operator command failed" in captured.err


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("assets", None),
        ("windows", {}),
        ("coverage", []),
        ("power", []),
        ("maxAttempts", None),
        ("maxCredits", None),
    ],
)
def test_manifest_command_rejects_missing_or_wrong_shaped_top_level_fields(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
    field: str,
    replacement: object,
) -> None:
    # given a config with one required top-level field missing or malformed
    config = _valid_manifest_config()
    if replacement is None:
        del config[field]
    else:
        config[field] = replacement
    path = _write_manifest_config(tmp_path, config)
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then no manifest is emitted
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Model Lab operator command failed" in captured.err


@pytest.mark.parametrize(
    "field",
    ["closedKept", "vetoedOpportunities", "effectiveObservations", "calendarBlocks", "pairedSdBps"],
)
def test_manifest_command_rejects_missing_power_fields(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
    field: str,
) -> None:
    # given a power object missing one required field
    config = _valid_manifest_config()
    del config["power"][field]
    path = _write_manifest_config(tmp_path, config)
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then no manifest is emitted
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Model Lab operator command failed" in captured.err


@pytest.mark.parametrize(
    ("max_attempts", "max_credits", "credit_per_call", "reason"),
    [
        (14, 100, 1, "attempt cap"),
        (100, 29, 2, "credit cap"),
    ],
)
def test_manifest_command_refuses_attempt_and_credit_caps(
    monkeypatch: Any,
    tmp_path: Path,
    capsys: Any,
    max_attempts: int,
    max_credits: int,
    credit_per_call: int,
    reason: str,
) -> None:
    # given a valid request whose incremental cost exceeds one explicit cap
    config = _valid_manifest_config()
    config["maxAttempts"] = max_attempts
    config["maxCredits"] = max_credits
    config["creditPerCall"] = credit_per_call
    path = _write_manifest_config(tmp_path, config)
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then the command refuses before emitting a manifest
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert reason in captured.err


def test_manifest_command_returns_failure_for_ineligible_power_preflight(
    monkeypatch: Any, tmp_path: Path, capsys: Any
) -> None:
    # given a valid manifest with an underpowered design
    config = _valid_manifest_config()
    config["power"]["effectiveObservations"] = 0
    path = _write_manifest_config(tmp_path, config)
    monkeypatch.setattr(model_lab_cli, "get_settings", lambda: object())

    # when / then the decision is visible but the process cannot be mistaken for approval
    assert model_lab_cli.main(["manifest", "--config", str(path)]) == 2
    output = json.loads(
        capsys.readouterr().out,
        parse_constant=lambda value: (_ for _ in ()).throw(
            AssertionError(f"non-standard JSON constant: {value}")
        ),
    )
    assert output["power"]["eligible"] is False
    assert output["power"]["mdeBps"] is None
    assert "fewer than 30 effective observations" in output["power"]["reasons"]
