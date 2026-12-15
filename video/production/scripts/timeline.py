"""Own the film's musical grid so scenes, narration and the score cannot drift apart.

The film is cut to 104 BPM in 4/4: one bar is 2.307692 s and the whole piece is
48 bars (110.7692 s). Scene cuts land on bar lines, narration enters on beat four
of the first bar it sits in, and the score's six phases are anchored to the same
grid. Every other script imports this module rather than repeating the numbers.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

FILM = Path(__file__).resolve().parents[1]
PROJECT = FILM / "project"
VOICE = PROJECT / "assets/audio/narration"

TEMPO_BPM = 104
BEATS_PER_BAR = 4
TOTAL_BARS = 48
# Narration enters on beat four of the first bar after a cut, never on the cut.
VOICE_OFFSET_BARS = 0.8
# Rounded so every consumer writes the same decimals.
TIME_PRECISION = 6


def bar_seconds() -> float:
    """Return the length of one 4/4 bar at the film's tempo."""
    return 60.0 / TEMPO_BPM * BEATS_PER_BAR


def bars_to_seconds(bars: float) -> float:
    """Convert a bar position to seconds, rounded for stable markup."""
    return round(bars * bar_seconds(), TIME_PRECISION)


def total_seconds() -> float:
    """Return the film's runtime, which is the end of its final bar."""
    return bars_to_seconds(TOTAL_BARS)


@dataclass(frozen=True, slots=True)
class Scene:
    """One mounted scene, measured in bars from the first downbeat."""

    id: str
    composition: str
    file: str
    title: str
    bars: int
    start_bar: int

    @property
    def start_seconds(self) -> float:
        return bars_to_seconds(self.start_bar)

    @property
    def duration_seconds(self) -> float:
        return bars_to_seconds(self.bars)


@dataclass(frozen=True, slots=True)
class Section:
    """One phase of the score, named after the journey it accompanies."""

    id: str
    name: str
    start_bar: int
    bars: int

    @property
    def start_seconds(self) -> float:
        return bars_to_seconds(self.start_bar)

    @property
    def duration_seconds(self) -> float:
        return bars_to_seconds(self.bars)


# The cut. Opening, workspace and editor each keep a full eight-bar phase; the
# three proof scenes and the closing share the last twenty-four bars in sixes.
SCENES: tuple[Scene, ...] = (
    Scene("opening", "opening", "scene-01.html", "Signal", 8, 0),
    Scene("workspace", "workspace", "scene-02.html", "Discovery", 8, 8),
    Scene("editor", "editor", "scene-03.html", "Strategy construction", 8, 16),
    Scene("history", "history", "scene-04.html", "Backtesting", 6, 24),
    Scene("synthetic", "synthetic", "scene-05.html", "Synthetic market lab", 6, 30),
    Scene("workflow", "workflow", "scene-06.html", "Results", 6, 36),
    Scene("closing", "closing", "scene-07.html", "Brand resolution", 6, 42),
)

# Six eight-bar phases on the bar lines. The last phase carries the results
# scene's final bars and the closing together, so the resolution is musical
# rather than a separate sting.
SECTIONS: tuple[Section, ...] = (
    Section("signal", "Signal and discovery", 0, 8),
    Section("exploration", "Market exploration", 8, 8),
    Section("strategy", "Strategy construction", 16, 8),
    Section("backtesting", "Backtesting", 24, 8),
    Section("synthetic", "Synthetic market lab", 32, 8),
    Section("resolution", "Results and brand resolution", 40, 8),
)

# The grid is only trustworthy if the scenes tile it exactly and the score's
# phases start and end inside it.
assert SCENES[0].start_bar == 0, "the film must open on bar one"
assert sum(scene.bars for scene in SCENES) == TOTAL_BARS, "scenes must tile the film"
assert all(
    scene.start_bar + scene.bars == other.start_bar
    for scene, other in zip(SCENES, SCENES[1:])
), "scene starts must follow each other without a gap"
assert all(
    section.start_bar + section.bars <= TOTAL_BARS for section in SECTIONS
), "a score phase must end inside the film"
assert sum(section.bars for section in SECTIONS) == TOTAL_BARS, (
    "score phases must cover the film"
)

