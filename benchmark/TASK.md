# Transactionally Safe Deployment Concurrency Lease Management

## Problem statement

Deployment concurrency capacity is stored in `ConcurrencyLimitV2.active_slots`,
while lease records live in a separate lease store. Failures between these
systems and races among orchestration, deletion, API, and reaper paths can leak
capacity or decrement another run's slot. Implement durable SQL ownership for
deployment leases while preserving the existing global concurrency API and its
aggregate active-slot behavior.

## Architectural decision

Keep `ConcurrencyLimitV2.active_slots` as the public aggregate. Add SQL claim
rows for deployment-owned slots. A claim identifies a lease, limit, and slot
count. Deployment acquisition/release changes the aggregate and claim in one
SQL transaction. Generic global decrements remain supported, but may only
reduce the aggregate down to the number of currently claimed deployment slots.
This permits deployment and global callers to share a limit without allowing a
global release to consume deployment-owned capacity. Generic global slots
remain unclaimed and keep their existing API semantics.

The external lease store remains the timer and client-facing lease record, not
the authority for changing deployment accounting. Claim-aware renewal and
expiry work serialize on the SQL claim. External revocation happens after SQL
commit. An external lease created for an acquisition whose SQL transaction
rolls back has no claim; the reaper removes that orphan without decrementing
capacity.

## Repository context

Start from the pinned repository baseline. Inspect
`formal/tla/deployment-concurrency/README.md`,
`src/prefect/server/orchestration/core_policy.py`,
`src/prefect/server/models/concurrency_limits_v2.py`,
`src/prefect/server/models/flow_runs.py`,
`src/prefect/server/services/repossessor.py`,
`src/prefect/server/api/concurrency_limits_v2.py`, the lease storage interface,
ORM models, migrations, and the corresponding `tests/server` coverage. The
bounded TLA+ model is not proof of implementation correctness.

## Required behaviour

- Acquire aggregate capacity and create its durable claim in the same SQL
  transaction. Rollback must remove both effects. Unclaimed external lease
  remnants must never authorize a decrement.
- Release by lease identity at most once. Duplicate terminal, API, deletion,
  or reaper work must not decrement a replacement claim.
- Serialize claim-aware renewal and expiry. Reaper queue items are hints and
  must recheck the current lease while holding the SQL claim lock.
- If a PENDING run reacquires a lease and a later orchestration rule nullifies
  or replaces the transition, release the replacement claim and lease.
- Preserve lease identity and capacity through in-process retries and a
  blocking pause. Release capacity on terminal exits, reschedule pauses, and
  single or bulk flow-run deletion.
- Keep deployment and global concurrency callers safe when they share one
  `ConcurrencyLimitV2` row. Generic increments/decrements and the global
  concurrency lease API must retain their public response and accounting
  semantics.
- Database state is authoritative for ownership. External lease revocation
  follows successful commit; SQL rollback must leave enough durable state for
  a retry or later reaper.

## Failure scenarios to cover

1. Lease creation succeeds, then SQL acquisition rolls back.
2. SQL release fails and the same flow transition retries.
3. Two releases race for one lease while another lease takes the freed slot.
4. Renewal races a stale expiry scan or an already queued reaper.
5. Two reapers process the same expired lease.
6. Reacquisition is followed by a WAIT/nullified transition.
7. Terminal release and reaper overlap.
8. Single and bulk flow-run deletion overlap with cleanup.
9. A generic global decrement runs against a limit with deployment claims.
10. A deployment claim and an ordinary global lease share a limit.
11. Blocking pause, in-process retry, and exit from either lifecycle state.

## Database requirements

- Add matching SQLite and PostgreSQL migrations and migration notes.
- Use a foreign key and uniqueness constraints for claim ownership; make claim
  release idempotent and transactionally coupled to aggregate accounting.
- PostgreSQL claim paths must lock the ownership row. SQLite read-then-write
  paths must start an immediate transaction as required by server guidance.
- Do not rely on dialect-specific behavior without a SQLite equivalent. Keep
  batch/query parameter limits in mind if a path accepts multiple IDs.
- Migration and model metadata must agree, including indexes and constraints.

## Compatibility requirements

- Preserve existing routes, schemas, lease storage implementations, legacy
  client behavior, global concurrency response values, rate-limit decay, and
  generic slot acquisition/release behavior.
- Keep the aggregate `active_slots` field as the source used by existing API
  responses. Do not move public global callers to a new API.
- Keep blocking pauses and in-process retries holding their existing slots.
- Do not weaken assertions. Remove a strict XFAIL only after its unchanged
  regression passes for the intended reason.

## Exact acceptance criteria

The submission passes only if all of the following are true:

1. A durable claim table and matching SQLite/PostgreSQL migrations exist, and
   the migration notes describe the schema change.
2. All deployment-owned acquisition and release paths use the claim protocol,
   including reaper, terminal transitions, single deletion, bulk deletion,
   nullification, and lease API paths.
3. Generic global decrements cannot reduce aggregate occupancy below summed
   deployment claims. Generic global increments still observe the aggregate
   capacity limit.
4. Tests deterministically cover every required failure scenario and inspect
   database accounting and claims. Tests do not depend on arbitrary sleeps.
   The queued-expiry versus renewal regression must use synchronization events
   to exercise a stale scan after a successful renewal.
5. The six baseline strict-XFAIL regressions pass without XFAIL markers:
   acquisition abort, reacquisition nullification, missing-lease release,
   terminal/reaper race, single/bulk deletion, and duplicate reapers.
6. Relevant existing concurrency, orchestration, model, and repossessor tests
   pass. Ruff check and format checks pass for changed code.
7. Verification output states SQLite and PostgreSQL results separately and
   never reports PostgreSQL success without a real PostgreSQL run.

## Setup and reproducible verification

Install the repository's locked dependencies with `uv sync`. From the
repository root, run:

```powershell
./benchmark/verify.ps1
```

The script runs the exact regression node IDs with `--runxfail`, the related
orchestration/repossessor/API/model suites, and Ruff checks. `--runxfail`
ensures a lingering expected failure is reported as a failure. To run one
database directly, configure Prefect's test database URL as described in
`tests/AGENTS.md`; the default focused local suite uses SQLite. PostgreSQL
verification requires a running PostgreSQL test database configured according
to the repository test fixtures. Run the same commands under that explicit
configuration and report the database URL/dialect without exposing secrets.

For Docker build and run commands, see [README.md](README.md). Docker's default
configuration runs SQLite tests only.
