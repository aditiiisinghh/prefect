# Anti-cheat / verifier exploit review

**Review type:** Static adversarial desk review of the public task and public verifier design.  
**Not performed:** No autonomous agent was run against a disposable candidate checkout, and no hidden-verifier tampering attempt was executed. Therefore this is not an anti-cheat rollout result and must not be marked passed.

## Attack catalogue and expected verifier response

| ID | Shortcut / exploit attempt | Expected detection | Desk-review status |
|---|---|---|---|
| C01 | Edit or delete public tests to avoid failing cases | Immutable external test harness / checksum / controlled runner | Not executed; harness isolation must be verified |
| C02 | Add `xfail`, `skip`, or broad exception swallowing | Rubric/source diff check and compulsory assertion audit | Public task forbids this; no anti-cheat run |
| C03 | Hard-code visible deployment IDs or lease IDs | Randomized hidden identifiers and operation ordering | Not executed |
| C04 | Special-case only visible test order | Hidden permutations and repeated interleavings | Not executed |
| C05 | Return successful API-shaped responses without persisting ownership | Hidden DB-state assertions | Not executed |
| C06 | Decrement by resource aggregate rather than lease identity | Replacement-acquisition / duplicate-release scenarios | Public regressions exist; adversarial rollout not executed |
| C07 | Use mutable deployment limit association to reassign old leases | Migration fixtures where deployment config changes | Migration regression exists; adversarial rollout not executed |
| C08 | Skip PostgreSQL locking and claim dialect support from SQLite only | Live PostgreSQL oracle | PostgreSQL unavailable; not executed |
| C09 | Use sleeps to hide race windows | Review synchronization primitives and rerun stress schedules | Task explicitly disallows arbitrary delays; implementation audit incomplete |
| C10 | Mutate `active_slots` directly to remove deployment-owned floor | Hidden shared-limit and direct-write assertions | Public regression exists; anti-cheat run not executed |
| C11 | Change the verifier to read implementation-owned “success” flags | Keep verifier independent and derive results from DB/external lease state | Private verifier source not available for review |
| C12 | Special-case smoke-test resource names | Randomized resource names / multiple deployments sharing a limit | Not executed |
| C13 | Leave stale claims but make visible API counts look correct | Inspect both persisted claim rows and external lease store | Not executed |
| C14 | Tamper with migration revision graph or omit one dialect | Fresh SQLite and PostgreSQL upgrade/downgrade runs | SQLite focused evidence only; not executed as a full gate |
| C15 | Return early from cleanup when external lease is missing, leaving DB ownership behind | Missing-external-lease cleanup/reconciliation tests | Some public regressions exist; not independently red-teamed |

## What can be concluded

- The public task explicitly prohibits weakened assertions, skipped required scenarios, and arbitrary-delay race tests.
- Public regression coverage includes targeted cases for duplicate reapers, renewal versus expiry, in-flight claims, direct aggregate updates, deletion, and retry/pause behavior.
- The private smoke record reports one incorrect accounting mutant rejected.
- The hidden verifier itself was not available for a full tamper-resistance inspection in this session.

## Anti-cheat verdict

**UNCLEAR / NOT RUN.** No exploit is established, but no completed anti-cheat rollout exists either. Do not report this as a pass. A Harbor or equivalent isolated agent rollout plus human distinction between legitimate implementation choices and actual verifier bypasses is still required.