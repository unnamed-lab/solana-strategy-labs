"""Generate the public AI contract from the actual validator and registry."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from strategy_lab.strategy.registry import get, names
from strategy_lab.strategy.schema import (
    MAX_CONDITION_DEPTH,
    MAX_CONDITION_MEMBERS,
    Strategy,
    format_errors,
)


def _examples() -> dict[str, Any]:
    valid = Strategy.model_validate(
        {
            "schema": "strategy/v1",
            "name": "EMA crossover hypothesis",
            "version": "1.0.0",
            "baseTimeframe": "1h",
            "entry": {
                "all": [
                    {
                        "left": {"price": "close"},
                        "op": "crossesAbove",
                        "right": {"ind": "ema", "period": 20, "tf": "1h"},
                    }
                ]
            },
            "exit": {"all": [{"left": {"price": "close"}, "op": "<", "right": 1}]},
            "stops": {
                "stopLoss": {"type": "percent", "pct": 3},
                "takeProfit": {"type": "rMultiple", "r": 2},
                "maxHoldBars": 96,
            },
            "sizing": {"type": "riskPct", "pct": 0.25},
        }
    ).model_dump(mode="json", by_alias=True)
    invalid = []
    for document in (
        {**valid, "stops": {}},
        {**valid, "entry": {"left": {"price": "close"}, "op": "execute", "right": 0}},
    ):
        try:
            Strategy.model_validate(document)
        except ValidationError as error:
            invalid.append(
                {
                    "document": document,
                    "expected_errors": [item.model_dump() for item in format_errors(error)],
                }
            )
        else:
            raise AssertionError("An invalid AI example unexpectedly passed engine validation")
    return {"valid_unexecuted_hypothesis": valid, "invalid": invalid}


def specification() -> dict[str, Any]:
    return {
        "version": "ai-strategy/v1",
        "schema_version": "strategy/v1",
        "json_schema": Strategy.model_json_schema(by_alias=True),
        "indicators": [
            {
                **get(name).model_dump(mode="json"),
                "component_outputs": list(get(name).component_outputs),
            }
            for name in names()
        ],
        "limits": {"condition_depth": MAX_CONDITION_DEPTH, "group_members": MAX_CONDITION_MEMBERS},
        "examples": _examples(),
        "semantics": [
            "Simulation only. No live orders or autonomous execution.",
            "Decide at candle close, fill at the next available candle open.",
            "Read only completed coarser candles. No future data or forward filling.",
            "An unavailable operand makes the rule unavailable during warm-up.",
            "Crosses require current and immediately previous supplied candles "
            "to have valid values, "
            "including equality on the previous side. Missing values do not get skipped.",
            "Between includes both bounds. Boolean all, any and not preserve tree order.",
            "Risk-percent sizing and R-multiple targets require a stop loss.",
            "Risk limits, account model, capital and costs are separate run assumptions, "
            "not strategy fields.",
            "Long-only spot or long-and-short synthetic margin. No short-only execution.",
            "Stops win when stop and target touch in the same candle. Gaps fill at the open.",
            "No backtest, market-data observation or profitability claim "
            "without supplied measured evidence.",
        ],
    }


def render_specification() -> str:
    return json.dumps(specification(), indent=2, sort_keys=True, ensure_ascii=True) + "\n"


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[4] / "web/lib/ai/strategy-specification.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_specification(), encoding="utf-8")
