#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [ValidateSet('Apply', 'Restore')]
    [string]$Mode = 'Apply',

    [ValidateSet('All', 'Canary', 'Dev', 'Experimental', 'Beta', 'ReleasePreview', 'Public')]
    [string]$InsiderChannel = 'All',

    [string]$RegistryFile
)

$ErrorActionPreference = 'Stop'
$Root = Join-Path $env:ProgramData 'FLASH\WindowsUpdatePolicy'
$BackupRoot = Join-Path $Root 'Backups'
$LogFile = Join-Path $Root 'WindowsUpdatePolicy.log'

function Write-Log {
    param([Parameter(Mandatory)][string]$Message)
    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    try {
        New-Item -ItemType Directory -Path $Root -Force | Out-Null
        Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
    } catch {
        Write-Warning "Could not write log: $($_.Exception.Message)"
    }
}

function Invoke-Reg {
    param(
        [Parameter(Mandatory)][string[]]$Arguments,
        [switch]$AllowFailure
    )
    & "$env:SystemRoot\System32\reg.exe" @Arguments | Out-Null
    $code = $LASTEXITCODE
    if ($code -ne 0 -and -not $AllowFailure) {
        throw "reg.exe $($Arguments -join ' ') failed with exit code $code."
    }
    return $code
}

function Get-MicrosoftUpdateRegistration {
    try {
        $manager = New-Object -ComObject 'Microsoft.Update.ServiceManager'
        $id = '7971f918-a847-4430-9279-4a52d1efe18d'
        foreach ($service in $manager.Services) {
            if ([string]$service.ServiceID -eq $id) {
                return $true
            }
        }
    } catch {
        Write-Log "Could not query Microsoft Update registration: $($_.Exception.Message)"
        return $null
    }
    return $false
}

function Save-RegistrySnapshot {
    New-Item -ItemType Directory -Path $BackupRoot -Force | Out-Null
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
    $folder = Join-Path $BackupRoot $stamp
    New-Item -ItemType Directory -Path $folder -Force | Out-Null

    $keys = @(
        'HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate',
        'HKLM\SOFTWARE\Policies\Microsoft\Windows\DataCollection',
        'HKLM\SOFTWARE\Policies\Microsoft\WindowsStore',
        'HKLM\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings',
        'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching',
        'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Device Metadata',
        'HKLM\SOFTWARE\Policies\Microsoft\Windows\Device Metadata'
    )

    $snapshot = foreach ($key in $keys) {
        $file = (($key -replace '[:\\]', '_') + '.reg')
        $providerPath = $key -replace '^HKLM\\', 'HKLM:\'
        $exists = Test-Path -LiteralPath $providerPath
        if ($exists) {
            Write-Log "Backing up $key"
            $null = Invoke-Reg -Arguments @('export', $key, (Join-Path $folder $file), '/y')
        }
        [pscustomobject]@{
            Key = $key
            Existed = [bool]$exists
            File = $file
        }
    }

    $manifest = [pscustomobject]@{
        Created = (Get-Date).ToString('o')
        MicrosoftUpdateWasRegistered = (Get-MicrosoftUpdateRegistration)
        Keys = @($snapshot)
    }
    $manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $folder 'manifest.json') -Encoding UTF8
    Write-Log "Registry snapshot saved to $folder"
    return $folder
}

function Test-ManagedUpdateSource {
    $wuPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
    $auPath = Join-Path $wuPath 'AU'

    $useWuServer = $null
    $wuServer = $null
    try { $useWuServer = (Get-ItemProperty -LiteralPath $auPath -Name UseWUServer -ErrorAction Stop).UseWUServer } catch {}
    try { $wuServer = (Get-ItemProperty -LiteralPath $wuPath -Name WUServer -ErrorAction Stop).WUServer } catch {}

    $domainJoined = $false
    try { $domainJoined = [bool](Get-CimInstance -ClassName Win32_ComputerSystem).PartOfDomain } catch {}

    $azureJoined = $false
    try {
        $dsreg = & "$env:SystemRoot\System32\dsregcmd.exe" /status 2>$null
        $azureJoined = [bool]($dsreg | Select-String -Pattern 'AzureAdJoined\s*:\s*YES')
    } catch {}

    return [pscustomobject]@{
        Managed = ($domainJoined -or $azureJoined -or ($useWuServer -eq 1) -or -not [string]::IsNullOrWhiteSpace([string]$wuServer))
        DomainJoined = $domainJoined
        AzureAdJoined = $azureJoined
        UseWUServer = $useWuServer
        WUServer = [string]$wuServer
    }
}

function Register-MicrosoftUpdate {
    $id = '7971f918-a847-4430-9279-4a52d1efe18d'
    try {
        $manager = New-Object -ComObject 'Microsoft.Update.ServiceManager'
        $manager.ClientApplicationID = 'FLASH Windows Update Policy'
        $registered = $false
        foreach ($service in $manager.Services) {
            if ([string]$service.ServiceID -eq $id) {
                $registered = $true
                break
            }
        }
        if (-not $registered) {
            $null = $manager.AddService2($id, 7, '')
            Write-Log 'Registered the Microsoft Update service.'
        } else {
            Write-Log 'Microsoft Update service was already registered.'
        }
        return $true
    } catch {
        Write-Log "Microsoft Update COM registration could not be completed: $($_.Exception.Message)"
        Write-Warning 'The Microsoft Update policy was still enabled. Check Windows Update settings if other Microsoft products are not offered.'
        return $false
    }
}

function Get-OptionalRegistryValue {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name
    )

    # Read the native 64-bit HKLM registry view so 32-bit and 64-bit hosts
    # inspect the same Windows Update policy values.
    if (-not $Path.StartsWith('HKLM:\', [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Unsupported registry path for FLASH policy access: $Path"
    }
    $subKeyPath = $Path.Substring(6)
    $view = [Microsoft.Win32.RegistryView]::Default
    if ([Environment]::Is64BitOperatingSystem) {
        $view = [Microsoft.Win32.RegistryView]::Registry64
    }

    $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        $view
    )
    try {
        $registryKey = $baseKey.OpenSubKey($subKeyPath, $false)
        if ($null -eq $registryKey) {
            return $null
        }
        try {
            if ($registryKey.GetValueNames() -notcontains $Name) {
                return $null
            }
            return $registryKey.GetValue(
                $Name,
                $null,
                [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
            )
        }
        finally {
            $registryKey.Dispose()
        }
    }
    finally {
        $baseKey.Dispose()
    }
}

function Set-DwordPolicy {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][int]$Value
    )

    if (-not $Path.StartsWith('HKLM:\', [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Unsupported registry path for FLASH policy write: $Path"
    }
    $subKeyPath = $Path.Substring(6)
    $view = [Microsoft.Win32.RegistryView]::Default
    if ([Environment]::Is64BitOperatingSystem) {
        $view = [Microsoft.Win32.RegistryView]::Registry64
    }

    $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        $view
    )
    try {
        $registryKey = $baseKey.CreateSubKey($subKeyPath)
        if ($null -eq $registryKey) {
            throw "Could not create or open registry policy key: $Path"
        }
        try {
            $registryKey.SetValue($Name, [int]$Value, [Microsoft.Win32.RegistryValueKind]::DWord)
            $registryKey.Flush()
            $actual = $registryKey.GetValue($Name, $null)
            if ($null -eq $actual -or [int]$actual -ne $Value) {
                throw "Registry write verification failed: $Name expected $Value, received '$actual'."
            }
        }
        finally {
            $registryKey.Dispose()
        }
    }
    finally {
        $baseKey.Dispose()
    }
}

