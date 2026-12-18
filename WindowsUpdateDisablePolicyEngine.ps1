#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [ValidateSet('Disable', 'Restore')]
    [string]$Mode = 'Disable',

    [ValidatePattern('^\d{8}_\d{6}_\d{3}$')]
    [string]$BackupId
)

$ErrorActionPreference = 'Stop'
$script:Root = Join-Path $env:ProgramData 'FLASH\WindowsUpdateDisable'
$script:BackupRoot = Join-Path $script:Root 'Backups'
$script:LogFile = Join-Path $script:Root 'WindowsUpdateDisable.log'
$script:TranscriptFile = Join-Path $script:Root 'WindowsUpdateDisable.transcript.log'
$script:RegExe = Join-Path $env:SystemRoot 'System32\reg.exe'
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $script:RegExe = Join-Path $env:SystemRoot 'Sysnative\reg.exe'
}
$script:MicrosoftUpdateServiceId = '7971f918-a847-4430-9279-4a52d1efe18d'
$script:RegistryKeys = @(
    'HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate',
    'HKLM\SOFTWARE\Policies\Microsoft\WindowsStore',
    'HKLM\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization',
    'HKLM\SOFTWARE\Policies\Microsoft\Windows\Device Metadata',
    'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching'
)

function Write-Log {
    param([Parameter(Mandatory)][string]$Message)

    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff'), $Message
    Write-Host $line
    try {
        New-Item -ItemType Directory -Path $script:Root -Force | Out-Null
        Add-Content -LiteralPath $script:LogFile -Value $line -Encoding UTF8
    }
    catch {
        Write-Warning "Could not append to the log: $($_.Exception.Message)"
    }
}

function Invoke-Reg {
    param(
        [Parameter(Mandatory)][string[]]$Arguments,
        [switch]$AllowFailure
    )

    $output = & $script:RegExe @Arguments 2>&1
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0 -and -not $AllowFailure) {
        throw "reg.exe $($Arguments -join ' ') failed with exit code $exitCode. $($output -join ' ')"
    }
    return $exitCode
}

function Convert-RegistryKeyToProviderPath {
    param([Parameter(Mandatory)][string]$Key)

    if ($Key -notmatch '^HKLM\\') {
        throw "Unsupported registry hive in backup manifest: $Key"
    }
    return ($Key -replace '^HKLM\\', 'HKLM:\')
}

function Get-RegistryValue {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        return $null
    }
    try {
        $item = Get-ItemProperty -LiteralPath $Path -Name $Name -ErrorAction Stop
        return $item.$Name
    }
    catch {
        return $null
    }
}

function Test-ManagedUpdateConfiguration {
    $domainJoined = $false
    try {
        $computer = Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop
        $domainJoined = [bool]$computer.PartOfDomain
    }
    catch {
        Write-Log "Could not determine domain membership: $($_.Exception.Message)"
    }

    $azureAdJoined = $false
    try {
        $dsregPath = Join-Path $env:SystemRoot 'System32\dsregcmd.exe'
        if (Test-Path -LiteralPath $dsregPath) {
            $dsregOutput = & $dsregPath /status 2>$null
            $azureAdJoined = [bool]($dsregOutput | Select-String -Pattern '^\s*AzureAdJoined\s*:\s*YES\s*$')
        }
    }
    catch {
        Write-Log "Could not determine Entra ID join state: $($_.Exception.Message)"
    }

    $wuPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
    $auPath = Join-Path $wuPath 'AU'
    $useWuServer = Get-RegistryValue -Path $auPath -Name 'UseWUServer'
    $wuServer = Get-RegistryValue -Path $wuPath -Name 'WUServer'
    $wuStatusServer = Get-RegistryValue -Path $wuPath -Name 'WUStatusServer'
    $hasWsusConfiguration = ($useWuServer -eq 1) -or
        (-not [string]::IsNullOrWhiteSpace([string]$wuServer)) -or
        (-not [string]::IsNullOrWhiteSpace([string]$wuStatusServer))

    # Never overwrite a domain-, Entra-, or WSUS-managed update configuration.
    $managed = $domainJoined -or $azureAdJoined -or $hasWsusConfiguration

    return [pscustomobject]@{
        Managed = [bool]$managed
        DomainJoined = [bool]$domainJoined
        AzureAdJoined = [bool]$azureAdJoined
        UseWUServer = $useWuServer
        WUServer = [string]$wuServer
        WUStatusServer = [string]$wuStatusServer
        HasWsusConfiguration = [bool]$hasWsusConfiguration
    }
}

