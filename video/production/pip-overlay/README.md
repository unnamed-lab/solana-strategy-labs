# Pip overlay animation pack

Animated Pip (PIPP) overlay assets for the Strategy Lab demo video: six reusable
states rendered from the canonical mascot rig, with transparent backgrounds.

## Canonical reference

Pip is built only from the three Strategy Lab mark lobes, unchanged:

- body `#a7f04b` (78 x 132 stadium), sprout `#12c98b` (27 x 62, rotated -27),
  arm `#1ff07c` (18 x 36, rotated 40), ink `#06130f` face in a 200 x 200 space.

Source of truth: `video/production/project/assets/pip.js` and
`video/production/design/pip-concept.html`. The wave pose (raised arm lobe plus
two motion arcs) reuses the shipped graphic def in
`docs/submission/graphics-source/index.html` (`#pip-wave`). No new character
was invented and no AI-generated frames were used: every frame is the same SVG
rig seeked through a GSAP timeline, so proportions cannot drift between states.

## Files

All animations are 600 x 600, 30 fps. Each state ships in three flavours:

- `.webp` animated WebP with alpha. Plays in browsers and as an `<img>` in
  HyperFrames. This is the transparent option that plays everywhere modern.
- `.mov` lossless alpha MOV (qtrle) for video editors that read it. Note: it
  does not play in browsers or Windows players (confirmed by the owner), so
  do not use it to preview.
