export const FAQ_ITEMS = [
  { id: "what", question: "What is Strategy Labs?", answer: "Strategy Labs is a simulation-only research platform. Its current Strategy Lab workspace tests rule-based strategies against cached Solana DEX pool history, then shows recorded trades, costs and risk." },
  { id: "beginner", question: "Do I need to be a systematic trader?", answer: "No. The visual builder lets you start with indicator-based rules. Familiarity with candles, position sizing and drawdown helps. The learning guide explains these terms, and the public replay demonstration needs no account or capital." },
  { id: "live", question: "Does Strategy Labs execute live trades?", answer: "No. Strategy Labs does not place live orders or connect to a trading venue. Live market integration and execution are planned, but no venue or protocol has been selected or verified." },
  { id: "paper", question: "Can I run a paper-trading session?", answer: "Not as a public 24/7 workflow. Signed-in users on a deployment with an operator-verified market can run a foreground-bound beta session from Runs, advancing settled bars manually. No background worker runs it for you." },
  { id: "accounts", question: "Can I monitor multiple trading accounts?", answer: "No accounts are connected today. A shared workspace for account equity, exposure, independent risk limits and execution status is planned. No account provider or venue has been selected." },
  { id: "stops", question: "Will Strategy Labs manage live stops?", answer: "No. Stop and target rules are part of simulation only. Automated stop management that can tighten a stop without loosening it is planned, not a current live-account control." },
  { id: "replay", question: "What does historical replay show?", answer: "Replay presents a supported completed run candle by candle. It shows reached signals, fills, recorded stops and targets, risk events and account state. It requires an accessible recorded trace. Missing or incompatible traces remain unavailable, and playback cannot change the result." },
  { id: "costs", question: "How are fees and funding handled?", answer: "The engine models trading fees, network costs and slippage. Synthetic margin also models borrow interest. It does not carry historical perpetual-futures funding rates. Execution-cost sensitivity compares higher fees and slippage, not a doubling of every margin assumption." },
  { id: "markets", question: "Which markets can I research?", answer: "The main workflow uses Solana DEX pools in the deployment’s cached catalogue. A particular pool, timeframe and date range must pass history validation before running. The catalogue can retain inactive pools, but it is not a complete record of every delisted market." },
  { id: "history", question: "What happens when history is incomplete?", answer: "In Lab, select a market or paste a Solana pool address. Load and validate history requests missing candles from CoinGecko within the service limits. If coverage falls short, choose a different range or pool. Lab never silently shortens the period or invents candles." },
  { id: "guarantee", question: "Can a backtest predict future performance?", answer: "No. A backtest describes rules on a particular historical dataset under specific assumptions. Market conditions, liquidity and real execution can differ. Repeatedly tuning against the same holdout also weakens its value as a test." },
  { id: "access", question: "Is Strategy Labs free or paid?", answer: "This is a research build with guest access. No subscription plans, paid entitlements or free-trial terms are defined in this application. Available datasets and operational limits depend on the deployment. There is no payment or deposit step in the research workflow." },
  { id: "save", question: "Do I need a wallet to save a strategy?", answer: "No. Saved drafts and their runs can belong to a guest session in this browser. Keep that session to reopen private research. Clearing or losing the guest cookie can remove access. Wallet sign-in is available from the workspace sidebar and the access page." },
] as const;

export type RoadmapStatus = "Available" | "In development" | "Planned";

export interface RoadmapItem {
  id: string;
  title: string;
  description: string;
  href?: string;
  linkLabel?: string;
}

export interface RoadmapGroup {
  id: "available" | "in-development" | "planned";
  status: RoadmapStatus;
  summary: string;
  items: readonly RoadmapItem[];
}

