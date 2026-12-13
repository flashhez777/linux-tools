#requires -Version 5.1
<##
.SYNOPSIS
    Restores Windows built-in power schemes and their power-setting values.
.DESCRIPTION
    Uses powercfg /restoredefaultschemes to restore Windows' built-in power
    schemes, including visible and hidden settings. Activates the standard
    Balanced scheme afterwards. Exports every detected scheme and captures
    policy/configuration diagnostics before making changes.

    This is a power-management reset, not a factory reset of Windows. It does
    not change BIOS/UEFI, device firmware, OEM utilities, graphics-driver
    controls, manual display brightness/refresh-rate preferences, or managed Group
    Policy/MDM settings. Those sources can override Windows power schemes.
#>

[CmdletBinding()]
param(
    [switch]$SkipConfirmation
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

if ($env:OS -ne 'Windows_NT') {
    throw 'This script must be run on Windows.'
}

$PowerCfg = Join-Path $env:SystemRoot 'System32\powercfg.exe'
if (-not (Test-Path -LiteralPath $PowerCfg -PathType Leaf)) {
    throw "powercfg.exe was not found: $PowerCfg"
}

# Self-elevate when launched without administrative privileges.
$Identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$Principal = New-Object Security.Principal.WindowsPrincipal($Identity)
if (-not $Principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    $PowerShellExe = (Get-Process -Id $PID).Path
    $ArgumentList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath))
    if ($SkipConfirmation) { $ArgumentList += '-SkipConfirmation' }
    Start-Process -FilePath $PowerShellExe -ArgumentList $ArgumentList -Verb RunAs
    exit
}

function Invoke-PowerCfg {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Arguments,
        [Parameter(Mandatory = $true)]
        [string]$Operation
    )

    $Output = & $PowerCfg @Arguments 2>&1
    $ExitCode = $LASTEXITCODE
    if ($ExitCode -ne 0) {
        $Details = ($Output | Out-String).Trim()
        throw "$Operation failed (exit code $ExitCode). $Details"
    }
    return $Output
}

Write-Host ''
Write-Host '============================================================' -ForegroundColor Cyan
Write-Host '       RESTORE WINDOWS POWER-MANAGEMENT DEFAULTS' -ForegroundColor Cyan
Write-Host '============================================================' -ForegroundColor Cyan
Write-Host 'This restores Windows built-in power schemes and their settings:' -ForegroundColor Yellow
Write-Host '  Sleep, hibernate, display/disk timeouts and adaptive brightness' -ForegroundColor Gray
Write-Host '  Processor limits, boost, cooling and performance policies' -ForegroundColor Gray
Write-Host '  Battery thresholds, warnings, critical actions and saver settings' -ForegroundColor Gray
Write-Host '  Power buttons, lid actions, USB, PCIe, wireless and other power settings' -ForegroundColor Gray
Write-Host ''
Write-Host 'All existing power schemes will be exported before the reset.' -ForegroundColor Yellow
Write-Host 'Custom schemes will be removed from the active Windows configuration.' -ForegroundColor Yellow
Write-Host 'Firmware, OEM software, manual display brightness/refresh rate and managed policies are outside this reset.' -ForegroundColor DarkYellow
Write-Host ''

if (-not $SkipConfirmation) {
    $Confirmation = Read-Host 'Type RESET to continue'
    if ($Confirmation -cne 'RESET') {
        Write-Host 'Cancelled. No settings were changed.' -ForegroundColor Yellow
        exit 0
    }
}

$Timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$BackupRoot = Join-Path $env:ProgramData 'PowerSettingsDefaultReset'
$BackupDirectory = Join-Path $BackupRoot $Timestamp
New-Item -ItemType Directory -Path $BackupDirectory -Force | Out-Null

Write-Host "Backup directory: $BackupDirectory" -ForegroundColor Cyan

# Capture OS/device context to explain hardware-specific defaults.
$OsInfo = Get-CimInstance -ClassName Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture
$ComputerInfo = Get-CimInstance -ClassName Win32_ComputerSystem | Select-Object Manufacturer, Model, SystemType
$OsInfo | Format-List | Out-String | Set-Content -LiteralPath (Join-Path $BackupDirectory 'Windows-Version.txt') -Encoding UTF8
$ComputerInfo | Format-List | Out-String | Set-Content -LiteralPath (Join-Path $BackupDirectory 'Computer-Model.txt') -Encoding UTF8

