"""Offline configuration tests. See integration_tests for the actual database drill."""

import sqlite3
from pathlib import Path

import pytest
from pydantic import SecretStr

from strategy_lab.config import Settings
from strategy_lab.postgres import close_pools
from strategy_lab.store import connect


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://lab@db.example.org/postgres",
        "postgresql://lab@db.example.org/postgres?sslmode=require",
        "postgresql://lab@127.0.0.1/postgres?hostaddr=192.0.2.1",
        "sqlite:///ignored",
    ],
)
def test_bad_remote_configuration_never_selects_local_storage(url: str) -> None:
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(database_url=SecretStr(url))


def test_unreachable_database_never_falls_back(tmp_path: Path) -> None:
    path = tmp_path / "unused.db"
    settings = Settings(db_path=path, database_url=SecretStr("postgresql://lab@127.0.0.1:1/test"))
    with pytest.raises(sqlite3.OperationalError):
        connect(settings.database)
    close_pools()
    assert not path.exists()
