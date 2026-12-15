"""Indicator registry: metadata, implementations and the registration gate.

Build doc section 14: one source of truth. The DSL validator, the compiler, the
builder forms and the generated reference doc all read this registry, so adding
an indicator never edits the compiler or the frontend.

The spec is metadata only. The maths lives in a separate implementation map,
keyed by (name, version), so a spec stays serialisable and hashable.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from strategy_lab.ingest.models import Candle
from strategy_lab.strategy.indicators import Series
from strategy_lab.timeframes import Timeframe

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
    "names",
    "register",
    "resolve_params",
    "warmup_bars",
]


class Category(StrEnum):
    TREND = "trend"
    OSCILLATOR = "oscillator"
    VOLATILITY = "volatility"
    VOLUME = "volume"
    CONTEXT = "context"


class ParamType(StrEnum):
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    ENUM = "enum"


class InputField(StrEnum):
    OPEN = "open"
    HIGH = "high"
    LOW = "low"
    CLOSE = "close"
    VOLUME = "volume"
    NONE = "none"


class StreamingMode(StrEnum):
    """How a spec behaves in the 24/7 paper worker.

    Core indicators use `BATCH_ONLY`, supported by the paper worker's exact
    full-history batch refolding. Marking them `INCREMENTAL` without an update
    state machine would be a claim the worker could not honour.
    """

    INCREMENTAL = "incremental"
    WINDOW = "window"
    BATCH_ONLY = "batch_only"


ParamValue = int | float | bool | str


class ParamSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    type: ParamType
    default: ParamValue | None = None
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    options: tuple[str, ...] | None = None
    doc: str = ""


class IndicatorSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    display_name: str
    category: Category
    version: str = "1.0.0"
    inputs: tuple[InputField, ...] = (InputField.CLOSE,)
    params: tuple[ParamSpec, ...] = ()
    outputs: tuple[str, ...]
    streaming: StreamingMode
    window_bars: int | None = None
    origin: Literal["core", "talib_bridge", "custom"] = "core"
    talib_name: str | None = None
    audit: dict[str, object] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_shape(self) -> IndicatorSpec:
        if not self.outputs:
            raise ValueError(f"{self.name} must declare at least one output")
        if self.streaming is StreamingMode.WINDOW:
            if self.window_bars is None:
                raise ValueError(f"{self.name} is WINDOW mode and must declare window_bars")
        elif self.window_bars is not None:
            raise ValueError(f"{self.name}: window_bars only applies to WINDOW mode")
        if len(set(self.outputs)) != len(self.outputs):
            raise ValueError(f"{self.name} declares a duplicate output name")
        return self

    @property
    def component_outputs(self) -> tuple[str, ...]:
        """Outputs a rule addresses by `component`, empty for single-output specs."""
        return () if len(self.outputs) == 1 else self.outputs


class Batch(Protocol):
    """Full-series computation with explicit candle timeframe context."""

    def __call__(
        self,
        candles: Sequence[Candle],
        params: Mapping[str, ParamValue],
        *,
        timeframe: Timeframe,
    ) -> dict[str, Series]: ...


Update = Callable[[object, Candle], dict[str, float | None]]
Warmup = Callable[[Mapping[str, ParamValue]], int]


@dataclass(frozen=True, slots=True)
class Implementation:
    """One callable per spec.

    `batch` is the only entry point today. `update` is the incremental state
    machine an INCREMENTAL spec must provide; the registry refuses one without it.
    `warmup` is the exact number of bars the spec needs before every declared
    output has a value at the chosen parameters, which is what a "this range is
    too short for a 200 period average" hint needs.
    """

    batch: Batch
    update: Update | None = None
    warmup: Warmup | None = None


REGISTRY: dict[str, IndicatorSpec] = {}
IMPLEMENTATIONS: dict[tuple[str, str], Implementation] = {}


class UnknownIndicator(ValueError):
    """Raised when a rule names an indicator the build does not carry."""


def register(spec: IndicatorSpec, implementation: Implementation) -> IndicatorSpec:
    if spec.name in REGISTRY:
        raise ValueError(f"duplicate indicator: {spec.name}")
    if spec.origin != "custom" and spec.audit.get("passed") is not True:
        raise ValueError(f"{spec.name}: causality audit not passed, refusing registration")
    if spec.streaming is StreamingMode.INCREMENTAL and implementation.update is None:
        raise ValueError(f"{spec.name}: INCREMENTAL spec needs an update() state machine")
    REGISTRY[spec.name] = spec
    IMPLEMENTATIONS[(spec.name, spec.version)] = implementation
    return spec


def names() -> list[str]:
    return sorted(REGISTRY)


def get(name: str) -> IndicatorSpec:
    spec = REGISTRY.get(name)
    if spec is None:
        known = ", ".join(names())
        raise UnknownIndicator(f"unknown indicator {name!r}. Known indicators: {known}")
    return spec


def implementation_for(spec: IndicatorSpec) -> Implementation:
    implementation = IMPLEMENTATIONS.get((spec.name, spec.version))
    if implementation is None:
        raise UnknownIndicator(
            f"{spec.name}@{spec.version} is registered without an implementation"
        )
    return implementation


def _coerce(spec: IndicatorSpec, param: ParamSpec, value: object) -> ParamValue:
    if param.type is ParamType.INT:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{spec.name}.{param.name} must be an integer, got {value!r}")
        coerced: ParamValue = value
    elif param.type is ParamType.FLOAT:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError(f"{spec.name}.{param.name} must be a number, got {value!r}")
        coerced = float(value)
    elif param.type is ParamType.BOOL:
        if not isinstance(value, bool):
            raise ValueError(f"{spec.name}.{param.name} must be true or false, got {value!r}")
        coerced = value
    else:
        if not isinstance(value, str):
            raise ValueError(f"{spec.name}.{param.name} must be a string, got {value!r}")
        if param.options is not None and value not in param.options:
            raise ValueError(f"{spec.name}.{param.name} must be one of: {', '.join(param.options)}")
        coerced = value

    if isinstance(coerced, int | float) and not isinstance(coerced, bool):
        if param.minimum is not None and coerced < param.minimum:
            raise ValueError(f"{spec.name}.{param.name} must be at least {param.minimum}")
        if param.maximum is not None and coerced > param.maximum:
            raise ValueError(f"{spec.name}.{param.name} must be at most {param.maximum}")
    return coerced


def warmup_bars(spec: IndicatorSpec, params: Mapping[str, ParamValue]) -> int:
    implementation = implementation_for(spec)
    if implementation.warmup is None:
        raise ValueError(f"{spec.name} does not declare a warm-up")
    return implementation.warmup(params)


def resolve_params(
    spec: IndicatorSpec, supplied: Mapping[str, ParamValue | None]
) -> dict[str, ParamValue]:
    """Merge supplied values with the spec's defaults, refusing anything unknown."""
    accepted = {param.name for param in spec.params}
    unexpected = sorted(set(supplied) - accepted)
    if unexpected:
        raise ValueError(
            f"{spec.name} does not take {', '.join(unexpected)}. "
            f"Accepted: {', '.join(sorted(accepted)) or 'none'}"
        )

    resolved: dict[str, ParamValue] = {}
    missing: list[str] = []
    for param in spec.params:
        value = supplied.get(param.name)
        if value is None:
            value = param.default
        if value is None:
            missing.append(param.name)
            continue
        resolved[param.name] = _coerce(spec, param, value)
    if missing:
        raise ValueError(f"{spec.name} needs {', '.join(sorted(missing))}")
    return resolved
