# Prefect deployment concurrency benchmark

This benchmark tests transaction safety for deployment lease ownership across
Prefect orchestration, SQL accounting, external leases, cleanup services, and
the global concurrency API.

## Architecture

`ConcurrencyLimitV2.active_slots` remains the public aggregate. Deployment
leases receive SQL claim rows in the same transaction as slot acquisition.
Generic global decrements are bounded by the number of active deployment
claims, so shared limits retain aggregate semantics without allowing global
cleanup to consume deployment-owned slots. SQL claims authorize deployment
release; external lease records supply renewal and expiry information.

Read [TASK.md](TASK.md) for required behaviour, failure cases, compatibility
constraints, and exact acceptance criteria. The formal model under
`formal/tla/deployment-concurrency/` is a bounded protocol model, not a proof
that the Python implementation is correct.

## Verification

From the repository root, install dependencies and run the focused benchmark:

```powershell
uv sync
./benchmark/verify.ps1
```

The script uses exact failure-regression node IDs with `--runxfail`, then runs
the related test files and Ruff. Tests use the repository's test database
configuration. The default local run is SQLite. PostgreSQL is a separate
verification run and must use a real configured PostgreSQL test database; the
script does not start or claim PostgreSQL.

## Docker

Build from the repository root (the Dockerfile is inside this directory):

```powershell
docker build -f benchmark/Dockerfile -t prefect-deployment-claims .
```

Run the focused default SQLite test:

```powershell
docker run --rm prefect-deployment-claims
```

Run an individual test suite in the image (the image is Linux and does not
include PowerShell):

```powershell
docker run --rm --entrypoint uv prefect-deployment-claims run pytest --runxfail -x --tb=short tests/server/orchestration/test_validate_deployment_concurrency_at_running.py
```

The image contains the repository checkout and its locked Python dependencies.
It does not contain or configure PostgreSQL. Docker verification is SQLite
only unless the evaluator separately configures and runs a PostgreSQL service.

## Evaluation materials

The rubric is public in [RUBRIC.md](RUBRIC.md). Private evaluator tests must
remain in a separate access-controlled directory outside `benchmark/` and
must not be copied into candidate checkouts.

Prepare the clean candidate starting checkout from the repository root with:

```powershell
./benchmark/prepare-agent-copy.ps1
```

It creates `D:\Projects\prefect-benchmark-agent` at the pinned baseline in a
separate Git clone. The reference working tree and candidate copy stay
independent.
