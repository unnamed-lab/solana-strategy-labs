"""Private saved strategy persistence and opaque guest sessions."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import secrets
import sqlite3
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, NoReturn

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from strategy_lab.strategy.schema import Strategy, format_errors, parse_strategy

GUEST_TTL_SECONDS = 30 * 86_400
MAX_DOCUMENT_BYTES = 256 * 1024
MAX_LIST_LIMIT = 100
MAX_SAVED_STRATEGIES = 100
MAX_TOTAL_DOCUMENT_BYTES = 4 * 1024 * 1024

BUILDER_SCHEMA = "builder/v1"
MAX_BUILDER_BYTES = 32 * 1024
MAX_BUILDER_DEPTH = 64


class SavedStrategy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    document: dict[str, Any]
    strategy_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    revision: int = Field(ge=1)
    created_at: int = Field(ge=0)
    updated_at: int = Field(ge=0)
    archived_at: int | None = Field(default=None, ge=0)
    builder: dict[str, Any] | None = None


class SavedStrategiesError(RuntimeError):
    """A typed strategy persistence or validation refusal."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int,
        field_errors: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.field_errors = field_errors


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def csrf_token_for_session(session_token: str) -> str:
    """Derive one stable CSRF token from the high-entropy session cookie.

    The domain separator keeps this digest distinct from the session-token hash.
    The cookie is already the secret, so this needs no second configuration key;
    only the hash of the derived value is persisted.
    """
    return hashlib.sha256(f"strategy-csrf:v1:{session_token}".encode()).hexdigest()


def owner_key(*, wallet: str | None, guest_token: str | None) -> str | None:
    if wallet:
        return f"wallet:{wallet}"
    if guest_token:
        return f"guest:{token_hash(guest_token)}"
    return None


def parse_document(document: object) -> tuple[Strategy, dict[str, Any]]:
    try:
        strategy = parse_strategy(document)
    except ValidationError as exc:
        raise SavedStrategiesError(
            "invalid_strategy",
            "The strategy document does not match strategy/v1.",
            422,
            [{"path": item.path, "message": item.message} for item in format_errors(exc)],
        ) from exc
    canonical = strategy.model_dump(mode="json", by_alias=True)
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    if len(encoded.encode("utf-8")) > MAX_DOCUMENT_BYTES:
        raise SavedStrategiesError(
            "strategy_too_large", "The strategy document exceeds 256 KB.", 413
        )
    return strategy, canonical


def _refuse_builder(message: str, path: str = "builder") -> NoReturn:
    raise SavedStrategiesError(
        "invalid_builder",
        message,
        422,
        [{"path": path, "message": message}],
    )


def _check_json_value(value: object, path: str, depth: int) -> None:
    """Accept only the JSON value types a browser can round-trip.

    Bytes, tuples, sets and non-finite floats reach the store when a caller builds
    the payload in Python, and `json.dumps` would quietly coerce or emit some of
    them. A builder that cannot be read back unchanged is refused here instead.
    """
    if depth > MAX_BUILDER_DEPTH:
        _refuse_builder("The builder payload is nested too deeply.", path)
    if value is None or isinstance(value, (str, bool)):
        return
    if isinstance(value, int):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            _refuse_builder("The builder payload contains a value that is not finite.", path)
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _check_json_value(item, f"{path}[{index}]", depth + 1)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                _refuse_builder("The builder payload has a key that is not text.", path)
            _check_json_value(item, f"{path}.{key}" if path else key, depth + 1)
        return
    _refuse_builder("The builder payload holds a value that is not plain JSON.", path)


