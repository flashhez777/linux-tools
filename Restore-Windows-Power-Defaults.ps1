# Restore-Windows-Power-Defaults.ps1
# Restores Windows built-in power schemes and their settings to Windows defaults.
# Existing schemes are exported first so custom plans can be imported again if needed.

$ErrorActionPreference = 'Stop'

if ($env:OS -ne 'Windows_NT') {
    throw 'This script must be run on Windows.'
}

$powerCfg = Join-Path $env:SystemRoot 'System32\powercfg.exe'
if (-not (Test-Path -LiteralPath $powerCfg)) {
    throw "powercfg.exe was not found at: $powerCfg"
}

# Relaunch elevated when necessary.
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $arguments = '-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $PSCommandPath
    $currentPowerShell = (Get-Process -Id $PID).Path
    Start-Process -FilePath $currentPowerShell -ArgumentList $arguments -Verb RunAs
    exit
}

Write-Host ''
Write-Host '==============================================' -ForegroundColor Cyan
Write-Host '       WINDOWS POWER SETTINGS RESET' -ForegroundColor Cyan
Write-Host '==============================================' -ForegroundColor Cyan
Write-Host 'This will restore Windows default power plans.' -ForegroundColor Yellow
Write-Host 'Custom power plans may be removed. They will be backed up first.' -ForegroundColor Yellow
Write-Host ''

$confirmation = Read-Host 'Type RESET to continue'
if ($confirmation -cne 'RESET') {
    Write-Host 'Cancelled. No power settings were changed.' -ForegroundColor Yellow
    exit 0
}

$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupRoot = Join-Path $env:ProgramData 'PowerSettingsDefaultReset'
$backupDirectory = Join-Path $backupRoot $timestamp
New-Item -ItemType Directory -Path $backupDirectory -Force | Out-Null

# Record the active plan and current scheme list before changing anything.
$activeBefore = & $powerCfg /getactivescheme 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Could not read the active power scheme: $($activeBefore -join ' ')"
}
$activeBefore | Set-Content -LiteralPath (Join-Path $backupDirectory 'ActiveScheme-Before.txt') -Encoding UTF8

$schemeList = & $powerCfg /list 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Could not list power schemes: $($schemeList -join ' ')"
}
$schemeList | Set-Content -LiteralPath (Join-Path $backupDirectory 'PowerSchemes-Before.txt') -Encoding UTF8

$schemeText = [string]::Join([Environment]::NewLine, $schemeList)
$schemeGuids = [regex]::Matches(
    $schemeText,
    '(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b'
) | ForEach-Object { $_.Value } | Sort-Object -Unique

if (-not $schemeGuids -or $schemeGuids.Count -eq 0) {
    throw "No power scheme GUIDs were detected. Nothing was reset. Backup information: $backupDirectory"
}

Write-Host "Backing up $($schemeGuids.Count) power scheme(s)..." -ForegroundColor Cyan
foreach ($guid in $schemeGuids) {
    $backupFile = Join-Path $backupDirectory ("PowerScheme-{0}.pow" -f $guid)
    $exportOutput = & $powerCfg /export $backupFile $guid 2>&1
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $backupFile)) {
        throw "Backup failed for scheme $guid. Reset was not performed. Details: $($exportOutput -join ' ')"
    }
    Write-Host "  Backed up: $guid" -ForegroundColor Green
}

# Preserve a record of the system's power configuration before the reset.
$queryOutput = & $powerCfg /query 2>&1
if ($LASTEXITCODE -eq 0) {
    $queryOutput | Set-Content -LiteralPath (Join-Path $backupDirectory 'ActiveScheme-Settings-Before.txt') -Encoding UTF8
}

Write-Host ''
Write-Host 'Restoring Windows default power schemes...' -ForegroundColor Cyan
$resetOutput = & $powerCfg /restoredefaultschemes 2>&1
$resetExitCode = $LASTEXITCODE
$resetOutput | Set-Content -LiteralPath (Join-Path $backupDirectory 'Reset-Output.txt') -Encoding UTF8

if ($resetExitCode -ne 0) {
    throw "powercfg /restoredefaultschemes failed with exit code $resetExitCode. Review: $backupDirectory"
}

# Ensure the standard Windows Balanced scheme is active.
$balancedGuid = '381b4222-f694-41f0-9685-ff5bb260df2e'
$activateOutput = & $powerCfg /setactive $balancedGuid 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Windows schemes were restored, but the Balanced plan could not be activated: $($activateOutput -join ' ')"
}

# Verify and save the resulting state.
$schemesAfter = & $powerCfg /list 2>&1
$activeAfter = & $powerCfg /getactivescheme 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Could not verify the active power scheme. Review: $backupDirectory"
}
$schemesAfter | Set-Content -LiteralPath (Join-Path $backupDirectory 'PowerSchemes-After.txt') -Encoding UTF8
$activeAfter | Set-Content -LiteralPath (Join-Path $backupDirectory 'ActiveScheme-After.txt') -Encoding UTF8

$activeAfterText = [string]::Join(' ', $activeAfter)
if ($activeAfterText -notmatch [regex]::Escape($balancedGuid)) {
    throw "Verification failed: Balanced is not active. Review: $backupDirectory"
}

Write-Host ''
Write-Host 'Power settings reset and verification completed.' -ForegroundColor Green
Write-Host "Active scheme: $activeAfterText" -ForegroundColor Green
Write-Host "Backup folder: $backupDirectory" -ForegroundColor Cyan
Write-Host ''
Write-Host 'A Windows restart is optional; the power scheme change takes effect immediately.' -ForegroundColor Yellow
Read-Host 'Press Enter to close' | Out-Null
