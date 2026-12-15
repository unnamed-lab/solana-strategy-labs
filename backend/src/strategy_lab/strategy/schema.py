"""The rule DSL, validated at the boundary.

This module is the contract between the rule builder, the compiler and the
engine. It validates shape and semantics, and it does so with field paths a
trader can act on ("entry.all.1.right.period"), because a rule that fails to
compile must never look like a rule that simply did not trade.

Naming follows the JSON in the build document: camelCase on the wire, snake
case in Python. Every model is frozen and forbids unknown keys, so a typo in a
rule is an error rather than a silently ignored condition.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from strategy_lab.strategy import registry
from strategy_lab.timeframes import Timeframe

SCHEMA_ID = "strategy/v1"

Operator = Literal[">", "<", ">=", "<=", "crossesAbove", "crossesBelow", "between"]
PriceField = Literal["open", "high", "low", "close", "volume"]

# Indicator names, parameters and components come from the registry (build doc
# section 14), so a rule can only reference maths the engine carries. The DSL
# exposes one parameter slot per registry parameter name; an indicator that needs
# a new kind of parameter adds it here and in the registry together.

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")

ParamField = Annotated[int, Field(ge=1, le=1_000)]


class IndicatorRef(BaseModel):
    """A request for one indicator output, for example `{ind: ema, tf: 1h, period: 20}`."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    ind: str
    tf: Timeframe | None = None
    period: ParamField | None = None
    fast: ParamField | None = None
    slow: ParamField | None = None
    signal: ParamField | None = None
    deviations: float | None = Field(default=None, gt=0, le=10)
    smoothing: ParamField | None = None
    component: str | None = None

    @model_validator(mode="after")
    def check_known_indicator(self) -> IndicatorRef:
        spec = registry.get(self.ind)

        supplied = {name: value for name, value in self.param_map().items() if value is not None}
        registry.resolve_params(spec, supplied)

        if (
            self.ind == "macd"
            and self.fast is not None
            and self.slow is not None
            and self.fast >= self.slow
        ):
            raise ValueError(f"macd fast ({self.fast}) must be shorter than slow ({self.slow})")

        components = spec.component_outputs
        if components:
            if self.component is None:
                raise ValueError(
                    f"{self.ind} needs a component. Choose one of: {', '.join(sorted(components))}"
                )
            if self.component not in components:
                raise ValueError(
                    f"{self.ind} has no component {self.component!r}. "
                    f"Choose one of: {', '.join(sorted(components))}"
                )
        elif self.component is not None:
            raise ValueError(f"{self.ind} does not take a component")
        return self

    def param_map(self) -> dict[str, int | float | None]:
        return {
            "period": self.period,
            "fast": self.fast,
            "slow": self.slow,
            "signal": self.signal,
            "deviations": self.deviations,
            "smoothing": self.smoothing,
        }


class PriceRef(BaseModel):
    """A raw bar field, for example `{price: close}`."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    price: PriceField


Operand = IndicatorRef | PriceRef | float
LeftOperand = IndicatorRef | PriceRef


def check_operand_shapes(values: object) -> object:
    """Reject operand shapes pydantic would otherwise report as union noise."""
    if not isinstance(values, dict):
        return values
    left = values.get("left")
    if left is not None and not isinstance(left, BaseModel | dict):
        raise ValueError(
            "the left operand must be an indicator (ind) or a price field (price), not a constant"
        )
    for key in ("right", "upper"):
        value = values.get(key)
        if value is not None and not isinstance(value, BaseModel | dict | int | float):
            raise ValueError(f"the {key} operand must be a number, an indicator or a price field")
    return values


class Comparison(BaseModel):
    """One comparison, a leaf of the condition tree."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    left: LeftOperand
    op: Operator
    right: Operand | None = None
    upper: Operand | None = None
    lag: int = Field(default=0, ge=0, le=1_000)

    @model_validator(mode="before")
    @classmethod
    def check_shapes(cls, values: object) -> object:
        return check_operand_shapes(values)

    @model_validator(mode="after")
    def check_bounds(self) -> Comparison:
        if self.op == "between":
            if self.right is None or self.upper is None:
                raise ValueError(
                    "between needs both a lower bound (right) and an upper bound (upper)"
                )
        else:
            if self.right is None:
                raise ValueError(f"{self.op} needs a right operand")
            if self.upper is not None:
                raise ValueError(f"{self.op} does not take an upper bound; only between does")
        return self


