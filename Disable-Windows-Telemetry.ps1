#requires -Version 5.1
<#
.SYNOPSIS
    Disables optional Windows telemetry and hardens built-in privacy diagnostics.

.DESCRIPTION
    Applies Windows 10 and Windows 11 policy settings for diagnostic data,
    CEIP/SQM, Application Compatibility telemetry, feedback prompts, tailored
    experiences, advertising ID, activity history, app diagnostic access,
    handwriting/typing personalization, and Windows Error Reporting.

    Windows Enterprise and Education editions support AllowTelemetry=0
    (diagnostic data off). Other client editions are configured to Required
    diagnostic data (AllowTelemetry=1); Windows Home/Pro cannot be forced to
    the unsupported diagnostic-data-off level by this policy.

    This script does not disable Windows Update, Microsoft Defender, Windows
    Firewall, Microsoft Store, licensing, or MDM/WAP push services. It does not
    block Microsoft endpoints or remove Windows system binaries.

    No backup, restore point, transcript, log file, or automatic rollback file
    is created. Existing data already uploaded to Microsoft is not deleted.

.NOTES
    Run elevated. Supports Windows PowerShell 5.1 and PowerShell 7 on Windows.
    Restart Windows after applying the settings.
#>

[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$script:ChangeCount = 0
$script:WarningCount = 0

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Start-ElevatedCopy {
    if (-not $PSCommandPath) {
        throw 'Save this script as a .ps1 file before running it.'
    }

    if ($PSVersionTable.PSEdition -eq 'Core') {
        $powerShellExe = Join-Path $PSHOME 'pwsh.exe'
    }
    else {
        $powerShellExe = Join-Path $PSHOME 'powershell.exe'
        if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
            $nativePowerShell = Join-Path $env:WINDIR 'Sysnative\WindowsPowerShell\v1.0\powershell.exe'
            if (Test-Path -LiteralPath $nativePowerShell) {
                $powerShellExe = $nativePowerShell
            }
        }
    }

    if (-not (Test-Path -LiteralPath $powerShellExe -PathType Leaf)) {
        throw "PowerShell executable was not found: $powerShellExe"
    }

    $argumentParts = @(
        '-NoProfile'
        '-ExecutionPolicy'
        'Bypass'
        '-File'
        ('"{0}"' -f $PSCommandPath)
    )
    if ($WhatIfPreference) {
        $argumentParts += '-WhatIf'
    }
    if ($PSBoundParameters.ContainsKey('Confirm')) {
        $argumentParts += '-Confirm'
    }

    try {
        $process = Start-Process -FilePath $powerShellExe -Verb RunAs -ArgumentList ($argumentParts -join ' ') -Wait -PassThru -ErrorAction Stop
        exit [int]$process.ExitCode
    }
    catch {
        Write-Error ("Elevation was cancelled or failed: {0}" -f $_.Exception.Message)
        exit 1
    }
}

function Set-RegistryDword {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][int]$Value
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        New-Item -Path $Path -Force -ErrorAction Stop | Out-Null
    }

    New-ItemProperty -LiteralPath $Path -Name $Name -PropertyType DWord -Value $Value -Force -ErrorAction Stop | Out-Null

    $readBack = Get-ItemProperty -LiteralPath $Path -Name $Name -ErrorAction Stop
    $actualValue = [int]$readBack.PSObject.Properties[$Name].Value
    if ($actualValue -ne $Value) {
        throw "Verification failed: expected $Path\$Name=$Value, read $actualValue."
    }
}

function Write-ChangeWarning {
    param(
        [Parameter(Mandatory = $true)][string]$Target,
        [Parameter(Mandatory = $true)][string]$Message
    )
    $script:WarningCount++
    Write-Host ("[WARN] {0}: {1}" -f $Target, $Message) -ForegroundColor Yellow
}

if (-not (Test-IsAdministrator)) {
    Write-Host '[INFO] Administrator permission is required. Requesting elevation...' -ForegroundColor Cyan
    Start-ElevatedCopy
    return
}