function Verify-UpdatePolicyState {
    param(
        [Parameter(Mandatory)][string]$WindowsUpdatePath,
        [Parameter(Mandatory)][string]$AuPath
    )

    $expected = @(
        @{ Path = $WindowsUpdatePath; Name = 'DoNotConnectToWindowsUpdateInternetLocations'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'ExcludeWUDriversInQualityUpdate'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'AllowOptionalContent'; Value = 1 },
        @{ Path = $WindowsUpdatePath; Name = 'AllowTemporaryEnterpriseFeatureControl'; Value = 1 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForQualityUpdates'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForFeatureUpdates'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForDriverUpdates'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForOtherUpdates'; Value = 0 },
        @{ Path = $AuPath; Name = 'UseUpdateClassPolicySource'; Value = 1 },
        @{ Path = $AuPath; Name = 'NoAutoUpdate'; Value = 0 },
        @{ Path = $AuPath; Name = 'AUOptions'; Value = 4 },
        @{ Path = $AuPath; Name = 'AllowMUUpdateService'; Value = 1 }
    )

    foreach ($item in $expected) {
        $actual = Get-OptionalRegistryValue -Path $item.Path -Name $item.Name
        if ($null -eq $actual) {
            throw "Policy verification failed: required value $($item.Name) is missing at $($item.Path)."
        }
        if ([int]$actual -ne [int]$item.Value) {
            throw "Policy verification failed: $($item.Name) expected $($item.Value), received $actual."
        }
        Write-Log "Verified $($item.Name)=$actual"
    }
}

function Set-InsiderServicingPolicy {
    param(
        [Parameter(Mandatory)][string]$WindowsUpdatePath,
        [Parameter(Mandatory)][string]$DataCollectionPath,
        [Parameter(Mandatory)][ValidateSet('All', 'Canary', 'Dev', 'Experimental', 'Beta', 'ReleasePreview', 'Public')][string]$RequestedChannel,
        [Parameter(Mandatory)][int]$BuildNumber
    )

    # Microsoft consolidated the former Canary and Dev channels into
    # Experimental in 2026. "All" and the old names are compatibility aliases
    # for the current earliest preview channel; they do not subscribe a device
    # to multiple Insider channels at once.
    $resolvedChannel = $RequestedChannel
    $branchReadinessLevel = $null

    if ($RequestedChannel -in @('All', 'Canary', 'Dev', 'Experimental')) {
        $resolvedChannel = 'Experimental'
        $branchReadinessLevel = 2
    }
    elseif ($RequestedChannel -eq 'Beta') {
        $resolvedChannel = 'Beta'
        $branchReadinessLevel = 4
    }
    elseif ($RequestedChannel -eq 'ReleasePreview') {
        $resolvedChannel = 'ReleasePreview'
        $branchReadinessLevel = 8
    }
    else {
        $resolvedChannel = 'Public'
    }

    # The current Windows Insider servicing channels are Windows 11 channels.
    # Windows 10 remains on the public servicing path; its eligibility depends
    # on ESU or the lifecycle of the installed LTSC edition.
    if ($BuildNumber -lt 22000 -and $resolvedChannel -ne 'Public') {
        Write-Warning 'Windows 10 is not enrolled in the current Windows 11 Insider channel model. Applying public Windows Update policies only.'
        Write-Log "Requested Insider channel '$RequestedChannel' was reduced to Public because build $BuildNumber is Windows 10."
        $resolvedChannel = 'Public'
        $branchReadinessLevel = $null
    }

    if ($resolvedChannel -eq 'Public') {
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'ManagePreviewBuilds' -Value 0
        Remove-ItemProperty -LiteralPath $WindowsUpdatePath -Name @('ManagePreviewBuildsPolicyValue', 'BranchReadinessLevel') -ErrorAction SilentlyContinue
        Remove-ItemProperty -LiteralPath $DataCollectionPath -Name 'AllowTelemetry' -ErrorAction SilentlyContinue
        Write-Log 'Configured the public release channel. Preview-build policies were disabled or removed.'
    }
    else {
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'ManagePreviewBuilds' -Value 2
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'ManagePreviewBuildsPolicyValue' -Value 2
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'BranchReadinessLevel' -Value $branchReadinessLevel
        Set-DwordPolicy -Path $DataCollectionPath -Name 'AllowTelemetry' -Value 3

        Write-Log "Enabled Windows Insider preview policy for $resolvedChannel (BranchReadinessLevel=$branchReadinessLevel)."
        Write-Log 'Enabled optional diagnostic data (AllowTelemetry=3), required for current Insider Preview eligibility.'
        Write-Warning 'Insider Preview eligibility also requires supported Windows edition, enrollment, account/program terms and Microsoft availability. Optional diagnostic data is enabled.'
    }

    $expectedPreviewValue = if ($resolvedChannel -eq 'Public') { 0 } else { 2 }
    $actualPreviewValue = Get-OptionalRegistryValue -Path $WindowsUpdatePath -Name 'ManagePreviewBuilds'
    if ($null -eq $actualPreviewValue) {
        throw 'Preview policy verification failed: ManagePreviewBuilds is missing.'
    }
    if ([int]$actualPreviewValue -ne $expectedPreviewValue) {
        throw "Preview policy verification failed: ManagePreviewBuilds expected $expectedPreviewValue, received $actualPreviewValue."
    }

    if ($resolvedChannel -eq 'Public') {
        foreach ($name in @('ManagePreviewBuildsPolicyValue', 'BranchReadinessLevel')) {
            $value = Get-OptionalRegistryValue -Path $WindowsUpdatePath -Name $name
            if ($null -ne $value) {
                throw "Public-channel verification failed: stale $name policy remains set to $value."
            }
        }
        $telemetry = Get-OptionalRegistryValue -Path $DataCollectionPath -Name 'AllowTelemetry'
        if ($null -ne $telemetry) {
            throw "Public-channel verification failed: helper-managed AllowTelemetry remains set to $telemetry."
        }
    }
    else {
        $actualPolicyValue = Get-OptionalRegistryValue -Path $WindowsUpdatePath -Name 'ManagePreviewBuildsPolicyValue'
        $actualBranch = Get-OptionalRegistryValue -Path $WindowsUpdatePath -Name 'BranchReadinessLevel'
        $actualTelemetry = Get-OptionalRegistryValue -Path $DataCollectionPath -Name 'AllowTelemetry'
        if ($null -eq $actualPolicyValue -or $null -eq $actualBranch -or $null -eq $actualTelemetry) {
            throw 'Insider preview verification failed: one or more required preview policy values are missing.'
        }

        if ([int]$actualPolicyValue -ne 2) {
            throw "Preview policy verification failed: ManagePreviewBuildsPolicyValue expected 2, received $actualPolicyValue."
        }
        if ([int]$actualBranch -ne $branchReadinessLevel) {
            throw "Preview policy verification failed: BranchReadinessLevel expected $branchReadinessLevel, received $actualBranch."
        }
        if ([int]$actualTelemetry -ne 3) {
            throw "Insider eligibility verification failed: AllowTelemetry expected 3, received $actualTelemetry."
        }
    }

    Write-Log "Verified Windows servicing channel: $resolvedChannel."
    return [pscustomobject]@{
        RequestedChannel = $RequestedChannel
        Channel = $resolvedChannel
        BranchReadinessLevel = $branchReadinessLevel
        IsPreview = ($resolvedChannel -ne 'Public')
    }
}

function Start-UpdateScan {
    foreach ($serviceName in @('wuauserv', 'bits')) {
        try {
            $service = Get-Service -Name $serviceName -ErrorAction Stop
            if ($serviceName -eq 'wuauserv' -and $service.Status -eq 'Running') {
                Restart-Service -Name $serviceName -Force -ErrorAction Stop
                Write-Log 'Restarted Windows Update service so it reloads the applied policy.'
            } elseif ($service.Status -ne 'Running') {
                Start-Service -Name $serviceName -ErrorAction Stop
                Write-Log "Started service $serviceName."
            }
        } catch {
            Write-Log "Service $serviceName was not started: $($_.Exception.Message)"
        }
    }

    try {
        $autoUpdate = New-Object -ComObject 'Microsoft.Update.AutoUpdate'
        $autoUpdate.DetectNow()
        Write-Log 'Requested a Windows Update detection scan through the Windows Update Agent.'
    } catch {
        Write-Log "Windows Update Agent DetectNow could not be called: $($_.Exception.Message)"
    }

    try {
        $uso = Join-Path $env:SystemRoot 'System32\UsoClient.exe'
        if (Test-Path -LiteralPath $uso) {
            Start-Process -FilePath $uso -ArgumentList 'StartScan' -WindowStyle Hidden -ErrorAction Stop
            Write-Log 'Sent a StartScan request to UsoClient.'
        }
    } catch {
        Write-Log "UsoClient scan request could not be started: $($_.Exception.Message)"
    }
}

