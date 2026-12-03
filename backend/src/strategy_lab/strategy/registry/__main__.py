"""`python -m strategy_lab.strategy.registry docs [--out PATH]`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from strategy_lab.strategy.registry.render import render_docs

DEFAULT_OUT = Path("docs/indicators.md")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategy_lab.strategy.registry")
    subparsers = parser.add_subparsers(dest="command", required=True)
    docs = subparsers.add_parser("docs", help="write the indicator reference to docs/indicators.md")
    docs.add_argument("--out", type=Path, default=DEFAULT_OUT, help="where to write the file")
    args = parser.parse_args(argv)

    if args.command == "docs":
        text = render_docs()
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out} ({len(text.splitlines())} lines)")
        return 0

    print(f"unknown command {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