try {
    $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
    if ([string]$os.Caption -notmatch 'Windows 10|Windows 11' -or [int]$os.ProductType -ne 1) {
        throw "This script targets Windows 10/11 client editions. Detected: $($os.Caption)"
    }

    $currentVersion = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -Name EditionID -ErrorAction Stop
    $editionId = [string]$currentVersion.EditionID

    # Microsoft documents diagnostic-data-off (0) for Enterprise and Education.
    # On Home/Pro and other client editions, use Required (1).
    $securityLevelSupported = $editionId -match '^(Enterprise|EnterpriseN|EnterpriseS|EnterpriseSN|EnterpriseG|EnterpriseEval|Education|EducationN)$'
    $telemetryLevel = if ($securityLevelSupported) { 0 } else { 1 }

    Write-Host ''
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ' FLASH | WINDOWS TELEMETRY & PRIVACY HARDENING' -ForegroundColor Cyan
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ("[INFO] Operating system : {0}" -f $os.Caption)
    Write-Host ("[INFO] Edition ID       : {0}" -f $editionId)
    if ($securityLevelSupported) {
        Write-Host '[INFO] Diagnostic policy: Off (AllowTelemetry=0; supported edition)' -ForegroundColor Green
    }
    else {
        Write-Host '[INFO] Diagnostic policy: Required only (AllowTelemetry=1; minimum supported client level)' -ForegroundColor Yellow
    }
    Write-Host '[INFO] Windows Update, Defender, Firewall, Store and MDM services are left intact.'
    Write-Host '[INFO] No backup, restore point or log file will be created.'
    Write-Host ''

    $registryPlan = @(
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'; Name = 'AllowTelemetry'; Value = $telemetryLevel },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'; Name = 'DoNotShowFeedbackNotifications'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'; Name = 'LimitDiagnosticLogCollection'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'; Name = 'LimitDumpCollection'; Value = 1 },

        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\SQMClient\Windows'; Name = 'CEIPEnable'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppCompat'; Name = 'AITEnable'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppCompat'; Name = 'DisableInventory'; Value = 1 },

        [pscustomobject]@{ Path = 'HKCU:\Software\Policies\Microsoft\Windows\CloudContent'; Name = 'DisableTailoredExperiencesWithDiagnosticData'; Value = 1 },
        [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Privacy'; Name = 'TailoredExperiencesWithDiagnosticDataEnabled'; Value = 0 },

        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\AdvertisingInfo'; Name = 'DisabledByGroupPolicy'; Value = 1 },
        [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo'; Name = 'Enabled'; Value = 0 },

        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'; Name = 'EnableActivityFeed'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'; Name = 'PublishUserActivities'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'; Name = 'UploadUserActivities'; Value = 0 },

        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\InputPersonalization'; Name = 'AllowInputPersonalization'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\InputPersonalization'; Name = 'RestrictImplicitTextCollection'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\InputPersonalization'; Name = 'RestrictImplicitInkCollection'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\HandwritingErrorReports'; Name = 'PreventHandwritingErrorReports'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\TabletPC'; Name = 'PreventHandwritingDataSharing'; Value = 1 },

        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppPrivacy'; Name = 'LetAppsGetDiagnosticInfo'; Value = 2 },

        [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Siuf\Rules'; Name = 'NumberOfSIUFInPeriod'; Value = 0 },
        [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Siuf\Rules'; Name = 'PeriodInNanoSeconds'; Value = 0 },

        [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced'; Name = 'Start_TrackProgs'; Value = 0 },

        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Error Reporting'; Name = 'Disabled'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting'; Name = 'Disabled'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting'; Name = 'DontSendAdditionalData'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting'; Name = 'LoggingDisabled'; Value = 1 }
    )

    Write-Host '[1/3] Applying diagnostic and privacy policies...' -ForegroundColor Cyan
    foreach ($item in $registryPlan) {
        $target = '{0}\{1}' -f $item.Path, $item.Name
        if ($PSCmdlet.ShouldProcess($target, "Set DWORD to $($item.Value)")) {
            try {
                Set-RegistryDword -Path $item.Path -Name $item.Name -Value $item.Value
                $script:ChangeCount++
                Write-Host ("[OK] {0} = {1}" -f $target, $item.Value) -ForegroundColor Green
            }
            catch {
                Write-ChangeWarning -Target $target -Message $_.Exception.Message
            }
        }
    }

    Write-Host ''
    Write-Host '[2/3] Disabling Windows telemetry and error-reporting services...' -ForegroundColor Cyan
    $serviceNames = @('DiagTrack', 'WerSvc')
    foreach ($serviceName in $serviceNames) {
        try {
            $service = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $serviceName) -ErrorAction SilentlyContinue
            if ($null -eq $service) {
                Write-Host ("[SKIP] Service not present: {0}" -f $serviceName) -ForegroundColor DarkGray
                continue
            }

            if ($PSCmdlet.ShouldProcess($serviceName, 'Set startup type to Disabled and stop service')) {
                Set-Service -Name $serviceName -StartupType Disabled -ErrorAction Stop
                Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue

                $verifiedService = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $serviceName) -ErrorAction Stop
                if ([string]$verifiedService.StartMode -ne 'Disabled') {
                    throw "Service startup mode verification failed (actual: $($verifiedService.StartMode))."
                }
                if ([string]$verifiedService.State -eq 'Running') {
                    throw 'Service startup is disabled, but the service is still running.'
                }

                $script:ChangeCount++
                Write-Host ("[OK] Disabled service: {0}" -f $serviceName) -ForegroundColor Green
            }
        }
        catch {
            Write-ChangeWarning -Target $serviceName -Message $_.Exception.Message
        }
    }

    Write-Host ''
    Write-Host '[3/3] Disabling optional telemetry and feedback scheduled tasks...' -ForegroundColor Cyan
    $taskDefinitions = @(
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Application Experience\'; TaskName = 'Microsoft Compatibility Appraiser' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Application Experience\'; TaskName = 'ProgramDataUpdater' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Application Experience\'; TaskName = 'AitAgent' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Application Experience\'; TaskName = 'StartupAppTask' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Autochk\'; TaskName = 'Proxy' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Customer Experience Improvement Program\'; TaskName = 'Consolidator' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Customer Experience Improvement Program\'; TaskName = 'KernelCeipTask' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Customer Experience Improvement Program\'; TaskName = 'UsbCeip' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Customer Experience Improvement Program\'; TaskName = 'BthSQM' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\DiskDiagnostic\'; TaskName = 'Microsoft-Windows-DiskDiagnosticDataCollector' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Feedback\Siuf\'; TaskName = 'DmClient' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Feedback\Siuf\'; TaskName = 'DmClientOnScenarioDownload' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\PI\'; TaskName = 'Sqm-Tasks' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Windows Error Reporting\'; TaskName = 'QueueReporting' }
    )

    foreach ($definition in $taskDefinitions) {
        $taskLabel = '{0}{1}' -f $definition.TaskPath, $definition.TaskName
        try {
            $task = Get-ScheduledTask -TaskPath $definition.TaskPath -TaskName $definition.TaskName -ErrorAction SilentlyContinue
            if ($null -eq $task) {
                Write-Host ("[SKIP] Task not present: {0}" -f $taskLabel) -ForegroundColor DarkGray
                continue
            }
            if ([string]$task.State -eq 'Disabled') {
                Write-Host ("[OK] Already disabled: {0}" -f $taskLabel) -ForegroundColor DarkGray
                continue
            }

            if ($PSCmdlet.ShouldProcess($taskLabel, 'Disable scheduled task')) {
                Disable-ScheduledTask -InputObject $task -ErrorAction Stop | Out-Null
                $verifiedTask = Get-ScheduledTask -TaskPath $definition.TaskPath -TaskName $definition.TaskName -ErrorAction Stop
                if ([string]$verifiedTask.State -ne 'Disabled') {
                    throw 'Scheduled-task state verification failed.'
                }
                $script:ChangeCount++
                Write-Host ("[OK] Disabled task: {0}" -f $taskLabel) -ForegroundColor Green
            }
        }
        catch {
            Write-ChangeWarning -Target $taskLabel -Message $_.Exception.Message
        }
    }

    Write-Host ''
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ("Completed. Successful changes: {0}; warnings: {1}" -f $script:ChangeCount, $script:WarningCount)
    if (-not $securityLevelSupported) {
        Write-Host 'LIMITATION: This Windows edition retains Required diagnostic data.' -ForegroundColor Yellow
    }
    Write-Host 'No backup, restore point, log file, or rollback state was created.'
    Write-Host 'Windows Update, Defender, Firewall, Store, and dmwappushservice were not disabled.'
    Write-Host 'Restart Windows to reload all applicable policies.'
    Write-Host 'Previously uploaded Microsoft diagnostic data is not removed by this script.'
    Write-Host '============================================================' -ForegroundColor Cyan

    if ($script:WarningCount -gt 0) {
        exit 2
    }
    exit 0
}
catch {
    Write-Error ("Telemetry hardening failed: {0}" -f $_.Exception.Message)
    exit 1
}
