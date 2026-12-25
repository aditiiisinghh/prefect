# Evidence reconciliation and current gate state

Date: 2026-12-25  
Exact GitHub branch head checked: `191da73a6dee04d72c16c8ab703e78435f0234b0`

## Baseline / no-op score reconciliation

Two different evaluation runs are in the supplied record and must not be conflated:

1. **Seven-case SQLite differential smoke:** baseline 0/7, reference 7/7, one accounting mutant 0/7. This demonstrates a 0.0 no-op score only for that seven-case smoke configuration.
2. **Expanded private evaluator:** 32 total cases, 31 runnable, one PostgreSQL-only case skipped; candidate/reference 31/31 runnable passed. The independent-review document also records an earlier baseline result of 17/31 = 0.5484.

The expanded evaluator therefore does **not** establish an overall no-op score of 0.0. It may be possible that baseline-passing cases are compatibility checks outside the task-specific reward denominator, but the per-case classification/score configuration was not supplied. Until those cases are classified by the evaluator owner, the full no-op gate is **UNCLEAR / NOT PROVEN**.

## Mutation evidence reconciliation

- The earlier seven-case smoke record reports one accounting mutant rejected.
- The updated independent technical review reports **eight source mutations detected** by the expanded evaluation.
- The uploaded materials do not include the eight mutation definitions, per-mutant outcomes, or raw logs. Record this as **8/8 reported by the supplied review**, not as a fresh execution performed in this session. It is stronger reported evidence than the earlier single-mutant smoke, but a reviewer should retain the raw private report.

## Current gate table

| Gate | Current status | Basis |
|---|---|---|
| Latest-head PostgreSQL public tests | **PASS** | 90/90 PostgreSQL 14 canonical CI shards and PostgreSQL 16 integration jobs succeeded on `191da73a...`. |
| Latest-head SQLite public tests | **PASS** | 40/40 SQLite CI shards succeeded on `191da73a...`. |
| Full public migration test suite | **PASS in CI** | The latest-head canonical `tests --ignore=tests/typesafety` matrix ran on PostgreSQL 14 and SQLite; all 90 PG14 and 40 SQLite shards passed. The private PG-only evaluator case remains skipped. |
| Expanded reference evaluator | **PASS, reported** | 31/31 runnable, 1 PostgreSQL-only case skipped, per supplied review. |
| Expanded baseline/no-op gate | **UNCLEAR / NOT PROVEN** | 17/31 baseline passes reported; no per-case task-vs-compatibility classification. |
| Mutations | **8/8 reported; raw audit pending** | Supplied independent-review document reports eight detected; raw per-mutant evidence not attached. |
| Human technical follow-up | **APPROVE WITH CHANGES, reported** | Review document supplied; reviewer name/role field is blank. |
| Formal rubric outcome audit | **PENDING** | No authorized checkpoint sign-off. |
| Anti-cheat rollout | **NOT RUN** | Static adversarial desk review exists only. |
| Difficulty / mean agent score | **NOT ESTABLISHED** | Only one partial agent attempt; no comparable hidden-verifier scores. |
| Trajectory validation | **PARTIAL / INSUFFICIENT** | Trial-01 test logs and summary exist; raw trace/token/tool ledger absent. |
| Docker build/run | **NOT VERIFIED** | Docker engine unavailable locally; CI Docker jobs did not get past DockerHub login. |
| Official Deccan decision | **PENDING** | Not accessible from this workspace. |

## Final evidence-based recommendation

**REPAIR / CONDITIONAL TECHNICAL APPROVAL — NOT OFFICIALLY ACCEPTED.** The production implementation now has exact-latest-head PostgreSQL and SQLite CI evidence. The remaining blockers are score-denominator reconciliation, independent agent/anti-cheat rollouts, raw trajectory evidence, formal authorized human audits, Docker, and the official Deccan decision.