"""Authorised, cache-only replay reads. There is no preparation endpoint."""

from __future__ import annotations

import sqlite3
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query, Request, Response

from strategy_lab.api.deps import ReadConnectionDep, SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.api.run_access import JUDGE_OWNER, run_identity
from strategy_lab.engine.replaystore import ReplayError, ReplayStore

router = APIRouter(prefix="/api/runs", tags=["replay"])
RunId = Annotated[str, Path(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")]
ArtifactHash = Annotated[str, Query(min_length=64, max_length=64, pattern=r"^[a-f0-9]{64}$")]


def _authorise(
    request: Request, run_id: str, connection: ReadConnectionDep, settings: SettingsDep
) -> dict[str, str]:
    row = connection.execute("SELECT owner FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise ApiError(404, "not_found", "No accessible replay was found for this run.")
    if run_id in settings.replay_public_run_ids:
        return {"x-replay-access": "public"}
    identity = run_identity(request, connection, settings)
    judge_readable = identity is not None and identity.owner == JUDGE_OWNER
    if (
        row["owner"] is None
        or identity is None
        or (identity.owner != row["owner"] and not judge_readable)
    ):
        # Do not disclose whether a private, unowned or unknown run exists.
        raise ApiError(404, "not_found", "No accessible replay was found for this run.")
    return {
        "x-replay-access": "private",
        "x-replay-session-expires-at": str(identity.expires_at),
    }


def _error(exc: ReplayError) -> ApiError:
    if exc.reason == "invalidRange":
        return ApiError(
            422, "invalid_range", "Use a descriptor chunk start and a sufficient limit."
        )
    if exc.reason == "artifactMismatch":
        return ApiError(409, "artifact_mismatch", "Reload the replay descriptor before continuing.")
    return ApiError(
        409,
        "replay_unavailable",
        "This replay cannot be read safely. Return to the run or reload its descriptor.",
        [{"path": "replay", "message": exc.reason}],
    )


@router.get("/{run_id}/replay/v1")
def descriptor(
    run_id: RunId,
    request: Request,
    response: Response,
    connection: ReadConnectionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    try:
        response.headers.update(_authorise(request, run_id, connection, settings))
        return ReplayStore(connection).descriptor(run_id)
    except ReplayError as exc:
        raise _error(exc) from exc
    except sqlite3.Error as exc:
        raise ApiError(
            503, "replay_unavailable", "Replay storage is temporarily unavailable."
        ) from exc


@router.get("/{run_id}/replay/v1/frames", response_model=None)
def frames(
    run_id: RunId,
    request: Request,
    response: Response,
    connection: ReadConnectionDep,
    settings: SettingsDep,
    artifact_hash: ArtifactHash,
    start: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=256)] = 256,
    format: Annotated[Literal["json", "canonical"], Query()] = "json",
) -> dict[str, Any] | Response:
    try:
        access_headers = _authorise(request, run_id, connection, settings)
        store = ReplayStore(connection)
        if format == "canonical":
            return Response(
                content=store.frame_bytes(
                    run_id, artifact_hash=artifact_hash, start=start, limit=limit
                ),
                media_type="application/vnd.strategy-lab.replay-content.v1+json",
                headers={**access_headers, "cache-control": "no-store"},
            )
        response.headers.update(access_headers)
        return store.frames(run_id, artifact_hash=artifact_hash, start=start, limit=limit)
    except ReplayError as exc:
        raise _error(exc) from exc
    except sqlite3.Error as exc:
        raise ApiError(
            503, "replay_unavailable", "Replay storage is temporarily unavailable."
        ) from exc
