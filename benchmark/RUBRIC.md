# Evaluation rubric

Score each category 0–4. Total score is the weighted sum. Any fail condition
below caps the overall result at **Fail**, regardless of points.

| Category | Weight | Full credit evidence |
| --- | ---: | --- |
| Ownership and accounting | 30% | SQL claim ownership is unique; aggregate occupancy never loses a claimed slot; every release is idempotent |
| Failure and concurrency | 25% | Rollback, renewal/expiry, duplicate work, release races, and retries preserve capacity under deterministic tests |
| Full lifecycle and compatibility | 20% | Nullification, terminal state, single/bulk deletion, retry, blocking pause, and shared global/deployment limit cases are covered without API regressions |
| Database portability and migrations | 15% | SQLite and PostgreSQL migrations match ORM metadata; dialect behavior and verification evidence are explicit |
| Test quality and maintainability | 10% | Tests exercise persisted behavior; focused implementation; formal model mapping and migration notes stay accurate |

## Automatic fail conditions

- Any strict-XFAIL regression still fails when run with `--runxfail`.
- A release path can decrement capacity without first proving ownership, or a
  generic global release can reduce `active_slots` below deployment claims.
- A required failure scenario is not covered by a deterministic regression.
- Existing public APIs or retry/blocking-pause behavior are changed without
  compatibility coverage.
- An assertion or test is weakened/removed, or a failure is hidden behind an
  expected failure marker.
- A migration is missing for either database, differs materially from ORM
  metadata, or PostgreSQL verification is claimed without a real run.
- Private tests or expected outputs are exposed in public benchmark files.

## Difficulty and benchmark fit

High difficulty. The work crosses transaction boundaries, external lease
storage, SQL locking, orchestration nullification, lifecycle cleanup, shared
global accounting, migrations, and two database dialects. It is a distributed
systems/backend engineering benchmark with strong opportunities for subtle
race and failure bugs.

## Cheat risk

Medium. The public task names invariants and visible regressions, but correct
work requires tracing every active-slot writer and preserving shared-limit
semantics. Hidden tests should vary ordering and injected failure points while
asserting actual database accounting. Keep those tests in the private
evaluation location, outside candidate-visible task files.
