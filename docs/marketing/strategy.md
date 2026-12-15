# Marketing strategy and content

## Positioning

Strategy Lab is a simulation-only research workspace for Solana DEX strategies.
Research the rules, replay the decisions and examine the risk before committing
capital. Evidence, rather than a profitable headline, is the organising idea.

Voice: technical, direct and accessible. UK English. Explain a term on first use.
Use "modelled borrowing", never venue funding. Avoid investment recommendations,
unmeasured speed claims, profitability promises and comparative superlatives.

## Audience and questions

| Audience | Question | Evidence and next step |
|---|---|---|
| Solana spot trader revisiting a rule-based setup each week | Would I change my setup after accounting for costs and failed exits? | Open a validated historical experiment, inspect marks and fills, revise one rule and compare in Runs |

This audience is a research hypothesis. No repeat-use or payment evidence is implied.

Primary action throughout: **Explore Strategy Lab**, `/lab`, guest research entry.
Secondary: **See how it works**, `/how-it-works`. Contextual links open the actual
builder, Runs, Universe and Reports. No separate sign-in CTA until a public sign-in
flow is verified. Do not create a pretend account form.

## Page-specific plan

| Route | Primary question | Distinct content |
|---|---|---|
| `/` | Why should I research here? | Large product preview, return versus context, varied capability compositions, workflow, risk, interactive replay, FAQ, close |
| `/product` | How do the areas connect? | Lab, Runs, Strategies, Universe, Reports, Settings, each linked to the app |
| `/features` | What exactly can I do? | Rule development, supported indicators, simulation, replay, reports and limitations |
| `/how-it-works` | What happens on my first visit? | Configure, validate and test, inspect, evaluate; explain missing cache coverage |
| `/historical-replay` | What can playback explain? | Reached candles/events, cursor-bound account state, immutable results, unavailable traces, interactive fixture |
| `/research-methodology` | What do these numbers mean? | Next-open fills, costs, synthetic margin, gaps/dead pools, chronological splits, sample size, reproducibility |
| `/faq` | What might stop me? | Audience, live execution, data, replay, costs, incomplete history, access and guarantees |
| `/access` | What does access cost or require? | Current research build, guest entry, no defined subscriptions; operator-managed data and deployment limits |
| `/learn` | What should I understand first? | Substantial introductory glossary and research checklist, links to deeper methodology |
| `/privacy` | What does the site store? | No added analytics, browser preferences, guest ownership, deployment-specific server logs; no invented retention guarantee |
| `/terms` | What is offered? | Research build, simulated outputs, access/data limits, no financial advice; not counsel-approved terms |
| `/risk-disclosure` | What can go wrong? | Historical/synthetic limits, gaps, slippage, leverage/liquidation and overfitting |

No `/pricing` route or commercial tiers. No newsletter, registration or contact
form without an actual destination. Real support links: GitHub `unnamed-lab` and
X `unnamedcodes`, as supplied by the project owner.

## Direction contract

THESIS: The decision behind the result. Show research as an inspectable process,
not an investment outcome or a generic collection of dashboard tiles.

OWN-WORLD: Inherit Instrument Sans, near-black forest ground, lime action,
emerald/coral outcomes, exact data typography and existing mark. Spacious live
copy surrounds real chart components. No stock photographs, glows or new fonts.

STORY: Understand simulation, inspect an illustrative trade, learn the assumptions,
then enter the guest Lab and build a strategy against available cached history.

FIRST VIEWPORT: Left-aligned oversized headline and concise category explanation;
paired CTAs immediately below; one broad, shallow research composition beneath.
One dominant candle chart and an adjacent evidence rail, not floating cards.
On phones the copy and actions lead, with a simplified readable chart below.

FORM: seed: none (pinned). "premium research-terminal aesthetic" and "hero visual
is a major design priority". Code-led in the existing app; no generated comp or
paid image production. Purposeful replay is the signature interaction.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish
review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.

## Measurement and SEO

No analytics provider is configured, and project policy prohibits trackers. Add
no network tracking or personal event data. A documented future event taxonomy
is sufficient: primary/secondary CTA, demo start/complete, feature view and docs
open. Activation should mean a completed valid run, never merely a click.

Use server-rendered unique content/metadata. Configure `SITE_URL` to the actual
deployment origin for canonical URLs and absolute sitemap entries; never invent
the production domain. Share artwork is local brand geometry, not a result.
Index marketing content only; keep private runs, API and operational app routes
out of the marketing sitemap. No invented ratings, offers or structured claims.

## Reference decisions

- Owner's dashboard/replay references govern palette, chart language and mark.
- [Privy hero on 21st](https://21st.dev/community/sites?site=www.privy.io&section=02-section):
  study copy-to-product balance only. Do not reuse assets, copy or purple treatment.
- [FAQ Accordion Section](https://21st.dev/@vamsiy78/components/faq-1): compare split
  question hierarchy. Code retrieval quota-locked; native details implementation.
- User's explicit multi-page, labelled-demonstration and mobile brief overrides
  taste-skill defaults for single-page links, caption bans, unlabelled samples,
  fixed viewport-height sections and compulsory decorative moments. No static
  export: the existing app has authenticated APIs and a server runtime.
