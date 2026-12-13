$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
Set-Location -LiteralPath $projectRoot
$env:PYTHONIOENCODING = 'utf-8'
$savedPreference = $ErrorActionPreference
try {
    # PowerShell 5 must not turn ordinary Git stderr progress into a failed build.
    $ErrorActionPreference = 'Continue'
    & $python tools\publish_github_update.py publish
    $result = $LASTEXITCODE
} finally { $ErrorActionPreference = $savedPreference }
if ($result -eq 2) { Write-Host 'The branch is on GitHub; main requires follow-up. Tell the assistant.'; exit 2 }
if ($result -ne 0) { throw 'Publication did not complete. Keep the error output for review; do not force push.' }
