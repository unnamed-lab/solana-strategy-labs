# Known product gaps (from the 15 Dec 2026 audit)

1. Paper trading is experimental backend only. Public UI and README correctly
   say there is no supported public paper session. Do not demo it as a
   finished flow.
2. Wallet sign-in and memo anchoring exist as infrastructure; no mainnet
   anchor was executed or verified in this audit. Devnet/default behaviour
   and the verify page need a live pass before demo claims.
3. A bare clone has no candle cache. Without an operator-seeded database and
   a CoinGecko key, judges can only see honest empty states, not a backtest.
   The hosted demo (seeded cache) is therefore a submission dependency.
4. Container/Vercel configuration is documented but no live deployment was
   verified. PUBLIC_ACCESS/PostgreSQL/TLS gates in PROJECT_STATE remain open.
5. "Use in Lab" navigation can be lost once while Universe chart paging
   re-renders the panel under load (test hardened; product fix optional P2).
6. README previously lacked embedded screenshots; fixed during audit.
   Demo video and X thread remain submission tasks outside this audit.
7. Live CoinGecko discovery/backtest for the supplied Tesla/SpaceX strings
   was not executed: both strings are token mints, and the Tesla pool is
   illiquid with gaps/flags. Use a liquid verified pool for the demo run.
