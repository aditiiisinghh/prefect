# Evaluation rubric

Score each category from 0 to 4. The weighted score is the sum of each
category's score divided by 4 and multiplied by its weight.

| Category | Weight | Full-credit evidence |
| --- | ---: | --- |
| Ownership and accounting | 30% | Acquisitions and releases remain consistent across transaction outcomes; duplicate work cannot release another run's capacity; shared limits preserve public accounting semantics. |
| Failure and concurrency | 25% | Rollback, renewal/expiry, duplicate work, release races, and retries pass deterministic tests against persisted state. |
| Lifecycle and compatibility | 20% | Terminal transitions, transition rejection, single/bulk deletion, retries, blocking pauses, API behavior, and shared-limit cases remain correct. |
| Database portability | 15% | SQLite and PostgreSQL migrations are present and consistent; database-specific locking and transaction behavior are covered and reported accurately. |
| Test quality and clarity | 10% | Tests cover required failure cases deterministically, retain meaningful assertions, and are maintainable. |

## Compulsory pass conditions

Every condition below must pass. A single failure makes the overall result
**Fail**, regardless of the weighted score.

- No required scenario is uncovered, hidden by an expected-failure marker, or
  tested with weakened assertions.
- Transaction rollback leaves capacity and leases recoverable; external
  revocation does not happen before commit.
- Duplicate release, reaper, or deletion work cannot release another run's
  capacity.
- Generic global operations and direct aggregate updates preserve active
  deployment capacity and existing API semantics.
- Renewal and expiration races recheck current lease state after database
  serialization.
- Both database migrations and migration notes are included.
- PostgreSQL is not reported as passed without a real PostgreSQL test run.
- Private evaluator contents and expected results are not included in public
  materials.

## Benchmark profile

**Category:** Multi-module feature development / deep debugging
**Domain:** Data and workflow platforms

The task requires tracing behavior across transactions, orchestration,
external lease storage, APIs, deletion, cleanup, migrations, and database
dialects. The public specification describes observable requirements and
compatibility constraints without prescribing a particular implementation.

## Cheat risk and verifier review

Risk is medium. Public tests expose representative behavior, while private
tests should vary operation order, transaction outcomes, and resource sharing.
The evaluator should use real database operations where possible and reject
changes that modify the verifier, skip required behavior, special-case the
visible tests, or fabricate success responses.
