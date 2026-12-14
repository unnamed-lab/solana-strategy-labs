# Self-hosted typography

Onest Variable is the prose/display face. Geist Variable is the financial-data
face. Geist Mono is reserved for code and identifiers. `next/font/local` serves
the files from this deployment; builds and browsers do not contact a font CDN.
Prose and data are preloaded with metric-adjusted Arial fallbacks. Mono is loaded
only when used. Normal variable weight range: 100–900. Latin glyph coverage
includes UK English, $, £, €, the true minus sign, percentages and vertical arrows.
Other scripts use the declared system fallbacks; no multilingual coverage claim.

Unmodified official Google Fonts Latin variable WOFF2 files, retrieved 12 Dec 2026.
Each is redistributed under its accompanying SIL Open Font License 1.1 notice.
The old Instrument Sans asset remains unused for provenance; it is not loaded.

| File | Source | Bytes | SHA-256 |
|---|---|---:|---|
| `onest-latin-variable.woff2` | https://fonts.gstatic.com/s/onest/v11/gNMKW3F-SZuj7xmf-HY.woff2 | 33,760 | `052df74533250c2e0ca0c4bdd32de594e107d99c1648e63820ef9c6142067828` |
| `geist-latin-variable.woff2` | https://fonts.gstatic.com/s/geist/v5/gyByhwUxId8gMEwcGFU.woff2 | 29,400 | `19f9c92546aa300c312235e3125af1b81394d8db9a4bc4a425cd5b641d2d54e1` |
| `geist-mono-latin-variable.woff2` | https://fonts.gstatic.com/s/geistmono/v6/or3nQ6H-1_WfwkMZI_qYFrcdmg.woff2 | 23,128 | `684ad5b531f81d43c1e8c7038262d5db7cdc1f68006e04d6c7769efa8d33c8cc` |

Licences: [Onest](https://github.com/google/fonts/blob/main/ofl/onest/OFL.txt),
[Geist](https://github.com/google/fonts/blob/main/ofl/geist/OFL.txt),
[Geist Mono](https://github.com/google/fonts/blob/main/ofl/geistmono/OFL.txt).
No font package or runtime external request is required.
