param([string]$Port = 'COM7', [switch]$SkipBuild, [switch]$SkipFlash, [switch]$BuildOnly)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$projectPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
$firmwareRoot = Join-Path $projectRoot 'firmware'
$buildRoot = Join-Path $firmwareRoot 'build'
$logRoot = Join-Path $projectRoot 'runs\device_build'
New-Item -ItemType Directory -Path $logRoot -Force | Out-Null
Set-Location -LiteralPath $projectRoot
function Invoke-LoggedNative {
    param([string]$Executable,[string[]]$Arguments,[string]$LogPath)
    $savedPreference = $ErrorActionPreference
    try {
        # Windows PowerShell 5 treats native stderr warnings as ErrorRecords.
        # Preserve the actual native exit code instead of aborting on a warning.
        $ErrorActionPreference = 'Continue'
        & $Executable @Arguments 2>&1 | Tee-Object -FilePath $LogPath
        $nativeExit = $LASTEXITCODE
    } finally { $ErrorActionPreference = $savedPreference }
    if ($nativeExit -ne 0) { throw "Native command failed (exit $nativeExit). See $LogPath" }
}
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONDONTWRITEBYTECODE = '1'
if (-not $env:IDF_PATH) {
    $installationFile = 'C:\Espressif\tools\eim_idf.json'
    if (-not (Test-Path -LiteralPath $installationFile)) { throw 'Open ESP-IDF PowerShell first, then run this script.' }
    $installations = Get-Content -LiteralPath $installationFile -Raw | ConvertFrom-Json
    $selection = $installations.idfInstalled | Where-Object id -EQ $installations.idfSelectedId | Select-Object -First 1
    if (-not $selection.activationScript) { throw 'No selected ESP-IDF activation script. Open the IDF Terminal.' }
    . $selection.activationScript
}
$idfPython = Join-Path $env:IDF_PYTHON_ENV_PATH 'Scripts\python.exe'
$idfEntry = Join-Path $env:IDF_PATH 'tools\idf.py'
if (-not (Test-Path -LiteralPath $idfPython)) { throw 'ESP-IDF Python was not found.' }
# Component versions are pinned. Their first download needs internet; later runs use local caches.
Remove-Item Env:IDF_COMPONENT_LOCAL_STORAGE_URL -ErrorAction SilentlyContinue
$env:IDF_COMPONENT_CACHE_PATH = Join-Path $projectRoot 'data\processed\idf_component_cache'
& $projectPython tools\export_firmware_assets.py
if ($LASTEXITCODE -ne 0) { throw 'Model/raw-window asset validation failed.' }
if (-not $SkipBuild) {
    Invoke-LoggedNative -Executable $idfPython -Arguments @($idfEntry,'-C',$firmwareRoot,'-B',$buildRoot,'build') -LogPath (Join-Path $logRoot 'build.log')
    Invoke-LoggedNative -Executable $idfPython -Arguments @($idfEntry,'-C',$firmwareRoot,'-B',$buildRoot,'size') -LogPath (Join-Path $logRoot 'size.log')
    & $projectPython tools\record_firmware_build.py
    if ($LASTEXITCODE -ne 0) { throw 'Build artifact recording failed.' }
}
if ($BuildOnly) { Write-Host 'Build and size logs saved; no device was flashed.'; exit 0 }
if (-not $SkipFlash) {
    Invoke-LoggedNative -Executable $idfPython -Arguments @($idfEntry,'-C',$firmwareRoot,'-B',$buildRoot,'-p',$Port,'flash') -LogPath (Join-Path $logRoot 'flash.log')
}
& $idfPython tools\device_session.py --port $Port --command PARITY
if ($LASTEXITCODE -ne 0) { throw 'Genuine board capture did not complete. No measurement is invented.' }
$latest = Get-Content -LiteralPath (Join-Path $projectRoot 'runs\device\latest.json') -Raw | ConvertFrom-Json
$deviceExport = Join-Path (Join-Path $projectRoot $latest.relative_capture_dir) $latest.export
& $projectPython tools\compare_parity.py $deviceExport
if ($LASTEXITCODE -ne 0) { throw 'Measured device parity has a mismatch; inspect the saved tables before continuing.' }
Write-Host 'Real 20-window ESP32 parity passed. Raw log and measured tables are saved.'
