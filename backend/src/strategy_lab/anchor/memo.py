"""The memo an anchor transaction carries, and the rules for reading it back.

A memo is the only thing the chain needs to hold: a short string that names a run
and the first 32 hex characters of its result hash. Nothing about the strategy,
the account or the pools goes on chain, so the transaction is cheap and publishes
nothing a user would not publish in a screenshot.

The program id is SPL Memo v2, confirmed against the Solana cookbook and the
memo program's own docs on 7 Dec: `MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr`.
The v1 id exists for legacy transactions and is not used here.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "MEMO_PROGRAM_ID",
    "MemoError",
    "ParsedMemo",
    "build_memo",
    "parse_memo",
]

MEMO_PROGRAM_ID = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"
PREFIX = "sslab"
VERSION = "v1"
RUN_PREFIX_LENGTH = 12
HASH_PREFIX_LENGTH = 32
_PARTS = 4


class MemoError(RuntimeError):
    """A memo this application would not have written."""


@dataclass(frozen=True, slots=True)
class ParsedMemo:
    run_prefix: str
    hash_prefix: str

    def matches_hash(self, result_hash: str) -> bool:
        return result_hash.startswith(self.hash_prefix)

    def matches_run(self, run_id: str) -> bool:
        return run_id.startswith(self.run_prefix)


def build_memo(*, run_id: str, result_hash: str) -> str:
    """Deterministic, short, and checkable against the stored run.

    The same run always produces the same memo, so a signature can be checked
    later without trusting anything the server remembers.
    """
    if not run_id or not result_hash:
        raise MemoError("an anchor memo needs a run id and a result hash")
    if len(result_hash) != 64:
        raise MemoError(f"a result hash is 64 hex characters, and this one is {len(result_hash)}")
    return ":".join(
        [
            PREFIX,
            VERSION,
            run_id[:RUN_PREFIX_LENGTH],
            result_hash[:HASH_PREFIX_LENGTH],
        ]
    )


def parse_memo(text: str) -> ParsedMemo:
    """Read a memo written by `build_memo` and nothing else."""
    parts = text.strip().split(":")
    if len(parts) != _PARTS or parts[0] != PREFIX or parts[1] != VERSION:
        raise MemoError(f"this transaction's memo is not one of ours: {text.strip()[:64]!r}")
    run_prefix, hash_prefix = parts[2], parts[3]
    if len(run_prefix) != RUN_PREFIX_LENGTH or not run_prefix.startswith("run_"):
        raise MemoError("the memo's run id is malformed")
    if len(hash_prefix) != HASH_PREFIX_LENGTH or any(
        character not in "0123456789abcdef" for character in hash_prefix
    ):
        raise MemoError("the memo's result hash is not lowercase hex")
    return ParsedMemo(run_prefix=run_prefix, hash_prefix=hash_prefix)
