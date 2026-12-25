# Prefect deployment concurrency benchmark

This benchmark evaluates a durable and transaction-safe lifecycle for
deployment concurrency leases. The task crosses orchestration, database
transactions, lease storage, API behavior, deletion, and cleanup. It specifies
required behavior while leaving implementation choices to the candidate.

Read [TASK.md](TASK.md) for the requirements and [RUBRIC.md](RUBRIC.md) for the
compulsory scoring criteria.

## Verification

From the repository root, install the locked dependencies and run the public
verification script:

```powershell
uv sync
./benchmark/verify.ps1
```

The script runs public regressions, the related repository test modules
sequentially without xdist, and Ruff checks. The default configuration uses
SQLite. PostgreSQL requires a real PostgreSQL test database configured through
the Prefect test settings; a SQLite run does not count as PostgreSQL evidence.

## Docker

Build from the repository root:

```powershell
docker build -f benchmark/Dockerfile -t prefect-deployment-claims .
```

Run the image's default focused test:

```powershell
docker run --rm prefect-deployment-claims
```

Run the public verifier in the image:

```powershell
docker run --rm --entrypoint uv prefect-deployment-claims run pytest -q tests/server/orchestration/test_validate_deployment_concurrency_at_running.py
```

The image uses Python 3.12, installs the locked dependencies with `uv sync
--frozen`, and runs SQLite tests. It does not start or configure PostgreSQL.
Report Docker as verified only after a successful build and run.

## Candidate starting point

The candidate checkout is the pinned baseline plus these public benchmark
files. Create it without replacing an existing destination:

```powershell
./benchmark/prepare-agent-copy.ps1
```

The script uses a detached worktree at
`D:\Projects\prefect-agent-starting`. Keep the candidate checkout separate
from any reference implementation. Private evaluation materials must remain
outside both the candidate checkout and this public directory.


## Submission review evidence

Author-side evaluation and handover evidence is maintained separately in [review-evidence/README.md](review-evidence/README.md). It includes the current CI reconciliation, the supplied independent technical review, trial status, QC self-assessment, and prepared rubrics. These are supporting records, not official acceptance or authorized audit sign-offs. The candidate ZIP intentionally remains limited to candidate-facing task materials.