function Restore-RegistrySnapshot {
    if (-not (Test-Path -LiteralPath $BackupRoot)) {
        throw "No backup directory exists: $BackupRoot"
    }

    $folders = @(Get-ChildItem -LiteralPath $BackupRoot -Directory | Sort-Object Name -Descending)
    if ($folders.Count -eq 0) {
        throw 'No saved registry snapshots were found.'
    }

    Write-Host ''
    Write-Host 'Available restore points (newest first):'
    for ($i = 0; $i -lt $folders.Count; $i++) {
        Write-Host ('  {0}. {1}' -f ($i + 1), $folders[$i].Name)
    }
    $selection = Read-Host 'Enter restore point number, or press ENTER for the newest'
    $index = 0
    if (-not [string]::IsNullOrWhiteSpace($selection)) {
        if (-not [int]::TryParse($selection, [ref]$index) -or $index -lt 1 -or $index -gt $folders.Count) {
            throw 'Invalid restore point selection.'
        }
        $index--
    }
    $folder = $folders[$index]
    $manifestPath = Join-Path $folder.FullName 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw "Backup manifest is missing: $manifestPath"
    }

    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $entries = @($manifest.Keys)
    if ($entries.Count -eq 0) {
        throw 'The selected backup has no registry key entries.'
    }

    foreach ($entry in $entries) {
        Write-Log "Restoring $($entry.Key)"
        $providerPath = $entry.Key -replace '^HKLM\\', 'HKLM:\'
        if (Test-Path -LiteralPath $providerPath) {
            $null = Invoke-Reg -Arguments @('delete', $entry.Key, '/f')
        }
        if ($entry.Existed) {
            $backupFile = Join-Path $folder.FullName $entry.File
            if (-not (Test-Path -LiteralPath $backupFile)) {
                throw "Backup file is missing: $backupFile"
            }
            $null = Invoke-Reg -Arguments @('import', $backupFile)
        }
    }

    if ($manifest.MicrosoftUpdateWasRegistered -eq $false) {
        try {
            $manager = New-Object -ComObject 'Microsoft.Update.ServiceManager'
            foreach ($service in @($manager.Services)) {
                if ([string]$service.ServiceID -eq '7971f918-a847-4430-9279-4a52d1efe18d') {
                    $null = $manager.RemoveService('7971f918-a847-4430-9279-4a52d1efe18d')
                    Write-Log 'Removed the Microsoft Update service because it was not registered before this tool ran.'
                    break
                }
            }
        } catch {
            Write-Log "Microsoft Update service rollback could not be completed: $($_.Exception.Message)"
        }
    }

    Start-UpdateScan
    Write-Log "Registry settings restored from $($folder.FullName)"
    Write-Host ''
    Write-Host '[SUCCESS] The saved registry state has been restored.'
}

try {
    New-Item -ItemType Directory -Path $Root -Force | Out-Null

    if ($Mode -eq 'Restore') {
        Restore-RegistrySnapshot
        exit 0
    }

    if ([string]::IsNullOrWhiteSpace($RegistryFile)) {
        throw 'RegistryFile must be specified when Mode=Apply.'
    }
    if (-not (Test-Path -LiteralPath $RegistryFile)) {
        throw "Registry file not found: $RegistryFile"
    }

    $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
    if ($os.ProductType -ne 1 -or $os.Version -notmatch '^10\.') {
        throw 'This policy package is intended for Windows 10 and Windows 11 client editions only.'
    }

    Write-Log 'Starting Windows Update enablement.'
    $managed = Test-ManagedUpdateSource
    if ($managed.Managed) {
        $reason = "Managed update configuration detected (DomainJoined={0}; AzureAdJoined={1}; UseWUServer={2}; WUServer={3})." -f $managed.DomainJoined, $managed.AzureAdJoined, $managed.UseWUServer, $managed.WUServer
        Write-Log $reason
        Write-Warning 'No registry changes were made. This PC appears to be managed by an organization or configured to use WSUS. Change update policies through the organization management system.'
        exit 3
    }

    $backupFolder = Save-RegistrySnapshot
    Write-Log "Importing policy file $RegistryFile"
    $null = Invoke-Reg -Arguments @('import', $RegistryFile)

    $wuPolicy = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
    $auPolicy = Join-Path $wuPolicy 'AU'

    # Keep every Windows Update class on the public Microsoft Windows Update
    # endpoint. The master switch belongs under AU; the four class selectors
    # belong under WindowsUpdate.
    Set-DwordPolicy -Path $wuPolicy -Name 'DoNotConnectToWindowsUpdateInternetLocations' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'DisableWindowsUpdateAccess' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'ExcludeWUDriversInQualityUpdate' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'AllowOptionalContent' -Value 1
    Set-DwordPolicy -Path $wuPolicy -Name 'AllowTemporaryEnterpriseFeatureControl' -Value 1
    Set-DwordPolicy -Path $wuPolicy -Name 'SetDisableUXWUAccess' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'SetDisablePauseUXAccess' -Value 0
    Set-DwordPolicy -Path $auPolicy -Name 'UseUpdateClassPolicySource' -Value 1

    foreach ($name in @(
        'SetPolicyDrivenUpdateSourceForQualityUpdates',
        'SetPolicyDrivenUpdateSourceForFeatureUpdates',
        'SetPolicyDrivenUpdateSourceForDriverUpdates',
        'SetPolicyDrivenUpdateSourceForOtherUpdates'
    )) {
        Set-DwordPolicy -Path $wuPolicy -Name $name -Value 0
    }
    Write-Log 'Configured Quality, Feature, Driver and Other update classes to use public Windows Update.'

    # Remove deferrals, pauses and target-version/product pins so eligible
    # public feature and quality updates are not deliberately held back.
    foreach ($name in @(
        'DeferFeatureUpdates',
        'DeferFeatureUpdatesPeriodInDays',
        'DeferQualityUpdates',
        'DeferQualityUpdatesPeriodInDays',
        'PauseFeatureUpdates',
        'PauseFeatureUpdatesStartTime',
        'PauseQualityUpdates',
        'PauseQualityUpdatesStartTime',
        'TargetReleaseVersion',
        'TargetReleaseVersionInfo',
        'ProductVersion',
        'BranchReadinessLevel',
        'ManagePreviewBuildsPolicyValue',
        'DeferUpgrade',
        'DeferUpgradePeriod',
        'DeferUpdatePeriod',
        'Pause'
    )) {
        Remove-ItemProperty -LiteralPath $wuPolicy -Name $name -ErrorAction SilentlyContinue
    }
    Write-Log 'Removed update deferrals, pauses, target-release pins and legacy Insider readiness values.'

    # Automatic daily download and scheduled installation. Automatic restarts
    # are held while a user is signed in to avoid interrupting active work.
    Set-DwordPolicy -Path $auPolicy -Name 'NoAutoUpdate' -Value 0
    Set-DwordPolicy -Path $auPolicy -Name 'AUOptions' -Value 4
    Set-DwordPolicy -Path $auPolicy -Name 'ScheduledInstallDay' -Value 0
    Set-DwordPolicy -Path $auPolicy -Name 'ScheduledInstallTime' -Value 3
    Set-DwordPolicy -Path $auPolicy -Name 'NoAutoRebootWithLoggedOnUsers' -Value 1
    Set-DwordPolicy -Path $auPolicy -Name 'AllowMUUpdateService' -Value 1

    $dataCollection = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'
    $insiderState = Set-InsiderServicingPolicy -WindowsUpdatePath $wuPolicy -DataCollectionPath $dataCollection -RequestedChannel $InsiderChannel -BuildNumber ([int]$os.BuildNumber)

    Verify-UpdatePolicyState -WindowsUpdatePath $wuPolicy -AuPath $auPolicy

    $null = Register-MicrosoftUpdate
    Start-UpdateScan

    Write-Log "Apply completed. Pre-change backup: $backupFolder"
    Write-Host ''
    Write-Host '[SUCCESS] Windows Update policies have been configured.'
    Write-Host 'Enabled: public Windows Update sources, applicable drivers, Microsoft Update, automatic updates and supported optional updates.'
    Write-Host ("Configured servicing channel: {0}." -f $insiderState.Channel)
    if ($insiderState.IsPreview) {
        Write-Host ("Preview policy: ManagePreviewBuilds=2; BranchReadinessLevel={0}." -f $insiderState.BranchReadinessLevel)
        Write-Host 'Canary and Dev are treated as the current Experimental channel; Beta and Release Preview are selectable separately.'
    }
    else {
        Write-Host 'Configured the public release channel; preview-build policies are disabled.'
    }
    Write-Host 'Public Windows Update remains the source for quality, feature, driver and other updates.'
    Write-Host 'Microsoft safeguard holds, account eligibility, channel availability and phased rollouts remain in effect.'
    Write-Host 'Automatic downloads are not forced over metered connections.'
    Write-Host 'A scan was requested. Available updates may take time to appear.'
    Write-Host "Backup: $backupFolder"
    exit 0
}
catch {
    Write-Log "ERROR: $($_.Exception.Message)"
    Write-Error $_
    exit 1
}
) {
        throw "Unsupported registry path for FLASH policy access: $Path"
    }
    $subKeyPath = $Matches[1]
    $view = if ([Environment]::Is64BitOperatingSystem) {
        [Microsoft.Win32.RegistryView]::Registry64
    } else {
        [Microsoft.Win32.RegistryView]::Default
    }

    $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        $view
    )
    try {
        $registryKey = $baseKey.OpenSubKey($subKeyPath, $false)
        if ($null -eq $registryKey) {
            return $null
        }
        try {
            if ($registryKey.GetValueNames() -notcontains $Name) {
                return $null
            }
            return $registryKey.GetValue(
                $Name,
                $null,
                [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
            )
        }
        finally {
            $registryKey.Dispose()
        }
    }
    finally {
        $baseKey.Dispose()
    }
}