function Get-MicrosoftUpdateRegistration {
    try {
        $manager = New-Object -ComObject 'Microsoft.Update.ServiceManager'
        foreach ($service in $manager.Services) {
            if ([string]$service.ServiceID -eq $script:MicrosoftUpdateServiceId) {
                return $true
            }
        }
        return $false
    }
    catch {
        Write-Log "Could not query Microsoft Update service registration: $($_.Exception.Message)"
        return $null
    }
}

function Set-MicrosoftUpdateRegistration {
    param([Parameter(Mandatory)][bool]$Registered)

    try {
        $manager = New-Object -ComObject 'Microsoft.Update.ServiceManager'
        $isRegistered = $false
        foreach ($service in $manager.Services) {
            if ([string]$service.ServiceID -eq $script:MicrosoftUpdateServiceId) {
                $isRegistered = $true
                break
            }
        }

        if ($Registered -and -not $isRegistered) {
            $null = $manager.AddService2($script:MicrosoftUpdateServiceId, 7, '')
            Write-Log 'Restored the Microsoft Update service registration.'
        }
        elseif (-not $Registered -and $isRegistered) {
            $null = $manager.RemoveService($script:MicrosoftUpdateServiceId)
            Write-Log 'Removed the Microsoft Update service registration.'
        }
        else {
            Write-Log ('Microsoft Update service registration already matches requested state: {0}.' -f $Registered)
        }
        return $true
    }
    catch {
        Write-Log "Microsoft Update service registration change failed: $($_.Exception.Message)"
        return $false
    }
}

function Save-RegistrySnapshot {
    New-Item -ItemType Directory -Path $script:BackupRoot -Force | Out-Null
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
    $folder = Join-Path $script:BackupRoot $stamp
    New-Item -ItemType Directory -Path $folder -ErrorAction Stop | Out-Null

    try {
        $entries = foreach ($key in $script:RegistryKeys) {
            $providerPath = Convert-RegistryKeyToProviderPath -Key $key
            $exists = Test-Path -LiteralPath $providerPath
            $file = (($key -replace '[:\\]', '_') + '.reg')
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
            SchemaVersion = 1
            Created = (Get-Date).ToString('o')
            ComputerName = $env:COMPUTERNAME
            Tool = 'FLASH Windows Update Disable Policy Engine'
            MicrosoftUpdateWasRegistered = (Get-MicrosoftUpdateRegistration)
            Keys = @($entries)
        }
        $manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $folder 'manifest.json') -Encoding UTF8
        Write-Log "Registry snapshot saved to $folder"
        return $folder
    }
    catch {
        Remove-Item -LiteralPath $folder -Recurse -Force -ErrorAction SilentlyContinue
        throw
    }
}

function Set-PolicyDword {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][int]$Value
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        New-Item -Path $Path -Force | Out-Null
    }
    New-ItemProperty -LiteralPath $Path -Name $Name -Value $Value -PropertyType DWord -Force | Out-Null
    Write-Log "Set DWORD $Path\$Name = $Value"
}

function Remove-PolicyValue {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name
    )

    if (Test-Path -LiteralPath $Path) {
        Remove-ItemProperty -LiteralPath $Path -Name $Name -ErrorAction SilentlyContinue
    }
}

