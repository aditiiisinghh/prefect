$ErrorActionPreference = 'Stop'

$RegressionTests = @(
    'tests/server/database/test_migrations.py::test_deployment_claim_migration_backfills_awaiting_retry_from_lease_resource',
    'tests/server/models/test_concurrency_limits_v2.py::test_direct_active_slots_update_preserves_deployment_claim',
    'tests/server/models/test_concurrency_limits_v2.py::test_deployment_claim_and_slot_update_roll_back_together',
    'tests/server/orchestration/api/test_concurrency_limits_v2.py::test_update_active_slots_preserves_deployment_claim',
    'tests/server/orchestration/test_core_policy.py::TestFlowConcurrencyLimits::test_acquisition_abort_reaper_preserves_replacement_slot',
    'tests/server/orchestration/test_validate_deployment_concurrency_at_running.py::TestValidateDeploymentConcurrencyAtRunning::test_full_policy_wait_after_reacquisition_releases_capacity',
    'tests/server/orchestration/test_validate_deployment_concurrency_at_running.py::TestValidateDeploymentConcurrencyAtRunning::test_full_policy_missing_lease_release_preserves_replacement_slot',
    'tests/server/orchestration/test_validate_deployment_concurrency_at_running.py::TestValidateDeploymentConcurrencyAtRunning::test_terminal_release_racing_reaper_preserves_replacement_slot',
    'tests/server/orchestration/test_validate_deployment_concurrency_at_running.py::TestValidateDeploymentConcurrencyAtRunning::test_flow_run_deletion_reaper_preserves_replacement_slot',
    'tests/server/services/test_repossessor.py::TestRevokeExpiredLease::test_duplicate_reapers_preserve_replacement_capacity',
    'tests/server/services/test_repossessor.py::TestRevokeExpiredLease::test_renewal_wins_against_queued_expiry_release',
    'tests/server/services/test_repossessor.py::TestRevokeExpiredLease::test_reaper_waits_for_uncommitted_claim_insert'
)

uv run pytest --tb=short @RegressionTests
$VerificationFailed = $LASTEXITCODE -ne 0

$TestModules = @(
    'tests/server/database/test_migrations.py',
    'tests/server/models/test_concurrency_limits_v2.py',
    'tests/server/orchestration/api/test_concurrency_limits_v2.py',
    'tests/server/orchestration/test_core_policy.py',
    'tests/server/orchestration/test_validate_deployment_concurrency_at_running.py',
    'tests/server/services/test_repossessor.py'
)

foreach ($TestModule in $TestModules) {
    uv run pytest --tb=short $TestModule
    if ($LASTEXITCODE -ne 0) { $VerificationFailed = $true }
}

$ChangedPythonFiles = @(
    'src/prefect/server/database/orm_models.py',
    'src/prefect/server/database/interface.py',
    'src/prefect/server/concurrency/lease_storage/__init__.py',
    'src/prefect/server/models/concurrency_limits_v2.py',
    'src/prefect/server/models/flow_runs.py',
    'src/prefect/server/orchestration/core_policy.py',
    'src/prefect/server/services/repossessor.py',
    'src/prefect/server/api/concurrency_limits_v2.py',
    'src/prefect/server/api/flow_runs.py',
    'tests/server/models/test_concurrency_limits_v2.py',
    'tests/server/orchestration/api/test_concurrency_limits_v2.py',
    'tests/server/database/test_migrations.py',
    'tests/server/orchestration/test_core_policy.py',
    'tests/server/orchestration/test_validate_deployment_concurrency_at_running.py',
    'tests/server/services/test_repossessor.py',
    'src/prefect/server/database/_migrations/versions/sqlite/2026_12_24_000000_3a91c624d100_add_deployment_concurrency_claim.py',
    'src/prefect/server/database/_migrations/versions/postgresql/2026_12_24_000000_7dc9587ae511_add_deployment_concurrency_claim.py'
)

uv run ruff check --select E4,E7,E9,F,I @ChangedPythonFiles
$RuffCheckFailed = $LASTEXITCODE -ne 0

uv run ruff format --check @ChangedPythonFiles
$RuffFormatFailed = $LASTEXITCODE -ne 0
if ($VerificationFailed -or $RuffCheckFailed -or $RuffFormatFailed) { exit 1 }
exit 0
