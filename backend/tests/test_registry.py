from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence

import pytest

from strategy_lab.ingest.models import Candle
from strategy_lab.strategy.registry import (
    IMPLEMENTATIONS,
    REGISTRY,
    Category,
    Implementation,
    IndicatorSpec,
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
from strategy_lab.strategy.registry import base as registry_base
from strategy_lab.strategy.registry.probe import causality_mismatches, probe_params

LAUNCH_SET = {
    "adx",
    "atr",
    "bbands",
    "bollinger_pos",
    "donchian",
    "ema",
    "ema_cross",
    "ema_slope",
    "macd",
    "returns",
    "rsi",
    "sma",
    "stoch",
    "volSma",
    "volume_spike",
    "vwap",
}


def probe_bars(count: int = 24) -> list[Candle]:
    """A deterministic series with movement in both directions."""
    bars: list[Candle] = []
    for index in range(count):
        close = 100.0 + 5.0 * math.sin(index / 2.0) + index * 0.3
        opening = close - 0.2
        high = max(opening, close) + 0.6
        low = min(opening, close) - 0.6
        volume = 1_000.0 + 50.0 * ((index * 7) % 11)
        bars.append(Candle(ts=index * 900, o=opening, h=high, l=low, c=close, v=volume))
    return bars


def closes_bars(closes: Sequence[float], volumes: Sequence[float] | None = None) -> list[Candle]:
    bars: list[Candle] = []
    for index, close in enumerate(closes):
        volume = 1_000.0 if volumes is None else volumes[index]
        bars.append(Candle(ts=index * 900, o=close, h=close, l=close, c=close, v=volume))
    return bars


def batch(name: str, bars: Sequence[Candle], **params: ParamValue) -> dict[str, list[float | None]]:
    spec = get(name)
    resolved = resolve_params(spec, params)
    return implementation_for(spec).batch(bars, resolved)


@pytest.fixture
def isolated_registry(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Registration tests mutate the module tables; put them back afterwards."""
    monkeypatch.setattr(registry_base, "REGISTRY", dict(REGISTRY))
    monkeypatch.setattr(registry_base, "IMPLEMENTATIONS", dict(IMPLEMENTATIONS))
    yield


def test_the_registry_carries_the_launch_set() -> None:
    # given / when
    registered = set(names())

    # then
    assert registered >= LAUNCH_SET


def test_every_spec_has_an_implementation_and_declared_outputs() -> None:
    # given / when / then
    for name in names():
        spec = get(name)
        implementation = implementation_for(spec)
        assert spec.outputs
        assert callable(implementation.batch)


@pytest.mark.parametrize("name", sorted(LAUNCH_SET))
def test_a_batch_returns_exactly_the_declared_outputs(name: str) -> None:
    # given
    spec = get(name)
    bars = probe_bars()

    # when
    outputs = implementation_for(spec).batch(bars, probe_params(spec))

    # then
    assert set(outputs) == set(spec.outputs)
    for series in outputs.values():
        assert len(series) == len(bars)


@pytest.mark.parametrize("name", sorted(LAUNCH_SET))
def test_the_causality_probe_passes_for_every_spec(name: str) -> None:
    # given
    spec = get(name)

    # when
    problems = causality_mismatches(spec, probe_bars())

    # then
    assert problems == []


def test_an_unknown_indicator_lists_the_known_names() -> None:
    # given / when
    with pytest.raises(UnknownIndicator) as caught:
        get("supertrend")

    # then
    assert "unknown indicator" in str(caught.value)
    assert "ema" in str(caught.value)


def test_an_unknown_parameter_is_refused_with_the_accepted_names() -> None:
    # given
    spec = get("ema")

    # when
    with pytest.raises(ValueError) as caught:
        resolve_params(spec, {"period": 20, "fast": 3})

    # then
    message = str(caught.value)
    assert "ema does not take fast" in message
    assert "Accepted: period" in message


def test_a_missing_parameter_is_named() -> None:
    # given / when
    with pytest.raises(ValueError) as caught:
        resolve_params(get("ema"), {})

    # then
    assert "ema needs period" in str(caught.value)


def test_a_parameter_below_its_minimum_is_refused() -> None:
    # given / when
    with pytest.raises(ValueError) as caught:
        resolve_params(get("ema"), {"period": 0})

    # then
    assert "at least 1" in str(caught.value)


def test_a_fractional_integer_parameter_is_refused() -> None:
    # given / when
    with pytest.raises(ValueError) as caught:
        resolve_params(get("ema"), {"period": 2.5})

    # then
    assert "must be an integer" in str(caught.value)


def test_a_default_is_applied_when_the_parameter_is_absent() -> None:
    # given
    bbands = resolve_params(get("bbands"), {"period": 20})
    stoch = resolve_params(get("stoch"), {"period": 14})

    # then
    assert bbands["deviations"] == 2.0
    assert stoch["smoothing"] == 3


def test_a_duplicate_registration_is_refused(isolated_registry: None) -> None:
    # given
    spec = IndicatorSpec(
        name="sma",
        display_name="Duplicate",
        category=Category.TREND,
        params=(),
        outputs=("value",),
        streaming=StreamingMode.BATCH_ONLY,
        audit={"passed": True},
    )

    # when
    with pytest.raises(ValueError) as caught:
        register(spec, Implementation(batch=lambda bars, params: {"value": []}))

    # then
    assert "duplicate indicator" in str(caught.value)


def test_an_incremental_spec_without_an_update_is_refused(isolated_registry: None) -> None:
    # given
    spec = IndicatorSpec(
        name="streamed",
        display_name="Streamed",
        category=Category.TREND,
        outputs=("value",),
        streaming=StreamingMode.INCREMENTAL,
        audit={"passed": True},
    )

    # when
    with pytest.raises(ValueError) as caught:
        register(spec, Implementation(batch=lambda bars, params: {"value": []}))

    # then
    assert "update()" in str(caught.value)


def test_a_core_spec_without_a_passed_audit_is_refused(isolated_registry: None) -> None:
    # given
    spec = IndicatorSpec(
        name="unaudited",
        display_name="Unaudited",
        category=Category.TREND,
        outputs=("value",),
        streaming=StreamingMode.BATCH_ONLY,
    )

    # when
    with pytest.raises(ValueError) as caught:
        register(spec, Implementation(batch=lambda bars, params: {"value": []}))

    # then
    assert "causality audit not passed" in str(caught.value)


def test_the_probe_catches_an_indicator_that_reads_the_next_bar(
    isolated_registry: None,
) -> None:
    # given: a spec that publishes tomorrow's close
    def peeking(
        bars: Sequence[Candle], params: Mapping[str, ParamValue]
    ) -> dict[str, list[float | None]]:
        closes = [bar.c for bar in bars]
        return {
            "value": [
                closes[index + 1] if index + 1 < len(closes) else None
                for index in range(len(closes))
            ]
        }

    spec = IndicatorSpec(
        name="peeker",
        display_name="Peeker",
        category=Category.CONTEXT,
        outputs=("value",),
        streaming=StreamingMode.BATCH_ONLY,
        origin="custom",
    )
    register(spec, Implementation(batch=peeking))

    # when
    problems = causality_mismatches(spec, probe_bars())

    # then
    assert problems
    assert "bar 0" in problems[0]


def test_ema_cross_reports_which_leg_is_on_top() -> None:
    # given: a rising series, so the fast average leads from its first value
    bars = closes_bars([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])

    # when
    state = batch("ema_cross", bars, fast=2, slow=4)["state"]

    # then
    assert state == [None, None, None, 1.0, 1.0, 1.0]


def test_ema_slope_is_flat_on_a_flat_series() -> None:
    # given
    bars = closes_bars([1.0, 1.0, 1.0])

    # when
    slope = batch("ema_slope", bars, period=2)["pct"]

    # then
    assert slope == [None, None, 0.0]


def test_bollinger_position_is_the_middle_when_the_bands_have_no_width() -> None:
    # given
    bars = closes_bars([5.0, 5.0, 5.0])

    # when
    position = batch("bollinger_pos", bars, period=3)["pos"]

    # then
    assert position == [None, None, 0.5]


def test_volume_spike_is_volume_over_its_average() -> None:
    # given
    bars = closes_bars([10.0, 10.0, 10.0], volumes=[50.0, 100.0, 150.0])

    # when
    ratio = batch("volume_spike", bars, period=3)["ratio"]

    # then
    assert ratio == [None, None, 1.5]


@pytest.mark.parametrize("name", sorted(LAUNCH_SET))
def test_every_output_first_appears_within_its_declared_warmup(name: str) -> None:
    # given
    spec = get(name)
    params = probe_params(spec)
    bars = probe_bars(40)
    warmup = warmup_bars(spec, params)

    # when
    outputs = implementation_for(spec).batch(bars, params)

    # then: an output that appeared after the declared warm-up would leave the chart
    # short of a value the engine already uses, and an output at bar zero would be
    # published before any history exists.
    for output, series in outputs.items():
        first = next(index for index, value in enumerate(series) if value is not None)
        assert 1 <= first <= warmup, f"{name}.{output} first value at {first}, warm-up {warmup}"


@pytest.mark.parametrize("name", sorted(LAUNCH_SET))
def test_no_indicator_publishes_a_non_finite_number_on_a_flat_zero_volume_series(
    name: str,
) -> None:
    # given: a pool that never trades, which the universe keeps on purpose
    spec = get(name)
    bars = closes_bars([1.0] * 30, volumes=[0.0] * 30)

    # when
    outputs = implementation_for(spec).batch(bars, probe_params(spec))

    # then: zero division must surface as `None`, never as `nan` or `inf`, because
    # one non-finite value breaks the JSON column the runs list reads.
    for output, series in outputs.items():
        for value in series:
            assert value is None or math.isfinite(value), f"{name}.{output}"


@pytest.mark.parametrize("name", sorted(LAUNCH_SET))
def test_every_indicator_has_a_value_after_a_long_enough_series(name: str) -> None:
    # given: twice the declared warm-up, so no output is still warming up
    spec = get(name)
    params = probe_params(spec)
    bars = probe_bars(2 * warmup_bars(spec, params) + 10)

    # when
    outputs = implementation_for(spec).batch(bars, params)

    # then
    for output, series in outputs.items():
        assert any(value is not None for value in series), f"{name}.{output}"
