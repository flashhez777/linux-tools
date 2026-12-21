[CmdletBinding()]
param(
    [switch]$Restore
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

if ([string]::IsNullOrWhiteSpace($env:ProgramData)) {
    throw 'ProgramData is not defined; refusing to change Windows components.'
}

$script:StateRoot = Join-Path $env:ProgramData 'Vain\WindowsSearch'
$script:StateFile = Join-Path $script:StateRoot 'state.json'
$script:BackupRoot = Join-Path $script:StateRoot 'IndexBackups'
$script:SearchDataDirectory = Join-Path $env:ProgramData 'Microsoft\Search\Data'
$script:SearchIndexDirectory = Join-Path $script:SearchDataDirectory 'Applications\Windows'
$script:Warnings = 0

$script:OptionalFeatureNames = @(
    'SearchEngine-Client-Package',
    'WindowsMediaPlayer'
)
$script:CapabilityNames = @(
    'Microsoft.Windows.Notepad~~~~0.0.1.0',
    'Microsoft.Windows.Notepad.System~~~~0.0.1.0',
    'Media.WindowsMediaPlayer~~~~0.0.12.0'
)
$script:AppxNames = @(
    'Microsoft.ZuneMusic',
    'Microsoft.WindowsMediaPlayer',
    'Microsoft.WindowsNotepad'
)

function Write-SearchStatus {
    param(
        [Parameter(Mandatory = $true)][string]$Message,
        [ValidateSet('INFO','WARN','OK')][string]$Level = 'INFO'
    )
    $prefix = switch ($Level) {
        'OK'   { '[VAIN COMPONENTS] [OK]' }
        'WARN' { '[VAIN COMPONENTS] [WARNING]' }
        default { '[VAIN COMPONENTS] [INFO]' }
    }
    Write-Host ("{0} {1}" -f $prefix,$Message)
    if ($Level -eq 'WARN') { $script:Warnings++ }
}

function Assert-NotReparsePoint {
    param([Parameter(Mandatory = $true)][string]$LiteralPath)

    if (-not (Test-Path -LiteralPath $LiteralPath)) { return }
    $item = Get-Item -LiteralPath $LiteralPath -Force -ErrorAction Stop
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw ("Refusing to use a reparse-point path: {0}" -f $LiteralPath)
    }
}

function Assert-NoReparsePointTree {
    param([Parameter(Mandatory = $true)][string]$LiteralPath)

    Assert-NotReparsePoint -LiteralPath $LiteralPath
    if (Test-Path -LiteralPath $LiteralPath -PathType Container) {
        foreach ($item in @(Get-ChildItem -LiteralPath $LiteralPath -Force -Recurse -ErrorAction Stop)) {
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw ("Refusing to move a tree containing a reparse point: {0}" -f $item.FullName)
            }
        }
    }
}

