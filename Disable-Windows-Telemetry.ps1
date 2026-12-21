#requires -Version 5.1
<#
.SYNOPSIS
    Applies maximum supported Windows telemetry, tracking, connected-experience, and privacy hardening.

.DESCRIPTION
    Applies Windows 10/11 privacy policies for diagnostic data, CEIP/SQM,
    application compatibility, feedback, advertising ID, activity history,
    input personalization, location, Windows Spotlight, consumer suggestions,
    settings/clipboard sync, connected-device experiences, Windows Search indexing,
    and Windows Error Reporting. It also configures Microsoft Edge tracking and
    browser diagnostic-data policies. The local Search index is deleted after
    WSearch is verified stopped; protected Windows Search executables and DLLs
    are retained for servicing and system integrity. A managed hosts-file block
    covers exact documented diagnostic, Windows Error Reporting, and Online Crash
    Analysis endpoints, while outbound firewall rules are scoped to telemetry
    services and dedicated executables.

    Windows Enterprise and Education editions support AllowTelemetry=0
    (diagnostic data off). Other client editions are configured to Required
    diagnostic data (AllowTelemetry=1). Required data cannot be disabled on
    Home/Pro by this policy. No script can guarantee that all Windows services,
    installed apps, websites, or network observers stop collecting information.

    Windows Update, Microsoft Defender, Windows Firewall, Microsoft Store,
    activation/licensing, and core networking remain enabled. The WAP push
    service is disabled only on devices not detected as domain/Entra/MDM managed.
    Microsoft Edge receives strict tracker blocking and opt-out policies. Network
    restrictions target exact diagnostic endpoints and telemetry-only services/apps;
    shared Microsoft sign-in, diagnostics configuration, update, Defender, Store,
    activation, licensing, and core networking endpoints are deliberately preserved.
    Hardware identifiers are not spoofed.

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