function Assert-PolicyDword {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][int]$Expected
    )

    $actual = Get-RegistryValue -Path $Path -Name $Name
    if ($null -eq $actual -or [int]$actual -ne $Expected) {
        throw "Policy verification failed for $Path\$Name. Expected $Expected; found '$actual'."
    }
}

function Apply-DisablePolicies {
    $wuPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
    $auPath = Join-Path $wuPath 'AU'
    $storePath = 'HKLM:\SOFTWARE\Policies\Microsoft\WindowsStore'
    $doPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization'
    $driverPath = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching'
    $metadataPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Device Metadata'

    # Core machine policies: stop automatic updating, public WU endpoint access,
    # and user-initiated scan/download/install UX. These are policy values, not
    # service, ACL, scheduled-task, or Windows Update Medic modifications.
    Set-PolicyDword -Path $auPath -Name 'NoAutoUpdate' -Value 1
    Set-PolicyDword -Path $auPath -Name 'AUOptions' -Value 1
    Set-PolicyDword -Path $auPath -Name 'AllowMUUpdateService' -Value 0

    Set-PolicyDword -Path $wuPath -Name 'DisableWindowsUpdateAccess' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'DoNotConnectToWindowsUpdateInternetLocations' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'SetDisableUXWUAccess' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'SetDisablePauseUXAccess' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'ExcludeWUDriversInQualityUpdate' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'SetAllowOptionalContent' -Value 0
    Set-PolicyDword -Path $wuPath -Name 'ManagePreviewBuildsPolicyValue' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'AllowTemporaryEnterpriseFeatureControl' -Value 0
    Set-PolicyDword -Path $wuPath -Name 'AllowAutoWindowsUpdateDownloadOverMeteredNetwork' -Value 0

    # Remove settings left by the repository's Windows Update enabler. Those
    # select scan sources or preview-channel readiness; they are not disable
    # policies and can conflict with this profile.
    foreach ($name in @(
        'BranchReadinessLevel',
        'AllowOptionalContent',
        'SetPolicyDrivenUpdateSourceForQualityUpdates',
        'SetPolicyDrivenUpdateSourceForFeatureUpdates',
        'SetPolicyDrivenUpdateSourceForDriverUpdates',
        'SetPolicyDrivenUpdateSourceForOtherUpdates'
    )) {
        Remove-PolicyValue -Path $wuPath -Name $name
    }
    Remove-PolicyValue -Path $auPath -Name 'UseUpdateClassPolicySource'
    Write-Log 'Removed stale enablement and update-source selector values.'

    # Store updates are a separate policy surface from Windows Update.
    Set-PolicyDword -Path $storePath -Name 'AutoDownload' -Value 2

    # DownloadMode=0 means HTTP-only/no peer-to-peer. It does NOT turn off
    # Delivery Optimization or prevent downloads from the original source.
    Set-PolicyDword -Path $doPath -Name 'DODownloadMode' -Value 0

    # Additional Windows driver-search preferences; distinct from OS servicing.
    Set-PolicyDword -Path $driverPath -Name 'SearchOrderConfig' -Value 0
    Set-PolicyDword -Path $driverPath -Name 'DontSearchWindowsUpdate' -Value 1
    Set-PolicyDword -Path $metadataPath -Name 'PreventDeviceMetadataFromNetwork' -Value 1

    # Verify the policy values most critical to this profile before committing state.
    Assert-PolicyDword -Path $auPath -Name 'NoAutoUpdate' -Expected 1
    Assert-PolicyDword -Path $auPath -Name 'AUOptions' -Expected 1
    Assert-PolicyDword -Path $wuPath -Name 'DisableWindowsUpdateAccess' -Expected 1
    Assert-PolicyDword -Path $wuPath -Name 'DoNotConnectToWindowsUpdateInternetLocations' -Expected 1
    Assert-PolicyDword -Path $wuPath -Name 'SetDisableUXWUAccess' -Expected 1
    Assert-PolicyDword -Path $storePath -Name 'AutoDownload' -Expected 2
    Assert-PolicyDword -Path $doPath -Name 'DODownloadMode' -Expected 0
    Assert-PolicyDword -Path $metadataPath -Name 'PreventDeviceMetadataFromNetwork' -Expected 1
    Write-Log 'Policy read-back verification completed successfully.'

    # Microsoft documents that AllowMUUpdateService=0 alone does not remove a
    # previously registered Microsoft Update service. Remove it explicitly;
    # the original registration state is captured in the snapshot for rollback.
    $registrationState = Get-MicrosoftUpdateRegistration
    if ($registrationState -eq $true) {
        if (-not (Set-MicrosoftUpdateRegistration -Registered $false)) {
            throw 'Microsoft Update service registration could not be removed; rolling back the policy profile.'
        }
    }
    elseif ($null -eq $registrationState) {
        Write-Log 'Microsoft Update registration state could not be determined; policy value is still set to not allowed.'
    }
}

