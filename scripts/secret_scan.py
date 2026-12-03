#!/usr/bin/env python
"""Fail the build if a secret-looking string is tracked by git.

This is a first line of defence, not a replacement for gitleaks. It scans the
contents of tracked files, so nothing gitignored (such as .env) is reported.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    # CoinGecko keys are prefixed CG- on the pro API.
    ("coingecko key", re.compile(r"CG-[A-Za-z0-9]{8,}")),
    # A literal assignment of a real-looking value to a key variable.
    (
        "assigned api key",
        re.compile(
            r"""(?ix)
            (?:api[_-]?key|x-cg-pro-api-key|x-cg-demo-api-key)
            \s*[:=]\s*["']?(?!\s*(?:$|["']|your|<|xxx|placeholder))
            [A-Za-z0-9_-]{16,}
            """
        ),
    ),
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws access key", re.compile(r"AKIA[0-9A-Z]{16}")),
    # A Solana secret key is 64 bytes, so a real paste is a long array. Requiring
    # twelve values keeps price-series literals in tests from tripping it.
    (
        "solana secret key array",
        re.compile(r"\[" + r"\s*(?:25[0-5]|2[0-4]\d|1?\d?\d)\s*," * 12),
    ),
)

SKIP_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".woff",
    ".woff2",
    ".pdf",
    ".lock",
}
SKIP_PATHS = {"scripts/secret_scan.py"}


def tracked_files() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"],
            capture_output=True,
            check=True,
            text=True,
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("secret scan: not a git repository, skipping")
        return []
    return [p for p in out.split("\0") if p]


def main() -> int:
    findings: list[str] = []
    for name in tracked_files():
        if name in SKIP_PATHS or Path(name).suffix.lower() in SKIP_SUFFIXES:
            continue
        path = Path(name)
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_no, line in enumerate(text.splitlines(), start=1):
            for label, pattern in PATTERNS:
                if pattern.search(line):
                    findings.append(f"{name}:{line_no}: possible {label}")

    if findings:
        print("secret scan: FAILED")
        for finding in findings:
            print(f"  {finding}")
        print("Remove the value, rotate the key, then rewrite history before pushing.")
        return 1

    print("secret scan: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
