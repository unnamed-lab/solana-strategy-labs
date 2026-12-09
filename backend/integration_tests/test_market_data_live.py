"""Explicit opt-in network check, outside the default offline test directory."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

pytestmark = [
    pytest.mark.network,
    pytest.mark.skipif(
        os.environ.get("MARKET_DATA_INTEGRATION_TESTS", "").lower() != "true",
        reason="Set MARKET_DATA_INTEGRATION_TESTS=true to authorise at most three provider calls",
    ),
]


def test_real_provider_frozen_engine_and_recorded_replay() -> None:
    # given: credentials are loaded only inside the normal settings process
    # when
    process = subprocess.run(
        [sys.executable, "-m", "strategy_lab.ingest.live_validation"],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    # then: no assertion depends on profit, a current price or the existence of trades
    assert process.returncode == 0, process.stdout
    report = json.loads(process.stdout.splitlines()[-1])
    assert report["status"] == "passed"
    assert report["api_attempts"] <= 3
    assert report["candles"] == report["replay_frames"]
    assert report["reproduce"] is True
