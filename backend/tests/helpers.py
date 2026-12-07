"""Small builders shared by the run registry, manifest and reproduction tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.manifest import Manifest, build_manifest
from strategy_lab.ingest.models import Candle
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.schema import Strategy


def bar(ts: int, o: float, h: float, low: float, c: float, v: float = 1_000_000.0) -> Candle:
    return Candle(ts=ts, o=o, h=h, l=low, c=c, v=v)


def trending_bars(*, step: int = 900) -> list[Candle]:
    """A rise through ten, a fall back through twelve, then a flat tail.

    Enough movement for a price-cross strategy to enter once and leave once, so
    a stored run has a trade, a stop-free exit and a non-trivial equity curve.
    """
    rows = [
        (9.0, 9.5, 8.5, 9.0),
        (9.5, 10.5, 9.4, 10.4),
        (10.0, 10.6, 9.9, 10.5),
        (10.6, 11.1, 10.5, 11.0),
        (11.0, 11.9, 10.9, 11.8),
        (11.8, 12.6, 11.7, 12.5),
        (12.0, 12.2, 9.8, 9.9),
        (12.2, 12.3, 9.0, 9.4),
    ]
    rows += [(9.4, 9.6, 9.2, 9.5)] * 12
    return [bar(index * step, *row) for index, row in enumerate(rows)]


def simple_strategy(*, entry_above: float = 10.0, exit_above: float = 12.0) -> Strategy:
    return Strategy.model_validate(
        {
            "name": "reproduction test",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": entry_above},
            "exit": {"left": {"price": "close"}, "op": ">", "right": exit_above},
            "stops": {"maxHoldBars": 100},
            "sizing": {"type": "fixedUsd", "usd": 1_010},
        }
    )


def write_strategy(directory: Path, strategy: Strategy, name: str = "strategy.json") -> Path:
    target = directory / name
    target.write_text(strategy.canonical(), encoding="utf-8")
    return target


def make_manifest(**overrides: Any) -> Manifest:
    """A complete manifest with fixed inputs, so tests vary one field at a time."""
    fields: dict[str, Any] = {
        "engine_version": "0.3.0",
        "strategy_hash": "a" * 64,
        "strategy_document": simple_strategy().canonical(),
        "risk": RiskConfig(),
        "allocation": {"mode": "single-pool", "pool_ids": ["pool-1"]},
        "universe_hash": "b" * 64,
        "candle_hashes": {"pool-1:15m": "c" * 64},
        "base_timeframe": "15m",
        "window_start": 1_700_000_000,
        "window_end": 1_700_000_900,
        "initial_equity_usd": 10_000.0,
        "costs": CostModel(),
        "validation": {"candles": {"pool-1": {"rows": 20}}},
        "api_calls": 0,
        "result_hash": "d" * 64,
        "started_at": 1_700_000_000,
        "finished_at": 1_700_000_060,
        "code_state": ("e" * 40, False),
    }
    fields.update(overrides)
    return build_manifest(**fields)


# --- wallet helpers --------------------------------------------------------
# Shared by the auth, anchor and paper tests so a change to how a signature is
# encoded cannot leave one of them testing yesterday's format.

_B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def encode_address(raw: bytes) -> str:
    """Base58, so a test address looks like one a wallet would produce."""
    number = int.from_bytes(raw, "big")
    digits = ""
    while number:
        number, remainder = divmod(number, 58)
        digits = _B58_ALPHABET[remainder] + digits
    padding = len(raw) - len(raw.lstrip(b"\x00"))
    return "1" * padding + (digits or "")


def keypair() -> tuple[Any, str]:
    """A fresh ed25519 keypair and its Solana address."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return private, encode_address(public)


def sign(private: Any, message: str) -> str:
    """Base64, which is what the API documents and what a wallet hands back."""
    import base64

    return base64.b64encode(private.sign(message.encode("utf-8"))).decode("ascii")


def signed_in_client(client: Any) -> str:
    """Sign in through the real routes and return the address.

    Every write that belongs to a wallet goes through this, so the tests exercise
    the nonce, the signature and the cookie rather than a fabricated session.
    """
    private, address = keypair()
    issued = client.post("/api/auth/nonce", json={"address": address}).json()
    response = client.post(
        "/api/auth/verify",
        json={
            "address": address,
            "signature": sign(private, str(issued["message"])),
            "message": issued["message"],
        },
    )
    assert response.status_code == 200, response.text
    return address