class Condition(BaseModel):
    """A comparison, or a group of conditions joined by all, any or not."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    all: tuple[Condition, ...] | None = None
    any: tuple[Condition, ...] | None = None
    not_: Condition | None = Field(default=None, alias="not")

    left: LeftOperand | None = None
    op: Operator | None = None
    right: Operand | None = None
    upper: Operand | None = None
    lag: int = Field(default=0, ge=0, le=1_000)

    @model_validator(mode="before")
    @classmethod
    def check_operand_shapes(cls, values: object) -> object:
        return check_operand_shapes(values)

    @model_validator(mode="after")
    def check_shape(self) -> Condition:
        groups = [name for name in ("all", "any", "not_") if getattr(self, name) is not None]
        is_comparison = self.left is not None or self.op is not None

        if len(groups) > 1:
            raise ValueError("a condition may use only one of all, any or not")
        if groups and is_comparison:
            raise ValueError("a condition is either a group or a comparison, not both")
        if not groups and not is_comparison:
            raise ValueError("a condition needs all, any, not, or a comparison")
        if groups:
            if self.upper is not None or self.lag != 0:
                raise ValueError("upper and lag apply to a comparison, not a group")
            members = getattr(self, groups[0])
            if groups[0] != "not_" and not members:
                raise ValueError(f"{groups[0]} needs at least one condition")

        for name in ("all", "any"):
            members = getattr(self, name)
            if members is not None and len(members) == 0:
                raise ValueError(f"{name} needs at least one condition")

        if is_comparison:
            if self.left is None:
                raise ValueError("a comparison needs a left operand")
            if self.op is None:
                raise ValueError("a comparison needs an operator")
            Comparison(
                left=self.left,
                op=self.op,
                right=self.right,
                upper=self.upper,
                lag=self.lag,
            )
        return self

    def operands(self) -> list[LeftOperand]:
        """Every indicator and price operand in this subtree, for timeframe checks."""
        found: list[LeftOperand] = []
        if self.left is not None:
            found.append(self.left)
        for value in (self.right, self.upper):
            if isinstance(value, IndicatorRef | PriceRef):
                found.append(value)
        for group in (self.all, self.any):
            for member in group or ():
                found.extend(member.operands())
        if self.not_ is not None:
            found.extend(self.not_.operands())
        return found


Condition.model_rebuild()


class AtrStop(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    type: Literal["atr"]
    tf: Timeframe
    period: ParamField = 14
    mult: float = Field(gt=0, le=50)


class PercentStop(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    type: Literal["percent"]
    pct: float = Field(gt=0, le=100)


class RMultipleTarget(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    type: Literal["rMultiple"]
    r: float = Field(gt=0, le=50)


ExitStop = Annotated[AtrStop | PercentStop, Field(discriminator="type")]
TargetStop = Annotated[AtrStop | PercentStop | RMultipleTarget, Field(discriminator="type")]


class Stops(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    stop_loss: ExitStop | None = Field(default=None, alias="stopLoss")
    take_profit: TargetStop | None = Field(default=None, alias="takeProfit")
    trailing: ExitStop | None = None
    max_hold_bars: int | None = Field(default=None, alias="maxHoldBars", ge=1, le=100_000)


class RiskPercentSizing(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["riskPct"]
    pct: float = Field(gt=0, le=100)


class PercentEquitySizing(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["pctEquity"]
    pct: float = Field(gt=0, le=100)


class FixedUsdSizing(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["fixedUsd"]
    usd: float = Field(gt=0)


Sizing = Annotated[
    RiskPercentSizing | PercentEquitySizing | FixedUsdSizing, Field(discriminator="type")
]


# A rule tree is a document a person writes, so it is small. The caps exist
# because the tree is walked recursively during validation and again during
# compilation: a thousand nested groups would reach Python's recursion limit and
# surface as a 500 instead of a 422, and a thousand comparisons would multiply
# the per-bar work of every run.
MAX_CONDITION_DEPTH = 8
MAX_CONDITION_MEMBERS = 64


def _check_condition_shape(raw: object, *, depth: int = 1, path: str = "condition") -> None:
    """Walk the raw document before the models do, so the refusal names the path."""
    if depth > MAX_CONDITION_DEPTH:
        raise ValueError(
            f"{path} is nested more than {MAX_CONDITION_DEPTH} levels deep; flatten it"
        )
    if not isinstance(raw, dict):
        return
    for group in ("all", "any"):
        members = raw.get(group)
        if members is None:
            continue
        if not isinstance(members, (list, tuple)):
            continue
        if len(members) > MAX_CONDITION_MEMBERS:
            raise ValueError(
                f"{path}.{group} has {len(members)} members, more than "
                f"{MAX_CONDITION_MEMBERS}; split it into named groups"
            )
        for index, member in enumerate(members):
            _check_condition_shape(member, depth=depth + 1, path=f"{path}.{group}[{index}]")
    negated = raw.get("not")
    if isinstance(negated, dict):
        _check_condition_shape(negated, depth=depth + 1, path=f"{path}.not")


class Strategy(BaseModel):
    """A complete, versioned strategy document."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_id: Literal["strategy/v1"] = Field(default="strategy/v1", alias="schema")
    name: str = Field(min_length=1, max_length=120)
    version: str = "1.0.0"
    base_timeframe: Timeframe = Field(alias="baseTimeframe")
    entry: Condition
    short_entry: Condition | None = Field(default=None, alias="shortEntry")
    exit: Condition | None = None
    stops: Stops = Field(default_factory=Stops)
    sizing: Sizing

    @model_validator(mode="before")
    @classmethod
    def check_condition_bounds(cls, data: object) -> object:
        if isinstance(data, dict):
            for field in ("entry", "shortEntry", "exit"):
                if field in data:
                    _check_condition_shape(data[field], path=field)
        return data

    @model_validator(mode="after")
    def check_semantics(self) -> Strategy:
        if not SEMVER.match(self.version):
            raise ValueError(
                f"version {self.version!r} is not a semantic version, for example 1.0.0"
            )

        if self.sizing.type == "riskPct" and self.stops.stop_loss is None:
            raise ValueError(
                "riskPct sizing needs a stop loss: without a stop there is no distance to "
                "size the risk against"
            )
        if isinstance(self.stops.take_profit, RMultipleTarget) and self.stops.stop_loss is None:
            raise ValueError("an rMultiple take profit needs a stop loss to define one R of risk")

        base = self.base_timeframe
        seen: set[str] = set()
        for condition in (self.entry, self.short_entry, self.exit):
            if condition is None:
                continue
            for operand in condition.operands():
                if not isinstance(operand, IndicatorRef):
                    continue
                frame = operand.tf or base
                if (
                    registry.get(operand.ind).audit.get("native_timeframe_only")
                    and frame is not base
                ):
                    raise ValueError(
                        f"{operand.ind} requires the native {base.value} execution timeframe; "
                        "resampled pattern detection is not supported"
                    )
                if not frame.resamples_from(base):
                    raise ValueError(
                        f"{operand.ind} uses {frame.value}, which cannot be derived from the "
                        f"{base.value} base timeframe. Use a coarser, evenly divisible timeframe."
                    )
                seen.add(frame.value)

        for stop in (self.stops.stop_loss, self.stops.trailing):
            if isinstance(stop, AtrStop) and not stop.tf.resamples_from(base):
                raise ValueError(
                    f"a {stop.tf.value} ATR stop cannot be derived from the {base.value} "
                    "base timeframe"
                )
        return self

    def canonical(self) -> str:
        """Canonical JSON: sorted keys, no whitespace, camelCase aliases."""
        payload = self.model_dump(mode="json", by_alias=True)
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)

    def strategy_hash(self) -> str:
        return hashlib.sha256(self.canonical().encode("utf-8")).hexdigest()

    def used_timeframes(self) -> list[Timeframe]:
        frames = {self.base_timeframe}
        for condition in (self.entry, self.short_entry, self.exit):
            if condition is None:
                continue
            for operand in condition.operands():
                if isinstance(operand, IndicatorRef):
                    frames.add(operand.tf or self.base_timeframe)
        return sorted(frames, key=lambda frame: frame.seconds)


