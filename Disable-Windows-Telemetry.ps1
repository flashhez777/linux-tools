#requires -Version 5.1
<#
.SYNOPSIS
  Applies Windows 10/11 privacy policies and disables common optional telemetry tasks.

.DESCRIPTION
  This script minimizes Windows diagnostic/feedback collection. It does not claim
  to eliminate every data exchange: Windows Home/Pro continue sending required
  diagnostic data, and Microsoft/third-party apps can have separate telemetry.

  A dated backup of all modified registry values, service states, and scheduled-task
  states is saved under %ProgramData%\WinTelemetryPrivacy. Use -RestoreFrom with the
  generated state.json file to revert the changes made by this script.

.NOTES
  Run in an elevated PowerShell session. Windows PowerShell 5.1 and PowerShell 7
  on Windows are supported. A restart is recommended after applying the settings.
#>

[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param(
    [switch]$NoRestorePoint,
    [switch]$DisableDmwappushService,
    [switch]$KeepErrorReporting,
    [string]$RestoreFrom
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Start-ElevatedCopy {
    if (-not $PSCommandPath) {
        throw 'Save this script as a .ps1 file before running it.'
    }

    $powerShellExe = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $nativePowerShell = Join-Path $env:WINDIR 'Sysnative\WindowsPowerShell\v1.0\powershell.exe'
        if (Test-Path -LiteralPath $nativePowerShell) { $powerShellExe = $nativePowerShell }
    }
    if (-not (Test-Path -LiteralPath $powerShellExe)) {
        throw 'Windows PowerShell 5.1 could not be located for the elevated process.'
    }

    $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath))
    if ($NoRestorePoint) { $arguments += '-NoRestorePoint' }
    if ($DisableDmwappushService) { $arguments += '-DisableDmwappushService' }
    if ($KeepErrorReporting) { $arguments += '-KeepErrorReporting' }
    if ($RestoreFrom) { $arguments += @('-RestoreFrom', ('"{0}"' -f $RestoreFrom)) }
    if ($WhatIfPreference) { $arguments += '-WhatIf' }
    if ($PSBoundParameters.ContainsKey('Confirm')) { $arguments += '-Confirm' }

    Start-Process -FilePath $powerShellExe -Verb RunAs -ArgumentList ($arguments -join ' ')
}

function Write-Log {
    param([Parameter(Mandatory = $true)][string]$Message)
    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    if ($script:LogFile) {
        Add-Content -LiteralPath $script:LogFile -Value $line -Encoding UTF8
    }
}

function Get-RegistryRootAndSubPath {
    param([Parameter(Mandatory = $true)][string]$Path)
    if ($Path.StartsWith('HKLM:\', [StringComparison]::OrdinalIgnoreCase)) {
        return [pscustomobject]@{ Root = [Microsoft.Win32.Registry]::LocalMachine; SubPath = $Path.Substring(6) }
    }
    if ($Path.StartsWith('HKCU:\', [StringComparison]::OrdinalIgnoreCase)) {
        return [pscustomobject]@{ Root = [Microsoft.Win32.Registry]::CurrentUser; SubPath = $Path.Substring(6) }
    }
    throw "Unsupported registry path: $Path"
}

function Get-RegistryValueSnapshot {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name
    )

    $parts = Get-RegistryRootAndSubPath -Path $Path
    $key = $null
    $exists = $false
    $value = $null
    $kind = 'DWord'
    try {
        $key = $parts.Root.OpenSubKey($parts.SubPath)
        if ($null -ne $key -and $key.GetValueNames() -contains $Name) {
            $exists = $true
            $value = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            $kind = $key.GetValueKind($Name).ToString()
        }
    }
    finally {
        if ($null -ne $key) { $key.Dispose() }
    }

    [pscustomobject]@{
        Path   = $Path
        Name   = $Name
        Exists = $exists
        Value  = $value
        Kind   = $kind
    }
}

function Set-RegistryDword {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][int]$Value
    )
    New-Item -Path $Path -Force | Out-Null
    New-ItemProperty -LiteralPath $Path -Name $Name -PropertyType DWord -Value $Value -Force | Out-Null
}

