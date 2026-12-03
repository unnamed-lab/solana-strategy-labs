"""Resampling from the base timeframe onto coarser ones.

The engine fetches one base timeframe and derives everything else here, on
epoch-aligned boundaries, which is the only way two runs over the same base data
can produce the same numbers.

Lookahead rule: a coarser bar becomes usable only after its last base bar has
closed. `ResampledSeries.closed_at` implements that, and it refuses a bucket
that is missing base bars rather than presenting a partial aggregate as if it
were a whole bar.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from strategy_lab.ingest.models import Candle, CandleFlag
from strategy_lab.timeframes import Timeframe


@dataclass(frozen=True, slots=True)
class ResampledSeries:
    """Coarser bars, addressable by the base bar that closes them."""

    timeframe: Timeframe
    candles: tuple[Candle, ...]
    bucket_seconds: int
    base_seconds: int
    counts: dict[int, int] = field(default_factory=dict)
    positions: dict[int, int] = field(default_factory=dict)

    @property
    def expected_per_bucket(self) -> int:
        return self.bucket_seconds // self.base_seconds

    def closed_at(self, base_ts: int, *, require_complete: bool = True) -> Candle | None:
        """The coarser bar that completed when the base bar starting at `base_ts` closed."""
        end = base_ts + self.base_seconds
        boundary = (end // self.bucket_seconds) * self.bucket_seconds
        start = boundary - self.bucket_seconds
        position = self.positions.get(start)
        if position is None:
            return None
        if require_complete and self.counts.get(start, 0) != self.expected_per_bucket:
            return None
        return self.candles[position]

    def index_closed_at(self, base_ts: int, *, require_complete: bool = True) -> int | None:
        candle = self.closed_at(base_ts, require_complete=require_complete)
        if candle is None:
            return None
        return self.positions[candle.ts]


def resample(candles: Sequence[Candle], base: Timeframe, target: Timeframe) -> ResampledSeries:
    """Aggregate base bars into `target` bars aligned to the epoch."""
    if not target.resamples_from(base):
        raise ValueError(
            f"{target.value} cannot be derived from {base.value}: "
            "the target must be a whole multiple of the base"
        )
    if target is base:
        ordered = tuple(candles)
        return ResampledSeries(
            timeframe=target,
            candles=ordered,
            bucket_seconds=target.seconds,
            base_seconds=base.seconds,
            counts={candle.ts: 1 for candle in ordered},
            positions={candle.ts: index for index, candle in enumerate(ordered)},
        )

    buckets: dict[int, list[Candle]] = {}
    for candle in candles:
        if candle.ts % base.seconds != 0:
            raise ValueError(f"bar at {candle.ts} is not aligned to {base.value} boundaries")
        start = candle.ts - candle.ts % target.seconds
        buckets.setdefault(start, []).append(candle)

    aggregated: list[Candle] = []
    counts: dict[int, int] = {}
    positions: dict[int, int] = {}
    expected = target.seconds // base.seconds

    for start in sorted(buckets):
        group = sorted(buckets[start], key=lambda candle: candle.ts)
        flags = 0
        for candle in group:
            flags |= candle.flags
        if len(group) < expected:
            flags |= int(CandleFlag.GAP_BEFORE)
        positions[start] = len(aggregated)
        counts[start] = len(group)
        aggregated.append(
            Candle(
                ts=start,
                o=group[0].o,
                h=max(candle.h for candle in group),
                l=min(candle.l for candle in group),
                c=group[-1].c,
                v=sum(candle.v for candle in group),
                flags=flags,
            )
        )

    return ResampledSeries(
        timeframe=target,
        candles=tuple(aggregated),
        bucket_seconds=target.seconds,
        base_seconds=base.seconds,
        counts=counts,
        positions=positions,
    )
