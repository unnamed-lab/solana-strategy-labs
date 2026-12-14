"""Compose the film's original 48-bar score: A minor, 104 BPM, no samples.

Everything here is synthesised from oscillators and seeded noise, so the piece is
deterministic, reproducible from this repository and unambiguously ours: no
sample library, no catalogue track and no third-party material. The arrangement
follows the submitted brief: a warm pad and the four-note motif open, rhythm and
bass arrive inside seven seconds, the middle sections develop without a drop, the
upper layer opens at the synthetic lab, and the closing bars strip back to a
controlled Am9(add11) resolution.

Stems are filtered with the same linear chain as the master, so they sum back to
the master exactly.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf

import timeline

SAMPLE_RATE = 48_000
CHANNELS = 2
SEED = 2_026_1213
MASTER_PEAK = 0.80  # about -1.9 dBFS: AAC overshoot stays under -1.0 dBTP after encode
HIGH_PASS_HZ = 30.0

# Main cycle, two bars per chord: Am9 - Fmaj7 - Cmaj7 - G6.
CHORD_CYCLE: tuple[str, ...] = ("Am9", "Fmaj7", "Cmaj7", "G6")
PAD_VOICINGS: dict[str, tuple[int, ...]] = {
    "Am9": (57, 60, 64, 71),
    "Fmaj7": (53, 57, 60, 64),
    "Cmaj7": (48, 52, 55, 59),
    "G6": (55, 59, 62, 64),
}
BASS_ROOTS: dict[str, int] = {"Am9": 33, "Fmaj7": 29, "Cmaj7": 36, "G6": 31}

# The signature: E5 - A5 - G5 - C6, short, short, short, long.
MOTIF_MIDI: tuple[int, ...] = (76, 81, 79, 84)
MOTIF_BEATS: tuple[float, ...] = (0.5, 0.5, 0.5, 1.5)
MOTIF_PHRASE_BARS: tuple[int, ...] = (2, 9, 15, 18, 24, 27, 36, 42, 45)
FINAL_CHORD: tuple[int, ...] = (57, 60, 64, 66, 71)  # Am9(add11)

BAR = timeline.bar_seconds()
BEAT = BAR / timeline.BEATS_PER_BAR
STEM_NAMES = ("pads", "bass", "percussion", "motif", "vocal", "accents")


def midi_hz(note: int) -> float:
    """Return the equal-tempered frequency of a MIDI note."""
    return 440.0 * 2 ** ((note - 69) / 12)


def _frames(duration_seconds: float, sample_rate: int) -> int:
    return max(1, int(round(duration_seconds * sample_rate)))


def _attack_release(count: int, attack: float, release: float, sample_rate: int) -> np.ndarray:
    """Return a smooth attack and release window without clicks."""
    t = np.arange(count, dtype=np.float32) / sample_rate
    length = count / sample_rate
    rise = np.clip(t / max(attack, 1e-4), 0.0, 1.0)
    fall = np.clip((length - t) / max(release, 1e-4), 0.0, 1.0)
    return np.sin(rise * math.pi / 2) ** 2 * np.sin(fall * math.pi / 2) ** 2


def _add(buffer: np.ndarray, mono: np.ndarray, start: int, gain: float, pan: float) -> None:
    """Add a mono voice into a stereo buffer at an equal-power pan position."""
    if start >= buffer.shape[0] or gain == 0:
        return
    mono = mono[: buffer.shape[0] - start]
    left = math.cos((pan + 1) * math.pi / 4)
    right = math.sin((pan + 1) * math.pi / 4)
    buffer[start : start + mono.shape[0], 0] += mono * gain * left
    buffer[start : start + mono.shape[0], 1] += mono * gain * right


def _chord_at(bar: int) -> str:
    """Return the chord under a bar, two bars per chord."""
    return CHORD_CYCLE[(bar // 2) % len(CHORD_CYCLE)]


def _tone(note: int, count: int, sample_rate: int, harmonics: tuple[float, ...],
          detune: float = 0.0, vibrato_hz: float = 0.0, vibrato_depth: float = 0.0) -> np.ndarray:
    """Return one additive oscillator with optional vibrato, as float32."""
    t = np.arange(count, dtype=np.float32) / sample_rate
    frequency = midi_hz(note) * (1.0 + detune)
    if vibrato_hz:
        t = t + vibrato_depth / (2 * math.pi * vibrato_hz) * np.sin(2 * math.pi * vibrato_hz * t)
    phase = 2 * math.pi * frequency * t
    voice = np.zeros(count, dtype=np.float32)
    for index, level in enumerate(harmonics, start=1):
        voice += level * np.sin(index * phase)
    return voice


def render_pads(duration_seconds: float, sample_rate: int, rng: np.random.Generator) -> np.ndarray:
    """Slow, wide, evolving pads: the harmonic floor of the whole piece."""
    count = _frames(duration_seconds, sample_rate)
    buffer = np.zeros((count, CHANNELS), dtype=np.float32)
    tail = 1.9
    for bar in range(0, timeline.TOTAL_BARS, 2):  # one block per chord change
        start = bar * BAR
        if start >= duration_seconds:
            break
        length = min(2 * BAR + tail, duration_seconds - start)
        if length <= 0.05:
            continue
        n = _frames(length, sample_rate)
        envelope = _attack_release(n, 1.15, 1.5, sample_rate)
        chord = FINAL_CHORD if bar >= 46 else PAD_VOICINGS[_chord_at(bar)]
        brightness = min(1.0, 0.58 + 0.42 * bar / 33)
        for voice, note in enumerate(chord):
            harmonics = (0.20 * brightness, 0.10 * brightness, 0.05 * brightness,
                         0.022 * brightness, 0.010 * brightness)
            detune = rng.uniform(-0.0022, 0.0022)
            mono = _tone(note, n, sample_rate, harmonics, detune=detune) * envelope
            mono += 0.55 * _tone(note, n, sample_rate, harmonics,
                                 detune=detune + rng.uniform(-0.003, 0.003)) * envelope
            _add(buffer, mono, _frames(start, sample_rate), 0.20 / len(chord),
                 -0.62 + 0.42 * voice)
        # a whisper of filtered air keeps the top from sounding synthetic
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        kernel = np.ones(96, dtype=np.float32) / 96
        air = np.convolve(noise, kernel, mode="same") * envelope * 0.05
        _add(buffer, air, _frames(start, sample_rate), 0.5, rng.uniform(-0.8, 0.8))
        if bar == 46:
            break
    return buffer


def render_bass(duration_seconds: float, sample_rate: int) -> np.ndarray:
    """Rounded sub on the chord root, then a soft mid pulse from bar eight."""
    count = _frames(duration_seconds, sample_rate)
    buffer = np.zeros((count, CHANNELS), dtype=np.float32)
    bars = min(timeline.TOTAL_BARS, math.ceil(duration_seconds / BAR))
    for bar in range(bars):
        if bar < 3 or bar >= 46:
            continue
        chord = _chord_at(bar)
        root = BASS_ROOTS[chord]
        sub_level = 0.30 if bar < 15 else 0.36
        for beat in (0.0, 2.0) if bar < 24 else (0.0, 1.5, 2.0, 3.5):
            start = bar * BAR + beat * BEAT
            if start >= duration_seconds:
                continue
            n = _frames(min(0.72, duration_seconds - start), sample_rate)
            envelope = np.exp(-np.arange(n, dtype=np.float32) / sample_rate * 3.4)
            envelope *= _attack_release(n, 0.014, 0.09, sample_rate)
            mono = _tone(root, n, sample_rate, (1.0, 0.16, 0.05)) * envelope
            _add(buffer, mono, _frames(start, sample_rate), sub_level, 0.0)
        if bar >= 6:
            for eighth in range(8):
                start = bar * BAR + eighth * BEAT / 2
                if start >= duration_seconds:
                    continue
                n = _frames(min(0.24, duration_seconds - start), sample_rate)
                envelope = np.exp(-np.arange(n, dtype=np.float32) / sample_rate * 16)
                envelope *= _attack_release(n, 0.008, 0.05, sample_rate)
                accent = 1.0 if eighth % 4 == 0 else 0.62
                mono = _tone(root + 12, n, sample_rate, (0.32, 0.12, 0.05)) * envelope
                _add(buffer, mono, _frames(start, sample_rate), 0.11 * accent,
                     -0.18 if eighth % 2 else 0.18)
    return buffer


def render_percussion(duration_seconds: float, sample_rate: int,
                      rng: np.random.Generator) -> np.ndarray:
    """A muted kick, fine digital ticks and nothing that competes with speech."""
    count = _frames(duration_seconds, sample_rate)
    buffer = np.zeros((count, CHANNELS), dtype=np.float32)
    bars = min(timeline.TOTAL_BARS, math.ceil(duration_seconds / BAR))
    for bar in range(bars):
        if 3 <= bar < 42:
            beats = (0.0, 2.0) if bar < 24 else (0.0, 1.0, 2.0, 3.0)
            if bar >= 36:
                beats = (0.0, 2.0)
            for beat in beats:
                start = bar * BAR + beat * BEAT
                if start >= duration_seconds:
                    continue
                n = _frames(min(0.30, duration_seconds - start), sample_rate)
                t = np.arange(n, dtype=np.float32) / sample_rate
                frequency = 46.0 + 78.0 * np.exp(-t * 26.0)
                phase = 2 * math.pi * np.cumsum(frequency) / sample_rate
                envelope = np.exp(-t * 12.5) * np.clip(t / 0.004, 0, 1)
                mono = (np.sin(phase) * envelope).astype(np.float32)
                _add(buffer, mono, _frames(start, sample_rate), 0.30, 0.0)
        if bar >= 9 and bar < 42:
            pattern = (0, 3, 6, 10, 13)
            for step in pattern:
                start = bar * BAR + step * BEAT / 4
                if start >= duration_seconds:
                    continue
                n = _frames(min(0.055, duration_seconds - start), sample_rate)
                t = np.arange(n, dtype=np.float32) / sample_rate
                envelope = np.exp(-t * 90.0)
                mono = (rng.normal(0.0, 1.0, n).astype(np.float32)
                        * np.sin(2 * math.pi * 3200 * t) * envelope)
                pan = -0.55 + 0.28 * (step % 3)
                _add(buffer, mono, _frames(start, sample_rate), 0.085, pan)
    return buffer


def render_motif(duration_seconds: float, sample_rate: int) -> np.ndarray:
    """The glassy four-note signature, restated across the journey."""
    count = _frames(duration_seconds, sample_rate)
    buffer = np.zeros((count, CHANNELS), dtype=np.float32)
    for phrase_index, bar in enumerate(MOTIF_PHRASE_BARS):
        if bar * BAR >= duration_seconds:
            continue
        doubling = bar >= 36
        level = 0.155 if bar < 36 else 0.135
        position = bar * BAR
        for note_index, note in enumerate(MOTIF_MIDI):
            start = position
            if start >= duration_seconds:
                break
            n = _frames(min(1.55, duration_seconds - start), sample_rate)
            t = np.arange(n, dtype=np.float32) / sample_rate
            envelope = np.exp(-t * 3.1) * np.clip(t / 0.006, 0, 1)
            mono = _tone(note, n, sample_rate, (1.0, 0.20, 0.10, 0.045)) * envelope
            if doubling:
                mono += 0.34 * _tone(note + 12, n, sample_rate, (0.5, 0.12)) * envelope
            pan = -0.24 if note_index % 2 == 0 else 0.24
            _add(buffer, mono, _frames(start, sample_rate), level, pan)
            position += MOTIF_BEATS[note_index] * BEAT
        if phrase_index and bar in (15, 24, 36):
            # a quieter answer a bar later keeps the phrase from repeating bare
            for note_index, note in enumerate(MOTIF_MIDI):
                start = (bar + 1) * BAR + sum(MOTIF_BEATS[:note_index]) * BEAT
                if start >= duration_seconds:
                    break
                n = _frames(min(1.1, duration_seconds - start), sample_rate)
                t = np.arange(n, dtype=np.float32) / sample_rate
                envelope = np.exp(-t * 3.6) * np.clip(t / 0.006, 0, 1)
                mono = _tone(note, n, sample_rate, (0.7, 0.14, 0.05)) * envelope
                _add(buffer, mono, _frames(start, sample_rate), level * 0.5, 0.18)
    return buffer


def render_vocal(duration_seconds: float, sample_rate: int) -> np.ndarray:
    """Barely audible wordless oohs used as harmonic texture, never as a lead."""
    count = _frames(duration_seconds, sample_rate)
    buffer = np.zeros((count, CHANNELS), dtype=np.float32)
    windows = ((9, 15), (36, 42))
    for first_bar, last_bar in windows:
        start = first_bar * BAR
        length = min((last_bar - first_bar) * BAR + 1.2, duration_seconds - start)
        if length <= 0.1:
            continue
        n = _frames(length, sample_rate)
        envelope = _attack_release(n, 1.4, 1.8, sample_rate)
        for voice, note in enumerate((57, 64, 71)):
            harmonics = (0.30, 0.16, 0.07, 0.03)
            mono = _tone(note, n, sample_rate, harmonics,
                         vibrato_hz=4.6, vibrato_depth=0.0009) * envelope
            mono += 0.5 * _tone(note + 7, n, sample_rate, (0.12, 0.05)) * envelope
            _add(buffer, mono, _frames(start, sample_rate), 0.055, -0.5 + 0.5 * voice)
    return buffer


def render_accents(duration_seconds: float, sample_rate: int,
                   rng: np.random.Generator) -> np.ndarray:
    """Transition swells built from the music itself, never a stock riser."""
    count = _frames(duration_seconds, sample_rate)
    buffer = np.zeros((count, CHANNELS), dtype=np.float32)
    for bar in (7, 15, 23, 29, 35, 41):
        start = bar * BAR
        length = min(BAR, duration_seconds - start)
        if length <= 0.1:
            continue
        n = _frames(length, sample_rate)
        t = np.arange(n, dtype=np.float32) / sample_rate
        rise = (t / length) ** 2
        note = PAD_VOICINGS[_chord_at(bar + 1)][0] + 12
        swell = _tone(note, n, sample_rate, (0.5, 0.2, 0.08), vibrato_hz=3.0,
                      vibrato_depth=0.002) * rise
        noise = rng.normal(0.0, 1.0, n).astype(np.float32) * rise * 0.35
        _add(buffer, swell + noise, _frames(start, sample_rate), 0.05, -0.3)
        _add(buffer, swell, _frames(start, sample_rate), 0.04, 0.3)
    return buffer


def compose_stems(duration_seconds: float | None = None,
                  sample_rate: int = SAMPLE_RATE,
                  seed: int = SEED) -> dict[str, np.ndarray]:
    """Return each musical layer as its own stereo buffer, before mastering."""
    if duration_seconds is None:
        duration_seconds = timeline.total_seconds()
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be greater than zero")
    if sample_rate < 8_000:
        raise ValueError("sample_rate must be at least 8000 Hz")

    rng = np.random.default_rng(seed)
    stems = {
        "pads": render_pads(duration_seconds, sample_rate, rng),
        "bass": render_bass(duration_seconds, sample_rate),
        "percussion": render_percussion(duration_seconds, sample_rate, rng),
        "motif": render_motif(duration_seconds, sample_rate),
        "vocal": render_vocal(duration_seconds, sample_rate),
        "accents": render_accents(duration_seconds, sample_rate, rng),
    }
    return master(stems, sample_rate)


def master(stems: dict[str, np.ndarray], sample_rate: int) -> dict[str, np.ndarray]:
    """Apply one shared master chain, so the stems still sum to the master."""
    length = max(stem.shape[0] for stem in stems.values())
    filtered: dict[str, np.ndarray] = {}
    mix = np.zeros((length, CHANNELS), dtype=np.float32)
    for name, stem in stems.items():
        padded = np.zeros((length, CHANNELS), dtype=np.float32)
        padded[: stem.shape[0]] = stem
        filtered[name] = high_pass(padded, sample_rate)
        mix += filtered[name]

    fade = end_fade(length, sample_rate)
    mix *= fade[:, None]
    for name in filtered:
        filtered[name] = filtered[name] * fade[:, None]

    peak = float(np.max(np.abs(mix)))
    if peak <= 0:
        raise ValueError("the composed score contains no audible music")
    envelope = _limiter_envelope(mix, peak * 0.55, sample_rate)
    mix = mix * envelope[:, None]
    for name in filtered:
        filtered[name] = filtered[name] * envelope[:, None]

    peak = float(np.max(np.abs(mix)))
    gain = MASTER_PEAK / peak
    return {name: (stem * gain).astype(np.float32) for name, stem in filtered.items()}


def _limiter_envelope(mix: np.ndarray, ceiling: float, sample_rate: int) -> np.ndarray:
    """Return a smooth gain envelope (at most 1) that pulls peaks toward the ceiling.

    Attack is immediate per block with a short look-ahead, release is slow, so
    short transients are reduced without pumping the sustained layers. The same
    envelope is applied to every stem, so the stems still sum to the master.
    """
    peak = np.max(np.abs(mix), axis=1).astype(np.float64)
    hop = 128
    blocks = len(peak) // hop
    if blocks == 0:
        return np.ones(len(peak), dtype=np.float32)
    block_peak = peak[: blocks * hop].reshape(blocks, hop).max(axis=1)
    target = np.minimum(1.0, ceiling / np.maximum(block_peak, 1e-9))
    release = 1.0 - math.exp(-hop / (0.12 * sample_rate))
    block_gain = np.ones(blocks, dtype=np.float64)
    for index in range(1, blocks):
        goal = target[index]
        previous = block_gain[index - 1]
        block_gain[index] = goal if goal < previous else previous + (goal - previous) * release
    lookahead = 4
    block_gain = np.concatenate([block_gain[lookahead:], np.full(lookahead, block_gain[-1])])
    gain = np.repeat(block_gain, hop)
    gain = np.pad(gain, (0, len(peak) - len(gain)), mode="edge")
    smooth_window = 512
    gain = np.convolve(
        np.pad(gain, (smooth_window // 2, smooth_window // 2), mode="edge"),
        np.ones(smooth_window) / smooth_window,
        mode="valid",
    )[: len(peak)]
    return np.minimum(gain, 1.0).astype(np.float32)


def end_fade(count: int, sample_rate: int) -> np.ndarray:
    """Return the closing fade applied to every stem, so the piece ends cleanly."""
    fade_seconds = 1.4
    fade = np.ones(count, dtype=np.float32)
    span = min(int(fade_seconds * sample_rate), count)
    if span:
        t = np.linspace(0.0, math.pi / 2, span, dtype=np.float32)
        fade[count - span :] = np.cos(t) ** 2
    return fade


def high_pass(buffer: np.ndarray, sample_rate: int) -> np.ndarray:
    """Remove sub-sonic energy with a linear ramp, identically per stem.

    A zero-phase frequency-domain ramp keeps the filter linear between stems, so
    the stems still sum to the master exactly, unlike a per-block recursive filter.
    """
    spectrum = np.fft.rfft(buffer, axis=0)
    frequencies = np.fft.rfftfreq(buffer.shape[0], 1.0 / sample_rate)
    ramp = np.clip((frequencies - HIGH_PASS_HZ * 0.6) / (HIGH_PASS_HZ * 1.4), 0.0, 1.0)
    filtered = np.fft.irfft(spectrum * ramp[:, None], n=buffer.shape[0], axis=0)
    return filtered.astype(np.float32)


def generate_score(duration_seconds: float | None = None,
                   sample_rate: int = SAMPLE_RATE,
                   seed: int = SEED) -> np.ndarray:
    """Return the finished stereo score; the sum of the mastered stems."""
    stems = compose_stems(duration_seconds, sample_rate, seed)
    return np.sum(np.stack(list(stems.values())), axis=0, dtype=np.float32)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=timeline.PROJECT / "assets/audio/score-original.wav")
    parser.add_argument("--stems", type=Path,
                        default=timeline.PROJECT / "assets/audio/stems")
    parser.add_argument("--sample-rate", type=int, default=SAMPLE_RATE)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    duration = timeline.total_seconds()
    stems = compose_stems(duration, args.sample_rate, args.seed)
    master_audio = np.sum(np.stack(list(stems.values())), axis=0, dtype=np.float32)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    sf.write(args.output, master_audio, args.sample_rate, subtype="PCM_24")
    args.stems.mkdir(parents=True, exist_ok=True)
    for name, stem in stems.items():
        sf.write(args.stems / f"{name}.wav", stem, args.sample_rate, subtype="PCM_24")

    rms = float(np.sqrt(np.mean(np.square(master_audio))))
    report = {
        "output": str(args.output),
        "stems": {name: str(args.stems / f"{name}.wav") for name in stems},
        "duration_seconds": round(master_audio.shape[0] / args.sample_rate, 6),
        "sample_rate": args.sample_rate,
        "channels": CHANNELS,
        "seed": args.seed,
        "tempo_bpm": timeline.TEMPO_BPM,
        "bars": timeline.TOTAL_BARS,
        "key": "A minor",
        "chords": list(CHORD_CYCLE),
        "final_chord": "Am9(add11)",
        "motif_midi": list(MOTIF_MIDI),
        "sections": [
            {"name": name, "id": section_id,
             "start_seconds": start, "duration_seconds": length}
            for name, section_id, start, length in timeline.section_spans()
        ],
        "true_peak": round(float(np.max(np.abs(master_audio))), 4),
        "rms_dbfs": round(20 * math.log10(rms), 2) if rms > 0 else None,
        "licence": (
            "Original composition synthesised by video/production/scripts/compose_score.py. "
            "Contains no samples, no catalogue track and no third-party material."
        ),
        "attribution": "Original score for Strategy Lab",
    }
    report_path = timeline.PROJECT / "assets/audio/score-manifest.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