function Restore-RegistryValue {
    param([Parameter(Mandatory = $true)]$Entry)

    $parts = Get-RegistryRootAndSubPath -Path ([string]$Entry.Path)
    if (-not [bool]$Entry.Exists) {
        $key = $null
        try {
            $key = $parts.Root.OpenSubKey($parts.SubPath, $true)
            if ($null -ne $key) { $key.DeleteValue([string]$Entry.Name, $false) }
        }
        finally {
            if ($null -ne $key) { $key.Dispose() }
        }
        return
    }

    $restoreValue = $Entry.Value
    $kind = [Microsoft.Win32.RegistryValueKind]([Enum]::Parse([Microsoft.Win32.RegistryValueKind], [string]$Entry.Kind))
    switch ($kind.ToString()) {
        'DWord'      { $restoreValue = [int]$restoreValue }
        'QWord'      { $restoreValue = [long]$restoreValue }
        'MultiString'{ $restoreValue = [string[]]$restoreValue }
        'Binary'     { $restoreValue = [byte[]]$restoreValue }
        default      { $restoreValue = [string]$restoreValue }
    }

    $key = $null
    try {
        $key = $parts.Root.CreateSubKey($parts.SubPath)
        $key.SetValue([string]$Entry.Name, $restoreValue, $kind)
    }
    finally {
        if ($null -ne $key) { $key.Dispose() }
    }
}

function Restore-State {
    param([Parameter(Mandatory = $true)][string]$StateFile)

    if (-not (Test-Path -LiteralPath $StateFile -PathType Leaf)) {
        throw "Backup state file not found: $StateFile"
    }

    $state = Get-Content -LiteralPath $StateFile -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($entry in @($state.Registry)) {
            try {
                Restore-RegistryValue -Entry $entry
                Write-Log "Restored registry value: $($entry.Path)\$($entry.Name)"
            }
            catch {
                Write-Log "ERROR restoring registry value $($entry.Path)\$($entry.Name): $($_.Exception.Message)"
            }
        }

        foreach ($entry in @($state.Services)) {
            try {
                $service = Get-Service -Name ([string]$entry.Name) -ErrorAction Stop
                $startupType = switch ([string]$entry.StartMode) {
                    'Auto'     { 'Automatic' }
                    'Manual'   { 'Manual' }
                    'Disabled' { 'Disabled' }
                    default    { 'Manual' }
                }
                Set-Service -Name $service.Name -StartupType $startupType
                if ([bool]$entry.WasRunning) {
                    Start-Service -Name $service.Name -ErrorAction Stop
                }
                else {
                    Stop-Service -Name $service.Name -Force -ErrorAction SilentlyContinue
                }
                Write-Log "Restored service: $($entry.Name) (startup=$startupType, running=$($entry.WasRunning))"
            }
            catch {
                Write-Log "ERROR restoring service $($entry.Name): $($_.Exception.Message)"
            }
        }

        foreach ($entry in @($state.Tasks)) {
            try {
                $task = Get-ScheduledTask -TaskPath ([string]$entry.Path) -TaskName ([string]$entry.Name) -ErrorAction Stop
                if ([bool]$entry.WasDisabled) {
                    Disable-ScheduledTask -InputObject $task -ErrorAction Stop | Out-Null
                }
                else {
                    Enable-ScheduledTask -InputObject $task -ErrorAction Stop | Out-Null
                }
                Write-Log "Restored scheduled task: $($entry.Path)$($entry.Name)"
            }
            catch {
                Write-Log "ERROR restoring task $($entry.Path)$($entry.Name): $($_.Exception.Message)"
            }
        }
    Write-Log 'Restore operation finished. Restart Windows to ensure all policies are reloaded.'
}

if (-not (Test-IsAdministrator)) {
    Write-Host 'Administrator permission is required. Requesting elevation...'
    Start-ElevatedCopy
    exit
}

$script:LogFile = $null