function Initialize-StateRoot {
    foreach ($directory in @($script:StateRoot,$script:BackupRoot)) {
        if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
            New-Item -Path $directory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        }
        Assert-NotReparsePoint -LiteralPath $directory
    }

    $admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
    $system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
    $acl = Get-Acl -LiteralPath $script:StateRoot -ErrorAction Stop
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($entry in @($acl.Access)) {
        [void]$acl.RemoveAccessRuleSpecific($entry)
    }
    $acl.SetOwner($admin)
    $inherit = [Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit
    foreach ($sid in @($admin,$system)) {
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            $sid,[Security.AccessControl.FileSystemRights]::FullControl,$inherit,
            [Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow
        )
        [void]$acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $script:StateRoot -AclObject $acl -ErrorAction Stop
    $check = Get-Acl -LiteralPath $script:StateRoot -ErrorAction Stop
    if ($check.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $admin.Value) {
        throw 'The Windows-component rollback directory has an unexpected owner.'
    }
    foreach ($entry in @($check.Access)) {
        $sid = $entry.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        if ($sid -notin @($admin.Value,$system.Value) -or
            $entry.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow) {
            throw ("Unexpected ACL entry in the rollback directory: {0}" -f $entry.IdentityReference)
        }
    }
}

function Write-StateAtomically {
    param([Parameter(Mandatory = $true)][object]$State)

    $temporary = $script:StateFile + '.' + [Guid]::NewGuid().ToString('N') + '.tmp'
    try {
        $json = $State | ConvertTo-Json -Depth 12
        [IO.File]::WriteAllText($temporary,$json,(New-Object System.Text.UTF8Encoding($false)))
        Move-Item -LiteralPath $temporary -Destination $script:StateFile -Force -ErrorAction Stop
    }
    finally {
        if (Test-Path -LiteralPath $temporary) {
            Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue
        }
    }
}

function Get-OptionalFeatureSnapshot {
    param([Parameter(Mandatory = $true)][string]$Name)

    try {
        $feature = Get-WindowsOptionalFeature -Online -FeatureName $Name -ErrorAction Stop
        if ($null -eq $feature) {
            return [ordered]@{ Name=$Name; Present=$false; State=$null; WasEnabled=$false; RemovePayload=$false; RestartRequired=$false }
        }
        return [ordered]@{
            Name = $Name
            Present = $true
            State = [string]$feature.State
            WasEnabled = ([string]$feature.State -eq 'Enabled')
            RemovePayload = $false
            RestartRequired = $false
        }
    }
    catch {
        $message = [string]$_.Exception.Message
        if ($message -match '(?i)0x800f080c|unknown feature|feature name.*(unknown|not.*found)|does not exist') {
            Write-SearchStatus ("Optional feature '{0}' is not present on this Windows image." -f $Name)
            return [ordered]@{ Name=$Name; Present=$false; State=$null; WasEnabled=$false; RemovePayload=$false; RestartRequired=$false }
        }
        throw
    }
}

function Get-CapabilitySnapshot {
    param([Parameter(Mandatory = $true)][string]$Name)

    try {
        $capability = Get-WindowsCapability -Online -Name $Name -ErrorAction Stop
        if ($null -eq $capability) {
            return [ordered]@{ Name=$Name; Present=$false; State=$null; WasInstalled=$false; RestartRequired=$false }
        }
        return [ordered]@{
            Name = $Name
            Present = $true
            State = [string]$capability.State
            WasInstalled = ([string]$capability.State -eq 'Installed')
            RestartRequired = $false
        }
    }
    catch {
        $message = [string]$_.Exception.Message
        if ($message -match '(?i)0x800f080c|unknown capability|capability.*(unknown|not.*found)|does not exist') {
            Write-SearchStatus ("Feature-on-Demand capability '{0}' is not present on this Windows image." -f $Name)
            return [ordered]@{ Name=$Name; Present=$false; State=$null; WasInstalled=$false; RestartRequired=$false }
        }
        throw
    }
}

function Get-SearchServiceSnapshot {
    $subPath = 'SYSTEM\CurrentControlSet\Services\WSearch'
    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        [Microsoft.Win32.RegistryView]::Registry64
    )
    try {
        $key = $base.OpenSubKey($subPath,$false)
        if ($null -eq $key) {
            return [ordered]@{ Exists=$false; Start=$null; DelayedAutoStartExists=$false; DelayedAutoStart=$null; WasRunning=$false }
        }
        try {
            $names = @($key.GetValueNames())
            $service = Get-Service -Name 'WSearch' -ErrorAction SilentlyContinue
            return [ordered]@{
                Exists = $true
                Start = [int]$key.GetValue('Start',3)
                DelayedAutoStartExists = ($names -contains 'DelayedAutoStart')
                DelayedAutoStart = if ($names -contains 'DelayedAutoStart') { [int]$key.GetValue('DelayedAutoStart',0) } else { $null }
                WasRunning = ($null -ne $service -and $service.Status -eq [System.ServiceProcess.ServiceControllerStatus]::Running)
            }
        }
        finally { $key.Close() }
    }
    finally { $base.Close() }
}

