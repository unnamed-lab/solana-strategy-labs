"""Build the UK English subtitle master and HyperFrames track from Braith's stems.

Cue times come from the native word timings HeyGen returned beside each stem, so
captions sit on the words the voice actually says. The film's grid owns when each
stem starts; this script only lays phrases inside that window.
"""

import json
import re
from html import escape
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timeline

film = timeline.FILM
voice = timeline.VOICE
manifest = json.loads((voice / 'voiceover-manifest.json').read_text())

# Each cue is measured from its own stem, so word times are relative to the stem.
cues = []
for cue in manifest:
    words = json.loads((voice / f"{cue['id']}.words.json").read_text())
    cues.append((cue, words))

# Phrase lengths in written words. Short fragments are merged with a neighbour so
# no cue needs reading faster than about 3 words a second.
breaks = [[4, 4, 7, 7], [5, 2, 7], [5, 2, 6, 3],
          [4, 3, 3, 5], [5, 3, 4, 8], [8, 3, 3, 8]]


def normalise(text):
    return re.sub('[^a-z]', '', text.lower()).replace('behaviour', 'behavior')


def stamp(ms):
    return f'00:{ms//60000:02}:{ms//1000%60:02},{ms%1000:03}'


index = 0
tokens = [w for _, words in cues for w in words]
subtitles, lines = [], []
for (cue, timed), sizes in zip(cues, breaks, strict=True):
    words = cue['text'].split()
    assert sum(sizes) == len(words) == cue['expected_caption_words']
    phrases = []
    for size in sizes:
        text = ' '.join(words[:size])
        del words[:size]
        target = normalise(text)
        heard, taken = '', []
        while heard != target:
            assert index < len(tokens), text
            token = tokens[index]
            heard += normalise(token['text'])
            taken.append(token)
            index += 1
            assert len(taken) <= size, text
        assert heard == target, text
        onset = cue['start_seconds'] + taken[0]['start']
        phrases.append((round(1000*onset), text))
    end = round(1000*(cue['start_seconds']+cue['duration_seconds']))
    for (a, text), b in zip(phrases, [p[0] for p in phrases[1:]]+[end]):
        i = len(lines)+1
        subtitles.append(f'{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n')
        lines.append(f'    <p id="phrase-{i}" class="clip subtitle" data-start="{a/1000:g}" data-duration="{(b-a)/1000:g}" data-track-index="0">{escape(text)}</p>')
assert index == sum(len(words) for _, words in cues)
(film / 'strategy-lab-preview.srt').write_text('\n'.join(subtitles), encoding='utf-8')
track = film / 'project/compositions/captions.html'
track.parent.mkdir(exist_ok=True)
track.write_text('''<template>
  <style>
    #root { position:absolute; inset:0; }
    .subtitle {
      position:absolute; top:900px; left:192px; width:1536px; height:64px;
      text-align:center; font:510 38px/64px var(--body); letter-spacing:-.015em;
      color:var(--ink); white-space:nowrap;
    }
  </style>
  <div id="root" data-composition-id="captions" data-width="1920" data-height="1080">
''' + '\n'.join(lines) + '''
  </div>
  <script>
    const tl = gsap.timeline({paused:true});
    window.__timelines["captions"] = tl;
  </script>
</template>
''', encoding='utf-8')
print(f'{index} native tokens, {len(lines)} phrase cues, {track}')
