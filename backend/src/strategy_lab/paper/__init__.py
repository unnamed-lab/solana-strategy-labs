"""Paper trading: the same engine, folded over live closed bars.

A session owns a snapshot of its own bars, so re-seeding the shared cache cannot
rewrite its history, and it recomputes the fold on every tick rather than
carrying incremental indicator state. The engine is a pure fold with no
randomness, so recomputing it is the same function the backtester runs, which is
what makes "a restart changes nothing" and "a replay matches exactly" true by
construction instead of by careful bookkeeping.

Nothing in this package places an order, holds a venue key or reads a clock the
caller did not supply.
"""

from strategy_lab.paper.models import PaperConfig, PaperSession, PaperStatus, session_id
from strategy_lab.paper.service import (
    PaperError,
    SessionStart,
    VerifyReport,
    create_session,
    kill_session,
    pause_session,
    resume_session,
    verify_session,
)
from strategy_lab.paper.store import PaperExists, PaperStore

__all__ = [
    "PaperConfig",
    "PaperError",
    "PaperExists",
    "PaperSession",
    "PaperStatus",
    "PaperStore",
    "SessionStart",
    "VerifyReport",
    "create_session",
    "kill_session",
    "pause_session",
    "resume_session",
    "session_id",
    "verify_session",
]
