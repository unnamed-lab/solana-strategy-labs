# Superteam submission assets (standalone copy)

Self-contained copy of the Superteam Earn Long Tail submission package,
created 14 December 2026 so the new-prompt assets live in their own folder,
separate from the earlier portrait campaign in `../visual-thread/`.

## Contents

| Path | Purpose |
| --- | --- |
| `graphics/01-problem.png` | Post 1: the problem, real losing EMA run |
| `graphics/02-strategy-lab.png` | Post 2: meet Strategy Lab, four-step workspace |
| `graphics/03-coingecko-data.png` | Post 3: CoinGecko data layer flow |
| `graphics/04-strategy-testing.png` | Post 4: editor and rule under test |
| `graphics/05-data-quality.png` | Post 5: data quality checks |
| `graphics/06-pipp-goodbye.png` | Post 6: Pip waves goodbye, repository call to action |
| `graphics/contact-sheet.png` | All six graphics together |
| `x-thread.md` | Six post captions with alt text (all verified at or under 280 characters) |
| `superteam-answers.md` | Three form-ready submission answers with evidence |
| `readiness-audit.md` | Checklist audit with statuses and manual actions |
| `asset-guide.md` | Per-graphic purpose, sources and truth labels |

All graphics are 1600x900 PNGs built from real product screenshots, the
canonical Pip concept in `video/production/design/`, incumbent brand tokens
and website fonts (Onest, Geist, Geist Mono).

## Source of truth and re-export

Editable source and exporter stay at `../graphics-source/`:

```bash
node docs/submission/graphics-source/export.mjs
node docs/submission/graphics-source/check-thread.mjs
```

Re-export writes to `../graphics/`; refresh this folder by copying the PNGs
and markdown files across afterwards. Verified at copy time: SHA-256 of
every file in this folder matched its source in `../graphics/` and `../`.

## Before submitting

Open `readiness-audit.md`: the live app URL and public demo video link are
still missing inputs (none exist in the repository). Add them to graphic 06
and post 6 when available; do not submit placeholder links.
