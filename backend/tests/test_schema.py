from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from strategy_lab.strategy.schema import (
    Condition,
    Strategy,
    format_errors,
    parse_strategy,
    parse_strategy_json,
)
from strategy_lab.timeframes import Timeframe


def base_strategy() -> dict[str, Any]:
    return {
        "schema": "strategy/v1",
        "name": "EMA trend",
        "version": "1.0.0",
        "baseTimeframe": "15m",
        "entry": {
            "left": {"ind": "ema", "tf": "1h", "period": 20},
            "op": ">",
            "right": {"ind": "ema", "tf": "1h", "period": 50},
        },
        "sizing": {"type": "pctEquity", "pct": 10},
    }


def with_entry(entry: object) -> dict[str, Any]:
    payload = base_strategy()
    payload["entry"] = entry
    return payload


def paths(payload: dict[str, Any]) -> list[str]:
    with pytest.raises(ValidationError) as caught:
        parse_strategy(payload)
    return [problem.path for problem in format_errors(caught.value)]


def test_the_worked_example_parses() -> None:
    # given
    payload = base_strategy()

    # when
    strategy = parse_strategy(payload)

    # then
    assert strategy.base_timeframe is Timeframe.M15
    assert strategy.name == "EMA trend"
    assert strategy.used_timeframes() == [Timeframe.M15, Timeframe.H1]


def test_the_full_example_from_the_groundwork_document_parses() -> None:
    # given
    payload = {
        "schema": "strategy/v1",
        "name": "EMA trend plus RSI bounce",
        "version": "1.0.0",
        "baseTimeframe": "15m",
        "entry": {
            "all": [
                {
                    "left": {"ind": "ema", "tf": "1h", "period": 20},
                    "op": ">",
                    "right": {"ind": "ema", "tf": "1h", "period": 50},
                },
                {
                    "left": {"ind": "rsi", "tf": "15m", "period": 14},
                    "op": "crossesAbove",
                    "right": 30,
                },
            ]
        },
        "exit": {
            "any": [
                {
                    "left": {"ind": "rsi", "tf": "15m", "period": 14},
                    "op": ">",
                    "right": 65,
                }
            ]
        },
        "stops": {
            "stopLoss": {"type": "atr", "tf": "15m", "period": 14, "mult": 2},
            "takeProfit": {"type": "rMultiple", "r": 2},
            "trailing": {"type": "atr", "tf": "15m", "period": 14, "mult": 3},
            "maxHoldBars": 96,
        },
        "sizing": {"type": "riskPct", "pct": 1},
    }

    # when
    strategy = parse_strategy(payload)

    # then
    assert isinstance(strategy, Strategy)
    assert strategy.stops.max_hold_bars == 96
    assert strategy.sizing.type == "riskPct"


def test_an_unknown_key_is_rejected_rather_than_ignored() -> None:
    # given
    payload = base_strategy()
    payload["entri"] = payload.pop("entry")

    # when / then
    assert "entri" in paths(payload)


def test_canonical_json_uses_aliases_and_round_trips() -> None:
    # given
    strategy = parse_strategy(base_strategy())

    # when
    canonical = strategy.canonical()
    reparsed = parse_strategy_json(canonical)

    # then
    assert '"baseTimeframe":"15m"' in canonical
    assert reparsed.strategy_hash() == strategy.strategy_hash()
    assert json.loads(canonical)["schema"] == "strategy/v1"


def test_two_different_rules_hash_differently() -> None:
    # given
    first = parse_strategy(base_strategy())
    second = parse_strategy(with_entry({**base_strategy()["entry"], "op": "<"}))

    # when / then
    assert first.strategy_hash() != second.strategy_hash()


def test_an_empty_condition_is_rejected() -> None:
    # given / when / then
    assert paths(with_entry({})) == ["entry"]


def test_a_group_and_a_comparison_cannot_be_mixed() -> None:
    # given
    entry = {
        "all": [{"left": {"price": "close"}, "op": ">", "right": 1}],
        "left": {"price": "close"},
        "op": ">",
        "right": 1,
    }

    # when / then
    assert paths(with_entry(entry)) == ["entry"]


def test_mixing_two_group_kinds_is_rejected() -> None:
    # given
    leaf = {"left": {"price": "close"}, "op": ">", "right": 1}
    entry = {"all": [leaf], "any": [leaf]}

    # when / then
    assert paths(with_entry(entry)) == ["entry"]


def test_an_empty_all_group_is_rejected() -> None:
    # given / when / then
    assert paths(with_entry({"all": []})) == ["entry"]


