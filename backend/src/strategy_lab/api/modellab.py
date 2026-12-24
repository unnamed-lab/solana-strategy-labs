"""Model Lab API: datasets, experiments, jobs and the model registry.

Reads are owner-scoped through the shared run identity; writes additionally
require sign-in in restricted mode and pass the same mutation guard as run
creation. Simulation only: nothing here places an order or promotes a model
without the explicit transition call and its recorded reason.
"""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from strategy_lab.api.deps import ConnectionDep, SettingsDep
from strategy_lab.api.errors import ApiError
from strategy_lab.api.run_access import GUEST_COOKIE_NAME, run_identity
from strategy_lab.api.strategies import _mutation_guard
from strategy_lab.modellab.store import (
    ModelLabStoreError,
    current_champion,
    enqueue_job,
    get_experiment,
    initialise,
    list_datasets,
    list_experiments,
    list_jobs,
    list_models,
    transition_model,
)

__all__ = ["router"]

router = APIRouter(prefix="/api/modellab", tags=["modellab"])

ANONYMOUS_OWNER = "anonymous"


class TransitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    action: Literal["promote", "rollback", "reject", "archive", "deprecate"]
    reason: str = Field(min_length=1, max_length=500)


class EnqueueJobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    work: dict[str, Any] = Field(default_factory=dict)
    deadline_seconds: int = Field(default=3600, ge=60, le=86_400)
    nonce: str = Field(min_length=1, max_length=120)


def _owner(
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    *,
    write: bool = False,
) -> str:
    identity = run_identity(request, connection, settings)
    if settings.restricted and identity is None:
        raise ApiError(401, "login_required", "Sign in to use the Model Lab.")
    if identity is None:
        return ANONYMOUS_OWNER
    if write and settings.restricted and identity.owner.startswith("guest:"):
        raise ApiError(401, "login_required", "Sign in with Solana to change models.")
    # Unrestricted local workspaces collapse guest sessions onto the shared
    # anonymous owner, matching how the CSRF fetch itself creates a guest
    # session. Restricted mode above keeps guest and wallet owners apart.
    if not settings.restricted and identity.owner.startswith("guest:"):
        return ANONYMOUS_OWNER
    return identity.owner


def _guard_write(
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    owner: str,
    csrf_token: str | None,
) -> None:
    if owner != ANONYMOUS_OWNER or GUEST_COOKIE_NAME in request.cookies:
        principal = _mutation_guard(request, connection, settings, csrf_token)
        if settings.restricted and principal != f"wallet:{owner}":
            raise ApiError(403, "session_changed", "Sign in again before submitting.")


def _experiment_document(record: Any) -> dict[str, Any]:
    return {
        "experimentId": record.experiment_id,
        "owner": record.owner,
        "datasetHash": record.dataset_hash,
        "state": record.state.value,
        "document": record.document,
        "metrics": record.metrics,
        "failureReason": record.failure_reason,
        "createdAt": record.created_at,
        "updatedAt": record.updated_at,
    }


def _model_document(record: Any) -> dict[str, Any]:
    return {
        "modelId": record.model_id,
        "owner": record.owner,
        "experimentId": record.experiment_id,
        "family": record.family,
        "artifactHash": record.artifact_hash,
        "state": record.state.value,
        "evaluation": record.evaluation,
        "createdAt": record.created_at,
        "updatedAt": record.updated_at,
    }


@router.get("/overview")
def overview(request: Request, connection: ConnectionDep, settings: SettingsDep) -> dict[str, Any]:
    """Counts and champions for the Model Lab home. Simulation only."""
    initialise(connection)
    owner = _owner(request, connection, settings)
    datasets = list_datasets(connection, limit=200)
    experiments = list_experiments(connection, owner, limit=200)
    jobs = list_jobs(connection, owner, limit=200)
    families = [
        str(row[0])
        for row in connection.execute(
            "SELECT DISTINCT family FROM ml_models WHERE owner=? ORDER BY family", (owner,)
        ).fetchall()
    ]
    champions = []
    for family in families:
        champion = current_champion(connection, owner, family)
        if champion is not None:
            champions.append(_model_document(champion))

    def counts(values: Any, attr: str) -> dict[str, int]:
        result: dict[str, int] = {}
        for value in values:
            key = str(getattr(value, attr).value)
            result[key] = result.get(key, 0) + 1
        return result

    return {
        "simulationOnly": True,
        "owner": owner,
        "datasets": {"count": len(datasets), "latest": datasets[:5]},
        "experiments": {"count": len(experiments), "byState": counts(experiments, "state")},
        "jobs": {"count": len(jobs), "byState": counts(jobs, "state")},
        "families": families,
        "champions": champions,
    }


