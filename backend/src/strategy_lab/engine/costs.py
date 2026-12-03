"""Fees and slippage, applied the same way in every run.

Costs are not a detail to tune later: a strategy that only works at zero cost is
not a strategy. Every fill here carries a fee, a flat network fee and a slippage
model. An entry that is too large for the bar is refused rather than quietly
filled at a worse price; an exit is never refused, because a stop that cannot
fill is a lie about the risk.

`Candle.v` is assumed to be quote (USD) volume, because the client requests
`currency=usd`. That assumption is recorded in DECISIONS.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class SlippageModel(StrEnum):
    VOLUME_PARTICIPATION = "volumeParticipation"
    CPMM_LIQUIDITY = "cpmmLiquidity"


class OrderRejected(RuntimeError):
    """An order the cost model refuses. The engine logs it; it never fills."""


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

    def __post_init__(self) -> None:
        if self.fee_bps < 0:
            raise ValueError("fee_bps cannot be negative")
        if self.network_fee_usd < 0:
            raise ValueError("network_fee_usd cannot be negative")
        if self.base_slippage_bps < 0 or self.impact_bps < 0:
            raise ValueError("slippage components cannot be negative")
        if not 0 < self.max_participation <= 1:
            raise ValueError("max_participation must be a fraction between 0 and 1")
        if not 0 <= self.dead_pool_haircut < 1:
            raise ValueError("dead_pool_haircut must be a fraction between 0 and 1")
        if self.slippage_model is SlippageModel.CPMM_LIQUIDITY and self.liquidity_usd is None:
            raise ValueError("the cpmmLiquidity model needs a liquidity snapshot")

    def participation(self, notional_usd: float, bar_volume_usd: float) -> float:
        if notional_usd <= 0:
            raise OrderRejected(f"order notional must be positive, got {notional_usd}")
        if bar_volume_usd <= 0:
            raise OrderRejected("this bar has no volume, so no order can be sized against it")
        return notional_usd / bar_volume_usd

    def _depth(self, bar_volume_usd: float) -> float:
        """The volume an order is measured against: bar volume, or pool liquidity."""
        if self.slippage_model is SlippageModel.CPMM_LIQUIDITY:
            assert self.liquidity_usd is not None  # guaranteed by __post_init__
            return self.liquidity_usd
        return bar_volume_usd

    def _impact_bps(self, share: float) -> float:
        if self.slippage_model is SlippageModel.CPMM_LIQUIDITY:
            # An x*y=k pool moves the price by about twice the order's share of
            # the pool, so a 0.5% order costs roughly 1%.
            return self.base_slippage_bps + 20_000.0 * share
        return self.base_slippage_bps + self.impact_bps * share

    def entry_slippage_bps(self, notional_usd: float, bar_volume_usd: float) -> float:
        """Slippage for a new position. An entry above the ceiling is refused."""
        share = self.participation(notional_usd, self._depth(bar_volume_usd))
        if share > self.max_participation:
            raise OrderRejected(
                f"order is {share:.2%} of the bar's volume, above the "
                f"{self.max_participation:.0%} limit"
            )
        return self._impact_bps(share)

    def exit_slippage_bps(self, notional_usd: float, bar_volume_usd: float) -> float:
        """Slippage for a closing sale.

        An exit is never refused for size or for a bar without volume: a stop that
        cannot fill is a lie about the risk. It pays the impact of its share, and on
        a bar with no volume it pays the base slippage instead.
        """
        if notional_usd <= 0:
            raise OrderRejected(f"exit notional must be positive, got {notional_usd}")
        if bar_volume_usd <= 0:
            return self.base_slippage_bps
        return self._impact_bps(self.participation(notional_usd, self._depth(bar_volume_usd)))

    def buy_price(self, open_price: float, notional_usd: float, bar_volume_usd: float) -> float:
        return open_price * (1 + self.entry_slippage_bps(notional_usd, bar_volume_usd) / 10_000)

    def sell_price(self, open_price: float, notional_usd: float, bar_volume_usd: float) -> float:
        return open_price * (1 - self.exit_slippage_bps(notional_usd, bar_volume_usd) / 10_000)

    def fee_usd(self, notional_usd: float) -> float:
        return abs(notional_usd) * self.fee_bps / 10_000 + self.network_fee_usd

    def forced_exit_price(
        self, close_price: float, notional_usd: float, bar_volume_usd: float
    ) -> float:
        """A pool that stopped trading exits at its last close, minus a haircut."""
        price = self.sell_price(close_price, notional_usd, bar_volume_usd)
        return price * (1 - self.dead_pool_haircut)