def test_between_needs_both_bounds() -> None:
    # given
    entry = {"left": {"price": "close"}, "op": "between", "right": 10}

    # when / then
    assert paths(with_entry(entry)) == ["entry"]


def test_an_upper_bound_is_only_valid_for_between() -> None:
    # given
    entry = {"left": {"price": "close"}, "op": ">", "right": 10, "upper": 20}

    # when
    result = paths(with_entry(entry))

    # then
    assert result == ["entry"]


def test_a_comparison_needs_a_right_operand() -> None:
    # given
    entry = {"left": {"price": "close"}, "op": ">"}

    # when / then
    assert paths(with_entry(entry)) == ["entry"]


def test_a_negative_lag_is_rejected_with_its_field_path() -> None:
    # given
    entry = {"left": {"price": "close"}, "op": ">", "right": 1, "lag": -1}

    # when
    result = paths(with_entry(entry))

    # then
    assert any(path.endswith("lag") for path in result)


def test_an_unknown_indicator_lists_the_known_names() -> None:
    # given
    entry = {"left": {"ind": "supertrend", "period": 10}, "op": ">", "right": 0}

    # when
    with pytest.raises(ValidationError) as caught:
        parse_strategy(with_entry(entry))

    # then
    message = format_errors(caught.value)[0].message
    assert "unknown indicator" in message
    assert "ema" in message


def test_a_missing_indicator_parameter_is_named() -> None:
    # given
    entry = {"left": {"ind": "ema"}, "op": ">", "right": 0}

    # when
    with pytest.raises(ValidationError) as caught:
        parse_strategy(with_entry(entry))

    # then
    assert "period" in format_errors(caught.value)[0].message


def test_an_inapplicable_indicator_parameter_is_named() -> None:
    # given
    entry = {"left": {"ind": "sma", "period": 20, "fast": 3}, "op": ">", "right": 0}

    # when
    with pytest.raises(ValidationError) as caught:
        parse_strategy(with_entry(entry))

    # then
    assert "does not take fast" in format_errors(caught.value)[0].message


def test_macd_requires_a_component_and_an_ordered_pair() -> None:
    # given
    without_component = {"left": {"ind": "macd", "fast": 12, "slow": 26, "signal": 9}}
    inverted = {
        "left": {
            "ind": "macd",
            "fast": 26,
            "slow": 12,
            "signal": 9,
            "component": "line",
        },
        "op": ">",
        "right": 0,
    }

    # when / then
    with pytest.raises(ValidationError) as first:
        parse_strategy(with_entry(without_component))
    assert "component" in format_errors(first.value)[0].message

    with pytest.raises(ValidationError) as second:
        parse_strategy(with_entry(inverted))
    assert "must be shorter than slow" in format_errors(second.value)[0].message


def test_a_finer_timeframe_than_the_base_is_rejected() -> None:
    # given
    entry = {
        "left": {"ind": "ema", "tf": "5m", "period": 20},
        "op": ">",
        "right": 0,
    }

    # when
    with pytest.raises(ValidationError) as caught:
        parse_strategy(with_entry(entry))

    # then
    assert "cannot be derived" in format_errors(caught.value)[0].message


def test_a_coarser_base_can_still_derive_every_frame() -> None:
    # given
    payload = base_strategy()
    payload["baseTimeframe"] = "4h"
    payload["entry"] = {
        "left": {"ind": "ema", "tf": "12h", "period": 20},
        "op": ">",
        "right": {"ind": "ema", "tf": "1d", "period": 50},
    }

    # when
    strategy = parse_strategy(payload)

    # then
    assert strategy.used_timeframes() == [Timeframe.H4, Timeframe.H12, Timeframe.D1]


def test_an_atr_stop_must_also_be_derivable_from_the_base() -> None:
    # given
    payload = base_strategy()
    payload["stops"] = {"stopLoss": {"type": "atr", "tf": "5m", "period": 14, "mult": 2}}

    # when
    with pytest.raises(ValidationError) as caught:
        parse_strategy(payload)

    # then
    assert "cannot be derived" in format_errors(caught.value)[0].message


def test_a_percent_stop_needs_no_timeframe() -> None:
    # given
    payload = base_strategy()
    payload["stops"] = {"stopLoss": {"type": "percent", "pct": 4}}

    # when
    strategy = parse_strategy(payload)

    # then
    assert isinstance(strategy, Strategy)
    assert strategy.stops.stop_loss is not None


def test_a_stop_loss_cannot_be_an_r_multiple() -> None:
    # given
    payload = base_strategy()
    payload["stops"] = {"stopLoss": {"type": "rMultiple", "r": 2}}

    # when / then
    with pytest.raises(ValidationError):
        parse_strategy(payload)


