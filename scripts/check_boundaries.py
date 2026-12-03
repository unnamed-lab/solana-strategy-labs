#!/usr/bin/env python
"""Enforce the architectural boundaries that keep the numbers trustworthy.

Two rules, both from AGENTS.md:

1. One door to CoinGecko. Only the data layer may import an HTTP client or know
   a CoinGecko host name.
2. No trading SDK anywhere. This project simulates; it never places an order.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "backend" / "src"

HTTP_LIBRARIES = {"httpx", "requests", "aiohttp", "urllib3"}
HTTP_ALLOWED_DIR = SRC / "strategy_lab" / "ingest"
RISK_DIR = SRC / "strategy_lab" / "risk"
SIZING_TYPES = {"RiskPercentSizing", "PercentEquitySizing", "FixedUsdSizing"}
SIZING_DEFINITION = SRC / "strategy_lab" / "strategy" / "schema.py"
COINGECKO_HOSTS = ("pro-api.coingecko.com", "api.coingecko.com", "stream.coingecko.com")
HOST_ALLOWED_FILES = {SRC / "strategy_lab" / "config.py"}
TRADING_SDKS = {
    "ccxt",
    "binance",
    "binance_chain",
    "alpaca",
    "ib_insync",
    "metatrader5",
    "jupiter",
    "raydium",
    "orca_sdk",
    "solders_transaction",
}


def python_files() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def imported_modules(tree: ast.AST) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module.split(".")[0])
    return modules


def imported_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            names.update(alias.name for alias in node.names)
    return names


def main() -> int:
    problems: list[str] = []

    for path in python_files():
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            problems.append(f"{path.relative_to(ROOT)}: cannot parse: {exc}")
            continue

        modules = imported_modules(tree)
        relative = path.relative_to(ROOT)

        if not path.is_relative_to(HTTP_ALLOWED_DIR):
            for library in HTTP_LIBRARIES & modules:
                problems.append(
                    f"{relative}: imports {library}, but only strategy_lab/ingest may make "
                    "network calls"
                )

        for sdk in TRADING_SDKS & modules:
            problems.append(
                f"{relative}: imports trading SDK {sdk}. This project is simulation only"
            )

        text = path.read_text(encoding="utf-8")
        if path not in HOST_ALLOWED_FILES and path.is_relative_to(SRC):
            for host in COINGECKO_HOSTS:
                if host in text:
                    problems.append(
                        f"{relative}: names {host}. Host names live in config.py and .env only"
                    )

        # docs/risk-rulebook.md 0.3: risk decides size, nobody else does the arithmetic.
        if path != SIZING_DEFINITION and not path.is_relative_to(RISK_DIR):
            for name in sorted(SIZING_TYPES & imported_names(tree)):
                problems.append(
                    f"{relative}: imports {name} outside strategy_lab/risk. "
                    "Sizing intent is turned into a quantity only by risk/sizing.py"
                )
            if "quantity_increment" in text:
                problems.append(
                    f"{relative}: uses quantity_increment outside strategy_lab/risk. "
                    "Sizing intent is turned into a quantity only by risk/sizing.py"
                )

    if problems:
        print("boundary check: FAILED")
        for problem in problems:
            print(f"  {problem}")
        return 1

    print("boundary check: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