function Set-DwordPolicy {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][int]$Value
    )

    if ($Path -notmatch '^HKLM:\\(.+)
function Verify-UpdatePolicyState {
    param(
        [Parameter(Mandatory)][string]$WindowsUpdatePath,
        [Parameter(Mandatory)][string]$AuPath
    )

    $expected = @(
        @{ Path = $WindowsUpdatePath; Name = 'DoNotConnectToWindowsUpdateInternetLocations'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'ExcludeWUDriversInQualityUpdate'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'AllowOptionalContent'; Value = 1 },
        @{ Path = $WindowsUpdatePath; Name = 'AllowTemporaryEnterpriseFeatureControl'; Value = 1 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForQualityUpdates'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForFeatureUpdates'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForDriverUpdates'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForOtherUpdates'; Value = 0 },
        @{ Path = $AuPath; Name = 'UseUpdateClassPolicySource'; Value = 1 },
        @{ Path = $AuPath; Name = 'NoAutoUpdate'; Value = 0 },
        @{ Path = $AuPath; Name = 'AUOptions'; Value = 4 },
        @{ Path = $AuPath; Name = 'AllowMUUpdateService'; Value = 1 }
    )

    foreach ($item in $expected) {
        $actual = Get-ItemPropertyValue -LiteralPath $item.Path -Name $item.Name -ErrorAction Stop
        if ([int]$actual -ne [int]$item.Value) {
            throw "Policy verification failed: $($item.Name) expected $($item.Value), received $actual."
        }
        Write-Log "Verified $($item.Name)=$actual"
    }
}

function Set-InsiderServicingPolicy {
    param(
        [Parameter(Mandatory)][string]$WindowsUpdatePath,
        [Parameter(Mandatory)][string]$DataCollectionPath,
        [Parameter(Mandatory)][ValidateSet('All', 'Canary', 'Dev', 'Experimental', 'Beta', 'ReleasePreview', 'Public')][string]$RequestedChannel,
        [Parameter(Mandatory)][int]$BuildNumber
    )

    # Microsoft consolidated the former Canary and Dev channels into
    # Experimental in 2026. "All" and the old names are compatibility aliases
    # for the current earliest preview channel; they do not subscribe a device
    # to multiple Insider channels at once.
    $resolvedChannel = $RequestedChannel
    $branchReadinessLevel = $null

    if ($RequestedChannel -in @('All', 'Canary', 'Dev', 'Experimental')) {
        $resolvedChannel = 'Experimental'
        $branchReadinessLevel = 2
    }
    elseif ($RequestedChannel -eq 'Beta') {
        $resolvedChannel = 'Beta'
        $branchReadinessLevel = 4
    }
    elseif ($RequestedChannel -eq 'ReleasePreview') {
        $resolvedChannel = 'ReleasePreview'
        $branchReadinessLevel = 8
    }
    else {
        $resolvedChannel = 'Public'
    }

    # The current Windows Insider servicing channels are Windows 11 channels.
    # Windows 10 remains on the public servicing path; its eligibility depends
    # on ESU or the lifecycle of the installed LTSC edition.
    if ($BuildNumber -lt 22000 -and $resolvedChannel -ne 'Public') {
        Write-Warning 'Windows 10 is not enrolled in the current Windows 11 Insider channel model. Applying public Windows Update policies only.'
        Write-Log "Requested Insider channel '$RequestedChannel' was reduced to Public because build $BuildNumber is Windows 10."
        $resolvedChannel = 'Public'
        $branchReadinessLevel = $null
    }

    if ($resolvedChannel -eq 'Public') {
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'ManagePreviewBuilds' -Value 0
        Remove-ItemProperty -LiteralPath $WindowsUpdatePath -Name @('ManagePreviewBuildsPolicyValue', 'BranchReadinessLevel') -ErrorAction SilentlyContinue
        Remove-ItemProperty -LiteralPath $DataCollectionPath -Name 'AllowTelemetry' -ErrorAction SilentlyContinue
        Write-Log 'Configured the public release channel. Preview-build policies were disabled or removed.'
    }
    else {
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'ManagePreviewBuilds' -Value 2
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'ManagePreviewBuildsPolicyValue' -Value 2
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'BranchReadinessLevel' -Value $branchReadinessLevel
        Set-DwordPolicy -Path $DataCollectionPath -Name 'AllowTelemetry' -Value 3

        Write-Log "Enabled Windows Insider preview policy for $resolvedChannel (BranchReadinessLevel=$branchReadinessLevel)."
        Write-Log 'Enabled optional diagnostic data (AllowTelemetry=3), required for current Insider Preview eligibility.'
        Write-Warning 'Insider Preview eligibility also requires supported Windows edition, enrollment, account/program terms and Microsoft availability. Optional diagnostic data is enabled.'
    }

    $expectedPreviewValue = if ($resolvedChannel -eq 'Public') { 0 } else { 2 }
    $actualPreviewValue = Get-ItemPropertyValue -LiteralPath $WindowsUpdatePath -Name 'ManagePreviewBuilds' -ErrorAction Stop
    if ([int]$actualPreviewValue -ne $expectedPreviewValue) {
        throw "Preview policy verification failed: ManagePreviewBuilds expected $expectedPreviewValue, received $actualPreviewValue."
    }

    if ($resolvedChannel -eq 'Public') {
        foreach ($name in @('ManagePreviewBuildsPolicyValue', 'BranchReadinessLevel')) {
            $value = Get-OptionalRegistryValue -Path $WindowsUpdatePath -Name $name
            if ($null -ne $value) {
                throw "Public-channel verification failed: stale $name policy remains set to $value."
            }
        }
        $telemetry = Get-OptionalRegistryValue -Path $DataCollectionPath -Name 'AllowTelemetry'
        if ($null -ne $telemetry) {
            throw "Public-channel verification failed: helper-managed AllowTelemetry remains set to $telemetry."
        }
    }
    else {
        $actualPolicyValue = Get-ItemPropertyValue -LiteralPath $WindowsUpdatePath -Name 'ManagePreviewBuildsPolicyValue' -ErrorAction Stop
        $actualBranch = Get-ItemPropertyValue -LiteralPath $WindowsUpdatePath -Name 'BranchReadinessLevel' -ErrorAction Stop
        $actualTelemetry = Get-ItemPropertyValue -LiteralPath $DataCollectionPath -Name 'AllowTelemetry' -ErrorAction Stop

        if ([int]$actualPolicyValue -ne 2) {
            throw "Preview policy verification failed: ManagePreviewBuildsPolicyValue expected 2, received $actualPolicyValue."
        }
        if ([int]$actualBranch -ne $branchReadinessLevel) {
            throw "Preview policy verification failed: BranchReadinessLevel expected $branchReadinessLevel, received $actualBranch."
        }
        if ([int]$actualTelemetry -ne 3) {
            throw "Insider eligibility verification failed: AllowTelemetry expected 3, received $actualTelemetry."
        }
    }

    Write-Log "Verified Windows servicing channel: $resolvedChannel."
    return [pscustomobject]@{
        RequestedChannel = $RequestedChannel
        Channel = $resolvedChannel
        BranchReadinessLevel = $branchReadinessLevel
        IsPreview = ($resolvedChannel -ne 'Public')
    }
}

function Start-UpdateScan {
    foreach ($serviceName in @('wuauserv', 'bits')) {
        try {
            $service = Get-Service -Name $serviceName -ErrorAction Stop
            if ($serviceName -eq 'wuauserv' -and $service.Status -eq 'Running') {
                Restart-Service -Name $serviceName -Force -ErrorAction Stop
                Write-Log 'Restarted Windows Update service so it reloads the applied policy.'
            } elseif ($service.Status -ne 'Running') {
                Start-Service -Name $serviceName -ErrorAction Stop
                Write-Log "Started service $serviceName."
            }
        } catch {
            Write-Log "Service $serviceName was not started: $($_.Exception.Message)"
        }
    }

    try {
        $autoUpdate = New-Object -ComObject 'Microsoft.Update.AutoUpdate'
        $autoUpdate.DetectNow()
        Write-Log 'Requested a Windows Update detection scan through the Windows Update Agent.'
    } catch {
        Write-Log "Windows Update Agent DetectNow could not be called: $($_.Exception.Message)"
    }

    try {
        $uso = Join-Path $env:SystemRoot 'System32\UsoClient.exe'
        if (Test-Path -LiteralPath $uso) {
            Start-Process -FilePath $uso -ArgumentList 'StartScan' -WindowStyle Hidden -ErrorAction Stop
            Write-Log 'Sent a StartScan request to UsoClient.'
        }
    } catch {
        Write-Log "UsoClient scan request could not be started: $($_.Exception.Message)"
    }
}

function Restore-RegistrySnapshot {
    if (-not (Test-Path -LiteralPath $BackupRoot)) {
        throw "No backup directory exists: $BackupRoot"
    }

    $folders = @(Get-ChildItem -LiteralPath $BackupRoot -Directory | Sort-Object Name -Descending)
    if ($folders.Count -eq 0) {
        throw 'No saved registry snapshots were found.'
    }

    Write-Host ''
    Write-Host 'Available restore points (newest first):'
    for ($i = 0; $i -lt $folders.Count; $i++) {
        Write-Host ('  {0}. {1}' -f ($i + 1), $folders[$i].Name)
    }
    $selection = Read-Host 'Enter restore point number, or press ENTER for the newest'
    $index = 0
    if (-not [string]::IsNullOrWhiteSpace($selection)) {
        if (-not [int]::TryParse($selection, [ref]$index) -or $index -lt 1 -or $index -gt $folders.Count) {
            throw 'Invalid restore point selection.'
        }
        $index--
    }
    $folder = $folders[$index]
    $manifestPath = Join-Path $folder.FullName 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw "Backup manifest is missing: $manifestPath"
    }

    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $entries = @($manifest.Keys)
    if ($entries.Count -eq 0) {
        throw 'The selected backup has no registry key entries.'
    }

    foreach ($entry in $entries) {
        Write-Log "Restoring $($entry.Key)"
        $providerPath = $entry.Key -replace '^HKLM\\', 'HKLM:\'
        if (Test-Path -LiteralPath $providerPath) {
            $null = Invoke-Reg -Arguments @('delete', $entry.Key, '/f')
        }
        if ($entry.Existed) {
            $backupFile = Join-Path $folder.FullName $entry.File
            if (-not (Test-Path -LiteralPath $backupFile)) {
                throw "Backup file is missing: $backupFile"
            }
            $null = Invoke-Reg -Arguments @('import', $backupFile)
        }
    }

    if ($manifest.MicrosoftUpdateWasRegistered -eq $false) {
        try {
            $manager = New-Object -ComObject 'Microsoft.Update.ServiceManager'
            foreach ($service in @($manager.Services)) {
                if ([string]$service.ServiceID -eq '7971f918-a847-4430-9279-4a52d1efe18d') {
                    $null = $manager.RemoveService('7971f918-a847-4430-9279-4a52d1efe18d')
                    Write-Log 'Removed the Microsoft Update service because it was not registered before this tool ran.'
                    break
                }
            }
        } catch {
            Write-Log "Microsoft Update service rollback could not be completed: $($_.Exception.Message)"
        }
    }

    Start-UpdateScan
    Write-Log "Registry settings restored from $($folder.FullName)"
    Write-Host ''
    Write-Host '[SUCCESS] The saved registry state has been restored.'
}