def parse_builder(builder: object) -> tuple[dict[str, Any], str]:
    """Validate one versioned builder payload and return it with its JSON text.

    The builder carries the rule-builder screen state and the run settings the
    screen showed. It is stored beside the strategy document and never inside it,
    so changing a form never changes the strategy hash of a historical run.
    """
    if not isinstance(builder, dict):
        _refuse_builder("The builder payload must be a JSON object.")
    if builder.get("schema") != BUILDER_SCHEMA:
        _refuse_builder(
            f"The builder payload must declare schema {BUILDER_SCHEMA}.", "builder.schema"
        )
    _check_json_value(builder, "builder", 0)
    try:
        encoded = json.dumps(
            builder, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
        )
    except (TypeError, ValueError) as exc:
        raise SavedStrategiesError(
            "invalid_builder", "The builder payload is not plain JSON.", 422
        ) from exc
    if len(encoded.encode("utf-8")) > MAX_BUILDER_BYTES:
        raise SavedStrategiesError("builder_too_large", "The builder payload exceeds 32 KB.", 413)
    return json.loads(encoded), encoded


def _decode_builder(raw: object) -> dict[str, Any] | None:
    """Read a stored payload back, failing closed on anything hand-edited."""
    if raw is None:
        return None
    builder, encoded = parse_builder(json.loads(str(raw)))
    if encoded != str(raw):
        raise ValueError("stored builder payload is not canonical")
    return builder


class GuestSession:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def get_or_create(self, token: str | None, *, now: int) -> tuple[str, str, int, bool]:
        with _write_transaction(self._db):
            self._purge_expired(now)
            if token:
                digest = token_hash(token)
                row = self._db.execute(
                    "SELECT expires_at FROM strategy_guest_sessions "
                    "WHERE token_hash = ? AND expires_at > ?",
                    (digest, now),
                ).fetchone()
                if row is not None:
                    csrf_token = csrf_token_for_session(token)
                    self._db.execute(
                        "UPDATE strategy_guest_sessions SET csrf_hash = ? WHERE token_hash = ?",
                        (token_hash(csrf_token), digest),
                    )
                    return token, csrf_token, int(row["expires_at"]), False

            guest_token = secrets.token_urlsafe(32)
            csrf_token = csrf_token_for_session(guest_token)
            expires_at = now + GUEST_TTL_SECONDS
            self._db.execute(
                "INSERT INTO strategy_guest_sessions "
                "(token_hash, csrf_hash, created_at, expires_at) "
                "VALUES (?, ?, ?, ?)",
                (token_hash(guest_token), token_hash(csrf_token), now, expires_at),
            )
            return guest_token, csrf_token, expires_at, True

    def _purge_expired(self, now: int) -> None:
        """Expire guest drafts with their session, without touching historical runs."""
        self._db.execute(
            "DELETE FROM saved_strategies WHERE owner IN ("
            "SELECT 'guest:' || token_hash FROM strategy_guest_sessions WHERE expires_at <= ?"
            ")",
            (now,),
        )
        self._db.execute("DELETE FROM strategy_guest_sessions WHERE expires_at <= ?", (now,))

    def purge_expired(self, *, now: int) -> None:
        """Remove expired guest sessions and only the drafts they owned."""
        with _write_transaction(self._db):
            self._purge_expired(now)

    def csrf_matches(self, token: str, csrf_token: str, *, now: int) -> bool:
        row = self._db.execute(
            "SELECT csrf_hash FROM strategy_guest_sessions WHERE token_hash = ? AND expires_at > ?",
            (token_hash(token), now),
        ).fetchone()
        return row is not None and hmac.compare_digest(
            str(row["csrf_hash"]), token_hash(csrf_token)
        )


class SavedStrategyStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def list(self, owner: str, *, limit: int = 50, offset: int = 0) -> list[SavedStrategy]:
        if not 1 <= limit <= MAX_LIST_LIMIT or offset < 0:
            raise SavedStrategiesError("invalid_pagination", "The requested page is invalid.", 422)
        rows = self._db.execute(
            "SELECT * FROM saved_strategies WHERE owner = ? "
            "ORDER BY updated_at DESC, id LIMIT ? OFFSET ?",
            (owner, limit, offset),
        ).fetchall()
        return [self._read_row(row) for row in rows]

    def get(self, owner: str, strategy_id: str) -> SavedStrategy | None:
        row = self._db.execute(
            "SELECT * FROM saved_strategies WHERE id = ? AND owner = ?",
            (strategy_id, owner),
        ).fetchone()
        return None if row is None else self._read_row(row)

    def create(
        self,
        owner: str,
        document: object,
        *,
        builder: object | None = None,
        now: int | None = None,
    ) -> SavedStrategy:
        strategy, canonical = parse_document(document)
        encoded_builder = None if builder is None else parse_builder(builder)[1]
        timestamp = int(time.time()) if now is None else now
        strategy_id = uuid.uuid4().hex
        encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        encoded_bytes = len(encoded.encode("utf-8"))
        with _write_transaction(self._db):
            self._check_quota(owner, added_bytes=encoded_bytes, added_records=1)
            self._db.execute(
                "INSERT INTO saved_strategies "
                "(id, owner, document_json, strategy_hash, revision, created_at, updated_at, "
                "archived_at, builder_json) "
                "VALUES (?, ?, ?, ?, 1, ?, ?, NULL, ?)",
                (
                    strategy_id,
                    owner,
                    encoded,
                    strategy.strategy_hash(),
                    timestamp,
                    timestamp,
                    encoded_builder,
                ),
            )
            saved = self.get(owner, strategy_id)
            if saved is None:
                self._corrupt()
        return saved

    def update(
        self,
        owner: str,
        strategy_id: str,
        *,
        expected_revision: int,
        document: object | None = None,
        builder: object | None = None,
        archived: bool | None = None,
        now: int | None = None,
    ) -> SavedStrategy:
        """Change the fields supplied, and nothing else.

        `builder` replaces the stored payload whole. An omitted or `null` builder
        leaves the stored payload untouched, the same rule the document follows,
        so a screen that edits only the document cannot drop the builder state.
        A builder-only save still bumps the revision, so a stale screen cannot
        overwrite a newer draft.
        """
        if document is None and builder is None and archived is None:
            raise SavedStrategiesError(
                "empty_update", "Provide a document, builder or archived value.", 422
            )
        strategy: Strategy | None = None
        canonical: dict[str, Any] | None = None
        if document is not None:
            strategy, canonical = parse_document(document)
        encoded_builder = None if builder is None else parse_builder(builder)[1]
        timestamp = int(time.time()) if now is None else now
        encoded_document = (
            None
            if canonical is None
            else json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        )
        digest = None if strategy is None else strategy.strategy_hash()
        archived_value = None if archived is None else int(archived)
        with _write_transaction(self._db):
            if encoded_document is not None:
                current = self._db.execute(
                    "SELECT length(CAST(document_json AS BLOB)) AS document_bytes "
                    "FROM saved_strategies WHERE id = ? AND owner = ? AND revision = ?",
                    (strategy_id, owner, expected_revision),
                ).fetchone()
                if current is not None:
                    self._check_quota(
                        owner,
                        added_bytes=len(encoded_document.encode("utf-8")),
                        replaced_bytes=int(current["document_bytes"]),
                    )
            changed = self._db.execute(
                "UPDATE saved_strategies SET updated_at = ?, revision = revision + 1, "
                "document_json = COALESCE(?, document_json), "
                "strategy_hash = COALESCE(?, strategy_hash), "
                "builder_json = COALESCE(?, builder_json), "
                "archived_at = CASE WHEN ? IS NULL THEN archived_at "
                "WHEN ? = 1 THEN COALESCE(archived_at, ?) ELSE NULL END "
                "WHERE id = ? AND owner = ? AND revision = ?",
                (
                    timestamp,
                    encoded_document,
                    digest,
                    encoded_builder,
                    archived_value,
                    archived_value,
                    timestamp,
                    strategy_id,
                    owner,
                    expected_revision,
                ),
            ).rowcount
            if changed != 1:
                self._raise_missing_or_stale(owner, strategy_id, expected_revision)
            saved = self.get(owner, strategy_id)
            if saved is None:
                self._corrupt()
        return saved

    def _check_quota(
        self,
        owner: str,
        *,
        added_bytes: int,
        replaced_bytes: int = 0,
        added_records: int = 0,
    ) -> None:
        row = self._db.execute(
            "SELECT COUNT(*) AS draft_count, "
            "COALESCE(SUM(length(CAST(document_json AS BLOB))), 0) AS document_bytes "
            "FROM saved_strategies WHERE owner = ?",
            (owner,),
        ).fetchone()
        assert row is not None
        draft_count = int(row["draft_count"])
        document_bytes = int(row["document_bytes"]) - replaced_bytes + added_bytes
        if draft_count + added_records > MAX_SAVED_STRATEGIES:
            raise SavedStrategiesError(
                "strategy_quota_exceeded",
                "This owner has reached the 100 saved-draft limit, including archived drafts.",
                409,
            )
        if document_bytes > MAX_TOTAL_DOCUMENT_BYTES:
            raise SavedStrategiesError(
                "strategy_quota_exceeded",
                "This owner has reached the 4 MiB saved-draft storage limit.",
                409,
            )

    def delete(self, owner: str, strategy_id: str, *, expected_revision: int) -> None:
        changed = self._db.execute(
            "DELETE FROM saved_strategies WHERE id = ? AND owner = ? AND revision = ?",
            (strategy_id, owner, expected_revision),
        ).rowcount
        if changed != 1:
            self._raise_missing_or_stale(owner, strategy_id, expected_revision)

    def _raise_missing_or_stale(self, owner: str, strategy_id: str, expected_revision: int) -> None:
        row = self._db.execute(
            "SELECT revision FROM saved_strategies WHERE id = ? AND owner = ?",
            (strategy_id, owner),
        ).fetchone()
        if row is None:
            raise SavedStrategiesError("not_found", "No saved strategy with that id.", 404)
        raise SavedStrategiesError(
            "revision_conflict",
            f"This strategy is now at revision {int(row['revision'])}; reload it before saving.",
            409,
        )

    @staticmethod
    def _read_row(row: sqlite3.Row) -> SavedStrategy:
        try:
            raw_document = json.loads(str(row["document_json"]))
            strategy, canonical = parse_document(raw_document)
            if strategy.strategy_hash() != str(row["strategy_hash"]):
                raise ValueError("stored strategy hash does not match its document")
            if canonical != raw_document:
                raise ValueError("stored strategy document is not canonical")
            return SavedStrategy(
                id=str(row["id"]),
                document=canonical,
                strategy_hash=str(row["strategy_hash"]),
                revision=int(row["revision"]),
                created_at=int(row["created_at"]),
                updated_at=int(row["updated_at"]),
                archived_at=None if row["archived_at"] is None else int(row["archived_at"]),
                builder=_decode_builder(row["builder_json"]),
            )
        except (
            ValueError,
            TypeError,
            json.JSONDecodeError,
            ValidationError,
            SavedStrategiesError,
        ) as exc:
            raise SavedStrategiesError(
                "corrupt_saved_strategy",
                "A saved strategy failed its integrity check and cannot be trusted.",
                500,
            ) from exc

    @staticmethod
    def _corrupt() -> NoReturn:
        raise SavedStrategiesError(
            "corrupt_saved_strategy", "The saved strategy could not be read back.", 500
        )


@contextmanager
def _write_transaction(connection: sqlite3.Connection) -> Iterator[None]:
    """Serialize quota checks with the write they authorise."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
    except Exception:
        connection.execute("ROLLBACK")
        raise
    else:
        connection.execute("COMMIT")
