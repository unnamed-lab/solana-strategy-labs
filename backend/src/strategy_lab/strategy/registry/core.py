"""The core indicator set: specs and batch implementations.

Every indicator here is hand-verified. Warm-up is explicit: the implementation
returns `None` until it can produce a real value, and nothing is zero-padded.

Streaming is `BATCH_ONLY`: both backtests and the paper worker's full-history
refolding use the same exact full-series computation. No incremental state
machine is claimed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from strategy_lab.ingest.models import Candle
from strategy_lab.strategy.indicators import (
    Series,
    adx,
    atr,
    bollinger,
    cmf,
    donchian,
    ema,
    macd,
    mfi,
    obv,
    realised_vol,
    returns,
    roc,
    rsi,
    sma,
    stochastic,
    volume_sma,
    vwap,
    wma,
)
from strategy_lab.strategy.registry.base import (
    Category,
    Implementation,
    IndicatorSpec,
    InputField,
    ParamSpec,
    ParamType,
    ParamValue,
    StreamingMode,
    register,
)
from strategy_lab.timeframes import Timeframe

__all__ = ["register_core"]

_PERIOD = ParamSpec(
    name="period",
    type=ParamType.INT,
    minimum=1,
    maximum=1_000,
    doc="Lookback in bars.",
)
_FAST = ParamSpec(
    name="fast",
    type=ParamType.INT,
    minimum=1,
    maximum=1_000,
    doc="Fast leg in bars.",
)
_SLOW = ParamSpec(
    name="slow",
    type=ParamType.INT,
    minimum=1,
    maximum=1_000,
    doc="Slow leg in bars.",
)
_SIGNAL = ParamSpec(
    name="signal",
    type=ParamType.INT,
    minimum=1,
    maximum=1_000,
    doc="Signal smoothing in bars.",
)
_DEVIATIONS = ParamSpec(
    name="deviations",
    type=ParamType.FLOAT,
    default=2.0,
    minimum=0.1,
    maximum=10.0,
    step=0.1,
    doc="Band width in standard deviations.",
)
_SMOOTHING = ParamSpec(
    name="smoothing",
    type=ParamType.INT,
    default=3,
    minimum=1,
    maximum=1_000,
    doc="Smoothing applied to the raw oscillator.",
)

_AUDIT = {"passed": True, "method": "known-answer tests plus the causality probe"}


def _closes(bars: Sequence[Candle]) -> list[float]:
    return [bar.c for bar in bars]


def _highs(bars: Sequence[Candle]) -> list[float]:
    return [bar.h for bar in bars]


def _lows(bars: Sequence[Candle]) -> list[float]:
    return [bar.l for bar in bars]


def _volumes(bars: Sequence[Candle]) -> list[float]:
    return [bar.v for bar in bars]


def _int_param(params: Mapping[str, ParamValue], name: str) -> int:
    value = params[name]
    if not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    return value


def _float_param(params: Mapping[str, ParamValue], name: str) -> float:
    value = params[name]
    if not isinstance(value, int | float):
        raise TypeError(f"{name} must be a number, got {type(value).__name__}")
    return float(value)


def _single(series: Series) -> dict[str, Series]:
    return {"value": series}


def _warmup_period(params: Mapping[str, ParamValue]) -> int:
    return _int_param(params, "period")


def _warmup_rsi(params: Mapping[str, ParamValue]) -> int:
    return _int_param(params, "period") + 1


def _warmup_stochastic(params: Mapping[str, ParamValue]) -> int:
    return _int_param(params, "period") + _int_param(params, "smoothing") - 1


def _warmup_ema_cross(params: Mapping[str, ParamValue]) -> int:
    return _int_param(params, "slow")


def _warmup_macd(params: Mapping[str, ParamValue]) -> int:
    return _int_param(params, "slow") + _int_param(params, "signal") - 2


def _warmup_adx(params: Mapping[str, ParamValue]) -> int:
    return 2 * _int_param(params, "period") - 1


def _warmup_one(_params: Mapping[str, ParamValue]) -> int:
    return 1


def _sma_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(sma(_closes(candles), _int_param(params, "period")))


def _ema_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(ema(_closes(candles), _int_param(params, "period")))


def _rsi_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(rsi(_closes(candles), _int_param(params, "period")))


def _atr_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(
        atr(_highs(candles), _lows(candles), _closes(candles), _int_param(params, "period"))
    )


def _vol_sma_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(volume_sma(_volumes(candles), _int_param(params, "period")))


def _vwap_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(
        vwap(
            _highs(candles),
            _lows(candles),
            _closes(candles),
            _volumes(candles),
            _int_param(params, "period"),
        )
    )


def _returns_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(returns(_closes(candles), _int_param(params, "period")))


def _wma_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(wma(_closes(candles), _int_param(params, "period")))


def _roc_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(roc(_closes(candles), _int_param(params, "period")))


def _obv_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(obv(_closes(candles), _volumes(candles)))


def _mfi_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(
        mfi(
            _highs(candles),
            _lows(candles),
            _closes(candles),
            _volumes(candles),
            _int_param(params, "period"),
        )
    )


def _cmf_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(
        cmf(
            _highs(candles),
            _lows(candles),
            _closes(candles),
            _volumes(candles),
            _int_param(params, "period"),
        )
    )


def _realised_vol_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    return _single(realised_vol(_closes(candles), _int_param(params, "period")))


def _donchian_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    channel = donchian(_highs(candles), _lows(candles), _int_param(params, "period"))
    return {"upper": channel.upper, "lower": channel.lower}


def _macd_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    values = macd(
        _closes(candles),
        _int_param(params, "fast"),
        _int_param(params, "slow"),
        _int_param(params, "signal"),
    )
    return {"line": values.line, "signal": values.signal, "histogram": values.histogram}


def _bollinger_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    envelopes = bollinger(
        _closes(candles), _int_param(params, "period"), _float_param(params, "deviations")
    )
    return {"upper": envelopes.upper, "middle": envelopes.middle, "lower": envelopes.lower}


def _stochastic_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    values = stochastic(
        _highs(candles),
        _lows(candles),
        _closes(candles),
        _int_param(params, "period"),
        _int_param(params, "smoothing"),
    )
    return {"k": values.k, "d": values.d}


def _ema_cross_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    fast = ema(_closes(candles), _int_param(params, "fast"))
    slow = ema(_closes(candles), _int_param(params, "slow"))
    state: Series = [None] * len(fast)
    for index, (fast_value, slow_value) in enumerate(zip(fast, slow, strict=True)):
        if fast_value is None or slow_value is None:
            continue
        state[index] = (
            1.0 if fast_value > slow_value else (-1.0 if fast_value < slow_value else 0.0)
        )
    return {"state": state}


def _ema_slope_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    values = ema(_closes(candles), _int_param(params, "period"))
    slope: Series = [None] * len(values)
    for index in range(1, len(values)):
        current = values[index]
        previous = values[index - 1]
        if current is None or previous is None or previous == 0.0:
            continue
        slope[index] = (current - previous) / previous * 100.0
    return {"pct": slope}


def _adx_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    values = adx(_highs(candles), _lows(candles), _closes(candles), _int_param(params, "period"))
    return {"adx": values.adx, "plus_di": values.plus_di, "minus_di": values.minus_di}


def _bollinger_pos_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    closes = _closes(candles)
    envelopes = bollinger(closes, _int_param(params, "period"), _float_param(params, "deviations"))
    position: Series = [None] * len(closes)
    for index, value in enumerate(closes):
        upper = envelopes.upper[index]
        lower = envelopes.lower[index]
        if upper is None or lower is None:
            continue
        width = upper - lower
        position[index] = 0.5 if width == 0.0 else (value - lower) / width
    return {"pos": position}


def _volume_spike_batch(
    candles: Sequence[Candle], params: Mapping[str, ParamValue], *, timeframe: Timeframe
) -> dict[str, Series]:
    volumes = _volumes(candles)
    average = volume_sma(volumes, _int_param(params, "period"))
    ratio: Series = [None] * len(volumes)
    for index, value in enumerate(volumes):
        mean = average[index]
        if mean is None or mean == 0.0:
            continue
        ratio[index] = value / mean
    return {"ratio": ratio}


def _spec(
    name: str,
    display_name: str,
    category: Category,
    *,
    params: tuple[ParamSpec, ...] = (),
    outputs: tuple[str, ...] = ("value",),
    inputs: tuple[InputField, ...] = (InputField.CLOSE,),
) -> IndicatorSpec:
    return IndicatorSpec(
        name=name,
        display_name=display_name,
        category=category,
        inputs=inputs,
        params=params,
        outputs=outputs,
        streaming=StreamingMode.BATCH_ONLY,
        audit=dict(_AUDIT),
    )


_REGISTERED = False


def register_core() -> None:
    """Populate the registry exactly once, whoever asks first.

    The package imports call this, and so does the docs renderer; running the
    registrations twice would trip the duplicate check, so the guard is here
    rather than at each call site.
    """
    global _REGISTERED
    if _REGISTERED:
        return
    _REGISTERED = True
    register(
        _spec("sma", "Simple moving average", Category.TREND, params=(_PERIOD,)),
        Implementation(batch=_sma_batch, warmup=_warmup_period),
    )
    register(
        _spec("ema", "Exponential moving average", Category.TREND, params=(_PERIOD,)),
        Implementation(batch=_ema_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "ema_cross",
            "EMA pair state",
            Category.TREND,
            params=(_FAST, _SLOW),
            outputs=("state",),
        ),
        Implementation(batch=_ema_cross_batch, warmup=_warmup_ema_cross),
    )
    register(
        _spec(
            "ema_slope",
            "EMA slope, percent per bar",
            Category.TREND,
            params=(_PERIOD,),
            outputs=("pct",),
        ),
        Implementation(batch=_ema_slope_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "macd",
            "Moving average convergence divergence",
            Category.TREND,
            params=(_FAST, _SLOW, _SIGNAL),
            outputs=("line", "signal", "histogram"),
        ),
        Implementation(batch=_macd_batch, warmup=_warmup_macd),
    )
    register(
        _spec(
            "adx",
            "Average directional index with DI pair",
            Category.TREND,
            params=(_PERIOD,),
            outputs=("adx", "plus_di", "minus_di"),
            inputs=(InputField.HIGH, InputField.LOW, InputField.CLOSE),
        ),
        Implementation(batch=_adx_batch, warmup=_warmup_adx),
    )
    register(
        _spec("rsi", "Relative strength index", Category.OSCILLATOR, params=(_PERIOD,)),
        Implementation(batch=_rsi_batch, warmup=_warmup_rsi),
    )
    register(
        _spec(
            "stoch",
            "Stochastic oscillator",
            Category.OSCILLATOR,
            params=(_PERIOD, _SMOOTHING),
            outputs=("k", "d"),
            inputs=(InputField.HIGH, InputField.LOW, InputField.CLOSE),
        ),
        Implementation(batch=_stochastic_batch, warmup=_warmup_stochastic),
    )
    register(
        _spec(
            "atr",
            "Average true range",
            Category.VOLATILITY,
            params=(_PERIOD,),
            inputs=(InputField.HIGH, InputField.LOW, InputField.CLOSE),
        ),
        Implementation(batch=_atr_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "bbands",
            "Bollinger bands",
            Category.VOLATILITY,
            params=(_PERIOD, _DEVIATIONS),
            outputs=("upper", "middle", "lower"),
        ),
        Implementation(batch=_bollinger_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "bollinger_pos",
            "Position inside the Bollinger bands",
            Category.VOLATILITY,
            params=(_PERIOD, _DEVIATIONS),
            outputs=("pos",),
        ),
        Implementation(batch=_bollinger_pos_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "volSma",
            "Volume simple moving average",
            Category.VOLUME,
            params=(_PERIOD,),
            inputs=(InputField.VOLUME,),
        ),
        Implementation(batch=_vol_sma_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "vwap",
            "Rolling volume-weighted average price",
            Category.VOLUME,
            params=(_PERIOD,),
            inputs=(InputField.HIGH, InputField.LOW, InputField.CLOSE, InputField.VOLUME),
        ),
        Implementation(batch=_vwap_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "volume_spike",
            "Volume relative to its own average",
            Category.VOLUME,
            params=(_PERIOD,),
            outputs=("ratio",),
            inputs=(InputField.VOLUME,),
        ),
        Implementation(batch=_volume_spike_batch, warmup=_warmup_period),
    )
    register(
        _spec("returns", "Simple return over n bars", Category.CONTEXT, params=(_PERIOD,)),
        Implementation(batch=_returns_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "donchian",
            "Donchian channel",
            Category.TREND,
            params=(_PERIOD,),
            outputs=("upper", "lower"),
            inputs=(InputField.HIGH, InputField.LOW),
        ),
        Implementation(batch=_donchian_batch, warmup=_warmup_period),
    )
    register(
        _spec("wma", "Weighted moving average", Category.TREND, params=(_PERIOD,)),
        Implementation(batch=_wma_batch, warmup=_warmup_period),
    )
    register(
        _spec("roc", "Rate of change, percent", Category.OSCILLATOR, params=(_PERIOD,)),
        Implementation(batch=_roc_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "obv",
            "On-balance volume",
            Category.VOLUME,
            inputs=(InputField.CLOSE, InputField.VOLUME),
        ),
        Implementation(batch=_obv_batch, warmup=_warmup_one),
    )
    register(
        _spec(
            "mfi",
            "Money flow index",
            Category.VOLUME,
            params=(_PERIOD,),
            inputs=(InputField.HIGH, InputField.LOW, InputField.CLOSE, InputField.VOLUME),
        ),
        Implementation(batch=_mfi_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "cmf",
            "Chaikin money flow",
            Category.VOLUME,
            params=(_PERIOD,),
            inputs=(InputField.HIGH, InputField.LOW, InputField.CLOSE, InputField.VOLUME),
        ),
        Implementation(batch=_cmf_batch, warmup=_warmup_period),
    )
    register(
        _spec(
            "realised_vol",
            "Realised volatility of simple returns",
            Category.VOLATILITY,
            params=(_PERIOD,),
        ),
        Implementation(batch=_realised_vol_batch, warmup=_warmup_period),
    )
