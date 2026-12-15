"""Anchor prepare, confirm and verify.

The three steps are deliberately separate:

- `prepare` returns the memo. The browser builds one memo instruction with it,
  the wallet signs and sends, and the server never sees a key.
- `confirm` reads the transaction back from the node and stores the signature
  only if the memo is there and matches the run. A stored anchor is therefore a
  confirmed fact, not a claim.
- `verify` is public and recomputes the stored result. A proof page whose answer
  depends on being signed in is not a proof page.

Prepare and confirm require a signed-in address, because an anchor is a public
statement attributed to a wallet. Verify never does.
"""

from __future__ import annotations

import time
from typing import Annotated, Any

from fastapi import APIRouter, Path, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from strategy_lab.anchor import MEMO_PROGRAM_ID, AnchorStore, build_memo, parse_memo
from strategy_lab.api.auth import signed_in
from strategy_lab.api.deps import CacheDep, ConnectionDep, SettingsDep, StoreDep
from strategy_lab.api.errors import ApiError
from strategy_lab.engine.reproduce import reproduce_run
from strategy_lab.ingest.rpc import (
    CLUSTERS,
    MemoTransaction,
    RpcError,
    RpcNotFound,
    SolanaRpc,
)

__all__ = ["router"]

router = APIRouter(prefix="/api/anchor", tags=["anchor"])

EXPLORER = "https://explorer.solana.com/tx/{signature}?cluster={cluster}"


def _now() -> int:
    return int(time.time())


class PrepareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str = Field(min_length=1)
    cluster: str = Field(default="devnet", pattern="^(devnet|mainnet-beta)$")


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str = Field(min_length=1)
    signature: str = Field(min_length=32, max_length=128)
    cluster: str = Field(default="devnet", pattern="^(devnet|mainnet-beta)$")


@router.post("/prepare")
def prepare(
    body: PrepareRequest,
    request: Request,
    connection: ConnectionDep,
    store: StoreDep,
) -> dict[str, Any]:
    """The memo to put in one SPL Memo instruction."""
    _require_signed_in(request, connection)
    stored = store.get(body.run_id)
    if stored is None:
        raise ApiError(404, "not_found", f"No run with id {body.run_id}.")
    memo = build_memo(run_id=stored.run_id, result_hash=stored.manifest.result_hash)
    return {
        "run_id": stored.run_id,
        "memo": memo,
        "memo_program_id": MEMO_PROGRAM_ID,
        "cluster": body.cluster,
        "result_hash": stored.manifest.result_hash,
    }


@router.post("/confirm")
async def confirm(
    body: ConfirmRequest,
    request: Request,
    settings: SettingsDep,
    connection: ConnectionDep,
    store: StoreDep,
) -> dict[str, Any]:
    """Read the transaction back before believing anything about it."""
    address = _require_signed_in(request, connection)
    stored = store.get(body.run_id)
    if stored is None:
        raise ApiError(404, "not_found", f"No run with id {body.run_id}.")

    expected = build_memo(run_id=stored.run_id, result_hash=stored.manifest.result_hash)
    transaction = await _read_transaction(settings, cluster=body.cluster, signature=body.signature)
    if transaction.memo != expected:
        raise ApiError(
            409,
            "memo_mismatch",
            (
                "That transaction's memo is not this run's. It anchors a different result, "
                "or the memo was edited before it was sent."
            ),
        )
    if transaction.payer != address:
        raise ApiError(
            403,
            "not_your_transaction",
            (
                "That transaction was not paid for by the wallet you are signed in as. An "
                "anchor is attributed to the wallet that sent it, so sign in with that wallet "
                "or send your own memo."
                if transaction.payer is not None
                else "The node did not say which wallet paid for that transaction, so it "
                "cannot be attributed. Try again once it is confirmed."
            ),
        )
    anchored = AnchorStore(connection).save(
        run_id=stored.run_id,
        cluster=body.cluster,
        signature=body.signature,
        memo=transaction.memo,
        address=address,
        now=_now(),
    )
    if anchored is None:
        existing = AnchorStore(connection).get(stored.run_id, cluster=body.cluster)
        who = "another wallet" if existing is None else (existing.address or "another wallet")
        raise ApiError(
            409,
            "already_anchored",
            (
                f"This run is already anchored on {body.cluster} by {who}. An anchor is "
                "written once, so the attribution and the timestamp cannot be rewritten."
            ),
        )
    return {
        "run_id": anchored.run_id,
        "signature": anchored.signature,
        "cluster": anchored.cluster,
        "confirmed_at": anchored.anchored_at,
    }


