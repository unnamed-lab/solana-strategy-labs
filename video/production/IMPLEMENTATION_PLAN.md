# Strategy Lab submission film | implementation plan

**Goal:** Deliver a 115-second, 1920 × 1080 editable HyperFrames project with the owner-approved seven scenes and genuine current product evidence, invite owner review of its rendered preview, then export the review-approved final MP4.

**Architecture:** Offline, deterministic HyperFrames HTML/GSAP project; one composition for each supplied scene; one scene per composition; one root composition; one caption-track composition driven by locally recorded SAPI word timestamps; separate voice and instrumental WAV tracks. Product media are direct 1920 × 1080 Playwright screenshots of the running, current app. Capture and generation remain entirely in this project subdirectory or in the isolated browser/cache directory.

**Tech stack:** Cached HyperFrames CLI 0.9.23; static HTML, CSS and seekable GSAP; Next.js serving the unmodified checked-in local build against only an isolated cache-only SQLite snapshot; Playwright MCP for direct visual interaction and screenshot evidence; installed Windows `System.Speech.Synthesis`; locally installed NumPy and SoundFile for a score generated from seeded parameters; FFmpeg and FFprobe.

**Spec:** `video/production/DESIGN.md`. Exact story, scene durations, six narration lines and mandatory claims are supplied by the owner in the request and are recorded there.

## Global constraints

- Use one consistent source for every truthful screenshot and application label.
- A locally configured historical test is not a real verified result; omit any claim to trade or benchmark success when source evidence does not show it.
- Label the synthetic laboratory at the point of use and never imply synthetic performance proves live historical accuracy or profitability.
- Keep the seven exact scenes in the owner's supplied order at `[0,10)`, `[10,28)`, `[28,47)`, `[47,65)`, `[65,85)`, `[85,105)` and `[105,115)`.
- Use local cached dependencies and original, locally generated audio. No live data calls, third-party-media downloads, tracking, paid APIs, provider secrets, or external uploads.
- Keep the owner-specified project, route, logos, fonts, screen controls and source state intact. Do not alter product code, API code, runtime data or any live database.
- Omit unsupported results and incomplete features. Simulation-only product copy must not imply live execution.
- Inspect every actual rendered scene, route, word cue and final-file probe. Stop after the review MP4 and preview URL until owner feedback.
- Preserve the working tree and its existing uncommitted project changes. Add work only inside `video/production/`.

## Review focus

1. A history-eligibility or API error could be cut to resemble a successful run. Verify every historical screen and exclude refused results.
2. A generated benchmark could be mistaken for real market data. Retain its genuinely rendered synthetic-data boundary and visible label through close-ups.
3. A subtitle could claim to match narration but drift. Capture actual speech-engine word-event positions and compare all groups against the six actual audio lines.
4. A screenshot could be fabricated or date stale. Capture through the current app and local isolated test cache, and do not hide errors by retouching pixels.
5. An unsupported feature or interface could imply live trading or actual reliability. Check narration, every caption, graphic, icon and end card against the owner's claims.

## File map

- `video/production/DESIGN.md` — owner's approved seven-scene direction and research evidence boundary.
- `video/production/IMPLEMENTATION_PLAN.md` — decisions, acceptance and review focus.
- `video/production/task_plan.md` and `notes.md` — task progress and source provenance.
- `video/production/project/index.html` — root 115-second editable timeline and soundtrack metadata.
- `video/production/project/compositions/scene-*.html` — seven source-footage scenes plus the single animated explanatory-scene template as specified by HyperFrames.
- `video/production/project/compositions/captions.html` — caption source data and one timed line per actual narrated word group.
- `video/production/project/assets/` — genuine applicant screenshots, product mark, brand fonts, logged local audio, narration, soundtrack and word-level cue transcript.
- `video/production/scripts/` and `video/production/tests/` — reproducible offline audio composition and its deterministic signal checks.
- `video/production/project/SPEC.md` — 115-second, frame-based shot list.
- `video/production/project/STORYLINES.md` — exact supplied owner storyline.
- `video/production/REVIEW.md` — measured preview duration, source list, real claims, independent checks and open factual review.
- `video/production/strategy-lab-preview.mp4` — compressed 115-second H.264 owner-review render.
- `video/production/strategy-lab-final.mp4` — created only after explicit approval.

