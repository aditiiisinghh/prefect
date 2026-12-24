# Submission record

## Task

- **Title:** Transaction-Safe Deployment Concurrency Lease Management.
- **Repository:** PrefectHQ/prefect.
- **Category:** Multi-module feature development / deep debugging.
- **Challenge:** Preserve durable lease ownership and aggregate accounting across
  orchestration transitions, SQL transactions, external lease storage, API
  operations, cleanup, migration, and concurrent processing.
- **Public files:** `TASK.md`, `README.md`, `RUBRIC.md`, `Dockerfile`,
  `verify.ps1`, `prepare-agent-copy.ps1`, this record, and
  `FINAL_SUBMISSION_CHECKLIST.md`.

## Revisions

- Pinned task baseline: `07bc6a2475faab33cf21a4a7b02629baba45b300`.
- Reference checkpoint: `72e6f3191c07fd9101c4953bcdf8eb8c0e6e710b`.
- The reference source diff from baseline contains 684 added and 64 removed
  lines across 12 files under `src/`. Public benchmark preparation is recorded
  in the local handover commit and is separate from the reference source diff.

## Verification evidence

- Previous SQLite run: `tests/server/orchestration/test_core_policy.py` had
  323 passed and 1 skipped. The six related model/API/validation/repossessor
  modules had previously been run with SQLite; migration verification did not
  complete within the available execution window.
- Final focused public regression-node run in this preparation pass: 13 passed
  on SQLite, including the parameterized single and bulk deletion cases.
- Private differential evaluation is recorded outside the public benchmark
  directory. The 7-case smoke verifier scored 1.0 on the reference checkpoint,
  0.0 on the pinned baseline, and 0.0 on one deliberately incorrect accounting
  mutant. These scores do not represent the full requested scenario matrix.
- PostgreSQL: not verified against a PostgreSQL database.
- Docker: not verified. The Docker Desktop Linux engine was unavailable.
- Ruff/format: `ruff check --select E4,E7,E9,F,I` passed and `ruff format
  --check` reported 17 changed Python files already formatted.

## Evaluation limits

The private suite is a differential smoke verifier, not a complete hidden
acceptance suite. Public regressions add coverage for retry/pause transitions,
terminal cleanup, migrations, lock ordering, and expiry races, but the private
matrix does not independently exercise every requested domain. No independent
AI-agent rollout, adversarial rollout, or scored multi-agent evaluation was
available. The implementation source diff is below a 2,000-line benchmark
target. The 512k trajectory token, 200+ tool-call, and mean-agent-score targets
were not achieved or measurable here. No human review was performed.

## Packaging and handover

- Archive: `prefect-deployment-concurrency-benchmark.zip`.
- SHA-256: recorded in the adjacent
  `prefect-deployment-concurrency-benchmark.zip.sha256` sidecar.
- GitHub push: not performed. The only configured remote is Prefect's upstream
  repository; no user-owned remote or authenticated GitHub CLI was available.
- Final assessment: **REPAIR** until the blockers in
  `FINAL_SUBMISSION_CHECKLIST.md` are resolved.
