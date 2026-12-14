# Paper trading test plan

Use the existing virtual environment and isolated databases. Synthetic values
below exercise the engine, not a real market. Never run the provider-backed
worker CLI or seed a developer database as part of automated verification.

## Reproduce the original mutation

From the repository root run the following with the virtual environment's
Python. It reads a Git archive in a temporary directory, so no checkout,
database or local edits are replaced. Each run uses a fresh process.

```python
import subprocess
import sys
import tempfile
from pathlib import Path

case = '''
from strategy_lab.engine.loop import ENGINE_VERSION
from strategy_lab.store import connect
from test_paper_tick import START, STEP, PaperStore, bars, session, tick_session

store = PaperStore(connect(":memory:"))
s = session()
store.create(s)
previous = []
for n in (5, 6, 7, 8):
    count = store.append_bars(s.id, "pool-a", bars()[:n])
    tick_session(store, s, now=START + n * STEP + 15, new_bars=count)
    trades = store.read_trades(s.id)
    print(ENGINE_VERSION, n, [(t["exit_ts"] - START, t["exit_reason"],
                              t["fees_usd"], t["pnl_usd"]) for t in trades])
    assert trades[:len(previous)] == previous, "closed trade changed on append"
    previous = trades
assert len(previous) == 1 and previous[0]["exit_reason"] == "signal"
'''
with tempfile.TemporaryDirectory() as tmp:
    archive = Path(tmp) / 'baseline.zip'
    subprocess.run(['git', 'archive', '--format=zip', '-o', str(archive), '970116c',
                    'backend/src', 'backend/tests/test_paper_tick.py',
                    'backend/tests/helpers.py'], check=True)
    for root in (archive, Path.cwd()):
        paths = [str(root / 'backend' / name) for name in ('src', 'tests')]
        setup = f'import sys; sys.path[:0] = {paths!r}\n'
        result = subprocess.run([sys.executable, '-B', '-c', setup + case], cwd=tmp)
        print('exit code', result.returncode)
```

Expected: archived 0.8.0 fails the prefix assertion at six bars. Current 0.9.0
passes, with no sale on five or six bars. See [measured values](PAPER_TRADING_CURRENT_STATE.md).
The first exception is intentional. Import errors or a missing archive are not a reproduction.

## Checks

Run in the project environment from the repository root:

```text
python -m pytest backend/tests/test_paper_store.py backend/tests/test_paper_tick.py backend/tests/test_paper_api.py backend/tests/test_execution_integrity.py -o addopts= -q
pnpm check
```

`backend/tests/conftest.py` isolates settings and database paths. Use fixed UTC
times, fresh connections on restart and the existing stub or recorded transport.
Compare the full persisted record at exact precision across retries; use a
tolerance only for hand-calculated amounts. Verify a **non-empty** original
result and a subsequent change so that a no-op worker cannot pass.

| First correction | Required observation |
| --- | --- |
| Terminal mark | Five then six bars retain quantity and entry price. No exit fee until the seventh bar's next-open signal fill. |
| Published history | Protect committed trades against delete/update. Add an eighth bar. Check both fill prices, size, fees, slippage, reason, net PnL, cash, mark and risk prefix. A second position must have a distinct entry time. |
| Retry and recovery | Reopen the file between staging and publication, retry the same input and repeat after pause/resume. Compare with an uninterrupted fold. A stale replay badge must not survive insertion. |
| Corrections | Repeat identical data and a changed OHLCV for an existing timestamp. Keep the first accepted bar and all execution records. Record the observed discrepancy only once. |
| Bad publication | Reject altered or shorter history, late backfill that changes prior marks and incompatible engine versions. Force a write failure; no partial trade, mark, position or heartbeat may escape. |
| Settlement | Check creation and worker at close plus 14 and 15 seconds, repeated forming updates and no settled history. No premature evaluation. |
| Controls during work | Pause during fetch, then pause or kill during a failing fold. An outdated worker cannot stage the fetched candle after the pause or replace the newer control with an error. |
| Verification race | Use two SQLite connections. Stage a candle or alter the recorded trade between snapshot read and verification. Never certify that stale result. |
| Creation failure | Abort the initial candle insert. No orphaned `starting` row may occupy the owner's slot. |

## Additional release tests

These are acceptance requirements, **not** current pass claims.

- **M1–2:** Replay a forward session from its pinned inputs after API and worker
  process restarts. Compare order/fill IDs, fee events and every mark. Vary
  fill-bar volume independently. Check cash, precision, lot size, stop gaps,
  stop/target collision, next-bar trailing, loss halts, rejected entries,
  insufficient sale proceeds and unresolved exits. No margin events on spot.
- **M3:** Simulate out-of-order batches, missing intervals, delayed publication,
  corrections, timeout, malformed responses, 429 and recovery. Verify timestamps,
  backoff, no fabricated marks and no fresh-entry permission before reconciliation.
- **M4:** Two signed-in owners, signed-out requests and bounded judge access.
  Check every read, verify and control, Origin and CSRF, direct unsupported
  strategy/market submissions, archived or changed revisions, quota exhaustion
  after restart, duplicate starts/pauses, invalid transitions and pagination.
- **M5:** Use `pnpm --dir web test:e2e` with the isolated cache-only sandbox.
  Drive Lab preflight to Runs detail, keyboard control, pause/resume, stop,
  reload and return. Compare annotations, position, fees and timeline with SQL.
  Check empty/loading/error/stale and unresolved states at desktop and mobile
  widths, including 320 px overflow, focus and accessible chart alternatives.
- **M6–7:** On disposable SQLite and PostgreSQL, overlap writers and controls,
  interrupt before and after commit, restore and compare ledger IDs. Measure
  work and provider attempts per interval, retry rate and tail latency. Stop
  on any duplicate execution, ownership error or budget breach. Staging alone
  uses an approved real feed. Record actual plan cost and operating constraints.