### Task 1: Verify the existing toolchain and initialise the isolated video project

**Files:** HyperFrames template files under `video/production/project/`; this plan and `task_plan.md`.

- [ ] **Step 1: Confirm HyperFrames 0.9.23 from its existing npm cache, check ffmpeg/ffprobe, and record usage as unknown where unsupported.** Never attempt a new network install.
- [ ] **Step 2: Initialise the existing directory using the already installed CLI, without generating a new skill or installing a dependency.**

  `node C:/Users/user/AppData/Local/npm-cache/_npx/702923228c2ce1e6/node_modules/hyperframes/bin/hyperframes.mjs init video/production/project --skip-skills --non-interactive --resolution landscape`

  Expected: local scaffold, 1920 × 1080 root, Node 22+ renderer, no dependency installation.
- [ ] **Step 3: Save the exact two project story documents, eight scene boundaries, 115-second root timing and claim boundaries from `DESIGN.md` into editable project documentation.**
- [ ] **Step 4: Save the unchanged official bundled brand mark and official licensed font source files using the project toolchain's `copy` step.** Record provenance and original font licence files alongside them. Expected: no drawn or substitute mark and no missing font.

### Task 2: Capture real application footage in an isolated, cache-only browser

**Files:** Real screenshot output under `video/production/project/assets/screenshots/`; isolated SQLite and local server only under `.cache/film-lab/`.

- [ ] **Step 1: Build the isolated app snapshot using `python` and `scripts/e2e-sandbox.py prepare`.** Verify the command's output path is `.cache/film-lab/capture.sqlite` before launch. No real network or developer-database writes.
- [ ] **Step 2: Start only the Next frontend and `scripts/e2e-sandbox.py serve` cache backend, with `API_BASE_URL` on loopback and secrets unset.** Confirm the backend rejects all non-loopback traffic.
- [ ] **Step 3: Use the Playwright MCP to open the exact current home/Lab at 1920 × 1080; read accessibility state, run console and network checks, wait for loaded screenshots and capture.**
- [ ] **Step 4: Open and capture the actual New Strategy screen, then the actual eligible historical-data and backtest-setup workflow where it loads.** Preserve actual visible interface text. Capture real files only.
- [ ] **Step 5: Exclude all failed or stale screenshots. In particular, do not use the failed-run screen in the December 13 audit report as historical evidence.** If any live historical run refuses with 503 or no eligible data, record that blocker and use the owner's expressly approved workflow-only sequence.
- [ ] **Step 6: Open Synthetic Market Lab and inspect the source-labelled generator, working replay, pattern evidence and genuine controls.** Only capture a repeatable run after checking the current screen and console. Do not display synthetic benchmark summary text outside the marked synthetic lab.
- [ ] **Step 7: Capture the five actual full-screen Playwright MCP PNGs inside the project assets, with native pixels and no retouching.** If the browser MCP cannot save the exact route directly, stop and document the missing footage rather than constructing a UI image.
- [ ] **Step 8: Check every PNG and its actual route, visible state, resolution and source status; use only screens proven in a real browser.**

### Task 3: Record exact narration and build the offline original soundtrack

**Files:** Actual voice stems and music beneath `video/production/project/assets/audio/`; actual timestamps `assets/captions/word-timings.json`.

- [ ] **Step 1: Produce one narration WAV per actual supplied spoken line using the locally installed Microsoft Zira Desktop voice at a measured calm speech rate.** Use exact approved UK English copy; do not rewrite or add a result claim.
- [ ] **Step 2: Record `SpeakProgress` events into timestamp JSON for every actual spoken word and WAV sample rate.** Verify sorted contiguous source phrases, nonnegative start times, audible word durations and exact text equality with `DESIGN.md`.
- [ ] **Step 3: Implement and test a seeded local score composer in `video/production/scripts/compose_score.py`.** Verify deterministic renders, exact 115-second sample count, two separate stereo channels, bounded peak and refusal of invalid audio configuration in `video/production/tests/test_compose_score.py`. Run pytest before and after; the test results define correctness.
- [ ] **Step 4: Mix only the locally synthesised, original 48 kHz electronic score and exact narration WAVs; the narration must be audible above the soundtrack.** Normalise and meter peaks with `ffmpeg`; no source audio without a clear licence or owner approval.
- [ ] **Step 5: Draft 3–5-word on-screen subtitle groups from the captured spoken-word event times.** No inferred evenly apportioned timings; all text inside title-safe area; title-card beats kept readable.
- [ ] **Step 6: Hear the complete speech WAV and complete mixed playback.** Log narrator type and accent for owner review.

