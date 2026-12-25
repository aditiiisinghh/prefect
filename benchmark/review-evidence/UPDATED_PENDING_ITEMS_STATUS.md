# Updated pending-items status

| Requirement | Status now | What remains |
|---|---|---|
| Official rubric audit | Pending | Authorized reviewer must sign the formal rubric-outcome audit. Supplied human report says APPROVE WITH CHANGES but leaves reviewer identity blank. |
| Official rollout/anti-cheat audit | Pending | Run adversarial agents, capture traces, classify exploit vs legitimate attempts, then authorized human approval. |
| Official trajectory audit | Pending | Obtain full raw agent traces and token/tool-call data; score reward hacking, false positives/negatives, alignment; human audit. |
| PostgreSQL latest commit | **PASS for public CI** | 90/90 PG14 canonical jobs and PG16 integration jobs passed on exact SHA `191da73a...`; private PostgreSQL-only evaluator case remains skipped. |
| Full public migration test suite | **PASS in CI** | Included in the latest-head full `tests` matrix on PG14 and SQLite; all corresponding shards passed. |
| Independent agent difficulty | Not established | Need multiple comparable isolated rollouts scored with the same private verifier. |
| Mean score <= 0.50 | Not measured | No comparable rollout set. |
| 2,000+ line solution | Not met | Production source diff: 733 additions. Do not inflate with unrelated code. |
| 512k+ tokens / 200+ calls | Not measured | No official traces or tool ledger. |
| Baseline/no-op 0.0 | Unclear | 0/7 smoke, but expanded baseline 17/31; evaluator owner must identify task-specific reward denominator. |
| Mutation | 8/8 reported | Raw mutation IDs and per-mutant logs were not included in the uploaded evidence. |
| Docker | Not verified | Need working Docker engine and successful build/run. |
| Final acceptance | Pending | Deccan's authorized pipeline must decide; our recommendation remains REPAIR. |