function Test-IsManagedDevice {
    # Preserve WAP push where it may be required by domain, Entra, or MDM/Intune.
    try {
        $computerSystem = Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop
        if ([bool]$computerSystem.PartOfDomain) { return $true }
    }
    catch {
        # Continue with independent enrollment checks.
    }

    $dsregCommand = Join-Path $env:WINDIR 'System32\dsregcmd.exe'
    if (Test-Path -LiteralPath $dsregCommand -PathType Leaf) {
        try {
            $joinStatus = (& $dsregCommand /status 2>$null | Out-String)
            if ($joinStatus -match '(?im)^\s*AzureAdJoined\s*:\s*YES') { return $true }
        }
        catch {
            # Continue with MDM enrollment checks.
        }
    }

    try {
        $enrollmentRoot = 'HKLM:\SOFTWARE\Microsoft\Enrollments'
        if (Test-Path -LiteralPath $enrollmentRoot) {
            foreach ($enrollmentKey in @(Get-ChildItem -LiteralPath $enrollmentRoot -ErrorAction SilentlyContinue)) {
                try {
                    $enrollment = Get-ItemProperty -LiteralPath $enrollmentKey.PSPath -ErrorAction Stop
                    if ([int]$enrollment.EnrollmentState -eq 1 -and
                        -not [string]::IsNullOrWhiteSpace([string]$enrollment.ProviderID)) {
                        return $true
                    }
                }
                catch {
                    # Some enrollment subkeys are metadata-only.
                }
            }
        }
    }
    catch {
        # Continue with the scheduled-task enrollment check.
    }

    try {
        $mdmTasks = @(Get-ScheduledTask -ErrorAction SilentlyContinue |
            Where-Object { $_.TaskPath -like '\Microsoft\Windows\EnterpriseMgmt\*' })
        if ($mdmTasks.Count -gt 0) { return $true }
    }
    catch {
        # Inability to inspect the task store is not proof of an unmanaged device.
    }

    return $false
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



function Set-HostsTelemetryBlocklist {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string[]]$Hosts
    )

    $beginMarker = '# BEGIN FLASH WINDOWS TELEMETRY BLOCKLIST'
    $endMarker = '# END FLASH WINDOWS TELEMETRY BLOCKLIST'

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "The Windows hosts file was not found: $Path"
    }

    $originalContent = [System.IO.File]::ReadAllText($Path)
    $beginCount = [regex]::Matches($originalContent, '(?m)^' + [regex]::Escape($beginMarker) + '[ \t]*$').Count
    $endCount = [regex]::Matches($originalContent, '(?m)^' + [regex]::Escape($endMarker) + '[ \t]*$').Count

    if ($beginCount -ne $endCount -or $beginCount -gt 1) {
        throw 'The FLASH hosts-file markers are incomplete or duplicated. The hosts file was left unchanged.'
    }

    $remainingContent = $originalContent
    if ($beginCount -eq 1) {
        $managedBlockPattern = '(?ms)^' + [regex]::Escape($beginMarker) +
            '\r?\n.*?^' + [regex]::Escape($endMarker) + '(?:\r?\n|$)'
        $remainingContent = [regex]::Replace($remainingContent, $managedBlockPattern, '', 1)
    }

    $blockLines = New-Object 'System.Collections.Generic.List[string]'
    $blockLines.Add($beginMarker)

    foreach ($hostName in @($Hosts | Sort-Object -Unique)) {
        if ([string]$hostName -notmatch '^(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$') {
            throw "Invalid telemetry hostname in the managed blocklist: $hostName"
        }

        # Sinkhole both address families. Do not use wildcard or broad Microsoft domains.
        $blockLines.Add(('0.0.0.0 {0}' -f $hostName))
        $blockLines.Add((':: {0}' -f $hostName))
    }

    $blockLines.Add($endMarker)
    $newLine = [System.Environment]::NewLine
    $updatedContent = ($blockLines -join $newLine) + $newLine
    if (-not [string]::IsNullOrEmpty($remainingContent)) {
        $updatedContent += $newLine + $remainingContent
    }

    if ([string]::Equals($originalContent, $updatedContent, [System.StringComparison]::Ordinal)) {
        return $false
    }

    [System.IO.File]::WriteAllText(
        $Path,
        $updatedContent,
        (New-Object System.Text.UTF8Encoding -ArgumentList $false)
    )

    $verifiedContent = [System.IO.File]::ReadAllText($Path)
    if ($verifiedContent -notmatch '(?m)^' + [regex]::Escape($beginMarker) + '[ \t]*$' -or
        $verifiedContent -notmatch '(?m)^' + [regex]::Escape($endMarker) + '[ \t]*$') {
        throw 'Hosts-file marker verification failed after writing.'
    }

    foreach ($hostName in $Hosts) {
        $ipv4Entry = '(?im)^0\.0\.0\.0\s+' + [regex]::Escape($hostName) + '\s*$'
        $ipv6Entry = '(?im)^::\s+' + [regex]::Escape($hostName) + '\s*$'
        if ($verifiedContent -notmatch $ipv4Entry -or $verifiedContent -notmatch $ipv6Entry) {
            throw "Hosts-file verification failed for $hostName."
        }
    }

    return $true
}