### Task 4: Assemble the exact seven-scene HyperFrames timeline

**Files:** `index.html`; `compositions/scene-*.html`; `compositions/captions.html`; `assets/SPEC.md`; `assets/STORYLINES.md`.

- [ ] **Step 1: Add one authentic one-scene composition for each specified frame-bound interval, keeping the genuine image source and actual interface intact.**
- [ ] **Step 2: Add precise per-scene layout and a restrained, seekable zoom/fade over the original captured pixels only.** Keep each native 16:9 screenshot letterboxed/cropped only within user-safe decorative framing; never move, cover or fabricate a control.
- [ ] **Step 3: Add only owner-named copy and verbatim user captions, with all actual in-scene qualifiers.** The price/cost/workflow graphic is labelled an explanation, not a results dashboard.
- [ ] **Step 4: Build the workflow diagram incrementally from exactly “Market data → Strategy rules → Risk and costs → Historical testing → Results and analysis” at 85 seconds.** This is clearly motion-graphic and contains no numeric or financial result.
- [ ] **Step 5: Reference the actual strategy-lab product icon and licensed font assets; compose an original closing chart motif as a graphic, without implying a price or a performance curve.**
- [ ] **Step 6: Add six narration stem clips, one exactly timed 48 kHz score clip, the single editable captions track and `tracks` mapped to the exact HyperFrames root timeline.** Register all scene and caption timelines for deterministic Studio seeking.

### Task 5: Verify the editable preview and stop for owner review

**Files:** `REVIEW.md`, `strategy-lab-preview.mp4`, project under `video/production/project/`.

- [ ] **Step 1: Run the HyperFrames 0.9.23 CLI lint and JSON check against the project's own root.** Fix errors. Read and disposition every warning.
- [ ] **Step 2: Snapshot and open every scene at a representative midpoint and at the first and last frames.** Inspect readabilty, crop, actual product state, safe area and the hard-cut transitions in the rendered images themselves.
- [ ] **Step 3: Read every generated caption and subtitle sidecar against its exact actual speech-event source timings and original audio.**
- [ ] **Step 4: Probe both generated audio and complete MP4.** Assert MP4 is H.264, 1920 × 1080, 30 fps, exactly 115 seconds, with audible dual-track production sound and a nonempty file. Play and review the encode. No broken frame, accidental input text, synthetic-history implication, narration drift or unsupported result.
- [ ] **Step 5: Open the editable HyperFrames browser preview and save its URL.** Deliver the editable project, compiled review MP4, preview URL, narrator/accent and honest outstanding research-evidence limitation. Explicitly stop for owner factual, caption, sound and scene-order review. Do not create the delivery MP4 or say the cut is final.

### Task 6: Create the final export after explicit owner feedback

**Files:** `video/production/strategy-lab-final.mp4`, approval and changes in `REVIEW.md`.

- [ ] **Step 1: Record each actual owner correction and confirm the updated exact screen claims, screen states, captions and audio.**
- [ ] **Step 2: Make only requested edits to the current truthful footage and exact HyperFrames scenes.** Preserve the real workflow-state distinctions.
- [ ] **Step 3: Repeat every scene visual, spoken-word, copyright, boundary and final-output check; independently probe and view the exact 115-second H.264.**
- [ ] **Step 4: Render the approved final at the requested 1920 × 1080 delivery quality, verify the filename, MP4 properties, licence/source disclosures and zero missing frames, and deliver it with the editable project.**

## Stop conditions

At the preview milestone, stop and wait for owner review even if every technical gate passes. Stop earlier if current-route Playwright evidence or a real-app capture is inaccessible, narrator/audio checks fail, synthetic input is not visibly source-labelled or truth-segregated, source media's logo or font licence cannot be verified, or an MP4 frame contradicts the actual screen.
