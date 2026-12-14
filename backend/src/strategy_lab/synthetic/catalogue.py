"""Coverage is derived from the actual specification library, never a second list."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def coverage() -> dict[str, Any]:
    path = (
        Path(__file__).resolve().parents[4]
        / "docs/knowledge-base/price-action/pattern-catalogue.json"
    )
    raw = path.read_bytes()
    document = json.loads(raw)
    rows = []
    for entry in document["patterns"]:
        supported = entry["id"] in {"breakout", "swing_high", "swing_low"}
        rows.append(
            {
                "id": entry["id"],
                "name": entry["name"],
                "family": entry["family"],
                "specification_status": entry["status"],
                "runtime": "partial" if supported else "unsupported",
                "reason": (
                    "Strict confirmed pivots and flat/descending resistance close "
                    "breakout only; no catalogue-wide conformance claim."
                )
                if supported
                else (
                    "Specification exists; no executable production "
                    "detector or scenario adapter is registered."
                ),
            }
        )
    return {
        "version": document["library_version"],
        "hash": hashlib.sha256(raw).hexdigest(),
        "patterns": rows,
        "total": len(rows),
        "fully_supported": 0,
        "partial": sum(row["runtime"] == "partial" for row in rows),
    }
