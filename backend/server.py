"""Vercel entrypoint for the backend service.

Vercel runs the FastAPI service from this module (`entrypoint: "server:app"`
in the root ``vercel.json``). The package uses a ``src`` layout, so the
layout directory is put on the path before importing the application. Local
development does not use this file: ``pnpm api`` runs uvicorn against
``strategy_lab.api.app:app`` with the package installed by ``pnpm setup``.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from strategy_lab.api.app import app

__all__ = ["app"]
