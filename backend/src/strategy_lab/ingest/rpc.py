"""One JSON-RPC call to a Solana node, and the memo it carries.

The only thing this app asks a node is "show me this transaction". There is no
send, no keypair, no wallet adapter and no swap program anywhere in the package:
a transaction exists because the user's wallet built it in their browser, and the
server's whole role is to read it back.

The URL is the configured one. A request for a cluster the deployment is not
configured for is refused rather than quietly pointed at a public endpoint,
because an outbound call to a host nobody allowlisted is how a demo becomes a
proxy.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from strategy_lab.anchor.memo import MEMO_PROGRAM_ID, MemoError, parse_memo

__all__ = ["CLUSTERS", "MemoTransaction", "RpcError", "RpcNotFound", "SolanaRpc"]

CLUSTERS = {"devnet": "devnet", "mainnet-beta": "mainnet-beta"}
_TIMEOUT_SECONDS = 20.0


class RpcError(RuntimeError):
    """The node could not answer, or answered with something unusable."""


class RpcNotFound(RpcError):
    """The node has no confirmed transaction with that signature.

    Separated from the other refusals because "not there yet" is an answer a page
    can show as a plain no, while "that transaction has no memo" is a mistake the
    user has to fix.
    """


@dataclass(frozen=True, slots=True)
class MemoTransaction:
    signature: str
    memo: str
    slot: int | None
    block_time: int | None
    # The account that paid for the transaction, which is the one whose signature
    # authorised it. An anchor is attributed to a wallet, so the caller has to
    # prove it is that wallet.
    payer: str | None = None


class SolanaRpc:
    def __init__(
        self,
        url: str,
        *,
        cluster: str,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if cluster not in CLUSTERS:
            raise RpcError(f"unknown cluster {cluster!r}; use devnet or mainnet-beta")
        if not url:
            raise RpcError("no Solana RPC URL is configured")
        self._url = url
        self._cluster = cluster
        self._client = client

    @property
    def cluster(self) -> str:
        return self._cluster

    async def get_memo(self, signature: str) -> MemoTransaction:
        """Fetch a confirmed transaction and return its memo, or explain why not."""
        if not signature or len(signature) < 32:
            raise RpcError("that is not a transaction signature")
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getTransaction",
            "params": [
                signature,
                {
                    "encoding": "jsonParsed",
                    "commitment": "confirmed",
                    "maxSupportedTransactionVersion": 0,
                },
            ],
        }
        body = await self._post(payload)
        result = body.get("result")
        if not isinstance(result, dict):
            raise RpcNotFound(
                "the node has no confirmed transaction with that signature yet. "
                "If you just sent it, wait a few seconds and try again."
            )
        meta = result.get("meta")
        if isinstance(meta, dict) and meta.get("err") is not None:
            raise RpcError("that transaction failed on chain, so it proves nothing")
        memo = _find_memo(result)
        if memo is None:
            raise RpcError(
                "that transaction carries no memo, so it cannot anchor a run. "
                "Send the memo instruction the prepare step gave you."
            )
        try:
            parse_memo(memo)
        except MemoError as exc:
            raise RpcError(str(exc)) from exc
        return MemoTransaction(
            signature=signature,
            memo=memo,
            slot=_as_int(result.get("slot")),
            block_time=_as_int(result.get("blockTime")),
            payer=_fee_payer(result),
        )

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        own_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=_TIMEOUT_SECONDS)
        try:
            response = await client.post(self._url, json=payload)
        except httpx.HTTPError as exc:
            raise RpcError(
                "the Solana node did not answer. The signature is still valid; try again."
            ) from exc
        finally:
            if own_client:
                await client.aclose()
        if response.status_code >= 400:
            raise RpcError(f"the Solana node answered {response.status_code}")
        try:
            body = response.json()
        except ValueError as exc:
            raise RpcError("the Solana node answered with something that is not JSON") from exc
        if not isinstance(body, dict):
            raise RpcError("the Solana node answered with an unexpected shape")
        error = body.get("error")
        if isinstance(error, dict):
            raise RpcError(f"the Solana node refused the request: {error.get('message')}")
        return body


def _find_memo(result: dict[str, Any]) -> str | None:
    """The memo instruction, wherever the encoding put it."""
    transaction = result.get("transaction")
    message = transaction.get("message") if isinstance(transaction, dict) else None
    instructions = message.get("instructions") if isinstance(message, dict) else None
    found = _memo_in(instructions)
    if found is not None:
        return found
    meta = result.get("meta")
    inner_groups = meta.get("innerInstructions") if isinstance(meta, dict) else None
    if isinstance(inner_groups, list):
        for group in inner_groups:
            inner = group.get("instructions") if isinstance(group, dict) else None
            found = _memo_in(inner)
            if found is not None:
                return found
    return None


def _fee_payer(result: dict[str, Any]) -> str | None:
    """The first account key, which is the fee payer of a Solana transaction."""
    transaction = result.get("transaction")
    message = transaction.get("message") if isinstance(transaction, dict) else None
    keys = message.get("accountKeys") if isinstance(message, dict) else None
    if not isinstance(keys, list) or not keys:
        return None
    first = keys[0]
    if isinstance(first, dict):
        pubkey = first.get("pubkey")
        return pubkey if isinstance(pubkey, str) else None
    return first if isinstance(first, str) else None


def _memo_in(instructions: object) -> str | None:
    if not isinstance(instructions, list):
        return None
    for instruction in instructions:
        if not isinstance(instruction, dict):
            continue
        if instruction.get("programId") != MEMO_PROGRAM_ID:
            continue
        parsed = instruction.get("parsed")
        if isinstance(parsed, str) and parsed:
            return parsed
    return None


def _as_int(value: object) -> int | None:
    return int(value) if isinstance(value, int) else None
