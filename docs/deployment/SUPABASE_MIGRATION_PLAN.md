# SQLite to private PostgreSQL

## Source and rollback point

SQLite v4 stores text JSON with byte constraints and immutable replay/dataset triggers. Preserve double precision, original JSON bytes, compound keys, unique indexes, references, owner identifiers and ledger IDs. See `store.py`, `markets/store.py`, `ingest/universe_store.py`. Use an online SQLite backup including committed WAL contents, never copy a hot main file. Do not overwrite a backup.

```python
import sqlite3
from pathlib import Path
source = sqlite3.connect('file:data/strategy-lab.sqlite?mode=ro', uri=True)
target = Path.home() / 'protected-backups' / 'private-backup.sqlite'
if target.resolve().is_relative_to(Path.cwd().resolve()):
    raise ValueError('Choose a protected location outside the checkout')
target.touch(exist_ok=False, mode=0o600)
copy = sqlite3.connect(target)
source.backup(copy)
source.close()
assert copy.execute('pragma integrity_check').fetchall() == [('ok',)]
assert not copy.execute('pragma foreign_key_check').fetchall()
copy.close()
```

Development backup in ignored local storage passed both checks (SHA-256 `533f52908e468f64d4a091a8a80101b6cb693e3692a2624913602333f216f33e`); 1,478 pools, 37,944 candles, 23,462 evidence rows, 6 saved strategies, 9 runs, 3 replay descriptors and 37 chunks. Treat the copy as private even after sessions expire.

## Cutover gates

Install with `python -m pip install -e "backend[dev]"`. Inject `DATABASE_URL` for the owner of an empty PostgreSQL 16+ staging database. Choose **one** bootstrap mode:

- `python -m strategy_lab.migrate /protected/snapshot.sqlite` imports market data and ledgers only. Use this for a separate judging site; expect zero strategies and runs until the sample is created.
- `python -m strategy_lab.migrate /protected/snapshot.sqlite --include-private-records` adds existing private records with original owner keys. This is the continuity mode. Never transfer live login sessions or nonces. Wallet users must sign in again. Legacy guest records remain private, but guest cookies cannot recover them on another installation. Have guests export drafts first; retain the original deployment for recovery. Never reassign by guesswork.

Both modes refuse a pre-existing `strategy_lab` schema. COPY, evidence checks and count checks run in the same transaction. A failed import rolls back. Verify your source checksum and counts independently. The PostgreSQL market snapshot is immutable; operator ingestion CLIs still target a separate SQLite cache. Do not run these CLIs or the paper worker on a public service.

### Required after bootstrap

1. Run `python -m strategy_lab.upgrade` with the same migration owner. Bootstrap writes `schema_meta.postgres=1` (key/value); upgrade installs the access tables and advances the marker to `2`. It derives missing accounts from wallet-owned strategies and runs. Newer v4 snapshots with access tables preserve all four tables in private mode, including job links, existing counters and grants. Check grants against the current approval list. A partial access schema is refused. Do not start the API between these commands.
2. Provision a dedicated `lab_api` login through the database administrator, with no inheritance, ownership, superuser, schema creation or RLS bypass privileges. Set its password through protected administration tooling. Apply `psql service=lab_owner -v ON_ERROR_STOP=1 -f docs/deployment/runtime-grants.sql` as the owner. Use the corresponding protected service definition for the target environment. These grants are also required after a `--no-acl` restore. Use the runtime login exclusively for the app. Do not give it judge-grant writes or migration privileges.
3. In Supabase keep `strategy_lab` out of the Data API exposed schemas. Disable the Data API when unused. No per-user RLS policies are supplied for direct browser access. If any of these tables must be exposed, stop the release until grants and tested per-user RLS are in place. Verify the following with the operator on staging and after restore. Only `lab_api` should have schema usage or run reads and no listed role should write grants. Inspect inherited permissions and default privileges if results differ.

```sql
SELECT rolname, has_schema_privilege(rolname,'strategy_lab','USAGE') AS schema_access,
       has_table_privilege(rolname,'strategy_lab.runs','SELECT') AS run_reads,
       has_table_privilege(rolname,'strategy_lab.judge_grants','INSERT') AS issue_grants
FROM pg_roles WHERE rolname IN ('anon','authenticated','lab_api');
SELECT value FROM strategy_lab.schema_meta WHERE key='postgres';
SELECT state, count(*) FROM strategy_lab.backtest_jobs GROUP BY state;
SELECT count(*) AS invalid_links FROM strategy_lab.backtest_jobs j
LEFT JOIN strategy_lab.runs r ON r.id=j.run_id
WHERE j.state='complete' AND (r.id IS NULL OR r.owner IS DISTINCT FROM j.owner);
```

The last query must return zero. Compare counts for every imported table, including empty ones. Compare the exact stored strategy documents and revisions, manifests, result hashes and ordered replay payloads against the protected source. Never normalise JSON before byte comparisons. Exercise the runtime-role test described in the [verification report](PUBLIC_EVALUATION_RESULTS.md).

### Switching services

1. Provision a separate staging project with sufficient space. Disable Data API or exclude the application schema. Choose a nearby region, download the CA from the dashboard and use `sslmode=verify-full` with the correct host. Use a direct or session-mode connection, not transaction pooling. Reserve connection headroom for migrations, monitoring and pool restarts.
2. Rehearse with a protected, authorised copy, verify counts, ownership, integrity constraints and recorded hashes, then exercise the API with no SQLite file. Check database size including replay growth. Do not upload a developer database to a third party.
3. Verify backup restore in a separate empty database, repeat the judge checklist, then request cutover approval. Freeze writes and take a fresh export before switching. Until the new service accepts writes, rollback is to reconnect the old build to the intact source. After new writes, freeze both, preserve both exports and reconcile new IDs and revisions before resuming. Never blindly switch to stale SQLite or run a destructive downgrade.

## Backups and recovery

Do not assume downloadable free-plan backups or PITR. Use a matching PostgreSQL client with protected service and password files (no credentials in argv). After staging restore is verified, schedule daily and pre-release exports to encrypted off-host storage. Retain seven daily and four weekly snapshots. Alert if the most recent verified export exceeds 24 hours. Rehearse monthly and record recovery time. Restore to an empty project only; reapply least-privilege grants, verify row counts and sample hashes, invalidate sessions after recovery, and run the judge checklist before switching traffic.

```sh
pg_dump --dbname=service=lab_backup --schema=strategy_lab --format=custom --no-owner --no-acl --file=lab-YYYYMMDD.dump
sha256sum lab-YYYYMMDD.dump > lab-YYYYMMDD.sha256
sha256sum -c lab-YYYYMMDD.sha256
pg_restore --dbname=service=lab_empty_recovery --no-owner --no-acl --exit-on-error --single-transaction lab-YYYYMMDD.dump
```

[Supabase backup guidance](https://supabase.com/docs/guides/platform/backups) · [connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres).

The local rehearsal used a **stopped** dedicated PostgreSQL 17.9 cluster, no external tablespaces, two new directories and SHA-256 comparison of each file. A different loopback port and a fresh process read the restored copy. This is evidence for the local physical restore only. Managed Supabase requires the logical dump/restore test above or a provider-supported restore. No hosted backup schedule, PITR or recovery-time guarantee has been verified.