function Restore-RegistrySnapshot {
    param([string]$RequestedBackupId)

    if (-not (Test-Path -LiteralPath $script:BackupRoot)) {
        throw "No backup directory exists: $script:BackupRoot"
    }

    $folders = @(Get-ChildItem -LiteralPath $script:BackupRoot -Directory | Sort-Object Name -Descending)
    if ($folders.Count -eq 0) {
        throw 'No saved registry snapshots were found.'
    }

    if (-not [string]::IsNullOrWhiteSpace($RequestedBackupId)) {
        $folder = $folders | Where-Object { $_.Name -eq $RequestedBackupId } | Select-Object -First 1
        if ($null -eq $folder) {
            throw "Backup '$RequestedBackupId' was not found."
        }
    }
    else {
        $folder = $folders[0]
        if ($folders.Count -gt 1) {
            Write-Host ''
            Write-Host 'Available restore points (newest first):'
            for ($i = 0; $i -lt $folders.Count; $i++) {
                Write-Host ('  {0}. {1}' -f ($i + 1), $folders[$i].Name)
            }
            $selection = Read-Host 'Enter a restore point number, or press ENTER for the newest'
            if (-not [string]::IsNullOrWhiteSpace($selection)) {
                $number = 0
                if (-not [int]::TryParse($selection, [ref]$number) -or $number -lt 1 -or $number -gt $folders.Count) {
                    throw 'Invalid restore point selection.'
                }
                $folder = $folders[$number - 1]
            }
        }
    }

    $manifestPath = Join-Path $folder.FullName 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw "Backup manifest is missing: $manifestPath"
    }

    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $entries = @($manifest.Keys)
    if ($manifest.SchemaVersion -ne 1 -or $entries.Count -ne $script:RegistryKeys.Count) {
        throw 'The selected backup manifest has an unsupported schema or incomplete key list.'
    }
    if ([string]$manifest.ComputerName -ne [string]$env:COMPUTERNAME) {
        throw 'The selected registry backup was created on a different computer.'
    }

    $manifestKeys = @($entries | ForEach-Object { [string]$_.Key })
    $uniqueManifestKeys = @($manifestKeys | Sort-Object -Unique)
    if ($uniqueManifestKeys.Count -ne $script:RegistryKeys.Count) {
        throw 'Backup manifest contains duplicate registry key entries.'
    }
    foreach ($expectedKey in $script:RegistryKeys) {
        if ($manifestKeys -notcontains $expectedKey) {
            throw "Backup manifest is missing required registry key: $expectedKey"
        }
    }

    # Validate every manifest entry and export before changing any registry key.
    foreach ($entry in $entries) {
        $entryKey = [string]$entry.Key
        if ($entryKey -notin $script:RegistryKeys) {
            throw "Backup manifest contains an unexpected registry key: $entryKey"
        }
        $expectedFile = (($entryKey -replace '[:\\]', '_') + '.reg')
        if ([string]$entry.File -ne $expectedFile) {
            throw "Backup manifest contains an invalid export filename for $entryKey."
        }
        if ([bool]$entry.Existed) {
            $backupFile = Join-Path $folder.FullName $expectedFile
            if (-not (Test-Path -LiteralPath $backupFile)) {
                throw "Registry export is missing: $backupFile"
            }
        }
    }

    foreach ($entry in $entries) {
        $providerPath = Convert-RegistryKeyToProviderPath -Key ([string]$entry.Key)
        Write-Log "Restoring $($entry.Key)"
        if (Test-Path -LiteralPath $providerPath) {
            Remove-Item -LiteralPath $providerPath -Recurse -Force
        }
        if ([bool]$entry.Existed) {
            $backupFile = Join-Path $folder.FullName ([string]$entry.File)
            $null = Invoke-Reg -Arguments @('import', $backupFile)
        }
    }

    if ($manifest.MicrosoftUpdateWasRegistered -is [bool]) {
        if (-not (Set-MicrosoftUpdateRegistration -Registered ([bool]$manifest.MicrosoftUpdateWasRegistered))) {
            throw 'Registry settings were restored, but the prior Microsoft Update registration state could not be restored.'
        }
    }
    else {
        Write-Log 'Microsoft Update registration state was unknown in this backup; leaving it unchanged.'
    }

    Write-Log "Registry state restored from $($folder.FullName)"
    Write-Host ''
    Write-Host '[SUCCESS] The saved registry state has been restored.'
    Write-Host 'Open Settings > Windows Update and run Check for updates when you are ready.'
}

