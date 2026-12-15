"""Bounded PostgreSQL sessions for the SQL subset used by the existing stores.

Only application SQL templates are adapted. Values stay separate bound parameters.
Session mode is required for search_path and the configured timeouts.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterable, Iterator, Mapping, Sequence
from functools import lru_cache
from threading import Lock
from typing import Any

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from psycopg.pq import TransactionStatus
from psycopg_pool import ConnectionPool, PoolTimeout, TooManyRequests
from pydantic import SecretStr


def validate_url(value: SecretStr) -> None:
    url = value.get_secret_value()
    try:
        fields = conninfo_to_dict(url)
    except psycopg.Error:
        raise ValueError("Invalid DATABASE_URL") from None
    host = str(fields.get("host", ""))
    if (
        not url.startswith(("postgresql://", "postgres://"))
        or not host
        or "," in host
        or "hostaddr" in fields
        or "service" in fields
        or (host not in {"127.0.0.1", "::1"} and fields.get("sslmode") != "verify-full")
    ):
        raise ValueError("DATABASE_URL requires a single PostgreSQL host and sslmode=verify-full")


def _configure(db: psycopg.Connection[Any]) -> None:
    db.execute("SET search_path TO strategy_lab, pg_catalog")
    # Supabase sessions default to extra_float_digits=0, whose rounded
    # output breaks exact double round-trips (and candle evidence hashes).
    # 1 selects the shortest exact representation on output.
    db.execute("SET extra_float_digits TO '1'")
    db.execute("SET statement_timeout TO '10s'")
    db.execute("SET lock_timeout TO '2s'")
    db.execute("SET idle_in_transaction_session_timeout TO '30s'")


_pools: dict[tuple[SecretStr, int], ConnectionPool[psycopg.Connection[Any]]] = {}
_lock = Lock()


def _pool(url: SecretStr, size: int) -> ConnectionPool[psycopg.Connection[Any]]:
    with _lock:
        key = url, size
        if key not in _pools:
            validate_url(url)
            _pools[key] = ConnectionPool(
                url.get_secret_value(),
                kwargs={"autocommit": True, "connect_timeout": 4, "prepare_threshold": None},
                configure=_configure,
                min_size=0,
                max_size=size,
                timeout=4,
                max_waiting=size * 2,
                max_idle=60,
                open=True,
            )
        return _pools[key]


def close_pools() -> None:
    with _lock:
        for pool in _pools.values():
            pool.close()
        _pools.clear()


def _json_field(match: re.Match[str]) -> str:
    column, path = match.groups()
    result = f"({column}::json #>> '{{{path.replace('.', ',')}}}')"
    if path in {"reserve_usd", "volume_h24_usd", "market_snapshot.observed_at"}:
        return f"(CASE WHEN json_typeof({column}::json #> '{{{path.replace('.', ',')}}}') = 'number' THEN {result}::double precision END)"  # noqa: E501
    return result


@lru_cache(maxsize=256)
def _statement(template: str) -> sql.SQL:
    """Translate the fixed SQLite expressions in the API query catalogue."""
    text = template.replace("%", "%%").replace("instr(", "strpos(")
    text = re.sub(r"CAST\((\w+) AS BLOB\)", r"convert_to(\1, 'UTF8')", text)
    text = text.replace(" AS REAL)", " AS DOUBLE PRECISION)")
    text = text.replace("date(ts, 'unixepoch')", "(to_timestamp(ts) AT TIME ZONE 'UTC')::date")
    text = text.replace("unixepoch()", "extract(epoch from statement_timestamp())")
    # Imported evidence was checked against immutable candle rows during COPY.
    text = re.sub(
        r"research_evidence\([^)]+\)",
        "(CASE WHEN p.checked THEN CASE p.source WHEN 'coingecko' THEN 1 "
        "WHEN 'fixture' THEN 2 ELSE 0 END ELSE 0 END)",
        text,
    )
    text = text.replace("p.dex = :dex COLLATE NOCASE", "lower(p.dex) = lower(:dex)")
    text = text.replace("sqlite_master", "lab_catalogue")
    text = text.replace("json_valid(meta_json)", "meta_json IS JSON")
    text = text.replace(
        "json_type(meta_json,'$.market_snapshot')",
        "json_typeof(meta_json::json -> 'market_snapshot')",
    )
    text = text.replace("json_each(?)", "json_array_elements_text(?::json)")
    text = re.sub(r"json_extract\(([\w.]+),\s*'\$\.([\w.]+)'\)", _json_field, text)
    text = text.replace("? IS NULL", "?::text IS NULL")
    text = re.sub(r"(?<!:):(\w+) IS NULL", r":\1::text IS NULL", text)
    text = re.sub(r"(?<!:):(\w+)", r"%(\1)s", text)
    return sql.SQL(text.replace("?", "%s"))


class _Row:
    """SQLite rows unpack as values, but also support named lookup and dict(row)."""

    def __init__(self, names: tuple[str, ...], values: tuple[Any, ...]) -> None:
        self._names = names
        self._values = values

    def __iter__(self) -> Iterator[Any]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def keys(self) -> tuple[str, ...]:
        return self._names

    def __getitem__(self, key: str | int) -> Any:
        return self._values[key if isinstance(key, int) else self._names.index(key)]


class _Result:
    def __init__(self, cursor: psycopg.Cursor[Any]) -> None:
        self.cursor = cursor
        self.columns = tuple(col.name for col in cursor.description or ())
        self.rowcount = cursor.rowcount

    def __iter__(self) -> Iterator[_Row]:
        for row in self.cursor:
            yield _Row(self.columns, row)

    def fetchone(self) -> _Row | None:
        return next(iter(self), None)

    def fetchall(self) -> list[_Row]:
        return list(self)


class PgSession:
    def __init__(self, url: SecretStr, size: int, *, read_only: bool) -> None:
        self.pool = _pool(url, size)
        self.read_only = read_only
        self.total_changes = 0
        self.closed = False
        try:
            self.db = self.pool.getconn()
        except (psycopg.Error, PoolTimeout, TooManyRequests):
            raise sqlite3.OperationalError("PostgreSQL is unavailable") from None

    @property
    def in_transaction(self) -> bool:
        return self.db.info.transaction_status in {
            TransactionStatus.INTRANS,
            TransactionStatus.INERROR,
        }

    def execute(self, template: str, params: Sequence[Any] | Mapping[str, Any] = ()) -> _Result:
        if self.closed:
            raise sqlite3.ProgrammingError("Session already returned")
        try:
            if self.read_only and not self.in_transaction:
                cursor = self.db.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
                if template == "BEGIN":
                    return _Result(cursor)
            if template == "BEGIN IMMEDIATE":
                self.db.execute("BEGIN")
                return _Result(self.db.execute("SELECT pg_advisory_xact_lock(773001)"))
            cursor = self.db.execute(_statement(template), params)
            if cursor.statusmessage and cursor.statusmessage.startswith(
                ("INSERT", "UPDATE", "DELETE")
            ):
                self.total_changes += cursor.rowcount
            return _Result(cursor)
        except psycopg.IntegrityError as exc:
            raise sqlite3.IntegrityError("Database constraint refused the change") from exc
        except psycopg.Error as exc:
            raise sqlite3.OperationalError("Database operation failed") from exc

    def executemany(self, template: str, params: Iterable[Sequence[Any]]) -> None:
        if self.closed:
            raise sqlite3.ProgrammingError("Session already returned")
        if self.read_only:
            raise sqlite3.OperationalError("Batch writes require a writable session")
        try:
            with self.db.cursor() as cursor:
                cursor.executemany(_statement(template), params)
                self.total_changes += cursor.rowcount
        except psycopg.IntegrityError:
            raise sqlite3.IntegrityError("Database constraint refused the batch") from None
        except psycopg.Error as exc:
            raise sqlite3.OperationalError("Batch operation failed") from exc

    def rollback(self) -> None:
        self.db.rollback()

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            try:
                if self.in_transaction:
                    self.rollback()
            except psycopg.Error:
                self.db.close()
            finally:
                self.pool.putconn(self.db)