# Preserve current active scheme, scheme list, sleep capabilities and requests.
$ActiveBefore = Invoke-PowerCfg -Arguments @('/getactivescheme') -Operation 'Reading active power scheme'
$ActiveBefore | Set-Content -LiteralPath (Join-Path $BackupDirectory 'ActiveScheme-Before.txt') -Encoding UTF8

$SchemeListBefore = Invoke-PowerCfg -Arguments @('/list') -Operation 'Listing power schemes'
$SchemeListBefore | Set-Content -LiteralPath (Join-Path $BackupDirectory 'PowerSchemes-Before.txt') -Encoding UTF8

$PowerAliases = Invoke-PowerCfg -Arguments @('/aliases') -Operation 'Listing power setting aliases'
$PowerAliases | Set-Content -LiteralPath (Join-Path $BackupDirectory 'PowerSettingAliases-Before.txt') -Encoding UTF8

$SleepStates = & $PowerCfg /a 2>&1
$SleepStates | Set-Content -LiteralPath (Join-Path $BackupDirectory 'AvailableSleepStates-Before.txt') -Encoding UTF8

$PowerRequests = & $PowerCfg /requests 2>&1
$PowerRequests | Set-Content -LiteralPath (Join-Path $BackupDirectory 'PowerRequests-Before.txt') -Encoding UTF8

# Back up every power scheme. Regex is deliberately a single-quoted PowerShell
# pattern so the GUID word boundaries remain literal in Windows PowerShell.
$SchemeText = [string]::Join([Environment]::NewLine, $SchemeListBefore)
$SchemeGuids = @(
    [regex]::Matches($SchemeText, '(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b') |
        ForEach-Object { $_.Value } |
        Sort-Object -Unique
)

if ($SchemeGuids.Count -eq 0) {
    throw "No power scheme GUIDs were detected. Reset cancelled. Backup information: $BackupDirectory"
}

Write-Host "Backing up $($SchemeGuids.Count) power scheme(s)..." -ForegroundColor Cyan
foreach ($Guid in $SchemeGuids) {
    $SchemeFile = Join-Path $BackupDirectory ("PowerScheme-{0}.pow" -f $Guid)
    $ExportOutput = & $PowerCfg /export $SchemeFile $Guid 2>&1
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $SchemeFile -PathType Leaf)) {
        throw "Could not export power scheme $Guid. Reset cancelled. $($ExportOutput | Out-String)"
    }

    # /qh captures hidden settings as well as visible advanced settings.
    $SettingsOutput = & $PowerCfg /qh $Guid 2>&1
    if ($LASTEXITCODE -eq 0) {
        $SettingsOutput | Set-Content -LiteralPath (Join-Path $BackupDirectory ("PowerScheme-{0}-Settings-Before.txt" -f $Guid)) -Encoding UTF8
    }
    Write-Host "  Backed up $Guid" -ForegroundColor Green
}

# Preserve policy keys for diagnosis. Do not delete them: domain/MDM policies
# may be intentionally managed and can be re-applied by the organization.
$PolicyKeys = @(
    @{ Hive = 'HKLM'; Path = 'SOFTWARE\Policies\Microsoft\Power'; Name = 'HKLM-Power-Policies.reg' },
    @{ Hive = 'HKCU'; Path = 'SOFTWARE\Policies\Microsoft\Power'; Name = 'HKCU-Power-Policies.reg' },
    @{ Hive = 'HKLM'; Path = 'SOFTWARE\Microsoft\PolicyManager\current\device\Power'; Name = 'HKLM-PolicyManager-Power.reg' }
)
$DetectedPolicyKeys = @()
foreach ($Policy in $PolicyKeys) {
    $RegistryPath = if ($Policy.Hive -eq 'HKLM') { "Registry::HKEY_LOCAL_MACHINE\$($Policy.Path)" } else { "Registry::HKEY_CURRENT_USER\$($Policy.Path)" }
    if (Test-Path -LiteralPath $RegistryPath) {
        $DetectedPolicyKeys += "$($Policy.Hive)\$($Policy.Path)"
        $RegFile = Join-Path $BackupDirectory $Policy.Name
        & reg.exe export "$($Policy.Hive)\$($Policy.Path)" $RegFile /y | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "Could not export policy key $($Policy.Hive)\$($Policy.Path)."
        }
    }
}
$DetectedPolicyKeys | Set-Content -LiteralPath (Join-Path $BackupDirectory 'Detected-Power-Policy-Keys.txt') -Encoding UTF8

