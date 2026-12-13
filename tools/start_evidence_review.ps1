param([int]$Port = 8503)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$evidence = Join-Path $projectRoot 'docs\evidence\progress2'
Set-Location -LiteralPath $projectRoot
& $python tools\build_capture_pages.py
if ($LASTEXITCODE -ne 0) { throw 'Evidence source validation failed.' }
Write-Host "Evidence archive ready: http://127.0.0.1:$Port/capture_pages/"
Write-Host 'Keep this window open while the report screenshots are captured. Ctrl+C stops it.'
& $python -u -m http.server $Port --bind 127.0.0.1 --directory $evidence
