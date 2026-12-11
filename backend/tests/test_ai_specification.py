from __future__ import annotations

from pathlib import Path

from strategy_lab.strategy.specification import render_specification


def test_ai_specification_matches_engine_schema_and_indicator_registry() -> None:
    # given
    target = Path(__file__).resolve().parents[2] / "web/lib/ai/strategy-specification.json"
    # when
    expected = render_specification()
    # then
    assert target.read_text(encoding="utf-8") == expected, (
        "Run python -m strategy_lab.strategy.specification to regenerate the AI contract."
    )
