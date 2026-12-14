# Strategy Lab visual thread

Eight 1080 x 1350 graphics for the CoinGecko x Superteam Long Tail hackathon
thread: "Strategy Lab, from market data to tested strategies."

## Index

| File | Purpose |
| --- | --- |
| `assets/01-hook.png` | The hook: a real losing backtest, after costs |
| `assets/02-meet.png` | Meet Strategy Lab, four-step workflow |
| `assets/03-data.png` | CoinGecko data flow and example pool |
| `assets/04-strategy.png` | Strategy editor and the rule under test |
| `assets/05-test.png` | Real run figures and the four run states |
| `assets/06-risk.png` | Assumptions reviewed before the run |
| `assets/07-chain.png` | CoinGecko data, engine, Solana: what is live and what is not |
| `assets/08-goodbye.png` | Pip waves goodbye, Pip becomes the mark, repository link |
| `assets/contact-sheet.png` | All eight graphics together, for review |
| `captions.md` | Post captions, alt text and character counts |
| `thread-copy.md` | Pointer to captions.md (single source) |
| `evidence-map.md` | Every claim, its source and verification status |
| `design-system.md` | Colour, type, spacing and Pip conventions |
| `source/index.html` | Editable source for all eight cards |
| `source/export.mjs` | PNG and contact sheet export |
| `source/check-captions.mjs` | Verifies every post fits 280 characters |
| `source/assets/` | Copied fonts (Onest, Geist, Geist Mono) and screenshots |

## Export

From the repository root:

```bash
node docs/submission/visual-thread/source/export.mjs
node docs/submission/visual-thread/source/check-captions.mjs
```

The exporter uses the Playwright install in `web/node_modules`. If the
headless shell build is missing, point `PLAYWRIGHT_CHROMIUM_EXE` at a local
Chromium executable, or run `pnpm --dir web exec playwright install chromium`.

## Before posting

- Add the live application URL to graphic 08 and post 8 when one exists.
  None was found in the repository at export time; see evidence-map.md.
- Add a public demo video URL when hosted. A local preview exists at
  `video/production/strategy-lab-preview.mp4`.
- Re-run the caption check after any text change to captions.md.
