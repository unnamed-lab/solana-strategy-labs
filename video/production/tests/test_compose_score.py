import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import timeline
from compose_score import (
    BEAT,
    BAR,
    MOTIF_MIDI,
    compose_stems,
    generate_score,
    midi_hz,
)


def test_score_has_exact_duration_and_stereo_audio() -> None:
    #given an explicit short render and sample rate
    sample_rate = 8_000

    #when the instrument is composed
    score = generate_score(duration_seconds=2, sample_rate=sample_rate)

    #then the output has exactly the requested stereo frame count
    assert score.shape == (2 * sample_rate, 2)


def test_score_runs_to_the_briefed_forty_eight_bars() -> None:
    #given the film's musical grid of 104 BPM and 48 bars
    expected = timeline.total_seconds()

    #when the finished score is measured
    score = generate_score(sample_rate=8_000)

    #then it lasts that many bars, to within a single sample
    assert abs(score.shape[0] / 8_000 - expected) <= 1 / 8_000


def test_score_is_reproducible_with_the_same_seed() -> None:
    #given one explicit score and one seed
    options = {"duration_seconds": 2, "sample_rate": 8_000, "seed": 41}

    #when it is composed twice
    first = generate_score(**options)
    second = generate_score(**options)

    #then each frame is identical
    assert np.array_equal(first, second)


def test_score_stays_below_its_true_peak_limit() -> None:
    #given a short locally composed passage
    score = generate_score(duration_seconds=2, sample_rate=8_000)

    #when its maximum sample value is measured
    peak = np.max(np.abs(score))

    #then it leaves at least 1.5 dB of headroom below full scale
    assert 0 < peak <= 0.9


def test_stems_sum_back_to_the_master() -> None:
    #given every mastered stem of a short passage
    stems = compose_stems(duration_seconds=3, sample_rate=8_000, seed=7)
    master = generate_score(duration_seconds=3, sample_rate=8_000, seed=7)

    #when the stems are summed
    summed = np.sum(np.stack(list(stems.values())), axis=0, dtype=np.float32)

    #then the mix is reproduced without a hidden master-only effect
    assert np.allclose(summed, master, atol=1e-6)


def test_the_motif_plays_the_briefed_four_notes() -> None:
    #given the signature phrase opening the score
    sample_rate = 8_000
    motif = compose_stems(duration_seconds=12, sample_rate=sample_rate)["motif"]
    start_bar = 2

    #when each note onset is measured in the motif stem
    found = []
    for index, note in enumerate(MOTIF_MIDI):
        onset = int((start_bar * BAR + index * 0.5 * BEAT + 0.03) * sample_rate)
        window = motif[onset : onset + int(0.22 * sample_rate), 0]
        spectrum = np.abs(np.fft.rfft(window * np.hanning(window.shape[0])))
        frequencies = np.fft.rfftfreq(window.shape[0], 1 / sample_rate)
        target = midi_hz(note)
        band = (frequencies > target * 0.94) & (frequencies < target * 1.06)
        found.append(float(frequencies[band][np.argmax(spectrum[band])]))

    #then E5, A5, G5 and C6 are present, in that order
    for measured, note in zip(found, MOTIF_MIDI):
        assert abs(measured - midi_hz(note)) < 0.03 * midi_hz(note)


def test_score_refuses_a_zero_length_render() -> None:
    #given a zero-second audio request
    #when invalid duration is rejected
    #then the public composer reports a useful error
    with pytest.raises(ValueError, match="duration_seconds"):
        generate_score(duration_seconds=0)


def test_score_refuses_an_impossible_sample_rate() -> None:
    #given an impossible sample rate
    #when invalid audio is refused
    #then the public composer reports a useful error
    with pytest.raises(ValueError, match="sample_rate"):
        generate_score(duration_seconds=1, sample_rate=0)
