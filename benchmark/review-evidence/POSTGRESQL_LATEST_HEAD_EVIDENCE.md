# PostgreSQL latest-head CI evidence

**Result: PASS for the public PostgreSQL CI suites on the exact observed branch head.**

- Repository: `aditiiisinghh/prefect`
- Branch: `deccan-ai-concurrency-claims`
- Exact head: `191da73a6dee04d72c16c8ab703e78435f0234b0`
- Unit test workflow: [run 51704136742](https://github.com/aditiiisinghh/prefect/actions/runs/51704136742)
- Integration workflow: [run 51704136850](https://github.com/aditiiisinghh/prefect/actions/runs/51704136850)

## PostgreSQL 14 canonical tests

The latest-head Unit Tests workflow ran the canonical test matrix with a real PostgreSQL 14 service. The workflow definition sets `PREFECT_SERVER_DATABASE_CONNECTION_URL=postgresql+asyncpg://prefect:prefect@localhost/prefect` for the canonical matrix and runs `tests --ignore=tests/typesafety` split into 18 groups over Python 3.11–3.15.

Observed job results:

- Canonical PostgreSQL jobs: **90/90 passed** (18 groups × 5 Python versions).
- Groups covered: **1–18 of 18**.
- Python versions: **3.11, 3.12, 3.13, 3.14, 3.15**.
- Failed or skipped PostgreSQL canonical jobs: **0**.

This is direct GitHub Actions evidence against the exact latest commit, not merely a prior-checkpoint report. Because the matrix selection is `tests --ignore=tests/typesafety` (with Windows-marked tests excluded), it includes the public database migration test suite; the migration tests were therefore part of the successful public canonical matrix.

## PostgreSQL 16 integration tests

The latest-head Integration Tests workflow also used a PostgreSQL 16 service:

- `Integration tests @main`: **success**.
- `Prefect Client Compatibility Tests`: **success**.
- Run: [51704136850](https://github.com/aditiiisinghh/prefect/actions/runs/51704136850).

The workflow YAML confirms PostgreSQL 16 services for these jobs. The first integration job starts the current branch server using the PostgreSQL connection URL and runs `integration-tests/`.

## Important qualification

The parent Unit Tests workflow is marked **failure**, but this is not because the PostgreSQL canonical jobs failed. Its five Docker/Python matrix jobs failed at the DockerHub login step. All 90 PostgreSQL canonical jobs and all 40 reported SQLite shards succeeded. CodSpeed Benchmarks also failed separately.

Therefore:

- **PostgreSQL latest-head public CI verification: PASS.**
- **All GitHub CI workflows green: NO.**
- **Private evaluator's PostgreSQL-only case: still reported skipped in the supplied private-evaluator report.**
- **Docker image build/run: still not verified.**

This evidence closes the specific requirement to run the latest branch commit's public server tests against PostgreSQL 14 (and the integration workflow against PostgreSQL 16). It does not replace the skipped private evaluator case.