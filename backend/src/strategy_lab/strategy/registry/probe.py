"""The causality probe: no indicator may read a bar that has not closed.

Build doc section 14.5 asks for a probe that runs in CI over every registered
indicator, because "no lookahead" is a claim about code, not a promise. The probe
recomputes each indicator on a prefix of the series and compares every earlier
value with the full-series run. A spec that peeks at the next bar changes a value
it has already published, and the probe says which bar and output.

The comparison is exact. Both runs execute the same operations in the same order
over the same numbers, so a difference is a real dependency on future data, not
floating-point drift.
"""

from __future__ import annotations

from collections.abc import Sequence

from strategy_lab.ingest.models import Candle
from strategy_lab.strategy.registry.base import (
    IndicatorSpec,
    ParamValue,
    implementation_for,
    resolve_params,
)
from strategy_lab.timeframes import Timeframe

__all__ = ["PROBE_CUTS", "PROBE_VALUES", "causality_mismatches", "probe_params"]

# Small values keep every warm-up inside the probe series, so a peek cannot hide
# behind a `None` that would have been `None` anyway.
PROBE_VALUES: dict[str, ParamValue] = {
    "period": 3,
    "fast": 2,
    "slow": 4,
    "signal": 2,
    "deviations": 2.0,
    "smoothing": 2,
}

PROBE_CUTS = (1, 2, 5, 9, 17, 23)


def probe_params(spec: IndicatorSpec) -> dict[str, ParamValue]:
    """Probe parameters for a spec, using small values where it has a choice."""
    supplied = {
        param.name: PROBE_VALUES[param.name] for param in spec.params if param.name in PROBE_VALUES
    }
    return resolve_params(spec, supplied)


def causality_mismatches(
    spec: IndicatorSpec, bars: Sequence[Candle], *, timeframe: Timeframe
) -> list[str]:
    """Every earlier value that changed when later bars were removed."""
    params = probe_params(spec)
    implementation = implementation_for(spec)
    full = implementation.batch(bars, params, timeframe=timeframe)
    problems: list[str] = []

    for cut in PROBE_CUTS:
        if cut >= len(bars):
            continue
        prefix = implementation.batch(bars[:cut], params, timeframe=timeframe)
        for output in spec.outputs:
            ahead = full[output][:cut]
            behind = prefix[output][:cut]
            if ahead == behind:
                continue
            index = next(
                index
                for index, (left, right) in enumerate(zip(ahead, behind, strict=True))
                if left != right
            )
            problems.append(
                f"{spec.name}.{output} changed at bar {index} when bars {cut}.. were removed"
                f" (full={ahead[index]!r}, prefix={behind[index]!r})"
            )
    return problems