@router.get("/verify/{signature}")
async def verify(
    signature: Annotated[
        str, Path(min_length=32, max_length=128, pattern="^[1-9A-HJ-NP-Za-km-z]+$")
    ],
    settings: SettingsDep,
    connection: ConnectionDep,
    store: StoreDep,
    cache: CacheDep,
    cluster: Annotated[str, Query(pattern="^(devnet|mainnet-beta)$")] = "devnet",
) -> dict[str, Any]:
    """Recompute the run a signature names, and say whether the chain agrees."""
    explorer = EXPLORER.format(signature=signature, cluster=cluster)
    try:
        transaction = await _read_transaction(settings, cluster=cluster, signature=signature)
    except ApiError as exc:
        if exc.status_code == 404:
            # The chain has no such transaction yet. That is a "no", not an error
            # page: the proof is simply not there.
            return _unmatched(signature=signature, cluster=cluster, explorer=explorer)
        raise

    memo = parse_memo(transaction.memo)
    candidates = store.find_by_result_hash_prefix(memo.hash_prefix)
    if not candidates:
        return _unmatched(
            signature=signature,
            cluster=cluster,
            explorer=explorer,
            memo=transaction.memo,
        )

    run_id, stored_hash, _started = next(
        (item for item in candidates if memo.matches_run(item[0])), candidates[0]
    )
    report = reproduce_run(run_id, store=store, cache=cache)
    match = (
        memo.matches_hash(stored_hash)
        and memo.matches_run(run_id)
        and report.ok
        and report.recomputed_hash == stored_hash
    )
    return {
        "signature": signature,
        "cluster": cluster,
        "run_id": run_id,
        "memo": transaction.memo,
        "stored_hash": stored_hash,
        "recomputed_hash": report.recomputed_hash,
        "match": match,
        "explorer_url": explorer,
    }


def _unmatched(
    *,
    signature: str,
    cluster: str,
    explorer: str,
    memo: str | None = None,
) -> dict[str, Any]:
    return {
        "signature": signature,
        "cluster": cluster,
        "run_id": None,
        "memo": memo,
        "stored_hash": None,
        "recomputed_hash": None,
        "match": False,
        "explorer_url": explorer,
    }


async def _read_transaction(
    settings: SettingsDep, *, cluster: str, signature: str
) -> MemoTransaction:
    if cluster not in CLUSTERS:
        raise ApiError(422, "validation_error", "cluster must be devnet or mainnet-beta")
    if cluster != settings.solana_network:
        raise ApiError(
            409,
            "cluster_not_configured",
            (
                f"This deployment is configured for {settings.solana_network}, not {cluster}. "
                "Set SOLANA_NETWORK and SOLANA_RPC_URL for the cluster you want to anchor on."
            ),
        )
    try:
        rpc = SolanaRpc(settings.solana_rpc_url, cluster=cluster)
        return await rpc.get_memo(signature)
    except RpcNotFound as exc:
        raise ApiError(404, "not_found", str(exc)) from exc
    except RpcError as exc:
        raise ApiError(409, "transaction_unusable", str(exc)) from exc


def _require_signed_in(request: Request, connection: ConnectionDep) -> str:
    address = signed_in(request, connection)
    if address is None:
        raise ApiError(
            401,
            "signed_out",
            "Sign in with your wallet first: an anchor is attributed to the address that sent it.",
        )
    return address
