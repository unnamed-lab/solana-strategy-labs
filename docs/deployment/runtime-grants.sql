-- Apply as the schema owner, after upgrade or restore. lab_api must be a
-- dedicated non-owner role with no other grants, memberships or bypassrls.
BEGIN;
SET LOCAL search_path TO strategy_lab, pg_catalog;
GRANT USAGE ON SCHEMA strategy_lab TO lab_api;
GRANT SELECT ON schema_meta, lab_catalogue, judge_grants, pools, universes, candles,
  candle_provenance, fetch_log, pool_discovery_pages, market_assets, market_candles,
  market_request_ledger, anchors TO lab_api;
GRANT SELECT, INSERT ON accounts, runs, trades, equity_points, intents, risk_events,
  run_dataset_candles, replay_artifacts, replay_chunks TO lab_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON auth_nonces, auth_sessions,
  strategy_guest_sessions, saved_strategies, request_usage, backtest_jobs TO lab_api;
COMMIT;
