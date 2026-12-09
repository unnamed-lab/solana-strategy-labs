# Saved strategies implementation

Scope: New strategy modal, private saved drafts, API CRUD and Lab load/save.
Preserve the existing design and all concurrent replay work. No engine changes,
network market data, fabricated results or automatic chain transactions.

## Tasks

- [ ] In progress: contracts and private strategy persistence/API with tests.
- [ ] Pending: creation modal, saved list and Lab load/save integration.
- [ ] Pending: security, code, test-gap and accessibility reviews.
- [ ] Pending: unit checks, real browser desktop/mobile and failure-state checks.
- [ ] Pending: document measured results and commit only owned passing changes.

## Contract

`SavedStrategy`: `id`, `document` (existing strategy/v1), `strategy_hash`,
`revision` (positive integer), `created_at`, `updated_at`, `archived_at` (nullable).
GET/POST/PATCH use `{strategy: SavedStrategy}`; list is `{strategies: SavedStrategy[]}`.
POST takes `{document}`. PATCH takes `{document?, archived?, expected_revision}`
and atomically refuses stale revisions. DELETE takes `expected_revision` in the
query and removes only a saved draft, never a historical run.

Private anonymous drafts use an opaque httpOnly session cookie, not an anonymous
shared owner. Signed-in drafts belong to the SIWS wallet. Guest drafts are not
silently transferred on sign-in. GET `/api/strategies/session` establishes a private
session and returns `{csrf_token}`. Mutations require the token in
`X-Strategy-CSRF` plus an exact trusted Origin. Cross-owner IDs return 404.
Browser expiry means anonymous drafts are no longer accessible; the UI says so.

The Lab ticket is a deliberately small rule editor. It must not reinterpret an
arbitrary stored DSL into different rules. Unsupported documents remain editable
as validated JSON and runnable verbatim through the existing engine path.
