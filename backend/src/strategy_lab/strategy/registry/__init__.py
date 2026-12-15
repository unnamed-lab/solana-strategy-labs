"""The indicator registry package.

Importing this package registers the core set exactly once, so `schema.py` and
`compile.py` can resolve a rule's indicator names without a build step.
"""

from strategy_lab.price_action.runtime import register_price_action
from strategy_lab.strategy.registry.base import (
    IMPLEMENTATIONS,
    REGISTRY,
    Category,
    Implementation,
    IndicatorSpec,
    InputField,
    ParamSpec,
    ParamType,
    ParamValue,
    StreamingMode,
    UnknownIndicator,
    get,
    implementation_for,
    names,
    register,
    resolve_params,
    warmup_bars,
)
from strategy_lab.strategy.registry.core import register_core

register_core()
register_price_action()

__all__ = [
    "IMPLEMENTATIONS",
    "REGISTRY",
    "Category",
    "Implementation",
    "IndicatorSpec",
    "InputField",
    "ParamSpec",
    "ParamType",
    "ParamValue",
    "StreamingMode",
    "UnknownIndicator",
    "get",
    "implementation_for",
    "names",
    "register",
    "resolve_params",
    "warmup_bars",
]
