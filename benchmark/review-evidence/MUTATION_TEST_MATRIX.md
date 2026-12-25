# Wrong-solution / mutation test matrix

**Execution status:** One accounting mutant is recorded as rejected by the 7-case private smoke gate. The additional mutations below are a concrete test plan, **not claimed as executed**. The current environment could not run the repository tests: this checkout requires `uv >= 0.13.4`, while available `uv` is `0.10.0`; updating it required network access that was unavailable. Pytest collection also stopped at source-package build metadata (`prefect._build_info`) before test collection.

## Existing recorded mutation evidence

- Private smoke: reference 7/7 (1.0), pinned baseline 0/7 (0.0), one deliberately incorrect accounting mutant rejected (0.0).
- This verifies one mutation only. It does not prove all lifecycle, concurrency, migration, or verifier-tampering mutations are detected.

## Proposed mutation operators

| ID | Mutation | Expected failure / primary existing regression target | Risk exposed | Execution |
|---|---|---|---|---|
| M01 | Skip durable claim insert during deployment lease acquisition | `test_deployment_claim_and_slot_update_roll_back_together`; task acquisition/metadata tests | Capacity has no durable owner | Not run |
| M02 | Change claim uniqueness key or remove unique constraint | ORM uniqueness and duplicate acquisition tests; migration tests | Duplicate ownership rows | Not run |
| M03 | Release capacity by limit ID/slot count without matching lease identity | `test_global_decrement_preserves_deployment_claims`; `test_direct_active_slots_update_preserves_deployment_claim` | One run can free another run's slots | Not run |
| M04 | Allow duplicate claim release to decrement twice | `test_acquisition_abort_reaper_preserves_replacement_slot`; duplicate reaper tests | Double decrement / replacement corruption | Not run |
| M05 | Revoke external lease before SQL commit | rollback/retry release tests; transaction lifecycle tests | External state diverges after rollback | Not run |
| M06 | Remove rollback cleanup for externally created lease | acquisition-abort/reaper replacement regression | Orphaned external lease or leaked capacity | Not run |
| M07 | Remove renewal recheck after acquiring serialization lock | `test_renewal_wins_against_queued_expiry_release`; `test_does_not_revoke_lease_renewed_after_expiry_scan` | Renewed lease incorrectly expires | Not run |
| M08 | Let reaper use stale expiry scan result without reread | duplicate reaper and renewal/expiry race tests | Stale observation releases live lease | Not run |
| M09 | Remove deterministic lock ordering for multiple limits | contended release serialization tests; multi-limit concurrency tests | Deadlock / inconsistent lock acquisition | Not run |
| M10 | Treat an in-flight claim insert as orphan | `test_reaper_waits_for_uncommitted_claim_insert` | Cleanup races successful acquisition | Not run |
| M11 | Release capacity on in-process retry | `test_in_process_retry_transition_does_not_release_concurrency_slots` | Retry temporarily loses protected capacity | Not run |
| M12 | Release capacity on blocking pause | `test_blocking_pause_keeps_concurrency_slot_until_run_finishes` | Blocking pause loses ownership early | Not run |
| M13 | Retain capacity on reschedule-style pause | `test_rescheduled_retry_transition_releases_concurrency_slots` (assert expected release) and pause lifecycle tests | Incorrectly retained capacity after reschedule | Not run |
| M14 | Skip claim cleanup in bulk flow-run deletion | `test_flow_run_deletion_reaper_preserves_replacement_slot` | Leaked claim or incorrect replacement decrement | Not run |
| M15 | Backfill a retry claim from mutable deployment configuration rather than original resource association | `test_deployment_claim_migration_backfills_awaiting_retry_from_lease_resource` | Historical lease assigned to wrong limit | Not run |
| M16 | Remove claim floor from generic global decrement | `test_global_decrement_preserves_deployment_claims` | Global caller removes deployment-owned capacity | Not run |
| M17 | Remove claim floor from direct `active_slots` update path | `test_direct_active_slots_update_preserves_deployment_claim` | Direct aggregate write violates owned-capacity invariant | Not run |
| M18 | Remove commit wait for deferred revocation in async session hooks | `test_commit_waits_for_concurrency_lease_revocation` | Commit returns before external state matches DB | Not run |

## Required execution protocol

For every mutation:

1. Start from a clean checkout of the pinned baseline plus the reference solution.
2. Apply exactly one mutation in an isolated worktree; record patch and SHA-256.
3. Run the focused test target first, then the public full verifier.
4. Record whether the verifier rejects the mutant for the intended assertion (not an import, syntax, network, or fixture failure).
5. Revert the mutation and verify the reference tests still pass.
6. Never weaken tests, add `xfail`, skip tests, modify the verifier, or patch expected results to make the mutant appear rejected.

## Aggregate reporting

Do not report an aggregate mutation score until all planned mutants have been independently executed. An appropriate future metric is `intended mutants rejected / valid mutants executed`, with infrastructure-invalid runs excluded and separately reported. Mutants that survive should be logged as verifier gaps and repaired.


## Updated supplied-review evidence

The updated independent technical review supplied on 2026-12-25 reports that the expanded private evaluator detected **8 source mutations**. The raw eight-mutant definitions and per-mutant logs were not included in the available upload, so this is recorded as **8/8 reported**, not freshly re-executed or independently reproduced here. The earlier seven-case smoke record still documents one accounting mutant rejected. Retain the private raw report to make the eight-mutant claim auditable.