if ($RestoreFrom) {
    $restoreLogDirectory = Join-Path $env:ProgramData 'WinTelemetryPrivacy'
    if (-not (Test-Path -LiteralPath $restoreLogDirectory)) {
        New-Item -Path $restoreLogDirectory -ItemType Directory -Force | Out-Null
    }
    $script:LogFile = Join-Path $restoreLogDirectory ('Restore_{0}.log' -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
    if ($PSCmdlet.ShouldProcess($RestoreFrom, 'Restore previous Windows telemetry/privacy settings')) {
        Restore-State -StateFile $RestoreFrom
    }
    return
}

$os = Get-CimInstance -ClassName Win32_OperatingSystem
if ([string]$os.Caption -notmatch 'Windows 10|Windows 11') {
    throw "This script targets Windows 10 and Windows 11. Detected: $($os.Caption)"
}

# Microsoft only supports the Security/diagnostic-data-off level on eligible
# Enterprise, Education, and IoT editions. Home/Pro are configured to Required.
$securityLevelSupported = [string]$os.Caption -match '(?i)Enterprise|Education|IoT'
$telemetryLevel = if ($securityLevelSupported) { 0 } else { 1 }

$registryPlan = @(
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'; Name = 'AllowTelemetry'; Value = $telemetryLevel },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'; Name = 'DoNotShowFeedbackNotifications'; Value = 1 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'; Name = 'LimitDiagnosticLogCollection'; Value = 1 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'; Name = 'LimitDumpCollection'; Value = 1 },

    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppCompat'; Name = 'AITEnable'; Value = 0 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppCompat'; Name = 'DisableInventory'; Value = 1 },

    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\CloudContent'; Name = 'DisableWindowsConsumerFeatures'; Value = 1 },
    [pscustomobject]@{ Path = 'HKCU:\Software\Policies\Microsoft\Windows\CloudContent'; Name = 'DisableTailoredExperiencesWithDiagnosticData'; Value = 1 },

    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\AdvertisingInfo'; Name = 'DisabledByGroupPolicy'; Value = 1 },
    [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo'; Name = 'Enabled'; Value = 0 },

    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'; Name = 'EnableActivityFeed'; Value = 0 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'; Name = 'PublishUserActivities'; Value = 0 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'; Name = 'UploadUserActivities'; Value = 0 },

    # Keep local Windows Search working, but prevent web results and location use.
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'AllowCortana'; Value = 0 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'AllowSearchToUseLocation'; Value = 0 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'DisableWebSearch'; Value = 1 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'ConnectedSearchUseWeb'; Value = 0 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'ConnectedSearchUseWebOverMeteredConnections'; Value = 0 },
    [pscustomobject]@{ Path = 'HKCU:\Software\Policies\Microsoft\Windows\Explorer'; Name = 'DisableSearchBoxSuggestions'; Value = 1 },

    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\InputPersonalization'; Name = 'AllowInputPersonalization'; Value = 0 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\HandwritingErrorReports'; Name = 'PreventHandwritingErrorReports'; Value = 1 },
    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\TabletPC'; Name = 'PreventHandwritingDataSharing'; Value = 1 },

    [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppPrivacy'; Name = 'LetAppsGetDiagnosticInfo'; Value = 2 },

    [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Siuf\Rules'; Name = 'NumberOfSIUFInPeriod'; Value = 0 },
    [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Siuf\Rules'; Name = 'PeriodInNanoSeconds'; Value = 0 }
)

if (-not $KeepErrorReporting) {
    $registryPlan += [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Error Reporting'; Name = 'Disabled'; Value = 1 }
}

$taskDefinitions = @(
    [pscustomobject]@{ Path = '\Microsoft\Windows\Application Experience\'; Name = 'Microsoft Compatibility Appraiser' },
    [pscustomobject]@{ Path = '\Microsoft\Windows\Application Experience\'; Name = 'ProgramDataUpdater' },
    [pscustomobject]@{ Path = '\Microsoft\Windows\Autochk\'; Name = 'Proxy' },
    [pscustomobject]@{ Path = '\Microsoft\Windows\Customer Experience Improvement Program\'; Name = 'Consolidator' },
    [pscustomobject]@{ Path = '\Microsoft\Windows\Customer Experience Improvement Program\'; Name = 'UsbCeip' },
    [pscustomobject]@{ Path = '\Microsoft\Windows\Customer Experience Improvement Program\'; Name = 'BthSQM' },
    [pscustomobject]@{ Path = '\Microsoft\Windows\DiskDiagnostic\'; Name = 'Microsoft-Windows-DiskDiagnosticDataCollector' },
    [pscustomobject]@{ Path = '\Microsoft\Windows\Feedback\Siuf\'; Name = 'DmClient' },
    [pscustomobject]@{ Path = '\Microsoft\Windows\Feedback\Siuf\'; Name = 'DmClientOnScenarioDownload' },
    [pscustomobject]@{ Path = '\Microsoft\Windows\PI\'; Name = 'Sqm-Tasks' }
)
if (-not $KeepErrorReporting) {
    $taskDefinitions += [pscustomobject]@{ Path = '\Microsoft\Windows\Windows Error Reporting\'; Name = 'QueueReporting' }
}

$serviceNames = @('DiagTrack')
if (-not $KeepErrorReporting) { $serviceNames += 'WerSvc' }
if ($DisableDmwappushService) { $serviceNames += 'dmwappushservice' }

if ($PSCmdlet.ShouldProcess('This Windows installation', 'Apply telemetry and privacy hardening')) {
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
    $backupDirectory = Join-Path (Join-Path $env:ProgramData 'WinTelemetryPrivacy') ("Backup_{0}" -f $stamp)
    New-Item -Path $backupDirectory -ItemType Directory -Force | Out-Null
    $script:LogFile = Join-Path $backupDirectory 'Apply.log'
    $stateFile = Join-Path $backupDirectory 'state.json'

    $registrySnapshot = foreach ($item in $registryPlan) {
        Get-RegistryValueSnapshot -Path $item.Path -Name $item.Name
    }

    $serviceSnapshot = foreach ($serviceName in $serviceNames) {
        $service = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $serviceName) -ErrorAction SilentlyContinue
        if ($null -ne $service) {
            [pscustomobject]@{
                Name       = $service.Name
                StartMode  = $service.StartMode
                WasRunning = ([string]$service.State -eq 'Running')
            }
        }
    }

    $taskSnapshot = foreach ($definition in $taskDefinitions) {
        try {
            $task = Get-ScheduledTask -TaskPath $definition.Path -TaskName $definition.Name -ErrorAction Stop
            [pscustomobject]@{
                Path        = $definition.Path
                Name        = $definition.Name
                WasDisabled = ([string]$task.State -eq 'Disabled')
            }
        }
        catch {
            # Tasks vary by Windows build and edition; missing tasks are skipped.
        }
    }

    $state = [pscustomobject]@{
        Created   = (Get-Date).ToString('o')
        OS        = [string]$os.Caption
        Registry  = @($registrySnapshot)
        Services  = @($serviceSnapshot)
        Tasks     = @($taskSnapshot)
    }
    $state | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $stateFile -Encoding UTF8

    Write-Log "Backup saved: $stateFile"
    Write-Log "Detected edition: $($os.Caption)"
    if ($securityLevelSupported) {
        Write-Log 'Diagnostic-data policy: Security level (0), supported by this edition.'
    }
    else {
        Write-Log 'Diagnostic-data policy: Required level (1). Windows Home/Pro do not support diagnostic-data-off.'
    }

    if (-not $NoRestorePoint) {
        try {
            Checkpoint-Computer -Description 'Before Windows telemetry privacy hardening' -RestorePointType 'MODIFY_SETTINGS' -ErrorAction Stop
            Write-Log 'System Restore point created.'
        }
        catch {
            Write-Log "System Restore point was not created (continuing): $($_.Exception.Message)"
        }
    }
    else {
        Write-Log 'System Restore point skipped by -NoRestorePoint.'
    }

    foreach ($item in $registryPlan) {
        try {
            Set-RegistryDword -Path $item.Path -Name $item.Name -Value $item.Value
            Write-Log "Set DWORD: $($item.Path)\$($item.Name) = $($item.Value)"
        }
        catch {
            Write-Log "ERROR setting $($item.Path)\$($item.Name): $($_.Exception.Message)"
        }
    }

    foreach ($serviceName in $serviceNames) {
        try {
            Set-Service -Name $serviceName -StartupType Disabled -ErrorAction Stop
            Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue
            Write-Log "Disabled service: $serviceName"
        }
        catch {
            Write-Log "Could not disable service ${serviceName}: $($_.Exception.Message)"
        }
    }

    foreach ($definition in $taskDefinitions) {
        try {
            $task = Get-ScheduledTask -TaskPath $definition.Path -TaskName $definition.Name -ErrorAction Stop
            if ([string]$task.State -ne 'Disabled') {
                Disable-ScheduledTask -InputObject $task -ErrorAction Stop | Out-Null
            }
            Write-Log "Disabled telemetry task: $($definition.Path)$($definition.Name)"
        }
        catch {
            # Not present on this build, already inaccessible, or protected by Windows.
        }
    }

    Write-Log 'Completed. Restart Windows to reload all applicable policies.'
    Write-Host ''
    Write-Host 'BACKUP / UNDO:' -ForegroundColor Cyan
    Write-Host $stateFile
    Write-Host 'To restore the saved settings, run:'
    Write-Host ('  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{0}" -RestoreFrom "{1}"' -f $PSCommandPath, $stateFile)
}
