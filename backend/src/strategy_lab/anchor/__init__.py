"""Onchain anchoring: a memo transaction that names a run and its result hash.

The chain stores nothing but a short string. The proof is that the string is
there, that it was signed, and that it still matches the stored result when the
verify page recomputes it.

Nothing in this package can sign, send or hold a key.
"""

from strategy_lab.anchor.memo import (
    MEMO_PROGRAM_ID,
    MemoError,
    ParsedMemo,
    build_memo,
    parse_memo,
)
from strategy_lab.anchor.store import AnchoredRun, AnchorStore

__all__ = [
    "MEMO_PROGRAM_ID",
    "AnchorStore",
    "AnchoredRun",
    "MemoError",
    "ParsedMemo",
    "build_memo",
    "parse_memo",
]
