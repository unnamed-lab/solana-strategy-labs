"""Run-level risk configuration, taken from `docs/risk-rulebook.md` section 11.

Risk lives beside the strategy, not inside it: the manifest hashes the two
separately, so "the strategy changed" and "the rules changed" stay distinguishable
when a result moves.

Every threshold is validated at construction. A config that reads as unlimited but
was meant as "not set" is rejected rather than accepted quietly.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from enum import StrEnum

__all__ = [
    "DEFAULT_LADDER",
    "AmbiguousBarPolicy",
    "DrawdownBand",
    "MarketMode",
    "RiskConfig",
    "RiskState",
]


class MarketMode(StrEnum):
    """Spot settles in full; margin may borrow, lever and go short."""

    SPOT = "spot"
    MARGIN = "margin"


class AmbiguousBarPolicy(StrEnum):
    """A bar that touches both the stop and the target cannot be resolved from OHLC."""

    STOP_FIRST = "stopFirst"
    TARGET_FIRST = "targetFirst"


class RiskState(StrEnum):
    ACTIVE = "ACTIVE"
    DAY_HALTED = "DAY_HALTED"
    WEEK_HALTED = "WEEK_HALTED"
    DRAWDOWN_HALTED = "DRAWDOWN_HALTED"
    STALE_FEED = "STALE_FEED"
    KILLED = "KILLED"


@dataclass(frozen=True, slots=True)
class DrawdownBand:
    """One step of the drawdown ladder. Bands are half-open: [min, max)."""

    min_pct: float
    max_pct: float | None
    multiplier: float


DEFAULT_LADDER: tuple[DrawdownBand, ...] = (
    DrawdownBand(0.0, 5.0, 1.0),
    DrawdownBand(5.0, 8.0, 0.5),
    DrawdownBand(8.0, 10.0, 0.25),
    DrawdownBand(10.0, None, 0.0),
)


@dataclass(frozen=True, slots=True)
class RiskConfig:
    """The shipped profile. `conservative-v1` is the only one the demo uses."""

    profile: str = "conservative-v1"
    market_mode: MarketMode = MarketMode.SPOT
    risk_per_trade_pct: float = 0.25
    max_open_stop_risk_pct: float = 2.0
    daily_loss_limit_pct: float = 1.5
    weekly_loss_limit_pct: float = 4.0
    max_drawdown_pct: float = 10.0
    max_gross_exposure_pct: float = 100.0
    max_symbol_notional_pct: float | None = 20.0
    max_correlated_group_risk_pct: float | None = None
    max_positions: int = 5
    max_leverage: float = 1.0
    leverage_ceiling: float = 40.0
    allow_short: bool = False
    maintenance_margin_pct: float = 5.0
    liquidation_fee_bps: float = 50.0
    borrow_rate_bps_per_day: float = 10.0
    liquidation_before_stop: bool = True
    min_notional_usd: float = 1.0
    quantity_increment: float = 1e-9
    drawdown_ladder: tuple[DrawdownBand, ...] = DEFAULT_LADDER
    require_defined_risk: bool = True
    ambiguous_bar_policy: AmbiguousBarPolicy = AmbiguousBarPolicy.STOP_FIRST
    flatten_on_halt: bool = False
    require_explicit_rearm: bool = True

    @classmethod
    def paper_spot(cls, *, decimals: int) -> RiskConfig:
        """One vetted spot lot, with the conservative account limits."""
        if not 0 <= decimals <= 9:
            raise ValueError("Unsupported spot lot precision")
        return cls(
            max_positions=1,
            leverage_ceiling=1.0,
            borrow_rate_bps_per_day=0.0,
            liquidation_fee_bps=0.0,
            quantity_increment=10.0**-decimals,
        )

    def __post_init__(self) -> None:
        for field_name in self.__dataclass_fields__:
            value = getattr(self, field_name)
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError(f"{field_name} must be a finite number, got {value!r}")
        for name in (
            "risk_per_trade_pct",
            "max_open_stop_risk_pct",
            "daily_loss_limit_pct",
            "weekly_loss_limit_pct",
            "max_drawdown_pct",
        ):
            value = getattr(self, name)
            if not 0 < value <= 100:
                raise ValueError(f"{name} must be a percentage between 0 and 100, got {value}")

        if self.max_open_stop_risk_pct < self.risk_per_trade_pct:
            raise ValueError(
                "max_open_stop_risk_pct is below risk_per_trade_pct, so no trade could "
                "ever pass the heat check"
            )
        if not 0 < self.max_gross_exposure_pct <= 100:
            raise ValueError(
                "max_gross_exposure_pct must be at most 100: there is no leverage path "
                "through the spot exposure cap, leverage is set by max_leverage"
            )
        if self.leverage_ceiling < 1:
            raise ValueError("leverage_ceiling must be at least 1")
        if not 1 <= self.max_leverage <= self.leverage_ceiling:
            raise ValueError(
                f"max_leverage must be between 1 and the {self.leverage_ceiling:g} ceiling, "
                f"got {self.max_leverage:g}"
            )
        if self.market_mode is MarketMode.SPOT:
            if self.max_leverage != 1:
                raise ValueError(
                    "spot mode settles in full, so max_leverage must be 1: "
                    "set market_mode to margin to borrow"
                )
            if self.allow_short:
                raise ValueError(
                    "spot mode cannot short: set market_mode to margin to borrow the base"
                )
        if not 0 < self.maintenance_margin_pct <= 50:
            raise ValueError(
                "maintenance_margin_pct must be between 0 and 50, got "
                f"{self.maintenance_margin_pct:g}"
            )
        if not 0 <= self.liquidation_fee_bps <= 1_000:
            raise ValueError("liquidation_fee_bps must be between 0 and 1000")
        if not 0 <= self.borrow_rate_bps_per_day <= 1_000:
            raise ValueError("borrow_rate_bps_per_day must be between 0 and 1000")
        if self.max_symbol_notional_pct is not None and not (
            0 < self.max_symbol_notional_pct <= 100
        ):
            raise ValueError("max_symbol_notional_pct must be a percentage between 0 and 100")
        if self.max_correlated_group_risk_pct is None and self.max_symbol_notional_pct is None:
            raise ValueError(
                "max_correlated_group_risk_pct is null, which is not unlimited: set "
                "max_symbol_notional_pct or name a correlation limit"
            )
        if self.max_correlated_group_risk_pct is not None and not (
            0 < self.max_correlated_group_risk_pct <= 100
        ):
            raise ValueError("max_correlated_group_risk_pct must be a percentage or null")
        if self.max_positions < 1:
            raise ValueError("max_positions must be at least 1")
        if self.min_notional_usd <= 0:
            raise ValueError("min_notional_usd must be positive")
        if self.quantity_increment <= 0:
            raise ValueError("quantity_increment must be positive")
        self._validate_ladder()

    def _validate_ladder(self) -> None:
        bands = self.drawdown_ladder
        if not bands:
            raise ValueError("the drawdown ladder cannot be empty")
        if bands[0].min_pct != 0.0:
            raise ValueError("the drawdown ladder must start at 0")
        if bands[-1].max_pct is not None:
            raise ValueError("the drawdown ladder must end with an open band (max_pct null)")

        previous_multiplier = 1.0
        for index, band in enumerate(bands):
            if band.min_pct < 0:
                raise ValueError("ladder bands cannot start below 0")
            if band.max_pct is not None and band.max_pct <= band.min_pct:
                raise ValueError(
                    f"ladder band {index} ends at or before it starts: "
                    f"[{band.min_pct}, {band.max_pct})"
                )
            if not 0 <= band.multiplier <= 1:
                raise ValueError("ladder multipliers must be between 0 and 1")
            if band.multiplier > previous_multiplier:
                raise ValueError("ladder multipliers must never increase as drawdown deepens")
            previous_multiplier = band.multiplier
            if index and bands[index - 1].max_pct != band.min_pct:
                raise ValueError(
                    f"the ladder is not contiguous at {band.min_pct}: the previous band "
                    f"ends at {bands[index - 1].max_pct}"
                )

    def multiplier_for(self, drawdown_pct: float) -> float:
        """The risk multiplier for a drawdown given in percentage points."""
        if drawdown_pct < 0:
            raise ValueError("drawdown cannot be negative")
        for band in self.drawdown_ladder:
            if band.max_pct is None or drawdown_pct < band.max_pct:
                return band.multiplier
        return 0.0

    def canonical(self) -> str:
        payload = asdict(self)
        payload["ambiguous_bar_policy"] = self.ambiguous_bar_policy.value
        payload["market_mode"] = self.market_mode.value
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)

    def config_hash(self) -> str:
        return hashlib.sha256(self.canonical().encode("utf-8")).hexdigest()
