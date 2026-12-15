"""Cache-only Playwright sandbox. Never reads .env or changes the source database."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import socket
import sqlite3
from pathlib import Path


def prepare(destination: Path, source: Path | None) -> None:
    from strategy_lab.store import connect

    if destination.exists():
        raise SystemExit("Refusing to overwrite an existing test database")
    destination.parent.mkdir(parents=True, exist_ok=True)
    target = connect(destination)
    counts: dict[str, int] = {}
    target.execute("BEGIN")
    if source is not None and source.is_file():
        original = sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
        # Copy only market evidence, not private strategies, sessions or historical runs.
        for table in (
            "pools",
            "candles",
            "candle_provenance",
            "fetch_log",
            "universes",
        ):
            columns = [
                row[1] for row in original.execute(f"PRAGMA table_info({table})")
            ]
            supported = {
                row[1] for row in target.execute(f"PRAGMA table_info({table})")
            }
            columns = [column for column in columns if column in supported]
            if not columns:
                continue
            names = ",".join(f'"{column}"' for column in columns)
            rows = original.execute(f"SELECT {names} FROM {table}").fetchall()
            target.executemany(
                f"INSERT INTO {table} ({names}) VALUES ({','.join('?' for _ in columns)})",
                rows,
            )
            counts[table] = len(rows)
        original.close()
    target.commit()
    target.close()
    print(json.dumps({"sandbox": "cache-only", "copied_rows": counts}))


def serve(destination: Path, port: int, access_log: bool = False) -> None:
    import uvicorn

    from strategy_lab.config import Settings, get_settings

    # An inherited PostgreSQL URL takes precedence over DB_PATH in the app.
    os.environ.pop("DATABASE_URL", None)
    os.environ["DB_PATH"] = str(destination.resolve())
    Settings.model_config["env_file"] = None
    get_settings.cache_clear()
    original_connect = socket.socket.connect

    def loopback_only(sock: socket.socket, address: object) -> None:
        if isinstance(address, tuple) and address:
            host = str(address[0])
            if host == "localhost" or ipaddress.ip_address(host).is_loopback:
                original_connect(sock, address)  # type: ignore[arg-type] # Runtime socket address varies by family.
                return
        raise OSError("External network disabled in Playwright sandbox")

    socket.socket.connect = loopback_only  # type: ignore[method-assign] # Deliberate sandbox-wide egress guard.
    uvicorn.run(
        "strategy_lab.api.app:app", host="127.0.0.1", port=port, access_log=access_log
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "serve"))
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--port", type=int, default=8105)
    parser.add_argument(
        "--access-log",
        action="store_true",
        help="Count requests from the log. Used by the local load test only.",
    )
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.db, args.source)
    else:
        serve(args.db, args.port, args.access_log)


if __name__ == "__main__":
    main()
