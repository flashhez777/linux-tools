[CmdletBinding()]
param(
    [switch]$Restore
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

if ([string]::IsNullOrWhiteSpace($env:ProgramData)) {
    throw 'ProgramData is not defined; refusing to change Windows services.'
}

$script:StateRoot = Join-Path $env:ProgramData 'Vain\Services'
$script:StateFile = Join-Path $script:StateRoot 'state.json'
$script:Warnings = 0

# This allow-list is derived from the pinned Vain-Playbook 05-services.yml.
# Targets already owned by Disable-VainConnectivity.ps1 or the Windows
# component helper are intentionally omitted to prevent conflicting snapshots.
$script:DisabledServices = @(
    'SysMain',                                  # SysMain / Superfetch
    'MapsBroker',                               # Downloaded Maps Manager
    'fhsvc',                                    # File History
    'semgrsvc',                                 # Payments and NFC/SE Manager
    'wisvc',                                    # Windows Insider Service
    'diagnosticshub.standardcollector.service', # Diagnostics Hub collector
    'dusmsvc',                                  # Data Usage
    'Wecsvc'                                    # Windows Event Collector
)
$script:DisabledServicePatterns = @(
    '^OneSyncSvc(?:_[A-Za-z0-9]+)?$'             # Sync Host and per-user instances
)
$script:ManualServices = @(
    'ShellHWDetection',                          # AutoPlay / hardware notification
    'CloudBackupRestoreSvc',                     # Cloud backup / restore
    'WdiSystemHost',                             # Diagnostic System Host
    'WdiServiceHost',                            # Diagnostic Service Host
    'troubleshootingsvc',                        # Recommended troubleshooting
    'diagsvc',                                   # Diagnostic Execution
    'pla',                                       # Performance Logs and Alerts
    'WerSvc',                                    # Windows Error Reporting
    'svsvc',                                     # Spot Verifier
    'wercplsupport',                             # Error Reporting Control Panel
    'dps',                                       # Diagnostic Policy
    'pcasvc'                                     # Program Compatibility Assistant
)

# A second guard against accidental policy expansion. Services in this list
# are never modified by this helper, even if a future policy edit lists them.
# Driver-, security-, networking-, audio-, power-, update- and virtualization-
# critical targets are deliberately kept out of the service optimization set.
$script:NeverChangeServices = @(
    'BDESVC','CldFlt','UCPD','CloudIdSvc','WPCMonSvc','Themes','DSSvc',
    'intelpmt','kdnic','ndu',
    'WlanSvc','WwanSvc','bthserv','Dhcp','Dnscache','NlaSvc','MpsSvc',
    'WinDefend','wuauserv','BITS','CryptSvc','RpcSs','DcomLaunch',
    'PlugPlay','EventLog','Winmgmt','Audiosrv','AudioEndpointBuilder',
    'diagtrack',
    'acpipagr','AcpiPmi','PRM','acpitime','bam','dam',
    'vmbus','vmbushid','HvHost','vmicvmsession','vmicvss'
)

function Write-ServiceStatus {
    param(
        [Parameter(Mandatory = $true)][string]$Message,
        [ValidateSet('INFO','WARN','OK')][string]$Level = 'INFO'
    )
    $prefix = switch ($Level) {
        'OK'   { '[VAIN SERVICES] [OK]' }
        'WARN' { '[VAIN SERVICES] [WARNING]' }
        default { '[VAIN SERVICES] [INFO]' }
    }
    Write-Host ("{0} {1}" -f $prefix,$Message)
    if ($Level -eq 'WARN') { $script:Warnings++ }
}

function Assert-NotReparsePoint {
    param([Parameter(Mandatory = $true)][string]$LiteralPath)

    if (-not (Test-Path -LiteralPath $LiteralPath)) { return }
    $item = Get-Item -LiteralPath $LiteralPath -Force -ErrorAction Stop
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw ("Refusing to use a reparse-point service-state path: {0}" -f $LiteralPath)
    }
}

function Initialize-StateRoot {
    if (-not (Test-Path -LiteralPath $script:StateRoot -PathType Container)) {
        New-Item -Path $script:StateRoot -ItemType Directory -Force -ErrorAction Stop | Out-Null
    }
    Assert-NotReparsePoint -LiteralPath $script:StateRoot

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
        throw 'The VAIN service rollback directory has an unexpected owner.'
    }
    foreach ($entry in @($check.Access)) {
        $sid = $entry.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        if ($sid -notin @($admin.Value,$system.Value) -or
            $entry.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow) {
            throw ("Unexpected ACL entry in the VAIN service rollback directory: {0}" -f $entry.IdentityReference)
        }
    }
}

