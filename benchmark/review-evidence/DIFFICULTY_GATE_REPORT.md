# Task difficulty gate report

## Required profile targets from the recruiting PDF

The profile describes a frontier bar of a 2,000+ line solution, 512k+ token traces, 200+ tool calls, and mean agent score <= 0.50. These are reported as target characteristics, not as results already achieved.

## Evidence available for the current fork PR

GitHub compare for baseline `07bc6a2475faab33cf21a4a7b02629baba45b300` against head `191da73a6dee04d72c16c8ab703e78435f0234b0` reports:

- 6 commits ahead.
- 32 changed files.
- 1,888 additions and 244 deletions across the full PR diff.
- `src/`: 13 files, 733 additions, 71 deletions.
- `tests/`: 7 files, 701 additions, 149 deletions.
- `benchmark/`: 10 files, 424 additions.
- Other: 2 files, 30 additions, 24 deletions.

The 1,888 additions include tests, benchmark documentation, migration notes, and formal-model documentation. They must not be misrepresented as 1,888 lines of production solution. The production source addition count is 733, so the recorded evidence does **not** meet the 2,000+ line solution target.

## Agent evidence

- Antigravity Trial-01 is partially verified. It has some passing suites and reported core-policy/filesystem failures; it does not produce a valid complete hidden-verifier score.
- ChatGPT Web Trial-02 was blocked before source access and produced no implementation score.
- Trial-03 was not run.
- Earlier reports of Antigravity failing tests are not equivalent to a hidden-verifier score. A test failure may be caused by implementation defects, fixture/environment conditions, or mismatch with test transaction boundaries.

## Metrics

| Metric | Required profile | Available evidence | Gate result |
|---|---:|---|---|
| Production solution size | 2,000+ lines | 733 source additions in PR diff | Not met |
| Trace tokens | 512k+ | No official trace export | Not measured |
| Tool calls | 200+ | No official tool-call ledger | Not measured |
| Mean agent score | <= 0.50 | No set of comparable hidden-verifier rollouts | Not measurable |
| Reference score | 1.0 | Limited 7/7 private smoke | Met only for smoke scope |
| Baseline score | 0.0 | Limited 0/7 private smoke | Met only for smoke scope |

## Decision

**DIFFICULTY GATE: NOT ESTABLISHED.** The task has meaningful cross-module concurrency and transaction complexity, but the quantitative profile targets and multi-agent difficulty result are not demonstrated. Do not claim the difficulty gate passed.


## Updated latest-head database evidence

On `191da73a6dee04d72c16c8ab703e78435f0234b0`, GitHub Actions ran all 18 canonical test groups over Python 3.11–3.15 against PostgreSQL 14; all 90 jobs passed. PostgreSQL 16 integration jobs also passed. This strengthens database portability evidence but does not establish the agent difficulty gate.