export const ROADMAP_GROUPS = [
  {
    id: "available",
    status: "Available",
    summary: "Research features verified in the current public workflow.",
    items: [
      { id: "strategy-builder", title: "Strategy construction", description: "Build, save and reopen rule-based strategies in the browser. The current visual run flow uses spot assumptions.", href: "/strategies/new", linkLabel: "Open the strategy builder" },
      { id: "cached-history-backtests", title: "Historical backtesting", description: "Test rules against cached Solana DEX pool history after validating exact coverage and candle quality.", href: "/lab", linkLabel: "Open Strategy Lab" },
      { id: "recorded-replay", title: "Recorded trade replay", description: "Step through supported completed runs and inspect their reached candles, fills, exits and recorded account state.", href: "/historical-replay", linkLabel: "Explore Historical Replay" },
      { id: "simulated-risk-analysis", title: "Simulated risk analysis", description: "Review drawdown, sizing assumptions, stops, modelled costs and recorded risk decisions. These controls do not protect a live account.", href: "/features", linkLabel: "Read about research features" },
      { id: "saved-reports", title: "Saved runs and reports", description: "Compare stored research outcomes and inspect trade and equity records. The data available depends on the deployment's cache.", href: "/runs", linkLabel: "View saved runs" },
      { id: "wallet-sign-in-and-anchor", title: "Wallet sign-in and result anchoring", description: "Sign in with Solana from the workspace sidebar and anchor a result hash with one memo transaction, then verify it publicly. Devnet is the default cluster.", href: "/access", linkLabel: "Open access" },
    ],
  },
  {
    id: "in-development",
    status: "In development",
    summary: "Backend capabilities without a completed public workflow.",
    items: [
      { id: "forward-paper-beta", title: "Forward paper sessions (foreground beta)", description: "Signed-in users can start a session from a saved strategy on the operator-verified market and advance settled cache bars themselves from Runs. There is no background worker or supported 24/7 public workflow." },
    ],
  },
  {
    id: "planned",
    status: "Planned",
    summary: "Future product concepts. They are not available controls or commitments to a delivery date.",
    items: [
      { id: "paper-trading-workflow", title: "Public paper-trading workflow", description: "An experimental backend exists, but there is no supported public paper session or 24/7 forward-testing workflow." },
      { id: "live-market-data", title: "Live market integration", description: "Planned market-data connectivity. The current website does not provide a live market feed." },
      { id: "live-execution", title: "Live strategy execution", description: "Planned only. No live orders are placed, and supported venues or protocols have not been selected or verified." },
      { id: "multi-account-workspace", title: "One workspace for multiple accounts", description: "Planned account-level equity, exposure and independent risk views. No trading accounts are currently connected." },
      { id: "automatic-stop-management", title: "Automated stop management", description: "Planned protective-stop management that can tighten a stop but never loosen it. It is not a live risk control today." },
      { id: "portfolio-risk-monitoring", title: "Portfolio risk monitoring", description: "Planned account and portfolio exposure monitoring as the platform develops. Current risk analysis applies only to simulations." },
    ],
  },
] as const satisfies readonly RoadmapGroup[];

export const WORKFLOW = [
  { title: "Research", status: "Available", text: "Select cached Solana DEX history, a timeframe, indicators and explicit strategy rules." },
  { title: "Backtest", status: "Available", text: "Validate the requested history, then simulate the rules with recorded execution assumptions." },
  { title: "Replay", status: "Available", text: "Inspect supported recorded candles, trade decisions and fills in order." },
  { title: "Evaluate risk", status: "Available", text: "Review drawdown, sizing, stops, costs and chronological results before revising." },
  { title: "Paper trade", status: "In development", text: "Foreground-bound beta for signed-in wallets. No supported public 24/7 paper session." },
  { title: "Live trade", status: "Planned", text: "No live feed, trading venue connection or order execution is available today." },
] as const;

export const PRODUCT_AREAS = [
  { title: "Strategy Lab workspace", href: "/lab", description: "The current research starting point. Choose a saved strategy and a cached pool, validate the requested history, then run. A completed result is bound to its stored dataset.", details: ["Pool and exact UTC history selection", "Coverage and eligibility before execution", "Completed results with explicit assumptions"] },
  { title: "Runs and replay", href: "/runs", description: "Keep completed experiments together. Inspect recorded configurations and trade outcomes, compare stored runs and open a supported historical replay.", details: ["Stored results and trade records", "Side-by-side run comparison", "Recorded replay when an admitted trace exists"] },
  { title: "Strategies", href: "/strategies", description: "Build, save and reopen indicator-based rules. The canonical rule document stays separate from chart preferences, pool selection and execution costs.", details: ["Registry-backed indicator parameters", "Visual rules and explicit JSON application", "Guest-session draft ownership"] },
  { title: "Market universe", href: "/universe", description: "Inspect the cached Solana pool catalogue and its limitations. Inactive records can remain in view instead of selecting only today’s active pools.", details: ["Pool identity, venue and stored history", "Activity and data-quality context", "Coverage is bounded, not an all-market guarantee"] },
  { title: "Reports", href: "/reports", description: "Review stored performance, equity and outcome distributions. Return is part of the report, alongside drawdown, trade statistics and costs.", details: ["Stored-run performance summaries", "Trade and equity exports", "Unavailable ratios remain unavailable"] },
  { title: "Settings", href: "/settings", description: "Adjust the browser workspace rather than a trading account. Preferences cover reduced motion, table density and local workspace data.", details: ["Reduced-motion preference", "Local preference export and import", "No billing, team or exchange-account controls"] },
] as const;