function Get-MachineGuid {
    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        [Microsoft.Win32.RegistryView]::Registry64
    )
    try {
        $key = $base.OpenSubKey('SOFTWARE\Microsoft\Cryptography',$false)
        if ($null -eq $key) { throw 'Could not read the Windows MachineGuid for service-state binding.' }
        try {
            $value = [string]$key.GetValue('MachineGuid','')
            if ([string]::IsNullOrWhiteSpace($value)) {
                throw 'The Windows MachineGuid is empty; refusing to create an unbound service snapshot.'
            }
            return $value
        }
        finally { $key.Close() }
    }
    finally { $base.Close() }
}

function Write-StateAtomically {
    param([Parameter(Mandatory = $true)][object]$State)

    $temporary = $script:StateFile + '.' + [Guid]::NewGuid().ToString('N') + '.tmp'
    try {
        $json = $State | ConvertTo-Json -Depth 8
        [IO.File]::WriteAllText($temporary,$json,(New-Object System.Text.UTF8Encoding($false)))
        Move-Item -LiteralPath $temporary -Destination $script:StateFile -Force -ErrorAction Stop
        Assert-NotReparsePoint -LiteralPath $script:StateFile
    }
    finally {
        if (Test-Path -LiteralPath $temporary) {
            Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue
        }
    }
}

function Get-ServiceRegistrySnapshot {
    param(
        [Parameter(Mandatory = $true)][object]$Service
    )

    $name = [string]$Service.Name
    if ($name -notmatch '^[A-Za-z0-9_.-]+$') {
        throw ("Unexpected service name format; refusing registry access: {0}" -f $name)
    }

    $subPath = 'SYSTEM\CurrentControlSet\Services\' + $name
    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        [Microsoft.Win32.RegistryView]::Registry64
    )
    try {
        $key = $base.OpenSubKey($subPath,$false)
        if ($null -eq $key) {
            throw ("The service registry key is missing for {0}." -f $name)
        }
        try {
            $valueNames = @($key.GetValueNames())
            $start = [int]$key.GetValue('Start',3)
            if ($start -notin @(2,3,4)) {
                throw ("Service {0} uses a Boot/System or unknown start value ({1}); it is excluded." -f $name,$start)
            }
            return [ordered]@{
                Name = $name
                DisplayName = [string]$Service.DisplayName
                Start = $start
                DelayedAutoStartExists = ($valueNames -contains 'DelayedAutoStart')
                DelayedAutoStart = if ($valueNames -contains 'DelayedAutoStart') { [int]$key.GetValue('DelayedAutoStart',0) } else { $null }
                WasRunning = ([string]$Service.State -eq 'Running')
                OriginalState = [string]$Service.State
                OriginalStartMode = [string]$Service.StartMode
            }
        }
        finally { $key.Close() }
    }
    finally { $base.Close() }
}