class FieldError(BaseModel):
    """One validation problem, addressed by field path."""

    model_config = ConfigDict(frozen=True)

    path: str
    message: str


# Pydantic reports union branches by tagging the path with the branch it tried.
# Those tags are noise for a trader staring at a form, so they are stripped.
UNION_TAG_SEGMENTS = frozenset(
    {
        "IndicatorRef",
        "PriceRef",
        "AtrStop",
        "PercentStop",
        "RMultipleTarget",
        "RiskPercentSizing",
        "PercentEquitySizing",
        "FixedUsdSizing",
        "riskPct",
        "pctEquity",
        "fixedUsd",
        "atr",
        "percent",
        "rMultiple",
    }
)

WEAK_MESSAGES = (
    "Input should be a valid dictionary or instance of",
    "Input should be a valid float",
    "Input should be a valid integer",
    "Extra inputs are not permitted",
)


def _is_tag(segment: int | str) -> bool:
    if not isinstance(segment, str):
        return False
    if segment in UNION_TAG_SEGMENTS:
        return True
    return "[" in segment and segment.split("[", 1)[0].replace("-", "").isalpha()


def field_path(location: tuple[int | str, ...]) -> str:
    parts: list[str] = []
    for part in location:
        if _is_tag(part):
            continue
        if isinstance(part, int):
            if parts:
                parts[-1] = f"{parts[-1]}[{part}]"
            else:
                parts.append(f"[{part}]")
        else:
            parts.append("not" if part == "not_" else part)
    return ".".join(parts)


def format_errors(error: ValidationError) -> list[FieldError]:
    """Turn a pydantic error into one actionable message per field path."""
    best: dict[str, str] = {}
    for item in error.errors():
        path = field_path(tuple(item["loc"]))
        message = item["msg"].removeprefix("Value error, ")
        current = best.get(path)
        stronger = current is not None and current.startswith(WEAK_MESSAGES)
        if current is None or (stronger and not message.startswith(WEAK_MESSAGES)):
            best[path] = message
    return [FieldError(path=path, message=message) for path, message in best.items()]


def parse_strategy(payload: object) -> Strategy:
    """Validate a decoded JSON object, raising ValidationError with field paths."""
    return Strategy.model_validate(payload)


def parse_strategy_json(text: str) -> Strategy:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Strategy JSON is not valid: {exc.msg} at line {exc.lineno}") from exc
    return Strategy.model_validate(payload)