def test_an_invalid_sizing_block_is_rejected() -> None:
    # given
    payload = base_strategy()
    payload["sizing"] = {"type": "riskPct", "pct": 0}

    # when / then
    assert paths(payload) == ["sizing.pct"]


def test_an_unknown_sizing_type_is_rejected() -> None:
    # given
    payload = base_strategy()
    payload["sizing"] = {"type": "leverage", "x": 2}

    # when
    with pytest.raises(ValidationError) as caught:
        parse_strategy(payload)

    # then
    problems = format_errors(caught.value)
    assert problems[0].path == "sizing"
    assert "does not match any of the expected tags" in problems[0].message


def test_an_invalid_version_is_rejected() -> None:
    # given
    payload = base_strategy()
    payload["version"] = "v1"

    # when
    with pytest.raises(ValidationError) as caught:
        parse_strategy(payload)

    # then
    assert "semantic version" in format_errors(caught.value)[0].message


def test_the_wrong_schema_tag_is_rejected() -> None:
    # given
    payload = base_strategy()
    payload["schema"] = "strategy/v999"

    # when / then
    assert paths(payload) == ["schema"]


def test_not_is_accepted_as_an_alias() -> None:
    # given
    entry = {"not": {"left": {"price": "close"}, "op": ">", "right": 1}}

    # when
    strategy = parse_strategy(with_entry(entry))

    # then
    assert isinstance(strategy, Strategy)
    assert isinstance(strategy.entry, Condition)
    assert strategy.entry.not_ is not None


def test_a_nested_error_carries_its_index_path() -> None:
    # given
    entry = {
        "all": [
            {"left": {"price": "close"}, "op": ">", "right": 1},
            {"left": {"ind": "ema", "period": 0}, "op": ">", "right": 1},
        ]
    }

    # when
    result = paths(with_entry(entry))

    # then
    assert "entry.all[1].left.period" in result


def test_number_and_price_operands_are_both_accepted_on_the_right() -> None:
    # given
    entry = {
        "all": [
            {"left": {"price": "close"}, "op": ">", "right": {"ind": "sma", "period": 20}},
            {"left": {"ind": "rsi", "period": 14}, "op": "<", "right": 30},
        ]
    }

    # when
    strategy = parse_strategy(with_entry(entry))

    # then
    assert isinstance(strategy, Strategy)
    assert strategy.entry.all is not None
    assert len(strategy.entry.all) == 2


def test_a_left_operand_cannot_be_a_constant() -> None:
    # given
    entry = {"left": 5, "op": ">", "right": 1}

    # when
    with pytest.raises(ValidationError) as caught:
        parse_strategy(with_entry(entry))

    # then
    problems = format_errors(caught.value)
    assert problems[0].path == "entry"
    assert "left operand" in problems[0].message


def messages_for(payload: dict[str, Any]) -> list[str]:
    with pytest.raises(ValidationError) as caught:
        parse_strategy(payload)
    return [problem.message for problem in format_errors(caught.value)]


def test_risk_sizing_without_a_stop_is_refused() -> None:
    # given
    payload = base_strategy()
    payload["sizing"] = {"type": "riskPct", "pct": 1}

    # when
    messages = messages_for(payload)

    # then
    assert any("needs a stop loss" in message for message in messages)


def test_an_r_multiple_target_without_a_stop_is_refused() -> None:
    # given
    payload = base_strategy()
    payload["stops"] = {"takeProfit": {"type": "rMultiple", "r": 2}}

    # when
    messages = messages_for(payload)

    # then
    assert any("one R of risk" in message for message in messages)


def test_a_percent_target_needs_no_stop_because_it_is_self_defined() -> None:
    # given
    payload = base_strategy()
    payload["stops"] = {"takeProfit": {"type": "percent", "pct": 5}}

    # when
    parsed = parse_strategy(payload)

    # then
    assert isinstance(parsed, Strategy)
    assert parsed.stops.take_profit is not None


def test_a_component_must_be_an_output_the_indicator_publishes() -> None:
    # given: donchian publishes upper and lower, but not a middle line
    entry = {
        "left": {"ind": "donchian", "period": 20, "component": "middle"},
        "op": ">",
        "right": 0,
    }

    # when
    with pytest.raises(ValidationError) as caught:
        parse_strategy(with_entry(entry))

    # then
    message = format_errors(caught.value)[0].message
    assert "no component" in message
    assert "lower" in message
    assert "upper" in message
