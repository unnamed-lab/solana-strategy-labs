"""One fixed-version native-timeframe signal, not the specification catalogue.

The versioned indicator name pins every detector assumption without adding
nullable fields to legacy strategy documents or changing their canonical hashes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from strategy_lab.ingest.models import Candle
from strategy_lab.price_action.detector import detect_trendline_breakouts
from strategy_lab.price_action.models import DETECTOR_VERSION, DetectorConfig
from strategy_lab.strategy.indicators import Series
from strategy_lab.timeframes import Timeframe

if TYPE_CHECKING:
    from strategy_lab.strategy.registry.base import ParamValue

RESISTANCE_BREAKOUT = "pa_resistance_breakout_v1"


def breakout_series(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    if params:
        raise ValueError(
            f"{RESISTANCE_BREAKOUT} has a fixed versioned configuration, no parameters"
        )
    result = detect_trendline_breakouts(candles, timeframe.seconds, DetectorConfig())
    return {"breakout": list(result.breakout)}


def register_price_action() -> None:
    from strategy_lab.strategy.registry.base import (
        REGISTRY,
        Category,
        Implementation,
        IndicatorSpec,
        InputField,
        StreamingMode,
        register,
    )

    if RESISTANCE_BREAKOUT in REGISTRY:
        return
    register(
        IndicatorSpec(
            name=RESISTANCE_BREAKOUT,
            display_name="Price action: resistance breakout (fixed v1, native timeframe)",
            category=Category.CONTEXT,
            version="1.0.0",
            inputs=(InputField.OPEN, InputField.HIGH, InputField.LOW, InputField.CLOSE),
            outputs=("breakout",),
            streaming=StreamingMode.BATCH_ONLY,
            audit={
                "passed": True,
                "detector_version": DETECTOR_VERSION,
                "configuration": DetectorConfig().model_dump(),
                "native_timeframe_only": True,
                "evidence": "test_price_action.py and test_price_action_integration.py",
                "semantics": (
                    "Strict span-two swing highs; flat/descending boundary; maximum age100 bars; "
                    "0.1 percent buffered upward close crossing strictly after confirmation. "
                    "Undefined during gap warm-up, otherwise0, one on the breakout close only. "
                    "Not an ascending-triangle detector, ML score or profitability estimate."
                ),
            },
        ),
        Implementation(batch=breakout_series, warmup=lambda _params: 5),
    )