# One narration cue per scene, in scene order. Cue ids resolve the native word
# timings and the independent transcript beside each stem.
CUES: tuple[tuple[str, str, str], ...] = (
    (
        "braith-01",
        "opening",
        "Building a trading strategy is only the beginning. You also need to "
        "understand its rules, test its assumptions, and measure its behaviour.",
    ),
    (
        "braith-02",
        "workspace",
        "Strategy Lab brings market research, technical analysis, and strategy "
        "development into one focused workspace.",
    ),
    (
        "braith-03",
        "editor",
        "Build strategies from explicit conditions, configure indicators, and "
        "define how trades are sized, managed, and evaluated.",
    ),
    (
        "braith-04",
        "history",
        "Evaluate strategies against eligible historical market data, with "
        "trading costs and risk assumptions made explicit.",
    ),
    (
        "braith-05",
        "synthetic",
        "The Synthetic Market Lab provides controlled, reproducible scenarios "
        "for evaluating market-structure detection, replay behaviour, and the "
        "quality of the evidence.",
    ),
    (
        "braith-06",
        "workflow",
        "The goal is a more transparent research process: define the rules, "
        "understand the assumptions, and examine the evidence before trusting "
        "a strategy.",
    ),
)


def scenes_by_id() -> dict[str, Scene]:
    """Return the cut keyed by scene id."""
    return {scene.id: scene for scene in SCENES}


def section_spans() -> list[tuple[str, str, float, float]]:
    """Return each score phase as a name, id and second span."""
    return [
        (s.name, s.id, s.start_seconds, s.duration_seconds) for s in SECTIONS
    ]


def voice_windows(manifest: list[dict[str, object]]) -> list[tuple[float, float]]:
    """Return when narration is audible, for ducking and review checks."""
    return [
        (float(c["start_seconds"]), float(c["start_seconds"]) + float(c["duration_seconds"]))
        for c in manifest
    ]


def build_manifest() -> list[dict[str, object]]:
    """Return the narration manifest with cues placed on the film's grid."""
    import soundfile as sf

    scenes = scenes_by_id()
    manifest: list[dict[str, object]] = []
    for cue_id, scene_id, text in CUES:
        path = VOICE / f"{cue_id}.wav"
        duration = round(float(sf.info(path).duration), 5)
        start = round(
            bars_to_seconds(scenes[scene_id].start_bar + VOICE_OFFSET_BARS), 6
        )
        if start + duration > scenes[scene_id].start_seconds + scenes[scene_id].duration_seconds:
            raise ValueError(f"{cue_id} runs past its scene")
        manifest.append(
            {
                "id": cue_id,
                "scene": scene_id,
                "text": text,
                "file": f"assets/audio/narration/{cue_id}.wav",
                "start_seconds": start,
                "duration_seconds": duration,
                "expected_caption_words": len(text.split()),
                "voice": "HeyGen Voice Turbo / Braith (Evocative & Natural)",
                "voice_id": "9252544abbc04ed48ecb2e7394cdf5f3",
                "voice_culture": "en-GB",
            }
        )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="rewrite the narration manifest")
    parser.add_argument("--json", action="store_true", help="print the grid as JSON")
    args = parser.parse_args()

    manifest = build_manifest()
    report = {
        "tempo_bpm": TEMPO_BPM,
        "total_bars": TOTAL_BARS,
        "bar_seconds": round(bar_seconds(), 6),
        "total_seconds": total_seconds(),
        "scenes": [
            {
                "id": s.id,
                "composition": s.composition,
                "file": s.file,
                "start_bar": s.start_bar,
                "bars": s.bars,
                "start_seconds": s.start_seconds,
                "duration_seconds": s.duration_seconds,
            }
            for s in SCENES
        ],
        "sections": [
            {
                "id": s.id,
                "name": s.name,
                "start_bar": s.start_bar,
                "bars": s.bars,
                "start_seconds": s.start_seconds,
                "duration_seconds": s.duration_seconds,
            }
            for s in SECTIONS
        ],
        "voiceovers": manifest,
    }
    if args.write:
        (VOICE / "voiceover-manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print(f"{TEMPO_BPM} BPM | {TOTAL_BARS} bars | {total_seconds():.4f} s")
    for scene in SCENES:
        print(
            f"  {scene.id:10s} bars {scene.start_bar:2d}-{scene.start_bar + scene.bars:2d} "
            f"{scene.start_seconds:8.4f} +{scene.duration_seconds:7.4f}"
        )
    for cue in manifest:
        print(
            f"  voice      {cue['id']} at {cue['start_seconds']:8.4f} "
            f"+{cue['duration_seconds']:7.4f}"
        )


if __name__ == "__main__":
    main()
