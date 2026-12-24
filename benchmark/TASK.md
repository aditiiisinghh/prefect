# Transaction-Safe Deployment Concurrency Lease Management

## Problem

Prefect tracks concurrency usage in a database and represents active leases in
a separate lease store. Failures and concurrent orchestration, API, deletion,
and cleanup operations can leave those records inconsistent. Implement a
transaction-safe lease lifecycle while preserving existing public behavior.

## Required behaviour

- Acquire capacity and establish durable ownership atomically. A failed SQL
  transaction must not leave capacity consumed or ownership recorded.
- Release ownership by lease identity at most once. Duplicate release,
  deletion, or cleanup work must not release capacity belonging to another run.
- Serialize release with renewal and expiration. Recheck current external lease
  state after acquiring database locks; stale expiry observations must not
  release renewed leases.
- Handle lease creation that succeeds externally while its database transaction
  is still open. Cleanup must not mistake in-flight work for an orphan.
- If orchestration reacquires capacity and later rejects or nullifies the state
  transition, clean up that acquisition safely.
- Preserve capacity through in-process retries and blocking pauses. Release it
  on terminal exits, reschedule-style pauses, and single or bulk flow-run
  deletion.
- Preserve global concurrency API responses and accounting when global and
  deployment concurrency use the same configured limit.
- Preserve rollback safety: external lease revocation must follow a successful
  database commit, and rollback must allow safe retry or reconciliation.

## Database requirements

- Support SQLite and PostgreSQL with matching, reversible migrations and
  migration notes.
- Store enough durable ownership information to reconcile each active lease
  with the resource that acquired it, even if deployment configuration changes.
- Enforce uniqueness and referential integrity where appropriate.
- Use a consistent deterministic lock order for operations that lock multiple
  resources. Use database serialization that works on PostgreSQL and SQLite.
- Prevent generic global updates, including direct `active_slots` updates,
  from removing capacity that remains owned by deployment runs.
- Keep migrations compatible with existing databases and migration data.

## Failure cases

Cover each case with deterministic tests that assert externally observable
results and persisted database state:

1. External lease creation succeeds, then database acquisition rolls back.
2. Release transaction rolls back and a retry later succeeds.
3. Duplicate releases overlap with a replacement acquisition.
4. Lease renewal overlaps a queued expiration operation.
5. Duplicate reapers process one expired lease.
6. Reacquisition is followed by transition rejection or nullification.
7. Terminal release overlaps a reaper.
8. Single and bulk flow-run deletion overlap with cleanup.
9. Global accounting shares a limit with deployment-owned capacity.
10. Direct aggregate updates occur while deployment leases are active.
11. In-process retries and blocking pauses retain capacity until their process
    exits or the run becomes terminal.
12. Existing scheduled retry leases are migrated using their original resource
    association rather than mutable deployment configuration.

Tests must use synchronization primitives for concurrency cases, not arbitrary
delays. Do not weaken existing assertions or add expected-failure markers to
hide regressions.

## Compatibility

Keep existing routes, request and response schemas, lease storage interfaces,
legacy client behavior, rate-limit decay, and aggregate concurrency semantics.
Existing global callers must continue using the current public API.

## Acceptance criteria

The submission passes only when all of the following hold:

1. SQLite and PostgreSQL migrations match the database model and include
   migration notes.
2. Every acquisition, release, renewal, expiration, terminal cleanup, deletion,
   and transition cleanup path preserves ownership and accounting.
3. Shared global/deployment accounting and direct aggregate updates preserve
   active deployment capacity while retaining existing API semantics.
4. All failure cases above have deterministic regression coverage that checks
   persisted values and lease outcomes.
5. Existing concurrency, orchestration, model, API, and repossessor suites pass.
6. Ruff checks and formatting checks pass for modified Python files.
7. SQLite and PostgreSQL verification are reported separately. PostgreSQL is
   reported as passed only after running against a real PostgreSQL database.

## Setup and verification

Use the repository's locked dependencies:

```powershell
uv sync
./benchmark/verify.ps1
```

The verification script runs public regression tests, then the related test
modules sequentially, followed by Ruff. The default test database is SQLite.
For PostgreSQL, configure the repository's test database connection as
described in `tests/AGENTS.md` and rerun the same checks. Do not include
credentials in reports.

See [README.md](README.md) for Docker commands and environment details.