try {
    New-Item -ItemType Directory -Path $Root -Force | Out-Null

    if ($Mode -eq 'Restore') {
        Restore-RegistrySnapshot
        exit 0
    }

    if ([string]::IsNullOrWhiteSpace($RegistryFile)) {
        throw 'RegistryFile must be specified when Mode=Apply.'
    }
    if (-not (Test-Path -LiteralPath $RegistryFile)) {
        throw "Registry file not found: $RegistryFile"
    }

    $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
    if ($os.ProductType -ne 1 -or $os.Version -notmatch '^10\.') {
        throw 'This policy package is intended for Windows 10 and Windows 11 client editions only.'
    }

    Write-Log 'Starting Windows Update enablement.'
    $managed = Test-ManagedUpdateSource
    if ($managed.Managed) {
        $reason = "Managed update configuration detected (DomainJoined={0}; AzureAdJoined={1}; UseWUServer={2}; WUServer={3})." -f $managed.DomainJoined, $managed.AzureAdJoined, $managed.UseWUServer, $managed.WUServer
        Write-Log $reason
        Write-Warning 'No registry changes were made. This PC appears to be managed by an organization or configured to use WSUS. Change update policies through the organization management system.'
        exit 3
    }

    $backupFolder = Save-RegistrySnapshot
    Write-Log "Importing policy file $RegistryFile"
    $null = Invoke-Reg -Arguments @('import', $RegistryFile)

    $wuPolicy = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
    $auPolicy = Join-Path $wuPolicy 'AU'

    # Keep every Windows Update class on the public Microsoft Windows Update
    # endpoint. The master switch belongs under AU; the four class selectors
    # belong under WindowsUpdate.
    Set-DwordPolicy -Path $wuPolicy -Name 'DoNotConnectToWindowsUpdateInternetLocations' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'DisableWindowsUpdateAccess' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'ExcludeWUDriversInQualityUpdate' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'AllowOptionalContent' -Value 1
    Set-DwordPolicy -Path $wuPolicy -Name 'AllowTemporaryEnterpriseFeatureControl' -Value 1
    Set-DwordPolicy -Path $wuPolicy -Name 'SetDisableUXWUAccess' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'SetDisablePauseUXAccess' -Value 0
    Set-DwordPolicy -Path $auPolicy -Name 'UseUpdateClassPolicySource' -Value 1

    foreach ($name in @(
        'SetPolicyDrivenUpdateSourceForQualityUpdates',
        'SetPolicyDrivenUpdateSourceForFeatureUpdates',
        'SetPolicyDrivenUpdateSourceForDriverUpdates',
        'SetPolicyDrivenUpdateSourceForOtherUpdates'
    )) {
        Set-DwordPolicy -Path $wuPolicy -Name $name -Value 0
    }
    Write-Log 'Configured Quality, Feature, Driver and Other update classes to use public Windows Update.'

    # Remove deferrals, pauses and target-version/product pins so eligible
    # public feature and quality updates are not deliberately held back.
    foreach ($name in @(
        'DeferFeatureUpdates',
        'DeferFeatureUpdatesPeriodInDays',
        'DeferQualityUpdates',
        'DeferQualityUpdatesPeriodInDays',
        'PauseFeatureUpdates',
        'PauseFeatureUpdatesStartTime',
        'PauseQualityUpdates',
        'PauseQualityUpdatesStartTime',
        'TargetReleaseVersion',
        'TargetReleaseVersionInfo',
        'ProductVersion',
        'BranchReadinessLevel',
        'ManagePreviewBuildsPolicyValue',
        'DeferUpgrade',
        'DeferUpgradePeriod',
        'DeferUpdatePeriod',
        'Pause'
    )) {
        Remove-ItemProperty -LiteralPath $wuPolicy -Name $name -ErrorAction SilentlyContinue
    }
    Write-Log 'Removed update deferrals, pauses, target-release pins and legacy Insider readiness values.'

    # Automatic daily download and scheduled installation. Automatic restarts
    # are held while a user is signed in to avoid interrupting active work.
    Set-DwordPolicy -Path $auPolicy -Name 'NoAutoUpdate' -Value 0
    Set-DwordPolicy -Path $auPolicy -Name 'AUOptions' -Value 4
    Set-DwordPolicy -Path $auPolicy -Name 'ScheduledInstallDay' -Value 0
    Set-DwordPolicy -Path $auPolicy -Name 'ScheduledInstallTime' -Value 3
    Set-DwordPolicy -Path $auPolicy -Name 'NoAutoRebootWithLoggedOnUsers' -Value 1
    Set-DwordPolicy -Path $auPolicy -Name 'AllowMUUpdateService' -Value 1

    $dataCollection = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'
    $insiderState = Set-InsiderServicingPolicy -WindowsUpdatePath $wuPolicy -DataCollectionPath $dataCollection -RequestedChannel $InsiderChannel -BuildNumber ([int]$os.BuildNumber)

    Verify-UpdatePolicyState -WindowsUpdatePath $wuPolicy -AuPath $auPolicy

    $null = Register-MicrosoftUpdate
    Start-UpdateScan

    Write-Log "Apply completed. Pre-change backup: $backupFolder"
    Write-Host ''
    Write-Host '[SUCCESS] Windows Update policies have been configured.'
    Write-Host 'Enabled: public Windows Update sources, applicable drivers, Microsoft Update, automatic updates and supported optional updates.'
    Write-Host ("Configured servicing channel: {0}." -f $insiderState.Channel)
    if ($insiderState.IsPreview) {
        Write-Host ("Preview policy: ManagePreviewBuilds=2; BranchReadinessLevel={0}." -f $insiderState.BranchReadinessLevel)
        Write-Host 'Canary and Dev are treated as the current Experimental channel; Beta and Release Preview are selectable separately.'
    }
    else {
        Write-Host 'Configured the public release channel; preview-build policies are disabled.'
    }
    Write-Host 'Public Windows Update remains the source for quality, feature, driver and other updates.'
    Write-Host 'Microsoft safeguard holds, account eligibility, channel availability and phased rollouts remain in effect.'
    Write-Host 'Automatic downloads are not forced over metered connections.'
    Write-Host 'A scan was requested. Available updates may take time to appear.'
    Write-Host "Backup: $backupFolder"
    exit 0
}
catch {
    Write-Log "ERROR: $($_.Exception.Message)"
    Write-Error $_
    exit 1
}
) {
        throw "Unsupported registry path for FLASH policy write: $Path"
    }
    $subKeyPath = $Matches[1]
    $view = if ([Environment]::Is64BitOperatingSystem) {
        [Microsoft.Win32.RegistryView]::Registry64
    } else {
        [Microsoft.Win32.RegistryView]::Default
    }

    $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        $view
    )
    try {
        $registryKey = $baseKey.CreateSubKey($subKeyPath)
        if ($null -eq $registryKey) {
            throw "Could not create or open registry policy key: $Path"
        }
        try {
            $registryKey.SetValue(
                $Name,
                [int]$Value,
                [Microsoft.Win32.RegistryValueKind]::DWord
            )
            $registryKey.Flush()
            $actual = $registryKey.GetValue($Name, $null)
            if ($null -eq $actual -or [int]$actual -ne $Value) {
                throw "Registry write verification failed: $Name expected $Value, received '$actual'."
            }
        }
        finally {
            $registryKey.Dispose()
        }
    }
    finally {
        $baseKey.Dispose()
    }
}