function Set-SearchServiceSnapshot {
    param([Parameter(Mandatory = $true)][object]$Snapshot)

    if (-not $Snapshot.Exists) { return }
    $subPath = 'SYSTEM\CurrentControlSet\Services\WSearch'
    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        [Microsoft.Win32.RegistryView]::Registry64
    )
    try {
        $key = $base.CreateSubKey($subPath,$true)
        if ($null -eq $key) { throw 'Could not open the Windows Search service registry key for restoration.' }
        try {
            $key.SetValue('Start',[int]$Snapshot.Start,[Microsoft.Win32.RegistryValueKind]::DWord)
            if ($Snapshot.DelayedAutoStartExists) {
                $key.SetValue('DelayedAutoStart',[int]$Snapshot.DelayedAutoStart,[Microsoft.Win32.RegistryValueKind]::DWord)
            }
            else {
                $key.DeleteValue('DelayedAutoStart',$false)
            }
            $key.Flush()
        }
        finally { $key.Close() }
    }
    finally { $base.Close() }
}

function Get-AppxSnapshots {
    $result = New-Object 'System.Collections.Generic.List[object]'
    $processes = @(Get-Process -Name @('Notepad','Music.UI','MediaPlayer') -ErrorAction SilentlyContinue)
    if ($processes.Count -gt 0) {
        $names = @($processes | ForEach-Object { $_.ProcessName } | Select-Object -Unique)
        throw ("Close the target media player/Notepad app before applying VAIN component removal. Running process(es): {0}" -f ($names -join ', '))
    }

    foreach ($name in $script:AppxNames) {
        $packages = @(Get-AppxPackage -Name $name -ErrorAction SilentlyContinue |
            Where-Object { -not $_.IsResourcePackage })
        foreach ($package in $packages) {
            if ([string]::IsNullOrWhiteSpace([string]$package.PackageFamilyName) -or
                [string]::IsNullOrWhiteSpace([string]$package.PackageFullName)) {
                Write-SearchStatus ("Skipping '{0}' because Windows did not return a complete package identity." -f $name) 'WARN'
                continue
            }
            $installLocation = [string]$package.InstallLocation
            $manifestPath = if ($installLocation) { Join-Path $installLocation 'AppxManifest.xml' } else { '' }
            $appDataPath = Join-Path (Join-Path $env:LOCALAPPDATA 'Packages') ([string]$package.PackageFamilyName)
            $result.Add([ordered]@{
                Name = [string]$package.Name
                PackageFullName = [string]$package.PackageFullName
                PackageFamilyName = [string]$package.PackageFamilyName
                InstallLocation = $installLocation
                ManifestPath = $manifestPath
                AppDataPath = $appDataPath
                AppDataExisted = (Test-Path -LiteralPath $appDataPath -PathType Container)
                AppDataBackupPath = ''
                WasInstalledForCurrentUser = $true
            })
        }
    }
    return @($result)
}

