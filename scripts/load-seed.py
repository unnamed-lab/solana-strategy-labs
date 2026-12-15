"""Build a cache-only sandbox database with a sized run history for load tests.

The market evidence is copied exactly as the Playwright sandbox copies it. The
run history is the real run rows plus clones of the newest complete run, each
with a new id and a later `started_at`. The clones exist to give `/runs` and
`/strategies` a realistic N; they are never presented as product results.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
from pathlib import Path
from types import ModuleType


RUN_COLUMNS = (
    "id",
    "owner",
    "label",
    "strategy_hash",
    "universe_hash",
    "manifest_json",
    "status",
    "result_hash",
    "started_at",
    "finished_at",
    "result_json",
)


def _sandbox_module(path: Path) -> ModuleType:
    """Load `scripts/e2e-sandbox.py` so the copy rules live in one place."""
    spec = importlib.util.spec_from_file_location("e2e_sandbox", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"Cannot load the sandbox script at {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _copy_runs(source: sqlite3.Connection, target: sqlite3.Connection, total: int) -> list[str]:
    supported = {str(row[1]) for row in target.execute("PRAGMA table_info(runs)")}
    columns = [column for column in RUN_COLUMNS if column in supported]
    if "id" not in columns or "result_json" not in columns:
        raise SystemExit("The runs table is missing a column the load test needs")
    names = ",".join(f'"{column}"' for column in columns)
    # Only copy already public rows. Never relabel a private run as public.
    rows = source.execute(
        f"SELECT {names} FROM runs WHERE owner IS NULL ORDER BY started_at DESC, id LIMIT ?",
        (total,),
    ).fetchall()
    target.executemany(
        f"INSERT INTO runs ({names}) VALUES ({','.join('?' for _ in columns)})",
        rows,
    )
    return [str(row[0]) for row in rows]


def _clone_until(target, total: int) -> tuple[str | None, int]:
    existing = int(target.execute("SELECT COUNT(*) FROM runs").fetchone()[0])
    if existing >= total:
        return None, 0

    names = ",".join(f'"{column}"' for column in RUN_COLUMNS)
    seed = target.execute(
        f"SELECT {names} FROM runs "
        "WHERE owner IS NULL AND status = 'complete' AND result_json IS NOT NULL "
        "ORDER BY started_at DESC, id LIMIT 1"
    ).fetchone()
    if seed is None:
        raise SystemExit("No complete run is available to clone")

    record = dict(zip(RUN_COLUMNS, seed, strict=True))
    newest = int(target.execute("SELECT MAX(started_at) FROM runs").fetchone()[0])
    insert = (
        f"INSERT INTO runs ({names}) VALUES ({','.join('?' for _ in RUN_COLUMNS)})"
    )
    rows = []
    for offset in range(1, total - existing + 1):
        clone = dict(record)
        clone["id"] = f"run_{0x10000000 + offset:08x}"
        clone["started_at"] = newest + offset * 600
        if record["finished_at"] is not None:
            clone["finished_at"] = clone["started_at"] + record["finished_at"] - record["started_at"]
        rows.append(tuple(clone[column] for column in RUN_COLUMNS))
    target.executemany(insert, rows)
    return str(record["id"]), len(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--runs", type=int, default=200)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1] / ".cache" / "load"
    if not args.db.resolve().is_relative_to(root.resolve()) or args.db.suffix != ".sqlite":
        raise SystemExit("Use a new .sqlite file under .cache/load")
    if not 1 <= args.runs <= 1000:
        raise SystemExit("Expected 1 to 1000 runs")
    if args.db.exists():
        raise SystemExit(f"Refusing to overwrite {args.db}")
    if not args.source.is_file():
        raise SystemExit(f"No source database at {args.source}")

    sandbox = _sandbox_module(Path(__file__).with_name("e2e-sandbox.py"))
    sandbox.prepare(args.db, args.source)

    from strategy_lab.store import connect

    target = connect(args.db)
    source = sqlite3.connect(args.source.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        target.execute("BEGIN")
        copied = _copy_runs(source, target, args.runs)
        seed, cloned = _clone_until(target, args.runs)
        target.commit()
    finally:
        source.close()
        target.close()

    print(
        json.dumps(
            {
                "database": str(args.db),
                "copied_runs": len(copied),
                "cloned_runs": cloned,
                "seed_run": seed,
                "total_runs": len(copied) + cloned,
            }
        )
    )


if __name__ == "__main__":
    main()