function Verify-UpdatePolicyState {
    param(
        [Parameter(Mandatory)][string]$WindowsUpdatePath,
        [Parameter(Mandatory)][string]$AuPath
    )

    $expected = @(
        @{ Path = $WindowsUpdatePath; Name = 'DoNotConnectToWindowsUpdateInternetLocations'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'ExcludeWUDriversInQualityUpdate'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'AllowOptionalContent'; Value = 1 },
        @{ Path = $WindowsUpdatePath; Name = 'AllowTemporaryEnterpriseFeatureControl'; Value = 1 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForQualityUpdates'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForFeatureUpdates'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForDriverUpdates'; Value = 0 },
        @{ Path = $WindowsUpdatePath; Name = 'SetPolicyDrivenUpdateSourceForOtherUpdates'; Value = 0 },
        @{ Path = $AuPath; Name = 'UseUpdateClassPolicySource'; Value = 1 },
        @{ Path = $AuPath; Name = 'NoAutoUpdate'; Value = 0 },
        @{ Path = $AuPath; Name = 'AUOptions'; Value = 4 },
        @{ Path = $AuPath; Name = 'AllowMUUpdateService'; Value = 1 }
    )

    foreach ($item in $expected) {
        $actual = Get-ItemPropertyValue -LiteralPath $item.Path -Name $item.Name -ErrorAction Stop
        if ([int]$actual -ne [int]$item.Value) {
            throw "Policy verification failed: $($item.Name) expected $($item.Value), received $actual."
        }
        Write-Log "Verified $($item.Name)=$actual"
    }
}

function Set-InsiderServicingPolicy {
    param(
        [Parameter(Mandatory)][string]$WindowsUpdatePath,
        [Parameter(Mandatory)][string]$DataCollectionPath,
        [Parameter(Mandatory)][ValidateSet('All', 'Canary', 'Dev', 'Experimental', 'Beta', 'ReleasePreview', 'Public')][string]$RequestedChannel,
        [Parameter(Mandatory)][int]$BuildNumber
    )

    # Microsoft consolidated the former Canary and Dev channels into
    # Experimental in 2026. "All" and the old names are compatibility aliases
    # for the current earliest preview channel; they do not subscribe a device
    # to multiple Insider channels at once.
    $resolvedChannel = $RequestedChannel
    $branchReadinessLevel = $null

    if ($RequestedChannel -in @('All', 'Canary', 'Dev', 'Experimental')) {
        $resolvedChannel = 'Experimental'
        $branchReadinessLevel = 2
    }
    elseif ($RequestedChannel -eq 'Beta') {
        $resolvedChannel = 'Beta'
        $branchReadinessLevel = 4
    }
    elseif ($RequestedChannel -eq 'ReleasePreview') {
        $resolvedChannel = 'ReleasePreview'
        $branchReadinessLevel = 8
    }
    else {
        $resolvedChannel = 'Public'
    }

    # The current Windows Insider servicing channels are Windows 11 channels.
    # Windows 10 remains on the public servicing path; its eligibility depends
    # on ESU or the lifecycle of the installed LTSC edition.
    if ($BuildNumber -lt 22000 -and $resolvedChannel -ne 'Public') {
        Write-Warning 'Windows 10 is not enrolled in the current Windows 11 Insider channel model. Applying public Windows Update policies only.'
        Write-Log "Requested Insider channel '$RequestedChannel' was reduced to Public because build $BuildNumber is Windows 10."
        $resolvedChannel = 'Public'
        $branchReadinessLevel = $null
    }

    if ($resolvedChannel -eq 'Public') {
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'ManagePreviewBuilds' -Value 0
        Remove-ItemProperty -LiteralPath $WindowsUpdatePath -Name @('ManagePreviewBuildsPolicyValue', 'BranchReadinessLevel') -ErrorAction SilentlyContinue
        Remove-ItemProperty -LiteralPath $DataCollectionPath -Name 'AllowTelemetry' -ErrorAction SilentlyContinue
        Write-Log 'Configured the public release channel. Preview-build policies were disabled or removed.'
    }
    else {
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'ManagePreviewBuilds' -Value 2
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'ManagePreviewBuildsPolicyValue' -Value 2
        Set-DwordPolicy -Path $WindowsUpdatePath -Name 'BranchReadinessLevel' -Value $branchReadinessLevel
        Set-DwordPolicy -Path $DataCollectionPath -Name 'AllowTelemetry' -Value 3

        Write-Log "Enabled Windows Insider preview policy for $resolvedChannel (BranchReadinessLevel=$branchReadinessLevel)."
        Write-Log 'Enabled optional diagnostic data (AllowTelemetry=3), required for current Insider Preview eligibility.'
        Write-Warning 'Insider Preview eligibility also requires supported Windows edition, enrollment, account/program terms and Microsoft availability. Optional diagnostic data is enabled.'
    }

    $expectedPreviewValue = if ($resolvedChannel -eq 'Public') { 0 } else { 2 }
    $actualPreviewValue = Get-ItemPropertyValue -LiteralPath $WindowsUpdatePath -Name 'ManagePreviewBuilds' -ErrorAction Stop
    if ([int]$actualPreviewValue -ne $expectedPreviewValue) {
        throw "Preview policy verification failed: ManagePreviewBuilds expected $expectedPreviewValue, received $actualPreviewValue."
    }

    if ($resolvedChannel -eq 'Public') {
        foreach ($name in @('ManagePreviewBuildsPolicyValue', 'BranchReadinessLevel')) {
            $value = Get-OptionalRegistryValue -Path $WindowsUpdatePath -Name $name
            if ($null -ne $value) {
                throw "Public-channel verification failed: stale $name policy remains set to $value."
            }
        }
        $telemetry = Get-OptionalRegistryValue -Path $DataCollectionPath -Name 'AllowTelemetry'
        if ($null -ne $telemetry) {
            throw "Public-channel verification failed: helper-managed AllowTelemetry remains set to $telemetry."
        }
    }
    else {
        $actualPolicyValue = Get-ItemPropertyValue -LiteralPath $WindowsUpdatePath -Name 'ManagePreviewBuildsPolicyValue' -ErrorAction Stop
        $actualBranch = Get-ItemPropertyValue -LiteralPath $WindowsUpdatePath -Name 'BranchReadinessLevel' -ErrorAction Stop
        $actualTelemetry = Get-ItemPropertyValue -LiteralPath $DataCollectionPath -Name 'AllowTelemetry' -ErrorAction Stop

        if ([int]$actualPolicyValue -ne 2) {
            throw "Preview policy verification failed: ManagePreviewBuildsPolicyValue expected 2, received $actualPolicyValue."
        }
        if ([int]$actualBranch -ne $branchReadinessLevel) {
            throw "Preview policy verification failed: BranchReadinessLevel expected $branchReadinessLevel, received $actualBranch."
        }
        if ([int]$actualTelemetry -ne 3) {
            throw "Insider eligibility verification failed: AllowTelemetry expected 3, received $actualTelemetry."
        }
    }

    Write-Log "Verified Windows servicing channel: $resolvedChannel."
    return [pscustomobject]@{
        RequestedChannel = $RequestedChannel
        Channel = $resolvedChannel
        BranchReadinessLevel = $branchReadinessLevel
        IsPreview = ($resolvedChannel -ne 'Public')
    }
}

function Start-UpdateScan {
    foreach ($serviceName in @('wuauserv', 'bits')) {
        try {
            $service = Get-Service -Name $serviceName -ErrorAction Stop
            if ($serviceName -eq 'wuauserv' -and $service.Status -eq 'Running') {
                Restart-Service -Name $serviceName -Force -ErrorAction Stop
                Write-Log 'Restarted Windows Update service so it reloads the applied policy.'
            } elseif ($service.Status -ne 'Running') {
                Start-Service -Name $serviceName -ErrorAction Stop
                Write-Log "Started service $serviceName."
            }
        } catch {
            Write-Log "Service $serviceName was not started: $($_.Exception.Message)"
        }
    }

    try {
        $autoUpdate = New-Object -ComObject 'Microsoft.Update.AutoUpdate'
        $autoUpdate.DetectNow()
        Write-Log 'Requested a Windows Update detection scan through the Windows Update Agent.'
    } catch {
        Write-Log "Windows Update Agent DetectNow could not be called: $($_.Exception.Message)"
    }

    try {
        $uso = Join-Path $env:SystemRoot 'System32\UsoClient.exe'
        if (Test-Path -LiteralPath $uso) {
            Start-Process -FilePath $uso -ArgumentList 'StartScan' -WindowStyle Hidden -ErrorAction Stop
            Write-Log 'Sent a StartScan request to UsoClient.'
        }
    } catch {
        Write-Log "UsoClient scan request could not be started: $($_.Exception.Message)"
    }
}

function Restore-RegistrySnapshot {
    if (-not (Test-Path -LiteralPath $BackupRoot)) {
        throw "No backup directory exists: $BackupRoot"
    }

    $folders = @(Get-ChildItem -LiteralPath $BackupRoot -Directory | Sort-Object Name -Descending)
    if ($folders.Count -eq 0) {
        throw 'No saved registry snapshots were found.'
    }

    Write-Host ''
    Write-Host 'Available restore points (newest first):'
    for ($i = 0; $i -lt $folders.Count; $i++) {
        Write-Host ('  {0}. {1}' -f ($i + 1), $folders[$i].Name)
    }
    $selection = Read-Host 'Enter restore point number, or press ENTER for the newest'
    $index = 0
    if (-not [string]::IsNullOrWhiteSpace($selection)) {
        if (-not [int]::TryParse($selection, [ref]$index) -or $index -lt 1 -or $index -gt $folders.Count) {
            throw 'Invalid restore point selection.'
        }
        $index--
    }
    $folder = $folders[$index]
    $manifestPath = Join-Path $folder.FullName 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw "Backup manifest is missing: $manifestPath"
    }

    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $entries = @($manifest.Keys)
    if ($entries.Count -eq 0) {
        throw 'The selected backup has no registry key entries.'
    }

    foreach ($entry in $entries) {
        Write-Log "Restoring $($entry.Key)"
        $providerPath = $entry.Key -replace '^HKLM\\', 'HKLM:\'
        if (Test-Path -LiteralPath $providerPath) {
            $null = Invoke-Reg -Arguments @('delete', $entry.Key, '/f')
        }
        if ($entry.Existed) {
            $backupFile = Join-Path $folder.FullName $entry.File
            if (-not (Test-Path -LiteralPath $backupFile)) {
                throw "Backup file is missing: $backupFile"
            }
            $null = Invoke-Reg -Arguments @('import', $backupFile)
        }
    }

    if ($manifest.MicrosoftUpdateWasRegistered -eq $false) {
        try {
            $manager = New-Object -ComObject 'Microsoft.Update.ServiceManager'
            foreach ($service in @($manager.Services)) {
                if ([string]$service.ServiceID -eq '7971f918-a847-4430-9279-4a52d1efe18d') {
                    $null = $manager.RemoveService('7971f918-a847-4430-9279-4a52d1efe18d')
                    Write-Log 'Removed the Microsoft Update service because it was not registered before this tool ran.'
                    break
                }
            }
        } catch {
            Write-Log "Microsoft Update service rollback could not be completed: $($_.Exception.Message)"
        }
    }

    Start-UpdateScan
    Write-Log "Registry settings restored from $($folder.FullName)"
    Write-Host ''
    Write-Host '[SUCCESS] The saved registry state has been restored.'
}