function Restore-AppxSnapshots {
    param([Parameter(Mandatory = $true)][object[]]$Packages)

    $pending = $false
    foreach ($package in $Packages) {
        $installed = @(Get-AppxPackage -Name ([string]$package.Name) -ErrorAction SilentlyContinue)
        if ($installed.Count -eq 0) {
            $manifestPath = [string]$package.ManifestPath
            if ($manifestPath -and (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
                Add-AppxPackage -Register -DisableDevelopmentMode -Path $manifestPath -ErrorAction Stop
            }
            else {
                $command = Get-Command Add-AppxPackage -ErrorAction Stop
                if (-not $command.Parameters.ContainsKey('RegisterByFamilyName')) {
                    throw ("The original app package '{0}' is no longer staged and this Windows build cannot re-register it by family name." -f $package.Name)
                }
                Add-AppxPackage -RegisterByFamilyName -MainPackage ([string]$package.PackageFamilyName) -ErrorAction Stop
            }
        }

        $verified = @(Get-AppxPackage -Name ([string]$package.Name) -ErrorAction SilentlyContinue)
        if ($verified.Count -eq 0) {
            throw ("Windows did not restore the app package '{0}' for the current user." -f $package.Name)
        }

        if ($package.AppDataExisted -and $package.AppDataBackupPath -and
            (Test-Path -LiteralPath ([string]$package.AppDataBackupPath) -PathType Container)) {
            $target = [string]$package.AppDataPath
            if (Test-Path -LiteralPath $target -PathType Container) {
                Assert-NoReparsePointTree -LiteralPath $target
                $quarantine = Join-Path $script:BackupRoot ('post-restore-appdata-' + [Guid]::NewGuid().ToString('N'))
                Move-Item -LiteralPath $target -Destination $quarantine -ErrorAction Stop
                Write-SearchStatus ("Preserved newly generated app data in {0}" -f $quarantine)
            }
            $targetParent = Split-Path -Path $target -Parent
            if (-not (Test-Path -LiteralPath $targetParent -PathType Container)) {
                New-Item -Path $targetParent -ItemType Directory -Force -ErrorAction Stop | Out-Null
            }
            Move-Item -LiteralPath ([string]$package.AppDataBackupPath) -Destination $target -ErrorAction Stop
        }
    }
    return $pending
}

function Restore-ComponentState {
    param([Parameter(Mandatory = $true)][object]$State)

    $pendingRestart = $false
    $failures = New-Object 'System.Collections.Generic.List[string]'

    foreach ($feature in $State.OptionalFeatures) {
        if (-not $feature.Present -or -not $feature.WasEnabled) { continue }
        try {
            $current = Get-WindowsOptionalFeature -Online -FeatureName ([string]$feature.Name) -ErrorAction Stop
            if ([string]$current.State -notin @('Enabled','EnablePending')) {
                $result = Enable-WindowsOptionalFeature -Online -FeatureName ([string]$feature.Name) -All -NoRestart -ErrorAction Stop
                if ($result.RestartNeeded) { $pendingRestart = $true }
                $current = Get-WindowsOptionalFeature -Online -FeatureName ([string]$feature.Name) -ErrorAction Stop
            }
            if ([string]$current.State -notin @('Enabled','EnablePending')) {
                throw ("Feature state after restore: {0}" -f $current.State)
            }
            if ([string]$current.State -eq 'EnablePending') { $pendingRestart = $true }
        }
        catch {
            $failures.Add(("Optional feature {0}: {1}" -f $feature.Name,$_.Exception.Message))
        }
    }

    foreach ($capability in $State.Capabilities) {
        if (-not $capability.Present -or -not $capability.WasInstalled) { continue }
        try {
            $current = Get-WindowsCapability -Online -Name ([string]$capability.Name) -ErrorAction Stop
            if ([string]$current.State -ne 'Installed') {
                $result = Add-WindowsCapability -Online -Name ([string]$capability.Name) -ErrorAction Stop
                if ($result.RestartNeeded) { $pendingRestart = $true }
                $current = Get-WindowsCapability -Online -Name ([string]$capability.Name) -ErrorAction Stop
            }
            if ([string]$current.State -notin @('Installed','InstallPending')) {
                throw ("Capability state after restore: {0}" -f $current.State)
            }
            if ([string]$current.State -eq 'InstallPending') { $pendingRestart = $true }
        }
        catch {
            $failures.Add(("Capability {0}: {1}" -f $capability.Name,$_.Exception.Message))
        }
    }

    try {
        Restore-AppxSnapshots -Packages @($State.AppxPackages)
    }
    catch {
        $failures.Add(("UWP application registration/data: {0}" -f $_.Exception.Message))
    }

    if ($State.SearchService.Exists) {
        try {
            $serviceKeyPath = 'HKLM:\SYSTEM\CurrentControlSet\Services\WSearch'
            if (-not (Test-Path -LiteralPath $serviceKeyPath)) {
                if ($pendingRestart) {
                    Write-SearchStatus 'Windows Search service registration will return after the pending feature restoration and restart.' 'WARN'
                }
                else {
                    throw 'The original Windows Search service registration is still missing after feature restoration.'
                }
            }
            else {
                Set-SearchServiceSnapshot -Snapshot $State.SearchService
                if ($State.SearchService.WasRunning) {
                    if (-not $pendingRestart) {
                        Start-Service -Name 'WSearch' -ErrorAction Stop
                        $service = Get-Service -Name 'WSearch' -ErrorAction Stop
                        if ($service.Status -ne [System.ServiceProcess.ServiceControllerStatus]::Running) {
                            throw 'Windows Search did not return to its original Running state.'
                        }
                    }
                    else {
                        Write-SearchStatus 'Windows Search will return to its previous running state after restart.' 'WARN'
                    }
                }
            }
        }
        catch {
            $failures.Add(("Windows Search service: {0}" -f $_.Exception.Message))
        }
    }

    if ($State.SearchDataExisted) {
        try {
            $backup = [string]$State.SearchDataBackupPath
            $target = [string]$State.SearchDataDirectory
            if (Test-Path -LiteralPath $backup -PathType Container) {
                Assert-NoReparsePointTree -LiteralPath $backup
                if (Test-Path -LiteralPath $target -PathType Container) {
                    Assert-NoReparsePointTree -LiteralPath $target
                    $quarantine = Join-Path $script:BackupRoot ('post-disable-search-data-' + [Guid]::NewGuid().ToString('N'))
                    Move-Item -LiteralPath $target -Destination $quarantine -ErrorAction Stop
                    Write-SearchStatus ("Preserved regenerated Search data in {0}" -f $quarantine)
                }
                $parent = Split-Path -Path $target -Parent
                if (-not (Test-Path -LiteralPath $parent -PathType Container)) {
                    New-Item -Path $parent -ItemType Directory -Force -ErrorAction Stop | Out-Null
                }
                Move-Item -LiteralPath $backup -Destination $target -ErrorAction Stop
            }
        }
        catch {
            $failures.Add(("Windows Search index/database: {0}" -f $_.Exception.Message))
        }
    }

    if ($failures.Count -gt 0) {
        throw ("Restore had {0} failure(s); the original state file and remaining backups were preserved. {1}" -f $failures.Count,($failures -join ' | '))
    }

    if ($pendingRestart) {
        Write-SearchStatus 'A Windows feature or capability is pending servicing. Restart Windows, then run Restore again to verify completion.' 'WARN'
        return $true
    }

    $archive = Join-Path $script:StateRoot ('state.restored-{0}.json' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Move-Item -LiteralPath $script:StateFile -Destination $archive -Force -ErrorAction Stop
    Write-SearchStatus ("Search, media-player, Notepad, app-data and service snapshots were restored. Audit snapshot: {0}" -f $archive) 'OK'
    return $false
}

function Invoke-Apply {
    if (Test-Path -LiteralPath $script:StateFile -PathType Leaf) {
        throw 'A previous Windows component restore snapshot already exists. Run Restore before applying again; the original snapshot will not be overwritten.'
    }

    $backupFolder = Join-Path $script:BackupRoot ([Guid]::NewGuid().ToString('N'))
    New-Item -Path $backupFolder -ItemType Directory -Force -ErrorAction Stop | Out-Null
    Assert-NotReparsePoint -LiteralPath $backupFolder

    $state = [ordered]@{
        Version = 1
        CreatedUtc = [DateTime]::UtcNow.ToString('o')
        SearchService = Get-SearchServiceSnapshot
        OptionalFeatures = @($script:OptionalFeatureNames | ForEach-Object { Get-OptionalFeatureSnapshot -Name $_ })
        Capabilities = @($script:CapabilityNames | ForEach-Object { Get-CapabilitySnapshot -Name $_ })
        AppxPackages = @(Get-AppxSnapshots)
        SearchDataDirectory = $script:SearchDataDirectory
        SearchDataExisted = (Test-Path -LiteralPath $script:SearchDataDirectory -PathType Container)
        SearchDataBackupPath = Join-Path $backupFolder 'Search-Data'
        SearchDataMoved = $false
        RestartRequired = $false
    }

    if ($state.SearchDataExisted) {
        Assert-NoReparsePointTree -LiteralPath $script:SearchDataDirectory
    }

    foreach ($package in $state.AppxPackages) {
        $family = [string]$package.PackageFamilyName
        if ($family -match '[\\/:*?"<>|]' -or [IO.Path]::GetFileName($family) -ne $family) {
            throw ("Unsafe Windows app package family name: {0}" -f $family)
        }
        $package.AppDataBackupPath = Join-Path $backupFolder ('AppData-' + $family)
        if ($package.AppDataExisted) {
            Assert-NoReparsePointTree -LiteralPath ([string]$package.AppDataPath)
        }
    }

    Write-StateAtomically -State $state
    try {
        $searchService = Get-Service -Name 'WSearch' -ErrorAction SilentlyContinue
        if ($null -ne $searchService) {
            if ($searchService.Status -ne [System.ServiceProcess.ServiceControllerStatus]::Stopped) {
                Stop-Service -Name 'WSearch' -ErrorAction Stop
                $searchService = Get-Service -Name 'WSearch' -ErrorAction Stop
                $searchService.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Stopped,[TimeSpan]::FromSeconds(30))
            }
            Set-Service -Name 'WSearch' -StartupType Disabled -ErrorAction Stop
            $verifyService = Get-Service -Name 'WSearch' -ErrorAction Stop
            if ($verifyService.Status -ne [System.ServiceProcess.ServiceControllerStatus]::Stopped) {
                throw 'Windows Search service remained running after Stop-Service.'
            }
        }
        else {
            Write-SearchStatus 'WSearch is not installed on this image; no Search service registration was changed.'
        }

        foreach ($processName in @('SearchIndexer','SearchProtocolHost','SearchFilterHost')) {
            foreach ($process in @(Get-Process -Name $processName -ErrorAction SilentlyContinue)) {
                Stop-Process -Id $process.Id -Force -ErrorAction Stop
            }
        }

        foreach ($feature in $state.OptionalFeatures) {
            if (-not $feature.Present -or -not $feature.WasEnabled) { continue }
            Write-SearchStatus ("Disabling optional feature {0} and requesting payload removal..." -f $feature.Name)
            try {
                $result = Disable-WindowsOptionalFeature -Online -FeatureName ([string]$feature.Name) -Remove -NoRestart -ErrorAction Stop
                $feature.RemovePayload = $true
            }
            catch {
                $removeError = $_.Exception.Message
                $result = Disable-WindowsOptionalFeature -Online -FeatureName ([string]$feature.Name) -NoRestart -ErrorAction Stop
                $feature.RemovePayload = $false
                Write-SearchStatus ("Feature {0} was disabled, but DISM retained its payload because -Remove was unavailable: {1}" -f $feature.Name,$removeError) 'WARN'
            }
            if ($result.RestartNeeded) { $feature.RestartRequired = $true; $state.RestartRequired = $true }
            $current = Get-WindowsOptionalFeature -Online -FeatureName ([string]$feature.Name) -ErrorAction Stop
            if ([string]$current.State -notin @('Disabled','DisabledWithPayloadRemoved','DisablePending')) {
                throw ("Optional feature {0} did not reach a disabled state: {1}" -f $feature.Name,$current.State)
            }
            if ([string]$current.State -eq 'DisablePending') { $state.RestartRequired = $true }
        }

        foreach ($capability in $state.Capabilities) {
            if (-not $capability.Present -or -not $capability.WasInstalled) { continue }
            Write-SearchStatus ("Removing Feature-on-Demand capability {0}..." -f $capability.Name)
            $result = Remove-WindowsCapability -Online -Name ([string]$capability.Name) -ErrorAction Stop
            if ($result.RestartNeeded) { $capability.RestartRequired = $true; $state.RestartRequired = $true }
            $current = Get-WindowsCapability -Online -Name ([string]$capability.Name) -ErrorAction Stop
            if ([string]$current.State -notin @('NotPresent','Removed','RemovePending')) {
                throw ("Capability {0} did not reach a removed state: {1}" -f $capability.Name,$current.State)
            }
            if ([string]$current.State -eq 'RemovePending') { $state.RestartRequired = $true }
        }

        foreach ($package in $state.AppxPackages) {
            if ($package.AppDataExisted) {
                Move-Item -LiteralPath ([string]$package.AppDataPath) -Destination ([string]$package.AppDataBackupPath) -ErrorAction Stop
                Write-SearchStatus ("Preserved {0} app data for reversible removal." -f $package.Name)
            }
            Remove-AppxPackage -Package ([string]$package.PackageFullName) -ErrorAction Stop
            $remaining = @(Get-AppxPackage -Name ([string]$package.Name) -ErrorAction SilentlyContinue |
                Where-Object { $_.PackageFullName -eq [string]$package.PackageFullName })
            if ($remaining.Count -gt 0) {
                throw ("The current-user package '{0}' is still registered after Remove-AppxPackage." -f $package.PackageFullName)
            }
            Write-SearchStatus ("Removed current-user UWP app registration: {0}" -f $package.Name)
        }

        if ($state.SearchDataExisted) {
            Move-Item -LiteralPath $script:SearchDataDirectory -Destination ([string]$state.SearchDataBackupPath) -ErrorAction Stop
            $state.SearchDataMoved = $true
            Write-StateAtomically -State $state
            Write-SearchStatus ("Archived the full Windows Search data/index directory: {0}" -f $state.SearchDataBackupPath)
        }

        $serviceAfter = Get-Service -Name 'WSearch' -ErrorAction SilentlyContinue
        if ($null -ne $serviceAfter -and $serviceAfter.Status -ne [System.ServiceProcess.ServiceControllerStatus]::Stopped) {
            throw 'Windows Search service is still running after the disable operation.'
        }

        Write-SearchStatus 'Targeted Windows Search, Windows Media Player and Notepad components are removed or disabled for the current Windows image/user.' 'OK'
        Write-SearchStatus 'Personal libraries and user files are never deleted. Music/Videos/Documents/Pictures, WindowsApps, WinSxS, shared shell DLLs and protected system binaries remain untouched.'
        Write-SearchStatus 'UWP provisioning is intentionally retained for newly created user profiles; current-user app registrations are removed and their app data is archived.'
        if ($state.RestartRequired) {
            Write-SearchStatus 'A Windows restart is required to complete one or more DISM capability/feature changes. All rollback snapshots are retained.' 'WARN'
            Write-StateAtomically -State $state
            return 2
        }
        Write-StateAtomically -State $state
        return 0
    }
    catch {
        $applyError = $_.Exception.Message
        Write-SearchStatus ("Apply failed: {0}" -f $applyError) 'WARN'
        try {
            $rollbackPending = Restore-ComponentState -State $state
            if ($rollbackPending) {
                Write-SearchStatus 'Automatic rollback is pending a Windows restart; the original snapshot and backups were retained.' 'WARN'
                return 2
            }
        }
        catch {
            Write-SearchStatus ("Automatic rollback failed; retain the state and backups under {0}: {1}" -f $script:StateRoot,$_.Exception.Message) 'WARN'
            throw $applyError
        }
        if (Test-Path -LiteralPath $script:StateFile -PathType Leaf) {
            Remove-Item -LiteralPath $script:StateFile -Force -ErrorAction SilentlyContinue
        }
        throw $applyError
    }
}

try {
    Initialize-StateRoot
    if ($Restore) {
        if (-not (Test-Path -LiteralPath $script:StateFile -PathType Leaf)) {
            Write-SearchStatus 'No Windows Search/media-player/Notepad snapshot exists; nothing needs restoring.'
            exit 0
        }
        $saved = Get-Content -LiteralPath $script:StateFile -Raw -ErrorAction Stop | ConvertFrom-Json
        if ([int]$saved.Version -ne 1) {
            throw 'Unsupported Windows component snapshot version; the state file and backups were preserved.'
        }
        $pending = Restore-ComponentState -State $saved
        if ($pending) { exit 2 }
        exit 0
    }

    $resultCode = Invoke-Apply
    exit $resultCode
}
catch {
    Write-SearchStatus $_.Exception.Message 'WARN'
    exit 1
}