$exitCode = 0
New-Item -ItemType Directory -Path $script:Root -Force | Out-Null
try {
    try {
        Start-Transcript -Path $script:TranscriptFile -Append -Force | Out-Null
    }
    catch {
        Write-Warning "Transcript logging could not be started: $($_.Exception.Message)"
    }

    Write-Log "Starting Windows Update policy engine. Mode=$Mode"
    if ($Mode -eq 'Restore') {
        Restore-RegistrySnapshot -RequestedBackupId $BackupId
    }
    else {
        $managed = Test-ManagedUpdateConfiguration
        if ($managed.Managed) {
            $reason = 'DomainJoined={0}; AzureAdJoined={1}; HasWUServerConfiguration={2}; UseWUServer={3}' -f `
                $managed.DomainJoined, $managed.AzureAdJoined, $managed.HasWsusConfiguration, $managed.UseWUServer
            Write-Log "Managed update configuration detected: $reason"
            Write-Warning 'No registry changes were made. Use the organization''s Group Policy, Intune, or WSUS administration channel.'
            $exitCode = 3
        }
        else {
            $backupFolder = Save-RegistrySnapshot
            try {
                Apply-DisablePolicies
                Write-Log "Disable profile applied. Pre-change backup: $backupFolder"
                Write-Host ''
                Write-Host '[SUCCESS] The Windows Update disable policy profile was applied and verified.'
                Write-Host "Backup: $backupFolder"
                Write-Host "Log: $script:LogFile"
                Write-Host 'No Windows Update services or scheduled tasks were disabled.'
                Write-Host 'A restart may be needed before every Settings UI change is reflected.'
            }
            catch {
                Write-Log "Apply failed; restoring the pre-change snapshot: $($_.Exception.Message)"
                try {
                    Restore-RegistrySnapshot -RequestedBackupId (Split-Path -Leaf $backupFolder)
                }
                catch {
                    Write-Log "CRITICAL: automatic rollback also failed: $($_.Exception.Message)"
                }
                throw
            }
        }
    }
}
catch {
    $exitCode = 1
    Write-Log "ERROR: $($_.Exception.Message)"
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
}
finally {
    try { Stop-Transcript | Out-Null } catch {}
}

exit $exitCode