function Set-TelemetryFirewallRule {
    param(
        [Parameter(Mandatory = $true)][string]$RuleName,
        [Parameter(Mandatory = $true)][string]$DisplayName,
        [Parameter(Mandatory = $true)][string]$ProgramPath,
        [string]$ServiceName
    )

    if (-not (Get-Command -Name New-NetFirewallRule -ErrorAction SilentlyContinue)) {
        throw 'The NetSecurity firewall cmdlets are unavailable on this Windows installation.'
    }

    if (-not (Test-Path -LiteralPath $ProgramPath -PathType Leaf)) {
        throw "Telemetry executable was not found: $ProgramPath"
    }

    # Replace only the exact rule owned by this script. Other firewall rules are untouched.
    $existingRule = Get-NetFirewallRule -Name $RuleName -ErrorAction SilentlyContinue
    if ($null -ne $existingRule) {
        Remove-NetFirewallRule -Name $RuleName -ErrorAction Stop
    }

    $ruleParameters = @{
        Name        = $RuleName
        DisplayName = $DisplayName
        Group       = 'FLASH Windows Telemetry Hardening'
        Description = 'Outbound-only block scoped to a Windows telemetry service or dedicated telemetry executable.'
        Direction   = 'Outbound'
        Action      = 'Block'
        Enabled     = 'True'
        Profile     = 'Any'
        Program     = $ProgramPath
        ErrorAction = 'Stop'
    }

    # Service scoping prevents this rule from blocking unrelated svchost-hosted services.
    if (-not [string]::IsNullOrWhiteSpace($ServiceName)) {
        $ruleParameters['Service'] = $ServiceName
    }

    New-NetFirewallRule @ruleParameters | Out-Null

    $verifiedRule = Get-NetFirewallRule -Name $RuleName -ErrorAction Stop
    if ([string]$verifiedRule.Direction -ne 'Outbound' -or
        [string]$verifiedRule.Action -ne 'Block' -or
        [string]$verifiedRule.Enabled -ne 'True') {
        throw "Firewall rule verification failed for $RuleName."
    }

    $applicationFilter = $verifiedRule | Get-NetFirewallApplicationFilter -ErrorAction Stop
    if ([string]$applicationFilter.Program -ine $ProgramPath) {
        throw "Firewall application-filter verification failed for $RuleName."
    }

    if (-not [string]::IsNullOrWhiteSpace($ServiceName)) {
        $serviceFilter = $verifiedRule | Get-NetFirewallServiceFilter -ErrorAction Stop
        if ([string]$serviceFilter.Service -ine $ServiceName) {
            throw "Firewall service-filter verification failed for $RuleName."
        }
    }

    return $true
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

    # Microsoft documents the diagnostic-data-off level (AllowTelemetry=0) for Enterprise and Education.
    # On Home/Pro and other client editions, use Required (1).
    $securityLevelSupported = $editionId -match '^(Enterprise|EnterpriseN|EnterpriseS|EnterpriseSN|EnterpriseG|EnterpriseEval|Education|EducationN)$'
    $telemetryLevel = if ($securityLevelSupported) { 0 } else { 1 }
    $managedDevice = Test-IsManagedDevice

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
    Write-Host '[INFO] Windows Update, Defender, Firewall, Store, activation and core networking remain enabled.'
    if ($managedDevice) {
        Write-Host '[INFO] managed MDM device detected. The WAP push management service will be preserved.' -ForegroundColor Yellow
    }
    else {
        Write-Host '[INFO] Unmanaged device detected. Optional WAP push routing will also be disabled.'
    }
    Write-Host '[INFO] Edge receives Strict tracking prevention and data-collection opt-outs.'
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
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting'; Name = 'LoggingDisabled'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting\Consent'; Name = 'DefaultConsent'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting\Consent'; Name = 'DefaultOverrideBehavior'; Value = 1 },

        # Diagnostic-data policy mirrors used by Windows components and 32-bit apps.
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\DataCollection'; Name = 'AllowTelemetry'; Value = $telemetryLevel },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Wow6432Node\Microsoft\Windows\CurrentVersion\Policies\DataCollection'; Name = 'AllowTelemetry'; Value = $telemetryLevel },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'; Name = 'AllowDeviceNameInTelemetry'; Value = 0 },

        # Remove consumer experiences, Spotlight suggestions, and cloud-optimized content.
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\CloudContent'; Name = 'DisableWindowsConsumerFeatures'; Value = 1 },
        [pscustomobject]@{ Path = 'HKCU:\Software\Policies\Microsoft\Windows\CloudContent'; Name = 'DisableWindowsSpotlightFeatures'; Value = 1 },
        [pscustomobject]@{ Path = 'HKCU:\Software\Policies\Microsoft\Windows\CloudContent'; Name = 'DisableCloudOptimizedContent'; Value = 1 },

        # Disable system and app location access, including the Windows location provider.
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors'; Name = 'DisableLocation'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors'; Name = 'DisableWindowsLocationProvider'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors'; Name = 'DisableLocationScripting'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppPrivacy'; Name = 'LetAppsAccessLocation'; Value = 2 },

        # Stop cross-device discovery, activity sync, and clipboard roaming.
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'; Name = 'EnableCdp'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'; Name = 'AllowClipboardHistory'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'; Name = 'AllowCrossDeviceClipboard'; Value = 0 },

        # Disable roaming of Windows settings to Microsoft account-linked devices.
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\SettingSync'; Name = 'DisableSettingSync'; Value = 2 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\SettingSync'; Name = 'DisableSettingSyncUserOverride'; Value = 1 },
        [pscustomobject]@{ Path = 'HKCU:\SOFTWARE\Microsoft\Messaging'; Name = 'CloudServiceSyncEnabled'; Value = 0 },

        # Suppress web search suggestions and location-based Search integration.
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'AllowCortana'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'AllowSearchToUseLocation'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'DisableWebSearch'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'ConnectedSearchUseWeb'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'; Name = 'ConnectedSearchUseWebOverMeteredConnections'; Value = 0 },
        [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Search'; Name = 'BingSearchEnabled'; Value = 0 },
        [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Search'; Name = 'CortanaConsent'; Value = 0 },
        [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Search'; Name = 'IsDynamicSearchBoxEnabled'; Value = 0 },
        [pscustomobject]@{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Search'; Name = 'SearchboxTaskbarMode'; Value = 0 },

        # Microsoft Edge: opt out of diagnostic/personalization collection and use Strict tracking prevention.
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge'; Name = 'DiagnosticData'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge'; Name = 'PersonalizationReportingEnabled'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge'; Name = 'TrackingPrevention'; Value = 3 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge'; Name = 'SearchSuggestEnabled'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge'; Name = 'UserFeedbackAllowed'; Value = 0 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge'; Name = 'BlockThirdPartyCookies'; Value = 1 },
        [pscustomobject]@{ Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge'; Name = 'DoNotTrack'; Value = 1 }
    )

    if ([string]$os.Caption -match 'Windows 11' -and [int]$os.BuildNumber -ge 22621) {
        # Microsoft Search policy: fully disables the Search UI entry points on Windows 11 22H2+.
        $registryPlan += [pscustomobject]@{
            Path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search'
            Name = 'DisableSearch'
            Value = 1
        }
        Write-Host '[INFO] Windows 11 Search UI disablement policy is supported on this build.'
    }
    else {
        Write-Host '[INFO] Windows Search indexing will be disabled; full Search UI policy is not available on this Windows build.' -ForegroundColor Yellow
    }

    Write-Host '[1/6] Applying diagnostic and privacy policies...' -ForegroundColor Cyan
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
    Write-Host '[2/6] Disabling Windows telemetry, search indexing, and diagnostic collector services...' -ForegroundColor Cyan
    # Search indexing and optional diagnostic collector services.
    $serviceNames = @(
        'DiagTrack',
        'WerSvc',
        'CDPSvc',
        'lfsvc',
        'WSearch',
        'diagnosticshub.standardcollector.service',
        'diagsvc',
        'wercplsupport'
    )
    if (-not $managedDevice) { $serviceNames += 'dmwappushservice' }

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
    Write-Host '[3/6] Disabling optional telemetry, feedback, and Search tasks...' -ForegroundColor Cyan
    $taskDefinitions = @(
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Application Experience\'; TaskName = 'Microsoft Compatibility Appraiser' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Application Experience\'; TaskName = 'ProgramDataUpdater' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Application Experience\'; TaskName = 'AitAgent' },
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Application Experience\'; TaskName = 'StartupAppTask' },
        # DeviceCensus.exe system inventory/telemetry task.
        [pscustomobject]@{ TaskPath = '\Microsoft\Windows\Device Information\'; TaskName = 'Device' },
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

    # Disable all scheduled tasks that belong to Windows Search's own task folders.
    # This avoids hard-coding task names that differ between Windows builds.
    try {
        $searchTasks = @(Get-ScheduledTask -ErrorAction Stop |
            Where-Object {
                $_.TaskPath -match '\\Microsoft\\Windows\\(Windows )?Search\\'
            })

        foreach ($searchTask in $searchTasks) {
            $searchTaskLabel = '{0}{1}' -f $searchTask.TaskPath, $searchTask.TaskName
            try {
                if ([string]$searchTask.State -eq 'Disabled') {
                    Write-Host ("[OK] Already disabled Search task: {0}" -f $searchTaskLabel) -ForegroundColor DarkGray
                    continue
                }

                if ($PSCmdlet.ShouldProcess($searchTaskLabel, 'Disable Windows Search scheduled task')) {
                    Disable-ScheduledTask -InputObject $searchTask -ErrorAction Stop | Out-Null
                    $verifiedSearchTask = Get-ScheduledTask -TaskPath $searchTask.TaskPath -TaskName $searchTask.TaskName -ErrorAction Stop
                    if ([string]$verifiedSearchTask.State -ne 'Disabled') {
                        throw 'Search scheduled-task verification failed.'
                    }
                    $script:ChangeCount++
                    Write-Host ("[OK] Disabled Search task: {0}" -f $searchTaskLabel) -ForegroundColor Green
                }
            }
            catch {
                Write-ChangeWarning -Target $searchTaskLabel -Message $_.Exception.Message
            }
        }
        if ($searchTasks.Count -eq 0) {
            Write-Host '[SKIP] No Windows Search-folder scheduled tasks were registered.' -ForegroundColor DarkGray
        }
    }
    catch {
        Write-ChangeWarning -Target 'Windows Search scheduled tasks' -Message $_.Exception.Message
    }

    Write-Host ''
    Write-Host '[4/6] Removing the local Windows Search index database...' -ForegroundColor Cyan
    try {
        $searchService = Get-CimInstance -ClassName Win32_Service -Filter "Name='WSearch'" -ErrorAction SilentlyContinue
        if ($null -eq $searchService) {
            Write-Host '[SKIP] Windows Search service is not present.' -ForegroundColor DarkGray
        }
        elseif ([string]$searchService.StartMode -ne 'Disabled' -or [string]$searchService.State -eq 'Running') {
            Write-ChangeWarning -Target 'Search index data directory' -Message 'The WSearch service is not confirmed stopped and disabled; index files were left untouched.'
        }
        else {
            # Windows 10 commonly uses Windows.edb; Windows 11 uses Windows.db / Windows-gather.db.
            # Remove the entire index subdirectory, including version-specific databases and sidecar logs.
            # Honour a custom Windows Search DataDirectory when configured; otherwise use the default.
            $searchDataRoot = $null
            $searchSettings = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows Search' -Name DataDirectory -ErrorAction SilentlyContinue
            if ($null -ne $searchSettings -and
                -not [string]::IsNullOrWhiteSpace([string]$searchSettings.DataDirectory)) {
                $searchDataRoot = [Environment]::ExpandEnvironmentVariables([string]$searchSettings.DataDirectory).Trim().TrimEnd('\')
            }
            if ([string]::IsNullOrWhiteSpace($searchDataRoot)) {
                $searchDataRoot = Join-Path $env:ProgramData 'Microsoft\Search\Data'
            }
            $searchIndexDirectory = Join-Path $searchDataRoot 'Applications\Windows'
            if (-not (Test-Path -LiteralPath $searchIndexDirectory -PathType Container)) {
                Write-Host '[SKIP] No local Windows Search index directory was found.' -ForegroundColor DarkGray
            }
            else {
                $indexItems = @(Get-ChildItem -LiteralPath $searchIndexDirectory -Force -ErrorAction Stop)
                foreach ($indexItem in $indexItems) {
                    if ($PSCmdlet.ShouldProcess($indexItem.FullName, 'Delete local Windows Search index data (no backup)')) {
                        Remove-Item -LiteralPath $indexItem.FullName -Recurse -Force -ErrorAction Stop
                        $script:ChangeCount++
                        Write-Host ("[OK] Removed local Search index data: {0}" -f $indexItem.Name) -ForegroundColor Green
                    }
                }

                $remainingIndexItems = @(Get-ChildItem -LiteralPath $searchIndexDirectory -Force -ErrorAction Stop)
                if ($remainingIndexItems.Count -gt 0) {
                    Write-ChangeWarning -Target 'Search index data directory' -Message ("{0} item(s) remain; access may be restricted." -f $remainingIndexItems.Count)
                }
                else {
                    Write-Host '[OK] Local Windows Search index directory is empty.' -ForegroundColor Green
                }
            }
        }
    }
    catch {
        Write-ChangeWarning -Target 'Search index data directory' -Message $_.Exception.Message
    }

    Write-Host ''
    Write-Host '[5/6] Blocking exact Windows diagnostic and crash-reporting hostnames...' -ForegroundColor Cyan

    # These are exact endpoints documented by Microsoft for Windows diagnostic data,
    # Windows Error Reporting, and Online Crash Analysis. Wildcards and shared CDN
    # storage endpoints are intentionally excluded.
    $telemetryHosts = @(
        'v10.events.data.microsoft.com',
        'v10c.events.data.microsoft.com',
        'v10.vortex-win.data.microsoft.com',
        'watson.telemetry.microsoft.com',
        'umwatsonc.events.data.microsoft.com',
        'oca.telemetry.microsoft.com',
        'oca.microsoft.com',
        'kmwatsonc.events.data.microsoft.com',
        'self.events.data.microsoft.com',
        'functional.events.data.microsoft.com',
        'watson.events.data.microsoft.com',
        'telecommand.telemetry.microsoft.com'
    )

    # Do not block settings-win.data.microsoft.com (diagnostic configuration) or
    # login.live.com (device authentication). Windows Update, Defender, Store,
    # activation/licensing and shared Azure CDN endpoints are not in this list.
    $nativeSystemDirectory = Join-Path $env:WINDIR 'System32'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $nativeSystemDirectory = Join-Path $env:WINDIR 'Sysnative'
    }
    $hostsFilePath = Join-Path $nativeSystemDirectory 'drivers\etc\hosts'

    if ($PSCmdlet.ShouldProcess($hostsFilePath, 'Update the script-owned exact telemetry hosts block')) {
        try {
            $hostsChanged = Set-HostsTelemetryBlocklist -Path $hostsFilePath -Hosts $telemetryHosts
            if ($hostsChanged) {
                $script:ChangeCount++
                Write-Host ("[OK] Updated managed hosts block with {0} exact telemetry endpoints." -f $telemetryHosts.Count) -ForegroundColor Green
            }
            else {
                Write-Host '[OK] Managed hosts block is already current.' -ForegroundColor DarkGray
            }

            try {
                Clear-DnsClientCache -ErrorAction Stop
                Write-Host '[OK] Flushed the Windows DNS client cache.' -ForegroundColor Green
            }
            catch {
                Write-ChangeWarning -Target 'DNS client cache' -Message $_.Exception.Message
            }
        }
        catch {
            Write-ChangeWarning -Target $hostsFilePath -Message $_.Exception.Message
        }
    }

    Write-Host ''
    Write-Host '[6/6] Installing narrowly scoped outbound telemetry firewall rules...' -ForegroundColor Cyan

    $svchostPath = Join-Path $nativeSystemDirectory 'svchost.exe'
    $serviceFirewallRules = @(
        [pscustomobject]@{
            ServiceName = 'DiagTrack'
            RuleName = 'FLASH-WinTelemetry-Service-DiagTrack'
            DisplayName = 'FLASH: Block Connected User Experiences and Telemetry'
        },
        [pscustomobject]@{
            ServiceName = 'WerSvc'
            RuleName = 'FLASH-WinTelemetry-Service-WerSvc'
            DisplayName = 'FLASH: Block Windows Error Reporting service egress'
        }
    )

    foreach ($definition in $serviceFirewallRules) {
        try {
            $service = Get-Service -Name $definition.ServiceName -ErrorAction SilentlyContinue
            if ($null -eq $service) {
                Write-Host ("[SKIP] Telemetry service not present for firewall rule: {0}" -f $definition.ServiceName) -ForegroundColor DarkGray
                continue
            }

            $firewallTarget = '{0} ({1})' -f $definition.DisplayName, $definition.ServiceName
            if ($PSCmdlet.ShouldProcess($firewallTarget, 'Create an outbound svchost.exe rule scoped to this service')) {
                try {
                    Set-TelemetryFirewallRule -RuleName $definition.RuleName -DisplayName $definition.DisplayName -ProgramPath $svchostPath -ServiceName $definition.ServiceName | Out-Null
                    $script:ChangeCount++
                    Write-Host ("[OK] Added service-scoped outbound firewall block: {0}" -f $definition.ServiceName) -ForegroundColor Green
                }
                catch {
                    Write-ChangeWarning -Target $definition.ServiceName -Message $_.Exception.Message
                }
            }
        }
        catch {
            Write-ChangeWarning -Target $definition.ServiceName -Message $_.Exception.Message
        }
    }

    # These dedicated system binaries are used for compatibility inventory and device census.
    # A missing binary is normal on some Windows builds and is skipped without modifying files.
    $telemetryExecutableRules = @(
        [pscustomobject]@{
            FileName = 'CompatTelRunner.exe'
            RuleName = 'FLASH-WinTelemetry-CompatTelRunner'
            DisplayName = 'FLASH: Block Compatibility Telemetry executable'
        },
        [pscustomobject]@{
            FileName = 'DeviceCensus.exe'
            RuleName = 'FLASH-WinTelemetry-DeviceCensus'
            DisplayName = 'FLASH: Block Device Census executable'
        },
        [pscustomobject]@{
            FileName = 'wsqmcons.exe'
            RuleName = 'FLASH-WinTelemetry-wsqmcons'
            DisplayName = 'FLASH: Block Windows SQM executable'
        }
    )

    foreach ($definition in $telemetryExecutableRules) {
        $programPath = Join-Path $nativeSystemDirectory $definition.FileName
        if (-not (Test-Path -LiteralPath $programPath -PathType Leaf)) {
            Write-Host ("[SKIP] Telemetry executable not present: {0}" -f $programPath) -ForegroundColor DarkGray
            continue
        }

        if ($PSCmdlet.ShouldProcess($definition.DisplayName, 'Create an outbound application-specific firewall block')) {
            try {
                Set-TelemetryFirewallRule -RuleName $definition.RuleName -DisplayName $definition.DisplayName -ProgramPath $programPath | Out-Null
                $script:ChangeCount++
                Write-Host ("[OK] Added outbound firewall block for: {0}" -f $definition.FileName) -ForegroundColor Green
            }
            catch {
                Write-ChangeWarning -Target $definition.FileName -Message $_.Exception.Message
            }
        }
    }

    # Report, but never silently enable/disable, the user's firewall profiles.
    try {
        $disabledProfiles = @(Get-NetFirewallProfile -ErrorAction Stop | Where-Object { -not [bool]$_.Enabled })
        if ($disabledProfiles.Count -gt 0) {
            $profileNames = ($disabledProfiles | ForEach-Object { [string]$_.Name }) -join ', '
            Write-ChangeWarning -Target 'Windows Firewall profiles' -Message ("Firewall rules were installed, but these profiles are disabled: {0}" -f $profileNames)
        }
    }
    catch {
        Write-ChangeWarning -Target 'Windows Firewall status' -Message $_.Exception.Message
    }

    Write-Host ''
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ("Completed. Successful changes: {0}; warnings: {1}" -f $script:ChangeCount, $script:WarningCount)
    if (-not $securityLevelSupported) {
        Write-Host 'LIMITATION: This Windows edition retains Required diagnostic data.' -ForegroundColor Yellow
    }
    Write-Host 'No backup, restore point, log file, or rollback state was created.'
    Write-Host 'Windows Update, Defender, Firewall, Store, activation and core networking remain enabled.'
    Write-Host 'Location, cross-device sync, clipboard history/roaming and Spotlight are restricted.'
    Write-Host 'Exact diagnostic/WER/OCA hostnames are sinkholed in a managed hosts-file block.'
    Write-Host 'Outbound firewall blocks are scoped to DiagTrack/WerSvc and dedicated telemetry executables.'
    Write-Host 'Diagnostic configuration, sign-in, Windows Update, Defender, Store and activation/licensing endpoints are not blocked.'
    Write-Host 'Windows Search indexing service is disabled; the local index database was cleared when access allowed.'
    Write-Host 'Protected Search executables and System32 libraries were left intact for Windows servicing and OS integrity.'
    Write-Host 'Device identifiers were not spoofed; browser fingerprinting cannot be completely eliminated by Windows policies.'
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