function Set-ServiceSnapshot {
    param(
        [Parameter(Mandatory = $true)][object]$Snapshot
    )

    $name = [string]$Snapshot.Name
    if ($name -notmatch '^[A-Za-z0-9_.-]+$') {
        throw ("Unexpected service name in rollback snapshot: {0}" -f $name)
    }

    $startupType = switch ([int]$Snapshot.Start) {
        2 { 'Automatic' }
        3 { 'Manual' }
        4 { 'Disabled' }
        default { throw ("Unsupported original service start value for {0}: {1}" -f $name,$Snapshot.Start) }
    }
    Set-Service -Name $name -StartupType $startupType -ErrorAction Stop

    $subPath = 'SYSTEM\CurrentControlSet\Services\' + $name
    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
        [Microsoft.Win32.RegistryHive]::LocalMachine,
        [Microsoft.Win32.RegistryView]::Registry64
    )
    try {
        $key = $base.OpenSubKey($subPath,$true)
        if ($null -eq $key) {
            throw ("Could not open the service registry key during restore: {0}" -f $name)
        }
        try {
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

function Get-PolicyForService {
    param([Parameter(Mandatory = $true)][string]$Name)

    if ($script:NeverChangeServices -contains $Name) { return $null }
    if ($script:DisabledServices -contains $Name) { return 'Disabled' }
    foreach ($pattern in $script:DisabledServicePatterns) {
        if ($Name -match $pattern) { return 'Disabled' }
    }
    if ($script:ManualServices -contains $Name) { return 'Manual' }
    return $null
}

function Get-EligibleServiceChanges {
    $allServices = @(Get-CimInstance -ClassName Win32_Service -ErrorAction Stop)
    $result = New-Object 'System.Collections.Generic.List[object]'

    foreach ($service in $allServices) {
        $desired = Get-PolicyForService -Name ([string]$service.Name)
        if (-not $desired) { continue }

        try {
            $snapshot = Get-ServiceRegistrySnapshot -Service $service
        }
        catch {
            Write-ServiceStatus ("Skipping {0}: {1}" -f $service.Name,$_.Exception.Message) 'WARN'
            continue
        }

        $alreadyConfigured = if ($desired -eq 'Disabled') {
            ($snapshot.Start -eq 4 -and -not $snapshot.WasRunning)
        }
        else {
            ($snapshot.Start -eq 3)
        }
        if ($alreadyConfigured) { continue }

        if ($desired -eq 'Disabled') {
            $controller = Get-Service -Name ([string]$service.Name) -ErrorAction Stop
            $runningDependents = @($controller.DependentServices |
                Where-Object { $_.Status -eq [System.ServiceProcess.ServiceControllerStatus]::Running })
            if ($runningDependents.Count -gt 0) {
                $dependentNames = @($runningDependents | ForEach-Object { $_.Name })
                Write-ServiceStatus (
                    "Skipping {0}: a running dependent service depends on it ({1})." -f
                    $service.Name,($dependentNames -join ', ')
                ) 'WARN'
                continue
            }
        }

        $snapshot['TargetStartupType'] = $desired
        $result.Add($snapshot)
    }
    return @($result)
}

function Restore-ServiceState {
    param([Parameter(Mandatory = $true)][object]$State)

    $restoreFailures = New-Object 'System.Collections.Generic.List[string]'
    foreach ($snapshot in @($State.Services)) {
        try {
            $name = [string]$snapshot.Name
            $current = Get-Service -Name $name -ErrorAction Stop
            Set-ServiceSnapshot -Snapshot $snapshot

            $verified = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $name.Replace("'","''")) -ErrorAction Stop
            if ($null -eq $verified) {
                throw ("Service {0} disappeared during restore verification." -f $name)
            }

            $expectedMode = switch ([int]$snapshot.Start) {
                2 { 'Auto' }
                3 { 'Manual' }
                4 { 'Disabled' }
            }
            if ([string]$verified.StartMode -ne $expectedMode) {
                throw ("Service {0} startup verification failed; expected {1}, got {2}." -f $name,$expectedMode,$verified.StartMode)
            }

            if ($snapshot.WasRunning -and [string]$verified.State -ne 'Running') {
                if ([int]$snapshot.Start -eq 4) {
                    throw ("Service {0} was running with a Disabled start value in the saved snapshot; refusing to override it." -f $name)
                }
                Start-Service -Name $name -ErrorAction Stop
                $verified = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $name.Replace("'","''")) -ErrorAction Stop
                if ([string]$verified.State -ne 'Running') {
                    throw ("Service {0} did not return to its original Running state." -f $name)
                }
            }

            Write-ServiceStatus ("Restored {0} to {1} startup." -f $name,$expectedMode) 'OK'
        }
        catch {
            $message = ("{0}: {1}" -f $snapshot.Name,$_.Exception.Message)
            $restoreFailures.Add($message)
            Write-ServiceStatus ("Restore failed: {0}" -f $message) 'WARN'
        }
    }

    if ($restoreFailures.Count -eq 0) {
        Remove-Item -LiteralPath $script:StateFile -Force -ErrorAction Stop
        Write-ServiceStatus 'All saved service startup types and running states were restored and verified.' 'OK'
        return $false
    }

    Write-ServiceStatus (
        "One or more service restores failed; the original service snapshot was retained at {0}. Failures: {1}" -f
        $script:StateFile,($restoreFailures -join ' | ')
    ) 'WARN'
    return $true
}

