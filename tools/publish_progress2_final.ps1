param([switch]$Merge)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
Set-Location -LiteralPath $projectRoot
$env:PYTHONIOENCODING = 'utf-8'
$savedPreference = $ErrorActionPreference
$publishArgs = @('tools\publish_progress2_final.py', 'publish')
if ($Merge) { $publishArgs += '--merge' }
try {
    $ErrorActionPreference = 'Continue'
    & $python @publishArgs
    $result = $LASTEXITCODE
} finally { $ErrorActionPreference = $savedPreference }
if ($result -eq 2) { Write-Host 'Branch uploaded; main requires a PR/review. Send the output.'; exit 2 }
if ($result -ne 0) { throw 'Publication stopped. Send the output; do not force push.' }