Write-Host ''
Write-Host 'Restoring Windows built-in power schemes...' -ForegroundColor Cyan
$ResetOutput = & $PowerCfg /restoredefaultschemes 2>&1
$ResetExitCode = $LASTEXITCODE
$ResetOutput | Set-Content -LiteralPath (Join-Path $BackupDirectory 'RestoreDefaultSchemes-Output.txt') -Encoding UTF8
if ($ResetExitCode -ne 0) {
    throw "powercfg /restoredefaultschemes failed (exit code $ResetExitCode). Review: $BackupDirectory"
}

# Restore stock visibility for processor controls documented as hidden by
# default. PERFEPP1 is discovered by alias rather than assuming a CPU topology
# or a fixed efficiency-class setting GUID.
$ProcessorSubgroupGuid = '54533251-82be-4824-96c1-47b60b740d00'
$ProcessorSettingsKey = "HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerSettings\$ProcessorSubgroupGuid"
$ProcessorSettingsPath = "Registry::HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Power\PowerSettings\$ProcessorSubgroupGuid"
if (Test-Path -LiteralPath $ProcessorSettingsPath) {
    $ProcessorAttributesBackup = Join-Path $BackupDirectory 'Processor-PowerSettings-Visibility-Before.reg'
    & reg.exe export $ProcessorSettingsKey $ProcessorAttributesBackup /y | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Warning 'Could not export processor power-setting visibility metadata.'
    }
}

$StockHiddenProcessorAliases = @('PERFEPP', 'PERFEPP1', 'PERFBOOSTMODE')
$PowerAliasesText = [string]::Join([Environment]::NewLine, $PowerAliases)
foreach ($Alias in $StockHiddenProcessorAliases) {
    if ($PowerAliasesText -match ( '(?i)\b' + [regex]::Escape($Alias) + '\b' )) {
        & $PowerCfg /attributes $ProcessorSubgroupGuid $Alias +ATTRIB_HIDE 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "Could not restore the default hidden visibility for $Alias on this device."
        }
        else {
            Write-Host "  Restored default hidden visibility: $Alias" -ForegroundColor Green
        }
    }
}

# Activate the standard Windows Balanced scheme (stable GUID across locales).
$BalancedGuid = '381b4222-f694-41f0-9685-ff5bb260df2e'
$ActivateOutput = & $PowerCfg /setactive $BalancedGuid 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Default schemes were restored, but Balanced could not be activated. $($ActivateOutput | Out-String)"
}

# Verify the active plan and capture the resulting full (including hidden) settings.
$SchemeListAfter = Invoke-PowerCfg -Arguments @('/list') -Operation 'Verifying restored power schemes'
$ActiveAfter = Invoke-PowerCfg -Arguments @('/getactivescheme') -Operation 'Verifying active power scheme'
$ActiveAfterText = [string]::Join(' ', $ActiveAfter)
if ($ActiveAfterText -notmatch [regex]::Escape($BalancedGuid)) {
    throw "Verification failed: Balanced is not active. Review: $BackupDirectory"
}

$SchemeListAfter | Set-Content -LiteralPath (Join-Path $BackupDirectory 'PowerSchemes-After.txt') -Encoding UTF8
$ActiveAfter | Set-Content -LiteralPath (Join-Path $BackupDirectory 'ActiveScheme-After.txt') -Encoding UTF8
$RestoredSettings = Invoke-PowerCfg -Arguments @('/qh', $BalancedGuid) -Operation 'Capturing restored Balanced settings'
$RestoredSettings | Set-Content -LiteralPath (Join-Path $BackupDirectory 'Balanced-Settings-After.txt') -Encoding UTF8

if ($DetectedPolicyKeys.Count -gt 0) {
    Write-Warning 'Power policy registry keys were detected and preserved. Group Policy/MDM may override some reset values.'
}

Write-Host ''
Write-Host 'POWER-MANAGEMENT RESET COMPLETED' -ForegroundColor Green
Write-Host "Active scheme: $ActiveAfterText" -ForegroundColor Green
Write-Host "Built-in schemes after reset: $($SchemeListAfter -join ' ')" -ForegroundColor Green
Write-Host "Full backup and before/after reports: $BackupDirectory" -ForegroundColor Cyan
Write-Host ''
Write-Host 'This reset covers Windows power-scheme settings, including hidden settings, and restores stock visibility for EPP/boost controls.' -ForegroundColor Yellow
Write-Host 'It does not reset BIOS/UEFI, OEM tuning apps, graphics drivers, manual brightness/refresh rate, or managed policies.' -ForegroundColor Yellow
Write-Host 'Restart Windows to let all power-management components reload.' -ForegroundColor Yellow
Write-Host ''

if (-not $SkipConfirmation) {
    Read-Host 'Press Enter to close' | Out-Null
}
