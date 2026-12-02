"""FastAPI surface.

Only health and read-only diagnostics exist so far. Runs, paper sessions and
anchoring arrive with the engine, and each one is scoped to a wallet.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from strategy_lab import __version__
from strategy_lab.config import get_settings

app = FastAPI(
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
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["content-type"],
)


@app.get("/api/health")
def health() -> dict[str, object]:
    settings = get_settings()
    return {
        "status": "ok",
        "version": __version__,
        "simulationOnly": True,
        "dataKeyConfigured": settings.has_api_key,
        "network": settings.solana_network,
    }
