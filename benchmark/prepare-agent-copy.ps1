param(
    [string]$Destination = 'D:\Projects\prefect-agent-starting'
)

$ErrorActionPreference = 'Stop'
$Baseline = '07bc6a2475faab33cf21a4a7b02629baba45b300'
$Repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ResolvedDestination = [System.IO.Path]::GetFullPath($Destination)

if (Test-Path -LiteralPath $ResolvedDestination) {
    throw "Destination already exists: $ResolvedDestination"
}
if ($ResolvedDestination -eq $Repository) {
    throw 'Candidate worktree must be separate from the reference checkout.'
}

git -C $Repository worktree add --detach $ResolvedDestination $Baseline
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$BenchmarkDirectory = Join-Path $ResolvedDestination 'benchmark'
New-Item -ItemType Directory -Path $BenchmarkDirectory | Out-Null
Copy-Item -LiteralPath @(
    (Join-Path $PSScriptRoot 'TASK.md'),
    (Join-Path $PSScriptRoot 'README.md'),
    (Join-Path $PSScriptRoot 'RUBRIC.md'),
    (Join-Path $PSScriptRoot 'Dockerfile'),
    (Join-Path $PSScriptRoot 'verify.ps1')
) -Destination $BenchmarkDirectory

$ActualBaseline = (git -C $ResolvedDestination rev-parse HEAD).Trim()
if ($ActualBaseline -ne $Baseline) {
    throw "Candidate worktree is at $ActualBaseline; expected $Baseline"
}

git -C $ResolvedDestination diff --exit-code $Baseline -- src tests
if ($LASTEXITCODE -ne 0) {
    throw 'Candidate source differs from the pinned baseline.'
}

Write-Output "Candidate worktree: $ResolvedDestination"
Write-Output "Baseline commit: $ActualBaseline"
git -C $ResolvedDestination status --short