try {
    New-Item -ItemType Directory -Path $Root -Force | Out-Null

    if ($Mode -eq 'Restore') {
        Restore-RegistrySnapshot
        exit 0
    }

    if ([string]::IsNullOrWhiteSpace($RegistryFile)) {
        throw 'RegistryFile must be specified when Mode=Apply.'
    }
    if (-not (Test-Path -LiteralPath $RegistryFile)) {
        throw "Registry file not found: $RegistryFile"
    }

    $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
    if ($os.ProductType -ne 1 -or $os.Version -notmatch '^10\.') {
        throw 'This policy package is intended for Windows 10 and Windows 11 client editions only.'
    }

    Write-Log 'Starting Windows Update enablement.'
    $managed = Test-ManagedUpdateSource
    if ($managed.Managed) {
        $reason = "Managed update configuration detected (DomainJoined={0}; AzureAdJoined={1}; UseWUServer={2}; WUServer={3})." -f $managed.DomainJoined, $managed.AzureAdJoined, $managed.UseWUServer, $managed.WUServer
        Write-Log $reason
        Write-Warning 'No registry changes were made. This PC appears to be managed by an organization or configured to use WSUS. Change update policies through the organization management system.'
        exit 3
    }

    $backupFolder = Save-RegistrySnapshot
    Write-Log "Importing policy file $RegistryFile"
    $null = Invoke-Reg -Arguments @('import', $RegistryFile)

    $wuPolicy = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
    $auPolicy = Join-Path $wuPolicy 'AU'

    # Keep every Windows Update class on the public Microsoft Windows Update
    # endpoint. The master switch belongs under AU; the four class selectors
    # belong under WindowsUpdate.
    Set-DwordPolicy -Path $wuPolicy -Name 'DoNotConnectToWindowsUpdateInternetLocations' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'DisableWindowsUpdateAccess' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'ExcludeWUDriversInQualityUpdate' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'AllowOptionalContent' -Value 1
    Set-DwordPolicy -Path $wuPolicy -Name 'AllowTemporaryEnterpriseFeatureControl' -Value 1
    Set-DwordPolicy -Path $wuPolicy -Name 'SetDisableUXWUAccess' -Value 0
    Set-DwordPolicy -Path $wuPolicy -Name 'SetDisablePauseUXAccess' -Value 0
    Set-DwordPolicy -Path $auPolicy -Name 'UseUpdateClassPolicySource' -Value 1

    foreach ($name in @(
        'SetPolicyDrivenUpdateSourceForQualityUpdates',
        'SetPolicyDrivenUpdateSourceForFeatureUpdates',
        'SetPolicyDrivenUpdateSourceForDriverUpdates',
        'SetPolicyDrivenUpdateSourceForOtherUpdates'
    )) {
        Set-DwordPolicy -Path $wuPolicy -Name $name -Value 0
    }
    Write-Log 'Configured Quality, Feature, Driver and Other update classes to use public Windows Update.'

    # Remove deferrals, pauses and target-version/product pins so eligible
    # public feature and quality updates are not deliberately held back.
    foreach ($name in @(
        'DeferFeatureUpdates',
        'DeferFeatureUpdatesPeriodInDays',
        'DeferQualityUpdates',
        'DeferQualityUpdatesPeriodInDays',
        'PauseFeatureUpdates',
        'PauseFeatureUpdatesStartTime',
        'PauseQualityUpdates',
        'PauseQualityUpdatesStartTime',
        'TargetReleaseVersion',
        'TargetReleaseVersionInfo',
        'ProductVersion',
        'BranchReadinessLevel',
        'ManagePreviewBuildsPolicyValue',
        'DeferUpgrade',
        'DeferUpgradePeriod',
        'DeferUpdatePeriod',
        'Pause'
    )) {
        Remove-ItemProperty -LiteralPath $wuPolicy -Name $name -ErrorAction SilentlyContinue
    }
    Write-Log 'Removed update deferrals, pauses, target-release pins and legacy Insider readiness values.'

    # Automatic daily download and scheduled installation. Automatic restarts
    # are held while a user is signed in to avoid interrupting active work.
    Set-DwordPolicy -Path $auPolicy -Name 'NoAutoUpdate' -Value 0
    Set-DwordPolicy -Path $auPolicy -Name 'AUOptions' -Value 4
    Set-DwordPolicy -Path $auPolicy -Name 'ScheduledInstallDay' -Value 0
    Set-DwordPolicy -Path $auPolicy -Name 'ScheduledInstallTime' -Value 3
    Set-DwordPolicy -Path $auPolicy -Name 'NoAutoRebootWithLoggedOnUsers' -Value 1
    Set-DwordPolicy -Path $auPolicy -Name 'AllowMUUpdateService' -Value 1

    $dataCollection = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'
    $insiderState = Set-InsiderServicingPolicy -WindowsUpdatePath $wuPolicy -DataCollectionPath $dataCollection -RequestedChannel $InsiderChannel -BuildNumber ([int]$os.BuildNumber)

    Verify-UpdatePolicyState -WindowsUpdatePath $wuPolicy -AuPath $auPolicy

    $null = Register-MicrosoftUpdate
    Start-UpdateScan

    Write-Log "Apply completed. Pre-change backup: $backupFolder"
    Write-Host ''
    Write-Host '[SUCCESS] Windows Update policies have been configured.'
    Write-Host 'Enabled: public Windows Update sources, applicable drivers, Microsoft Update, automatic updates and supported optional updates.'
    Write-Host ("Configured servicing channel: {0}." -f $insiderState.Channel)
    if ($insiderState.IsPreview) {
        Write-Host ("Preview policy: ManagePreviewBuilds=2; BranchReadinessLevel={0}." -f $insiderState.BranchReadinessLevel)
        Write-Host 'Canary and Dev are treated as the current Experimental channel; Beta and Release Preview are selectable separately.'
    }
    else {
        Write-Host 'Configured the public release channel; preview-build policies are disabled.'
    }
    Write-Host 'Public Windows Update remains the source for quality, feature, driver and other updates.'
    Write-Host 'Microsoft safeguard holds, account eligibility, channel availability and phased rollouts remain in effect.'
    Write-Host 'Automatic downloads are not forced over metered connections.'
    Write-Host 'A scan was requested. Available updates may take time to appear.'
    Write-Host "Backup: $backupFolder"
    exit 0
}
catch {
    Write-Log "ERROR: $($_.Exception.Message)"
    Write-Error $_
    exit 1
}
