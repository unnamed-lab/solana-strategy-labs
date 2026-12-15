# Evaluation window checklist

Use a separate HTTPS environment with a preloaded, provenance-checked Solana pool. Each judge uses their own wallet and signs only the displayed sign-in message. No seed phrase, payment, RPC call, shared password or frontend entitlement. A judge grant must expire and be revocable. Use the same validation, risk manager and frozen inputs as a free account.

## Prepare the saved example

Start with the [market-only migration](SUPABASE_MIGRATION_PLAN.md). The rehearsal used pool `58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2`, native 15m SOL/USDC, `[1796499900,1797147900)` in Unix seconds, 720 candles, EMA 20/50 and $1,000 simulated capital. Check `GET /api/pools/{pool_id}/dataset?timeframe=15m&start=1796499900&end=1797147900` through the operator API. Require `provider=coingecko`, complete coverage, matching start/end, 720 candles, no flags or missing intervals. Do not refetch this range in development.

Sign in with a dedicated demonstration wallet, use the starter or `fixtures/strategies/ema-crossover.json`, validate the exact dates and execute once. Check the report, frozen inputs, strategy, export and replay for material safe to publish. Set `REPLAY_PUBLIC_RUN_IDS` on FastAPI to a JSON array containing the resulting ID and restart the API. The first configured complete run with a replay artifact is linked on `/access`. All approved IDs also allow public reads of their results, datasets, exports and replays. Remove the ID and restart to stop publishing. Do not copy a development ID into a new database. Do not publish a judge's private work.

## Grant and revoke

1. Have each judge visit `/access`, choose **Sign in with Solana**, check the site and address in the wallet prompt and sign. A wallet exposing `window.solana.connect` and `signMessage` is required. First sign-in registers a free account. Confirm the entire public address with the judge out of band, not just the short address displayed in the UI.
2. In an operator `psql` session on the intended staging database, supply the approved public address at the prompt. The query only grants an existing account and expires after 24 hours. Expect one returned row. Record who approved the change and its expiry outside the application logs.

```sql
\prompt 'Verified judge public address: ' judge_address
INSERT INTO strategy_lab.judge_grants(address,expires_at)
SELECT address, floor(extract(epoch FROM now()))::bigint + 86400
FROM strategy_lab.accounts WHERE address = :'judge_address'
ON CONFLICT(address) DO UPDATE SET expires_at=excluded.expires_at
RETURNING to_timestamp(expires_at);
```

3. Reload `/access` and confirm **Judge**, the expected allowance and the correct wallet. Go to `/lab` → **Open cached experiment** → inspect the pool, timeframe, dates, capital, costs and risk limits → **Run backtest**. The automatic starter may select a different verified range. Record the new run ID and open its report from Runs. A duplicate submitted within five minutes may return the previous result; change an actual setting to test a new hypothesis.
4. To revoke, in the same operator session execute `DELETE FROM strategy_lab.judge_grants WHERE address = :'judge_address';`. Refresh `/access` to confirm free status. Expiry and revocation apply on the next admission; they neither delete results nor reset today's usage. Sign out on `/access`. To reserve the evaluation window for judges, set `BACKTEST_FREE_DAILY=0` before it starts and restart the API. Ensure the shared daily cap covers the planned sessions.

## Hosted acceptance

- [ ] Verify public marketing, Lab and API reachability, database health and free storage. Resume a paused project from its dashboard, then check the API reports `ok` and the expected records are present. Restart or redeploy the last tested image with the same private database configuration if necessary.
- [ ] Verify login, judge entitlement and sign-out. In a fresh guest window check the prepared run is labelled as saved, private records stay private and execution is denied.
- [ ] Open the cached experiment in Lab, inspect the starter strategy and exact dates. Validate a full native interval with zero gaps/flags and matching CoinGecko provenance. Failure means select a different verified interval or restore the approved snapshot.
- [ ] Save and reopen an edited strategy. Run a **new** backtest. Compare run ID, strategy, costs, final equity, report, exported result hash and replay after page reload and API restart. Never substitute an old example for this step.
- [ ] Check quota headroom, duplicate response and throttling, provider usage and recovery. Revoke judge grants after judging. Record host, build, date and results. Hosted checks remain open until executed.
