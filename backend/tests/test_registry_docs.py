from __future__ import annotations

import difflib
from pathlib import Path

from strategy_lab.strategy.registry.render import render_docs

DOCS = Path(__file__).resolve().parents[2] / "docs" / "indicators.md"


def test_the_committed_reference_matches_the_registry() -> None:
    # given
    committed = DOCS.read_text(encoding="utf-8").splitlines(keepends=True)

    # when
    generated = render_docs().splitlines(keepends=True)

    # then
    delta = "".join(difflib.unified_diff(committed, generated, "docs/indicators.md", "registry"))
    assert not delta, (
        "docs/indicators.md is out of date. Regenerate it with "
        "`python -m strategy_lab.strategy.registry docs`.\n" + delta
    )
