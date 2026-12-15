"""Fees and slippage, applied the same way in every run.

Costs are not a detail to tune later: a strategy that only works at zero cost is
not a strategy. Every fill here carries a fee, a flat network fee and a slippage
model. Prior completed USD turnover bounds participation, not pool reserves.
Entries may be reduced. Exits are all-or-none and can remain unfilled.
The referencePrice model prices aggregated asset reference candles, which carry
no volume: a fixed base slippage per side plus the configured fee, with no
participation or impact curve invented from missing volume.

`Candle.v` is assumed to be quote (USD) volume, because the client requests
`currency=usd`. That assumption is recorded in docs/implementation/DECISIONS.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import StrEnum


class SlippageModel(StrEnum):
    VOLUME_PARTICIPATION = "volumeParticipation"
    CPMM_LIQUIDITY = "cpmmLiquidity"
    REFERENCE_PRICE = "referencePrice"


def _require_finite(item: object) -> None:
    """A config with an infinite threshold is not a number, it is a bug.

    Infinity passes every `>= 0` guard and then travels into the engine, where it
    becomes a non-finite price. Stored, the literal `Infinity` breaks SQLite's JSON
    functions, so one such run would make the whole runs list unreadable.
    """
    from dataclasses import fields

    for field in fields(item):  # type: ignore[arg-type]
        value = getattr(item, field.name)
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"{field.name} must be a finite number, got {value!r}")


class OrderRejected(RuntimeError):
    """An order the cost model refuses. The engine logs it; it never fills."""


def _positive(value: float, name: str) -> float:
    if not math.isfinite(value) or value <= 0:
        raise OrderRejected(f"{name} must be positive and finite")
    return value


@dataclass(frozen=True, slots=True)
class CostModel:
    """Fee and slippage assumptions for one run."""

    fee_bps: float = 30.0
    network_fee_usd: float = 0.02
    slippage_model: SlippageModel = SlippageModel.VOLUME_PARTICIPATION
    base_slippage_bps: float = 5.0
    impact_bps: float = 100.0
    max_participation: float = 0.05
    liquidity_usd: float | None = None
    dead_pool_haircut: float = 0.0
    cpmm_impact_multiplier: float = 1.0

    def __post_init__(self) -> None:
        _require_finite(self)
        if not isinstance(self.slippage_model, SlippageModel):
            raise ValueError("unsupported slippage model")
        if self.liquidity_usd is not None and self.liquidity_usd <= 0:
            raise ValueError("liquidity snapshot must be positive")
        if self.fee_bps < 0:
            raise ValueError("fee_bps cannot be negative")
        if self.network_fee_usd < 0:
            raise ValueError("network_fee_usd cannot be negative")
        if self.base_slippage_bps < 0 or self.impact_bps < 0:
            raise ValueError("slippage components cannot be negative")
        if isinstance(self.cpmm_impact_multiplier, bool) or self.cpmm_impact_multiplier <= 0:
            raise ValueError("CPMM impact multiplier must be positive")
        if not 0 < self.max_participation <= 1:
            raise ValueError("max_participation must be a fraction between 0 and 1")
        if not 0 <= self.dead_pool_haircut < 1:
            raise ValueError("dead_pool_haircut must be a fraction between 0 and 1")
        if self.slippage_model is SlippageModel.CPMM_LIQUIDITY and self.liquidity_usd is None:
            raise ValueError("the cpmmLiquidity model needs a liquidity snapshot")
        if self.slippage_model is SlippageModel.REFERENCE_PRICE and self.liquidity_usd is not None:
            raise ValueError("the referencePrice model does not use a liquidity snapshot")

    def scaled(self, multiplier: float) -> CostModel:
        """The same model with every per-unit cost multiplied.

        Used by sensitivity runs, which answer "does this survive worse fills".
        Participation and the liquidity snapshot are structural, so they are
        copied unchanged: scaling them would change which orders exist rather
        than what they cost, and a strategy that only survives at a different
        order size has not survived higher costs.
        """
        if multiplier <= 0:
            raise ValueError("a cost multiplier must be positive")
        return replace(
            self,
            fee_bps=self.fee_bps * multiplier,
            network_fee_usd=self.network_fee_usd * multiplier,
            base_slippage_bps=self.base_slippage_bps * multiplier,
            impact_bps=self.impact_bps * multiplier,
            cpmm_impact_multiplier=(
                self.cpmm_impact_multiplier * multiplier
                if self.slippage_model is SlippageModel.CPMM_LIQUIDITY
                else 1.0
            ),
        )

    def participation(self, notional_usd: float, bar_volume_usd: float) -> float:
        _positive(notional_usd, "order notional")
        if self.slippage_model is SlippageModel.REFERENCE_PRICE:
            raise OrderRejected("reference-price execution has no volume participation")
        if not math.isfinite(bar_volume_usd) or bar_volume_usd <= 0:
            raise OrderRejected("no volume available for participation")
        return notional_usd / bar_volume_usd

    def _depth(self, bar_volume_usd: float) -> float:
        """The prior turnover proxy or an explicitly configured balanced CPMM."""
        if not math.isfinite(bar_volume_usd) or bar_volume_usd <= 0:
            raise OrderRejected("no volume in the preceding completed interval")
        if self.slippage_model is SlippageModel.CPMM_LIQUIDITY:
            assert self.liquidity_usd is not None  # guaranteed by __post_init__
            return self.liquidity_usd
        return bar_volume_usd

    def _cpmm_slippage_bps(self, impact_bps: float) -> float:
        # Stress the adverse move after pricing the order against unchanged reserves.
        # The base charge has already been scaled; impact_bps on the model is volume-only.
        return self.base_slippage_bps + self.cpmm_impact_multiplier * impact_bps

    def _impact_bps(self, share: float) -> float:
        if self.slippage_model is SlippageModel.CPMM_LIQUIDITY:
            # Exact quote-in buy on x*y=k: mean price P*(1+input/(L/2)).
            return self._cpmm_slippage_bps(20_000.0 * share)
        bps = self.base_slippage_bps + self.impact_bps * share
        if not 0 <= bps < 10_000:
            raise OrderRejected("impact outside the participation model's price domain")
        return bps

    def entry_capacity_usd(self, bar_volume_usd: float) -> float:
        """The most one entry may take from a bar, under the participation cap.

        Measured against the same depth the slippage model uses: bar volume, or
        pool liquidity when the run models an x*y=k pool. Measuring capacity
        against one number and slippage against another would let an order pass
        the cap and then be priced as though it had not.

        Reference-price execution has no observable depth, so there is no
        participation capacity to measure against. Capacity is unbounded here
        and position size is bounded only by the risk and sizing rules.
        """
        if self.slippage_model is SlippageModel.REFERENCE_PRICE:
            return math.inf
        return _positive(self.max_participation * self._depth(bar_volume_usd), "capacity")

    def entry_fill_notional(self, desired_usd: float, bar_volume_usd: float) -> float:
        """How much of a desired entry the bar could absorb.

        An entry is clamped rather than refused: on a thin bar part of the order
        would have filled and the rest would not, and a hard reject hides that.
        The fill records `filled_fraction`, so the haircut is visible instead.
        """
        _positive(desired_usd, "order notional")
        return min(desired_usd, self.entry_capacity_usd(bar_volume_usd))

    def entry_slippage_bps(self, notional_usd: float, bar_volume_usd: float) -> float:
        """Slippage for a new position.

        The engine clamps an entry with `entry_fill_notional` before pricing it,
        so this ceiling is a guard against a caller that skipped the clamp, not
        the place an oversized entry is refused.
        """
        if self.slippage_model is SlippageModel.REFERENCE_PRICE:
            _positive(notional_usd, "order notional")
            if not 0 <= self.base_slippage_bps < 10_000:
                raise OrderRejected("base slippage is outside the reference price domain")
            return self.base_slippage_bps
        share = self.participation(notional_usd, self._depth(bar_volume_usd))
        if notional_usd > self.entry_capacity_usd(bar_volume_usd):
            raise OrderRejected(
                f"order is {share:.2%} of the bar's volume, above the "
                f"{self.max_participation:.0%} limit"
            )
        return self._impact_bps(share)

    def exit_slippage_bps(self, notional_usd: float, bar_volume_usd: float) -> float:
        """Base-in sale of a fixed quantity, specified at its reference value."""
        _positive(notional_usd, "exit notional")
        bps = self.entry_slippage_bps(notional_usd, bar_volume_usd)
        if self.slippage_model is SlippageModel.CPMM_LIQUIDITY:
            ratio = 2 * (notional_usd / self._depth(bar_volume_usd))
            return self._cpmm_slippage_bps(10_000 * ratio / (1 + ratio))
        return bps

    def buy_price(self, open_price: float, notional_usd: float, bar_volume_usd: float) -> float:
        bps = self.entry_slippage_bps(notional_usd, bar_volume_usd)
        return _positive(open_price * (1 + bps / 10_000), "buy price")

    def sell_price(self, open_price: float, notional_usd: float, bar_volume_usd: float) -> float:
        _positive(open_price, "reference price")
        bps = self.exit_slippage_bps(notional_usd, bar_volume_usd)
        return _positive(open_price * (1 - bps / 10_000), "sale price")

    def cover_price(self, open_price: float, notional_usd: float, bar_volume_usd: float) -> float:
        """A cover is a fixed base output, not a quote-in buy."""
        bps = self.entry_slippage_bps(notional_usd, bar_volume_usd)
        if self.slippage_model is SlippageModel.CPMM_LIQUIDITY:
            ratio = 2 * (notional_usd / self._depth(bar_volume_usd))
            if ratio >= 1:
                raise OrderRejected("cover would exhaust the base reserve")
            bps = self._cpmm_slippage_bps(10_000 * ratio / (1 - ratio))
        return _positive(open_price * (1 + bps / 10_000), "cover price")

    def fee_usd(self, notional_usd: float) -> float:
        fee = _positive(notional_usd, "fee notional") * self.fee_bps / 10_000 + self.network_fee_usd
        if not math.isfinite(fee):
            raise OrderRejected("non-finite fee")
        return fee

    def forced_exit_price(
        self, close_price: float, notional_usd: float, bar_volume_usd: float
    ) -> float:
        """A pool that stopped trading exits at its last close, minus a haircut."""
        price = self.sell_price(close_price, notional_usd, bar_volume_usd)
        return _positive(price * (1 - self.dead_pool_haircut), "forced sale price")

    def forced_cover_price(
        self, close_price: float, notional_usd: float, bar_volume_usd: float
    ) -> float:
        """A short in a pool that stopped trading covers at the last close, plus a haircut."""
        price = self.cover_price(close_price, notional_usd, bar_volume_usd)
        return _positive(price * (1 + self.dead_pool_haircut), "forced cover price")