- `_magenta.webm` VP9 WebM on a solid magenta (#ff00ff) background. Plays in
  browsers, VLC and Windows. Key the magenta out in the editor; it is far
  from every Pip colour, so the key is clean.

| File | State | Duration | Loops |
| --- | --- | --- | --- |
| `output/pipp_idle_loop.mov` / `.webp` | idle / listening | 6.6 s | yes, seamless |
| `output/pipp_confident.mov` / `.webp` | smug / confident | 3.0 s | no, ends at rest |
| `output/pipp_curious.mov` / `.webp` | curious / analysing | 3.0 s | no, ends at rest |
| `output/pipp_questioning.mov` / `.webp` | confused / questioning | 2.6 s | no, ends at rest |
| `output/pipp_positive_reaction.mov` / `.webp` | positive reaction | 2.0 s | no, ends at rest |
| `output/pipp_wave_goodbye.mov` / `.webp` | wave goodbye | 3.4 s | no, ends held |
| `output/pipp_static.png` / `.svg` | canonical rest pose | still | n/a |

Also in `output/`: `contact-sheet.png` (all six states on the product ground
colour) and `preview-1080p.png` (wave goodbye at demo overlay size over a real
product screenshot; the background there is a detail crop, for scale checking
only).

Alpha WebM was tested first and rejected: the ffmpeg build in this environment
drops the alpha plane when muxing VP8, VP9 and AV1 (decoded frames are fully
opaque), so alpha in a video container would have shipped with a wrong
background. Chrome MediaRecorder was also tested and produced zero-byte files
in this Chromium build, headed and headless. WebP alpha (ffmpeg) and MOV
alpha were verified by decoding frames and measuring the alpha channel
(min 0, max 255). The magenta WebMs were verified by decoding with ffprobe
(frame counts and durations match the WebP masters) and by playing one in
Chromium at 2.2 s next to the transparent WebP; both rendered Pip correctly.

## Where to use each state

Suggested placement in the 3-minute demo (adjust to the narration):

| Demo section | State |
| --- | --- |
| Opening, why a strategy needs testing | `pipp_confident` |
| Workspace introduction | `pipp_idle_loop` |
| CoinGecko data, market selection, indicators, configuration | `pipp_curious` |
| Unreliable setups, missing history, validation assumptions | `pipp_questioning` (briefly) |
| Completed backtest / report shown | `pipp_positive_reaction` |
| Closing | `pipp_wave_goodbye` |

Notes on meaning: the positive reaction marks workflow completion only. It
does not imply a strategy is profitable. Do not place `pipp_questioning` over a
genuine product error.

## How to place Pip in an editor

1. Import the WebP (transparent, no keying needed), or the magenta WebM with
   a chroma key on #ff00ff, onto a track above the screen recording. Skip the
   MOV unless your editor reads qtrle alpha and you want the lossless master.
2. Scale to about 230 to 380 px wide (12 to 20% of a 1920 px frame; the pack
   previews use 300 px). Keep one consistent corner for the whole film.
3. Recommended spot: bottom-right, about 56 px from the right edge and 190 px
   above the bottom, so Pip never enters the caption strip (bottom ~150 px)
   and stays clear of navigation, selectors, charts and results.
4. Use the idle loop as the bed. Cut a one-shot state (confident, curious,
   questioning, positive) over it at the matching narration beat; each returns
   to the rest pose, and the last frame matches the idle loop's rest pose, so
   cuts are invisible. The wave goodbye ends held: let it play to the end of
   the film, or freeze its last frame under the closing line.
5. Keep Pip under captions in z-order if captions are burned in last.

If Pip sits on the left instead of the right, flip the curious and questioning
clips horizontally so he still looks toward the product.

## Editable source and re-render

- `source/pip-rig.js`: the rig and one builder per state. Geometry constants
  are copied from the canonical film rig; builders only add parts the states
  need (folded arm, sprout perk/droop, smirk, wave smile and arcs).
- `source/states.html`: single-state page used for rendering
  (`?state=idle|confident|curious|questioning|positive|wave_goodbye`).
- `source/render.mjs`: renders every state frame by frame (transparent PNGs
  via headless Chromium, timeline seeked at 30 fps) and encodes MOV + WebP
  with ffmpeg. Run from the repo root:
  `node video/production/pip-overlay/source/render.mjs`
  It writes PNG sequences to `frames/` first (regenerable, not committed).
- `source/make-preview.mjs`: rebuilds `contact-sheet.png` and
  `preview-1080p.png` from the rendered frames.
- `source/encode-magenta.mjs`: derives the magenta WebM versions from the
  WebP masters (frame-exact, then deletes its temporary frames).
- `overlay/preview.html`: reusable 1920 x 1080 overlay preview. Open it (or
  add `?state=wave_goodbye&t=2.2&size=300`) to check placement and size over a
  real product screenshot before editing.
- `overlay/pip-overlay.html`: drop-in HyperFrames sub-composition playing the
  idle loop for one 18.46 s scene slot at the recommended position and size.
  Copy it into `video/production/project/compositions/`, mount it per the
  comment at the top of the file, then run `npm run check` in the project.
  This file was syntax-checked and its rig verified in Chromium through
  `overlay/preview.html`; it was not run through `hyperframes check` or a
  HyperFrames render.

Seek note for anyone editing the rig: timelines must be created with
`defaults: { immediateRender: false }`. Without it, chained `fromTo` tweens on
one property overwrite each other on seek (observed as wave arcs visible at
t=0 and a displaced arm mid-swing).

## QA performed

- Every state rendered and inspected at peak pose (contact sheet) and at
  260-300 px over a real 1080p product frame (caption strip clear).
- Alpha measured on decoded MOV and WebP frames for all six states
  (transparent corners, opaque character); VP8/VP9 WebM alpha shown absent.
- Idle loop: final frame matches the rest pose of the first frame.
- Wave goodbye: arm raise, three swings and held final pose inspected in
  frames across the clip; nothing clips at the canvas edge (padded viewBox).
- Durations and frame counts verified with ffprobe (MOV: 198/90/90/78/60/102
  frames at 30 fps).

## Limitations

- No alpha WebM from this ffmpeg build (VP8, VP9 and AV1 all drop alpha;
  Chrome MediaRecorder wrote zero-byte files). Use the transparent WebP in
  browsers and HyperFrames, or the magenta WebM with a #ff00ff chroma key in
  a desktop editor. The qtrle MOV is a lossless master for editors that read
  it; it will not preview in browsers or Windows players. If a tool only
  accepts alpha WebM, re-encode the PNG sequences with a WebM alpha-capable
  encoder elsewhere.
- `preview-1080p.png` uses a detail crop as its background, so product text is
  cropped there; it checks Pip scale and placement only.
- The HyperFrames overlay composition has not been through `hyperframes check`
  or a render; run both after mounting it in the film project.
