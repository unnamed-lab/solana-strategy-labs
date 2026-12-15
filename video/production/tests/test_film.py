"""Check the editable cut against its sources before spending time on an encode."""

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import soundfile as sf

FILM = Path(__file__).resolve().parents[1]
PROJECT = FILM / 'project'
VOICE = PROJECT / 'assets/audio/narration'
MANIFEST = json.loads((VOICE / 'voiceover-manifest.json').read_text())

sys.path.insert(0, str(FILM / 'scripts'))
import timeline  # noqa: E402


class Timeline(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.scene_hosts, self.scenes, self.audio = {}, [], {}
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'data-composition-src' in a and a.get('data-track-kind') == 'graphics':
            self.scenes.append((float(a['data-start']), float(a['data-duration'])))
        if 'data-composition-src' in a and a.get('data-track-kind') == 'captions':
            self.scene_hosts['captions'] = float(a['data-duration'])
        if tag == 'div' and a.get('id') == 'root':
            self.scene_hosts['root'] = float(a['data-duration'])
        if tag == 'audio' and a.get('id'):
            self.audio[a['src']] = (float(a['data-start']), float(a['data-duration']))


def test_scenes_cover_every_frame_once():
    # given the approved scene grid on the film's bar lines
    expected = [(scene.start_seconds, scene.duration_seconds) for scene in timeline.SCENES]
    # when mounted on the main timeline
    cut = Timeline(PROJECT / 'index.html')
    # then the footage changes exactly at the approved boundaries
    assert cut.scenes == expected


def test_root_and_captions_run_to_the_final_bar():
    # given the film's musical runtime
    runtime = timeline.total_seconds()
    # when the root and caption hosts are read back
    cut = Timeline(PROJECT / 'index.html')
    # then neither ends early or runs past the last bar
    assert cut.scene_hosts == {'root': runtime, 'captions': runtime}


def test_audio_uses_all_cues_at_the_recorded_offsets():
    # given the original stems and the composed score
    expected = {
        c['file']: (c['start_seconds'], round(sf.info(PROJECT / c['file']).duration, 5))
        for c in MANIFEST
    }
    expected['assets/audio/score-original.wav'] = (0, timeline.total_seconds())
    # when the project is read back
    cut = Timeline(PROJECT / 'index.html')
    # then each stem plays in full at its intended time
    assert cut.audio == expected


def _normalise(text):
    return re.sub('[^a-z]', '', text.lower()).replace('behaviour', 'behavior')


def test_caption_track_and_sidecar_preserve_speech_and_pauses():
    # given the approved text and source voice windows
    sidecar = FILM / 'strategy-lab-preview.srt'
    assert sidecar.is_file(), 'Missing review subtitles'
    # when comparing both forms of the subtitles
    html = (PROJECT / 'compositions/captions.html').read_text(encoding='utf-8')
    groups = re.findall(r'<p [^>]*data-start="([.\d]+)" data-duration="([.\d]+)"[^>]*>([^<]+)</p>', html)
    blocks = sidecar.read_text(encoding='utf-8').strip().split('\n\n')
    # then copy, times, actual word cues and gaps agree
    assert len(blocks) == len(groups)
    previous = 0
    for (start, length, text), block in zip(groups, blocks, strict=True):
        a, b = round(float(start)*1000), round((float(start)+float(length))*1000)
        assert previous <= a < b and b-a >= 800
        previous = b
        _, timing, line = block.splitlines()
        assert text == line
        assert [int(m)*60000+int(s)*1000+int(ms) for m,s,ms in re.findall(r'00:(\d\d):(\d\d),(\d{3})', timing)] == [a,b]


def test_captions_sit_on_native_words():
    # given captions laid from the native word timings
    html = (PROJECT / 'compositions/captions.html').read_text(encoding='utf-8')
    groups = re.findall(r'<p [^>]*data-start="([.\d]+)" data-duration="([.\d]+)"[^>]*>([^<]+)</p>', html)
    # when each phrase is matched back to the stem that says it
    for cue in MANIFEST:
        native = json.loads((VOICE / f"{cue['id']}.words.json").read_text())
        base = cue['start_seconds']
        remaining = list(native)
        text = ''
        while remaining:
            start, length, text = groups.pop(0)
            target = _normalise(text)
            spoken, taken = '', []
            while spoken != target:
                assert remaining, text
                token = remaining.pop(0)
                spoken += _normalise(token['text'])
                taken.append(token)
                assert len(taken) <= len(text.split()), text
            # then the caption starts on the exact native word and outlasts the speech
            assert abs(float(start) - (base + taken[0]['start'])) <= 0.0005, text
            shown_until = float(start) + float(length)
            assert base + taken[-1]['end'] - 0.001 <= shown_until, text
            assert shown_until <= base + cue['duration_seconds'] + 0.001, text
        assert not remaining
    assert not groups


def _letters(token):
    return re.sub('[^a-z]', '', token['text'].lower()).replace('behaviour', 'behavior')


def _stream(tokens):
    return ''.join(_letters(token) for token in tokens)


def _token_starting_at(tokens, index):
    cursor = 0
    for token in tokens:
        cursor += len(_letters(token))
        if index < cursor:
            return token
    raise AssertionError('word index outside the transcript')


def test_transcript_agrees_with_the_speech_and_the_native_timings():
    # given an independently transcribed copy of every stem
    for cue in MANIFEST:
        native = json.loads((VOICE / f"{cue['id']}.words.json").read_text())
        heard = json.loads((VOICE / f"{cue['id']}.transcript.json").read_text())['words']
        native_text = _stream(native)
        heard_text = _stream(heard)
        written = re.sub('[^a-z]', '', cue['text'].lower()).replace('behaviour', 'behavior')
        # when text and word onsets are compared, allowing hyphen splits
        assert native_text == heard_text == written
        cursor = 0
        for token in native:
            partner = _token_starting_at(heard, cursor)
            # measured drift reaches 0.248 s; 0.3 s allows token splits while still
            # catching a lost, merged or shifted phrase in the second transcription
            assert abs(float(token['start']) - float(partner['start'])) <= 0.3
            cursor += len(_letters(token))


def test_pip_is_shared_by_every_scene_and_stays_deterministic():
    # given the closing mascot and the six other scenes
    index = (PROJECT / 'index.html').read_text(encoding='utf-8')
    pip_js = (PROJECT / 'assets/pip.js').read_text(encoding='utf-8')

    # then one shared script serves all seven scenes, with no clock or repeat
    assert 'assets/pip.js' in index
    for scene in ('scene-01.html', 'scene-02.html', 'scene-03.html', 'scene-04.html', 'scene-05.html', 'scene-06.html'):
        markup = (PROJECT / 'compositions' / scene).read_text(encoding='utf-8')
        assert 'Pip.mount(' in markup, scene
        assert 'pip-clip' in markup, scene
        assert 'Pip.duck(' in markup, scene
    for forbidden in ('Math.random', 'Date.now', 'repeat:'):
        assert forbidden not in pip_js