@router.get("/datasets")
def datasets(
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    initialise(connection)
    _owner(request, connection, settings)
    return {"datasets": list_datasets(connection, limit=limit)}


@router.get("/experiments")
def experiments(
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    initialise(connection)
    owner = _owner(request, connection, settings)
    records = list_experiments(connection, owner, limit=limit)
    return {"experiments": [_experiment_document(record) for record in records]}


@router.get("/experiments/{experiment_id}")
def experiment_detail(
    experiment_id: str,
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    initialise(connection)
    owner = _owner(request, connection, settings)
    record = get_experiment(connection, owner, experiment_id)
    if record is None:
        raise ApiError(404, "experiment_not_found", "No such experiment for this account.")
    jobs = [
        job for job in list_jobs(connection, owner, limit=200) if job.experiment_id == experiment_id
    ]
    return {
        "experiment": _experiment_document(record),
        "jobs": [
            {
                "jobId": job.job_id,
                "state": job.state.value,
                "createdAt": job.created_at,
                "deadline": job.deadline,
                "failureReason": job.failure_reason,
            }
            for job in jobs
        ],
    }


@router.get("/jobs")
def jobs(
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    initialise(connection)
    owner = _owner(request, connection, settings)
    return {
        "jobs": [
            {
                "jobId": job.job_id,
                "experimentId": job.experiment_id,
                "state": job.state.value,
                "createdAt": job.created_at,
                "deadline": job.deadline,
                "failureReason": job.failure_reason,
            }
            for job in list_jobs(connection, owner, limit=limit)
        ]
    }


@router.get("/models")
def models(
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    family: str = Query(default="signal-quality", min_length=1, max_length=80),
) -> dict[str, Any]:
    initialise(connection)
    owner = _owner(request, connection, settings)
    records = list_models(connection, owner, family)
    champion = current_champion(connection, owner, family)
    return {
        "family": family,
        "models": [_model_document(record) for record in records],
        "champion": None if champion is None else _model_document(champion),
    }


@router.post("/models/{model_id}/transition")
def model_transition(
    model_id: str,
    body: TransitionRequest,
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    x_strategy_csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, Any]:
    """Promote, roll back, reject, archive or deprecate a model. Reason required."""
    initialise(connection)
    owner = _owner(request, connection, settings, write=True)
    _guard_write(request, connection, settings, owner, x_strategy_csrf)
    try:
        state = transition_model(
            connection,
            owner=owner,
            model_id=model_id,
            action=body.action,
            reason=body.reason,
            now=int(time.time()),
        )
    except ModelLabStoreError as exc:
        raise ApiError(422, "model_transition_refused", str(exc)) from exc
    return {"modelId": model_id, "state": state.value}


@router.post("/experiments/{experiment_id}/jobs")
def enqueue_training_job(
    experiment_id: str,
    body: EnqueueJobRequest,
    request: Request,
    connection: ConnectionDep,
    settings: SettingsDep,
    x_strategy_csrf: Annotated[str | None, Header(alias="X-Strategy-CSRF")] = None,
) -> dict[str, Any]:
    """Queue bounded training work for the worker executor."""
    initialise(connection)
    owner = _owner(request, connection, settings, write=True)
    _guard_write(request, connection, settings, owner, x_strategy_csrf)
    now = int(time.time())
    try:
        job_id = enqueue_job(
            connection,
            owner=owner,
            experiment_id=experiment_id,
            work=body.work,
            nonce=body.nonce,
            deadline=now + body.deadline_seconds,
            now=now,
        )
    except ModelLabStoreError as exc:
        raise ApiError(422, "job_refused", str(exc)) from exc
    return {"jobId": job_id, "experimentId": experiment_id, "state": "queued"}
