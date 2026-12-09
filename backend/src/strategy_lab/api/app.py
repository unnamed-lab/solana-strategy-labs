"""FastAPI surface.

One app, three route modules: the reference reads (health, the indicator
registry, universes and pools), the run registry and, later, paper sessions and
anchoring.

Every route answers in the shape the web contract validates, and every failure
answers in the contract's error envelope rather than FastAPI's default
`{"detail": ...}`, because a screen that cannot show why a request failed is a
screen that blames the user.

Simulation only: no route places an order, holds a venue key or signs anything
the user did not build in their own wallet.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from strategy_lab import __version__
from strategy_lab.api.anchor import router as anchor_router
from strategy_lab.api.auth import router as auth_router
from strategy_lab.api.errors import ApiError, api_error_handler, validation_error_handler
from strategy_lab.api.markets import router as markets_router
from strategy_lab.api.paper import router as paper_router
from strategy_lab.api.reference import router as reference_router
from strategy_lab.api.replay import router as replay_router
from strategy_lab.api.runs import router as runs_router
from strategy_lab.api.security import (
    BodySizeMiddleware,
    RateLimiter,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
)
from strategy_lab.api.strategies import router as strategies_router
from strategy_lab.config import get_settings
from strategy_lab.store import connect


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Create and migrate the database once, at boot.

    The schema is applied here rather than on the first request, so the health
    probe can open the database read-only and a fresh volume still comes up
    healthy. A probe that had to create the file it checks would be a probe that
    changes the thing it is measuring.
    """
    connection = connect(get_settings().db_file)
    connection.close()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Solana Strategy Lab",
    version=__version__,
    description=(
        "Survivorship-bias-free backtesting and paper trading for Solana pools. "
        "Simulation only: no live orders, ever."
    ),
)


def _allowed_origins() -> list[str]:
    return [get_settings().web_origin]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["content-type", "x-strategy-csrf"],
)

_limiter = RateLimiter()
app.add_middleware(BodySizeMiddleware)
app.add_middleware(
    SecurityHeadersMiddleware,
    secure=get_settings().web_origin.startswith("https://"),
)
app.add_middleware(
    RateLimitMiddleware,
    limiter=_limiter,
    trust_proxy=get_settings().trust_proxy,
)

app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

app.include_router(reference_router)
app.include_router(markets_router)
app.include_router(runs_router)
app.include_router(replay_router)
app.include_router(paper_router)
app.include_router(auth_router)
app.include_router(anchor_router)
app.include_router(strategies_router)