function Invoke-Apply {
    if (Test-Path -LiteralPath $script:StateFile -PathType Leaf) {
        throw ("An active VAIN service snapshot already exists at {0}. Run Restore before applying another service profile." -f $script:StateFile)
    }

    $snapshots = @(Get-EligibleServiceChanges)
    if ($snapshots.Count -eq 0) {
        Write-ServiceStatus 'No installed optional services require a startup change; no snapshot was created.'
        return 0
    }

    $state = [ordered]@{
        Version = 1
        MachineGuid = Get-MachineGuid
        CreatedUtc = [DateTime]::UtcNow.ToString('o')
        Services = @($snapshots)
    }

    # Persist every original service configuration before changing the first one.
    Write-StateAtomically -State $state

    $failures = New-Object 'System.Collections.Generic.List[string]'
    foreach ($service in $snapshots) {
        try {
            Set-Service -Name ([string]$service.Name) -StartupType ([string]$service.TargetStartupType) -ErrorAction Stop
            if ([string]$service.TargetStartupType -eq 'Disabled' -and $service.WasRunning) {
                Stop-Service -Name ([string]$service.Name) -Force -ErrorAction Stop
            }

            $verified = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f ([string]$service.Name).Replace("'","''")) -ErrorAction Stop
            if ($null -eq $verified) {
                throw ("Service {0} disappeared after its startup change." -f $service.Name)
            }
            if ([string]$service.TargetStartupType -eq 'Disabled') {
                if ([string]$verified.StartMode -ne 'Disabled' -or [string]$verified.State -eq 'Running') {
                    throw ("Disabled-state verification failed for {0}; current mode={1}, state={2}." -f $service.Name,$verified.StartMode,$verified.State)
                }
            }
            elseif ([string]$verified.StartMode -ne 'Manual') {
                throw ("Manual-start verification failed for {0}; current mode={1}." -f $service.Name,$verified.StartMode)
            }

            Write-ServiceStatus ("Configured {0} ({1}) as {2}." -f $service.Name,$service.DisplayName,$service.TargetStartupType) 'OK'
        }
        catch {
            $message = ("{0}: {1}" -f $service.Name,$_.Exception.Message)
            $failures.Add($message)
            Write-ServiceStatus ("Change failed; the original snapshot is retained: {0}" -f $message) 'WARN'
        }
    }

    if ($failures.Count -gt 0) {
        Write-ServiceStatus (
            "Service optimization completed with {0} warning(s). Use VAIN Restore to return every captured service to its original state." -f
            $failures.Count
        ) 'WARN'
        return 2
    }

    Write-ServiceStatus (
        "Configured {0} optional service(s). Security, update, networking, audio, power-management and hardware-driver services were preserved." -f
        $snapshots.Count
    ) 'OK'
    Write-ServiceStatus 'File History, NFC/SE, Insider, offline maps, Data Usage, Windows Event Collector, SysMain and Sync Host were disabled only where installed; conditional diagnostics and AutoPlay services were set to Manual.'
    return 0
}

try {
    Initialize-StateRoot
    Assert-NotReparsePoint -LiteralPath $script:StateFile

    if ($Restore) {
        if (-not (Test-Path -LiteralPath $script:StateFile -PathType Leaf)) {
            Write-ServiceStatus 'No optional-service snapshot exists; nothing needs restoring.'
            exit 0
        }

        $saved = Get-Content -LiteralPath $script:StateFile -Raw -ErrorAction Stop | ConvertFrom-Json
        if ([int]$saved.Version -ne 1) {
            throw 'Unsupported VAIN service snapshot version; the original state file was preserved.'
        }
        if ([string]$saved.MachineGuid -ne (Get-MachineGuid)) {
            throw 'Saved service state belongs to another Windows installation; refusing cross-system restoration.'
        }
        if ($null -eq $saved.Services) {
            throw 'The VAIN service snapshot has no Services collection; preserving it for inspection.'
        }

        $pending = Restore-ServiceState -State $saved
        if ($pending) { exit 2 }
        exit 0
    }

    if (-not [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator
    )) {
        throw 'Administrator privileges are required to change Windows service startup types.'
    }

    $resultCode = Invoke-Apply
    exit $resultCode
}
catch {
    Write-ServiceStatus $_.Exception.Message 'WARN'
    exit 1
}
