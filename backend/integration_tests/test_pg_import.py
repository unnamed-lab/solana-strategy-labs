"""Isolated private bootstrap, always rolled back using a temporary local test database."""

import os
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest

from strategy_lab.config import get_settings
from strategy_lab.migrate import migrate
from strategy_lab.store import connect


def test_private_import_preserves_access_and_balances(tmp_path: Path) -> None:
    parsed = urlsplit(os.environ.get("DATABASE_URL", ""))
    if parsed.hostname != "127.0.0.1" or parsed.path != "/lab_import_test" or parsed.query:
        pytest.skip("Requires empty loopback database lab_import_test")
    target = get_settings().database_url
    assert target is not None
    # given an isolated, clean local namespace and v4 backup with usage and a grant
    with (
        closing(connect(tmp_path / "copy.sqlite")) as source,
        psycopg.connect(target.get_secret_value()) as db,
    ):
        source.row_factory = None
        source.execute("INSERT INTO accounts VALUES ('person', 77)")
        source.execute("INSERT INTO judge_grants VALUES ('person', 102)")
        source.execute("INSERT INTO request_usage VALUES ('one', 60, 2)")
        source.execute(
            "INSERT INTO backtest_jobs VALUES ('job','person','digest',78,99,200,'failed',NULL)"
        )
        # Exercise the real import inside a transaction on a separate empty database.
        assert db.execute("SELECT current_database()").fetchone() == ("lab_import_test",)
        if db.execute("SELECT 1 FROM pg_namespace WHERE nspname='strategy_lab'").fetchone():
            pytest.skip("Requires empty PostgreSQL staging database")
        with db.transaction(force_rollback=True):
            counts = migrate(source, db, market_only=False)
            assert (
                counts["accounts"]
                == counts["judge_grants"]
                == counts["request_usage"]
                == counts["backtest_jobs"]
                == 1
            )
            assert db.execute("SELECT hits FROM strategy_lab.request_usage").fetchone() == (2,)
            assert db.execute("SELECT work FROM strategy_lab.backtest_jobs").fetchone() == (200,)
