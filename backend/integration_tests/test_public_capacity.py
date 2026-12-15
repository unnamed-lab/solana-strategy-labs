"""Small local service rehearsal. No external endpoints, no live provider or real wallets."""

import json
import statistics
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from strategy_lab.config import get_settings
from test_postgres import local_only


def test_two_local_readers_and_one_runner(monkeypatch: pytest.MonkeyPatch) -> None:
    local_only()
    from strategy_lab.api.app import app

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "backend/tests"))
    from helpers import signed_in_client

    cfg = get_settings()
    monkeypatch.setattr(cfg, "backtest_free_daily", 1)
    cpu_start = time.process_time()
    with TestClient(app) as client:

        def measure(path: str) -> float:
            start = time.perf_counter()
            result = client.get(path)
            elapsed = (time.perf_counter() - start) * 1000
            assert result.status_code == 200 and elapsed < 5000, (path, result.status_code, elapsed)
            return elapsed

        paths = [
            "/api/health",
            "/api/pools?limit=3",
            "/api/markets/assets?limit=3",
            "/api/universe/discovery",
            "/api/research/pools?limit=3",
            "/api/runs?limit=3",
        ]
        baseline = [measure(p) for p in paths]
        print("baseline ms", list(map(round, baseline)))
        signed_in_client(client)
        token = client.get("/api/strategies/session").json()["csrf_token"]
        headers = {"origin": cfg.web_origin, "x-strategy-csrf": token}
        document = json.loads((root / "fixtures/strategies/ema-crossover.json").read_text())
        created = client.post("/api/strategies", headers=headers, json={"document": document})
        assert created.status_code == 200
        draft = "/api/strategies/" + created.json()["strategy"]["id"]
        assert (
            client.patch(
                draft, headers=headers, json={"expected_revision": 1, "archived": True}
            ).status_code
            == 200
        )
        paths.extend([draft, "/api/strategies"])
        with ThreadPoolExecutor(max_workers=2) as pool:
            timings = list(pool.map(measure, paths * 2))
        print(
            "paired reads",
            len(timings),
            "median/max ms",
            round(statistics.median(timings)),
            round(max(timings)),
        )
        assert client.delete(draft + "?expected_revision=2", headers=headers).status_code == 200

        market = "58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2"
        window = {"start": 1797147900 - 240 * 900, "end": 1797147900}
        data = client.get(
            f"/api/pools/{market}/dataset", params={**window, "timeframe": "15m"}
        ).json()["dataset"]
        ticket = {
            "strategy": document,
            "pool_ids": [market],
            "dataset": {**window, "fingerprint": data["fingerprint"]},
        }
        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [
                pool.submit(client.post, "/api/runs", headers=headers, json=ticket)
                for _ in range(2)
            ]
            done, running = wait(pending, timeout=10, return_when=FIRST_COMPLETED)
            assert len(done) == len(running) == 1
            assert next(iter(done)).result().status_code == 409
            during_run = pool.submit(measure, "/api/runs?limit=3").result(timeout=5)
            assert not next(iter(running)).done()
            print("history during run ms", round(during_run))
            attempts = [attempt.result(timeout=35) for attempt in pending]
        codes = sorted(r.status_code for r in attempts)
        print("paired submission", codes, "wall ms", round((time.perf_counter() - start) * 1000))
        assert codes == [200, 409]
        limited = client.post(
            "/api/runs", headers=headers, json={**ticket, "label": "Second ticket"}
        )
        assert limited.status_code == 429 and int(limited.headers["retry-after"]) > 0
        assert limited.json()["error"]["code"] == "rate_limited"
        assert client.get("/api/auth/access").json()["used"] == 1
        print(
            "daily limit",
            limited.status_code,
            "parent CPU s",
            round(time.process_time() - cpu_start, 2),
        )
