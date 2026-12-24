param(
    [string]$Destination = 'D:\Projects\prefect-benchmark-agent'
)

$ErrorActionPreference = 'Stop'
$Baseline = '07bc6a2475faab33cf21a4a7b02629baba45b300'
$Repository = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ResolvedDestination = [System.IO.Path]::GetFullPath($Destination)

if (Test-Path -LiteralPath $ResolvedDestination) {
    throw "Destination already exists: $ResolvedDestination"
}
if ($ResolvedDestination -eq $Repository) {
    throw 'Agent copy destination must be separate from the reference checkout.'
}

git clone --no-hardlinks $Repository $ResolvedDestination
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

git -C $ResolvedDestination checkout --detach $Baseline
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

git -C $ResolvedDestination status --short --branch
