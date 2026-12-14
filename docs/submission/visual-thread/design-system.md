# Design system for the visual thread

Adapted from the incumbent product system in `web/app/globals.css` and
`DESIGN.md`. No new tokens were invented for this campaign.

## Canvas

- 1080 x 1350 px (4:5 portrait), exported as PNG at 1x.
- Safe padding: 72 px sides, 64 px top, 56 px bottom.
- Footer on every card: left context line, right page number `01 / 08` etc.

## Colour tokens (from `web/app/globals.css`)

| Token | Value | Use |
| --- | --- | --- |
| `--bg` | `#04120d` | Card ground |
| `--surface` / `--surface-2` / `--surface-3` | `#071a12` / `#0a2117` / `#0d2a1d` | Panels, shots, pills |
| `--border` / `--border-strong` | `#12301f` / `#1d4530` | Hairlines, shot frames |
| `--text` / `--muted` / `--faint` | `#eaf2ec` / `#93a89b` / `#6d8377` | Type hierarchy |
| `--accent` | `#a9ef4a` | Primary accent, live status |
| `--pos` / `--neg` / `--warn` | `#45e08c` / `#ff6172` / `#f6c453` | Semantics only: positive, negative, development |

Pip colours come from `video/production/design/pip-concept.html`: body
`#a7f04b`, sprout `#12c98b`, arm `#1ff07c`, ink `#06130f`.

## Typography (website fonts, from `web/app/fonts/`)

- Display and headlines: Onest, weight 620-640, tight tracking (-0.025em).
- Body and labels: Geist. Figures use tabular numerals.
- Mono labels and data lines: Geist Mono, sentence case, no tracked caps.
- Headline scale: 82 px on graphic 01, 68 px standard, 58 px where a panel
  follows. Body 19-25 px, captions 19 px. Nothing below 15 px.

## Layout and components

- Screenshot frames: 24 px radius, 1 px `--border-strong` border. Screenshot
  frames are sized to the source aspect (936 x 526) so product screenshots
  are shown uncropped.
- Panels: 20 px radius, `--surface` fill, `--border` hairline, 26-28 px padding.
- KPI cards: 18 px radius, Onest figures at 34-40 px.
- Status pills: green (`--pos`) means working in this build, amber (`--warn`)
  means in development. One pill per state, never decorative.
- Background: flat `--bg` with a faint 120 px grid and one restrained radial
  accent wash. No gradients on text, no glow effects.

## Pip rules (from the concept sheet guardrails)

- Build only from the three stadium lobes of the mark. No new shapes.
- Poses used: rest (graphic 05, 08 strip), lean 10 degrees (graphic 01),
  react with wide eyes and open mouth (graphic 06), wave with the arm lobe
  raised and two motion arcs (graphic 08).
- Pip never covers a number, a candle or body text. Graphic 08 closes with
  the morph strip: Pip at 0 degrees becomes the mark at 45 degrees.

## Attribution

- "Data by CoinGecko" pill on graphics 03 and 07, footer credit on 03 and 08.
- "Simulation only" badge on graphics 01, 02, 04, 05, 06, 08.
- No partner logos are redrawn or implied as endorsement.
