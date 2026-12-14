"""The exact user-supplied import fixture is valid under the engine contract."""

import json
from pathlib import Path

from strategy_lab.strategy.schema import parse_strategy


def test_supplied_hybrid_document_preserves_nested_exits_in_engine_serialisation() -> None:
    # #given
    fixture = Path(__file__).resolve().parents[2] / (
        "fixtures/strategies/hybrid-trend-momentum-v2.json"
    )
    supplied = json.loads(fixture.read_text(encoding="utf-8"))
    # #when
    strategy = parse_strategy(supplied)
    reopened = parse_strategy(json.loads(strategy.canonical()))
    # #then
    assert (
        reopened.name,
        len(reopened.entry.all or ()),
        len(reopened.short_entry.all or ()) if reopened.short_entry else 0,
        [len(group.all or ()) for group in reopened.exit.any or ()] if reopened.exit else [],
        reopened.strategy_hash(),
    ) == (
        "15m Hybrid Trend Momentum Strategy v2",
        8,
        8,
        [1, 1],
        strategy.strategy_hash(),
    )
