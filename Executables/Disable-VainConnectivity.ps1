[CmdletBinding()]
param(
    [switch]$Restore
)

$ErrorActionPreference = 'Continue'
$ConfirmPreference = 'None'
$PSDefaultParameterValues['*:Confirm'] = $false

$stateRoot = Join-Path $env:ProgramData 'Vain\ConnectivityLockdown'
$stateFile = Join-Path $stateRoot 'state.json'
$logFile = Join-Path $stateRoot 'connectivity.log'

$script:StateDirectoryProtected = $false

function Write-VainConnectivityLog {
    param([string]$Message, [string]$Level = 'INFO')
    $line = '[{0}] [{1}] {2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Level, $Message
    Write-Host $line
    if (-not $script:StateDirectoryProtected) { return }
    try {
        if (Test-Path -LiteralPath $logFile -PathType Leaf) {
            $logItem = Get-Item -LiteralPath $logFile -Force -ErrorAction Stop
            if (($logItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw 'The VAIN connectivity log path is a reparse point.'
            }
        }
        Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8 -ErrorAction Stop
    } catch {
        Write-Warning ("Could not safely append to the VAIN connectivity log: " + $_.Exception.Message)
    }
}

function Test-VainAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Save-VainConnectivityState {
    param($State)
    $tempFile = Join-Path $stateRoot ('state-' + [Guid]::NewGuid().ToString('N') + '.tmp')
    try {
        $json = $State | ConvertTo-Json -Depth 8
        [IO.File]::WriteAllText($tempFile, $json, [System.Text.UTF8Encoding]::new($false))
        Move-Item -LiteralPath $tempFile -Destination $stateFile -Force -ErrorAction Stop
    } finally {
        if (Test-Path -LiteralPath $tempFile -PathType Leaf) {
            Remove-Item -LiteralPath $tempFile -Force -ErrorAction SilentlyContinue
        }
    }
}

function Get-VainRegistryValueSnapshot {
    param([string]$Path,[string]$Name)
    $key = $null
    try {
        $key = Get-Item -LiteralPath $Path -ErrorAction Stop
    } catch {
        if ($_.CategoryInfo.Category -eq 'ObjectNotFound') {
            return [pscustomobject]@{ Path=$Path; Name=$Name; KeyExists=$false; Exists=$false; Value=$null; Kind=$null }
        }
        throw ("Could not snapshot registry key '{0}': {1}" -f $Path,$_.Exception.Message)
    }

    try {
        $exists = $key.GetValueNames() -contains $Name
        if (-not $exists) {
            return [pscustomobject]@{ Path=$Path; Name=$Name; KeyExists=$true; Exists=$false; Value=$null; Kind=$null }
        }
        $value = $key.GetValue($Name,$null,[Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        $kind = $key.GetValueKind($Name).ToString()
        return [pscustomobject]@{ Path=$Path; Name=$Name; KeyExists=$true; Exists=$true; Value=$value; Kind=$kind }
    } catch {
        throw ("Could not snapshot registry value '{0}\{1}': {2}" -f $Path,$Name,$_.Exception.Message)
    } finally {
        if ($key) { $key.Close() }
    }
}

function Set-VainRegistryValueFromSnapshot {
    param($Snapshot)
    if ($Snapshot.Exists) {
        New-Item -Path $Snapshot.Path -Force -ErrorAction Stop | Out-Null
        New-ItemProperty -LiteralPath $Snapshot.Path -Name $Snapshot.Name -Value $Snapshot.Value -PropertyType $Snapshot.Kind -Force -ErrorAction Stop | Out-Null
        $key = Get-Item -LiteralPath $Snapshot.Path -ErrorAction Stop
        try {
            if ($key.GetValueKind($Snapshot.Name).ToString() -ne [string]$Snapshot.Kind) {
                throw ("Registry restore type verification failed for '{0}\{1}'." -f $Snapshot.Path,$Snapshot.Name)
            }
            $actualValue = $key.GetValue($Snapshot.Name,$null,[Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            $actualJson = ConvertTo-Json -InputObject $actualValue -Compress -Depth 8
            $expectedJson = ConvertTo-Json -InputObject $Snapshot.Value -Compress -Depth 8
            if ($actualJson -cne $expectedJson) {
                throw ("Registry restore data verification failed for '{0}\{1}': expected {2}; found {3}." -f $Snapshot.Path,$Snapshot.Name,$expectedJson,$actualJson)
            }
        } finally { $key.Close() }
    } else {
        $key = $null
        $keyWasPresent = $false
        $shouldRemoveEmptyKey = $false
        try {
            $key = Get-Item -LiteralPath $Snapshot.Path -ErrorAction Stop
            $keyWasPresent = $true
            if ($key.GetValueNames() -contains [string]$Snapshot.Name) {
                Remove-ItemProperty -LiteralPath $Snapshot.Path -Name $Snapshot.Name -ErrorAction Stop
            }
            $legacySnapshot = -not $Snapshot.PSObject.Properties['KeyExists']
            $originalKeyExisted = if ($legacySnapshot) { $true } else { [bool]$Snapshot.KeyExists }
            $shouldRemoveEmptyKey = (-not $originalKeyExisted) -and
                (@($key.GetValueNames()).Count -eq 0) -and
                (@($key.GetSubKeyNames()).Count -eq 0)
        } catch {
            if ($_.CategoryInfo.Category -ne 'ObjectNotFound') { throw }
        } finally {
            if ($key) { $key.Close() }
        }
        if ($shouldRemoveEmptyKey -and $keyWasPresent) {
            Remove-Item -LiteralPath $Snapshot.Path -Force -ErrorAction Stop
        }
        if (Test-Path -LiteralPath $Snapshot.Path) {
            $verify = Get-Item -LiteralPath $Snapshot.Path -ErrorAction Stop
            try {
                if ($verify.GetValueNames() -contains [string]$Snapshot.Name) {
                    throw ("Registry restore removal verification failed for '{0}\{1}'." -f $Snapshot.Path,$Snapshot.Name)
                }
            } finally { $verify.Close() }
        }
    }
}

function Protect-VainConnectivityStateDirectory {
    param([Parameter(Mandatory=$true)][string]$Path)

    $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw ("The VAIN connectivity state directory is a reparse point; refusing to trust it: {0}" -f $Path)
    }

    $acl = Get-Acl -LiteralPath $Path -ErrorAction Stop
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($existingRule in @($acl.Access)) {
        [void]$acl.RemoveAccessRuleSpecific($existingRule)
    }

    $administratorsSid = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
    $systemSid = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
    $acl.SetOwner($administratorsSid)
    $rights = [Security.AccessControl.FileSystemRights]::FullControl
    $inheritance = [Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit
    $propagation = [Security.AccessControl.PropagationFlags]::None
    $accessType = [Security.AccessControl.AccessControlType]::Allow
    foreach ($sid in @($administratorsSid,$systemSid)) {
        $rule = [Security.AccessControl.FileSystemAccessRule]::new($sid,$rights,$inheritance,$propagation,$accessType)
        [void]$acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $Path -AclObject $acl -ErrorAction Stop

    $verifiedAcl = Get-Acl -LiteralPath $Path -ErrorAction Stop
    $ownerSid = $verifiedAcl.GetOwner([Security.Principal.SecurityIdentifier]).Value
    if ($ownerSid -ne $administratorsSid.Value) {
        throw ("The VAIN connectivity state directory owner was not restricted to Administrators: {0}" -f $ownerSid)
    }
    $allowedSids = @($administratorsSid.Value,$systemSid.Value)
    foreach ($rule in @($verifiedAcl.Access)) {
        $ruleSid = $rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        if ($ruleSid -notin $allowedSids -or $rule.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow) {
            throw ("Unexpected access-control entry on protected VAIN state directory: {0}" -f $rule.IdentityReference)
        }
    }
    $script:StateDirectoryProtected = $true
}

function Protect-VainConnectivityFile {
    param([Parameter(Mandatory=$true)][string]$Path)

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return }
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw ("The VAIN connectivity state file is a reparse point; refusing to trust it: {0}" -f $Path)
    }

    $administratorsSid = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
    $systemSid = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
    $acl = Get-Acl -LiteralPath $Path -ErrorAction Stop
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($existingRule in @($acl.Access)) {
        [void]$acl.RemoveAccessRuleSpecific($existingRule)
    }
    $acl.SetOwner($administratorsSid)
    foreach ($sid in @($administratorsSid,$systemSid)) {
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            $sid,
            [Security.AccessControl.FileSystemRights]::FullControl,
            [Security.AccessControl.AccessControlType]::Allow
        )
        [void]$acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $Path -AclObject $acl -ErrorAction Stop

    $verified = Get-Acl -LiteralPath $Path -ErrorAction Stop
    if ($verified.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $administratorsSid.Value) {
        throw ("Unexpected owner on protected VAIN file: {0}" -f $Path)
    }
    $allowed = @($administratorsSid.Value,$systemSid.Value)
    foreach ($rule in @($verified.Access)) {
        $sid = $rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
        if ($sid -notin $allowed -or $rule.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow) {
            throw ("Unexpected access-control entry on protected VAIN file '{0}': {1}" -f $Path,$rule.IdentityReference)
        }
    }
}

function Get-VainPowerTimeoutSnapshot {
    $active = @(& powercfg.exe /getactivescheme 2>&1)
    if ($LASTEXITCODE -ne 0) { throw ("powercfg /getactivescheme failed: " + ($active -join ' ')) }
    $guid = $null
    foreach ($line in $active) {
        if ([string]$line -match '([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})') {
            $guid = $Matches[1].ToLowerInvariant()
            break
        }
    }
    if (-not $guid) { throw ("Could not identify active power scheme: " + ($active -join ' ')) }
    $query = @(& powercfg.exe /query $guid SUB_SLEEP STANDBYIDLE 2>&1)
    if ($LASTEXITCODE -ne 0) { throw ("Could not query standby timeout: " + ($query -join ' ')) }
    $queryText = $query -join [Environment]::NewLine
    $ac = [regex]::Match($queryText,'(?im)Current AC Power Setting Index:\s*0x([0-9a-f]{1,8})')
    $dc = [regex]::Match($queryText,'(?im)Current DC Power Setting Index:\s*0x([0-9a-f]{1,8})')
    if (-not $ac.Success -or -not $dc.Success) {
        throw 'Could not parse current standby AC/DC indexes; sleep configuration was left unchanged.'
    }
    return [pscustomobject]@{
        SchemeGuid = $guid
        StandbyAc = [Convert]::ToUInt32($ac.Groups[1].Value,16)
        StandbyDc = [Convert]::ToUInt32($dc.Groups[1].Value,16)
        HibernateWasEnabled = Test-Path -LiteralPath (Join-Path $env:SystemDrive 'hiberfil.sys')
    }
}

function Invoke-VainWmiMethod {
    param($Instance,[string]$Method,[hashtable]$Arguments=@{})
    $result = Invoke-CimMethod -InputObject $Instance -MethodName $Method -Arguments $Arguments -ErrorAction Stop
    if ([int]$result.ReturnValue -notin @(0,1)) {
        throw ("WMI {0} returned code {1}." -f $Method,$result.ReturnValue)
    }
    return $result
}

function Get-VainServiceStartupType {
    param([string]$StartMode)
    switch ($StartMode) {
        'Auto' { return 'Automatic' }
        'Manual' { return 'Manual' }
        'Disabled' { return 'Disabled' }
        default { return $null }
    }
}

if (-not (Test-VainAdministrator)) {
    Write-VainConnectivityLog 'Administrator privileges are required.' 'ERROR'
    exit 1
}

if ([string]::IsNullOrWhiteSpace($env:ProgramData)) {
    Write-Error 'ProgramData is not defined; refusing to create connectivity state.'
    exit 1
}
try {
    New-Item -Path $stateRoot -ItemType Directory -Force -ErrorAction Stop | Out-Null
    Protect-VainConnectivityStateDirectory -Path $stateRoot
    Protect-VainConnectivityFile -Path $stateFile
    Protect-VainConnectivityFile -Path $logFile
} catch {
    Write-Error ("Could not secure the VAIN connectivity state directory: " + $_.Exception.Message)
    exit 1
}

if ($Restore) {
    if (-not (Test-Path -LiteralPath $stateFile)) {
        Write-VainConnectivityLog "No saved connectivity state exists at $stateFile." 'ERROR'
        exit 1
    }

    try {
        $state = Get-Content -LiteralPath $stateFile -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
    } catch {
        Write-VainConnectivityLog ("Could not read the connectivity state file: " + $_.Exception.Message) 'ERROR'
        exit 1
    }

    $restoreFailures = 0

    foreach ($device in @($state.Devices)) {
        if (-not $device.WasEnabled) { continue }
        try {
            Enable-PnpDevice -InstanceId $device.InstanceId -Confirm:$false -ErrorAction Stop | Out-Null
            Write-VainConnectivityLog ("Re-enabled PnP device: {0}" -f $device.FriendlyName)
        } catch {
            $restoreFailures++
            Write-VainConnectivityLog ("Could not re-enable PnP device {0}: {1}" -f $device.FriendlyName, $_.Exception.Message) 'WARN'
        }
    }

    foreach ($adapter in @($state.Adapters)) {
        if (-not $adapter.WasEnabled) { continue }
        try {
            $match = Get-NetAdapter -IncludeHidden -ErrorAction SilentlyContinue |
                Where-Object { [string]$_.InterfaceGuid -eq [string]$adapter.InterfaceGuid } |
                Select-Object -First 1
            if ($match) {
                Enable-NetAdapter -Name $match.Name -IncludeHidden -Confirm:$false -ErrorAction Stop | Out-Null
                Write-VainConnectivityLog ("Re-enabled network adapter: {0}" -f $match.Name)
            } else {
                $restoreFailures++
                Write-VainConnectivityLog ("Network adapter no longer exists: {0}" -f $adapter.Name) 'WARN'
            }
        } catch {
            $restoreFailures++
            Write-VainConnectivityLog ("Could not re-enable network adapter {0}: {1}" -f $adapter.Name, $_.Exception.Message) 'WARN'
        }
    }

    foreach ($service in @($state.Services)) {
        try {
            $startupType = Get-VainServiceStartupType -StartMode ([string]$service.StartMode)
            if ($startupType) {
                Set-Service -Name $service.Name -StartupType $startupType -ErrorAction Stop
            }
            if ([string]$service.State -eq 'Running') {
                Start-Service -Name $service.Name -ErrorAction Stop
            }
            Write-VainConnectivityLog ("Restored service {0}: StartMode={1}, State={2}" -f $service.Name, $service.StartMode, $service.State)
        } catch {
            $restoreFailures++
            Write-VainConnectivityLog ("Could not restore service {0}: {1}" -f $service.Name, $_.Exception.Message) 'WARN'
        }
    }

    foreach ($adapter in @($state.NetworkAdapters)) {
        try {
            $configuration = Get-CimInstance -ClassName Win32_NetworkAdapterConfiguration -Filter ("InterfaceIndex = {0}" -f [int]$adapter.InterfaceIndex) -ErrorAction Stop
            if (-not $configuration) { throw 'Network adapter configuration no longer exists.' }

            if ([bool]$adapter.DHCPEnabled) {
                Invoke-VainWmiMethod -Instance $configuration -Method 'EnableDHCP' | Out-Null
            } else {
                if (@($adapter.IPAddress).Count -gt 0 -and @($adapter.IPSubnet).Count -gt 0) {
                    Invoke-VainWmiMethod -Instance $configuration -Method 'EnableStatic' -Arguments @{
                        IPAddress = [string[]]@($adapter.IPAddress)
                        SubnetMask = [string[]]@($adapter.IPSubnet)
                    } | Out-Null
                }
                if (@($adapter.DefaultIPGateway).Count -gt 0) {
                    Invoke-VainWmiMethod -Instance $configuration -Method 'SetGateways' -Arguments @{
                        DefaultIPGateway = [string[]]@($adapter.DefaultIPGateway)
                    } | Out-Null
                }
            }

            if (@($adapter.DNSServerSearchOrder).Count -gt 0) {
                Invoke-VainWmiMethod -Instance $configuration -Method 'SetDNSServerSearchOrder' -Arguments @{
                    DNSServerSearchOrder = [string[]]@($adapter.DNSServerSearchOrder)
                } | Out-Null
            } else {
                Invoke-VainWmiMethod -Instance $configuration -Method 'SetDNSServerSearchOrder' -Arguments @{ DNSServerSearchOrder = $null } | Out-Null
            }
            if ($null -ne $adapter.TcpipNetbiosOptions) {
                Invoke-VainWmiMethod -Instance $configuration -Method 'SetTcpipNetbios' -Arguments @{
                    TcpipNetbiosOptions = [uint32]$adapter.TcpipNetbiosOptions
                } | Out-Null
            }
            if ($null -ne $adapter.FullDNSRegistrationEnabled -and $null -ne $adapter.DomainDNSRegistrationEnabled) {
                Invoke-VainWmiMethod -Instance $configuration -Method 'SetDynamicDNSRegistration' -Arguments @{
                    FullDNSRegistrationEnabled = [bool]$adapter.FullDNSRegistrationEnabled
                    DomainDNSRegistrationEnabled = [bool]$adapter.DomainDNSRegistrationEnabled
                } | Out-Null
            }
            if ($null -ne $adapter.RegisterThisConnectionsAddress -and $null -ne $adapter.UseSuffixWhenRegistering) {
                Set-DnsClient -InterfaceIndex ([uint32]$adapter.InterfaceIndex) -RegisterThisConnectionsAddress ([bool]$adapter.RegisterThisConnectionsAddress) -UseSuffixWhenRegistering ([bool]$adapter.UseSuffixWhenRegistering) -ErrorAction Stop
            }

            $adapterName = Get-NetAdapter -IncludeHidden -ErrorAction SilentlyContinue |
                Where-Object { [string]$_.InterfaceGuid -eq [string]$adapter.InterfaceGuid } |
                Select-Object -First 1
            if ($adapterName) {
                $pmArgs = @{ Name=[string]$adapterName.Name; NoRestart=$true; ErrorAction='Stop' }
                foreach ($setting in @('DeviceSleepOnDisconnect','SelectiveSuspend','D0PacketCoalescing')) {
                    $settingValue = [string]$adapter.$setting
                    if ($settingValue -in @('Enabled','Disabled')) { $pmArgs[$setting] = $settingValue }
                }
                if ($pmArgs.Count -gt 3) {
                    Set-NetAdapterPowerManagement @pmArgs
                }
                if ($null -ne $adapter.RssEnabled) {
                    Set-NetAdapterRss -Name ([string]$adapterName.Name) -Enabled ([bool]$adapter.RssEnabled) -NoRestart -Confirm:$false -ErrorAction Stop | Out-Null
                }
            }
            Write-VainConnectivityLog ("Restored IPv4/DNS/NetBIOS and supported NIC power/RSS state for {0} (ifIndex {1})." -f $adapter.Description,$adapter.InterfaceIndex)
        } catch {
            $restoreFailures++
            Write-VainConnectivityLog ("Could not restore network configuration for ifIndex {0}: {1}" -f $adapter.InterfaceIndex,$_.Exception.Message) 'WARN'
        }
    }

    if ($state.DhcpClientService) {
        try {
            $startupType = Get-VainServiceStartupType -StartMode ([string]$state.DhcpClientService.StartMode)
            if ($startupType) { Set-Service -Name 'Dhcp' -StartupType $startupType -ErrorAction Stop }
            if ([string]$state.DhcpClientService.State -eq 'Running') {
                Start-Service -Name 'Dhcp' -ErrorAction Stop
            } elseif ([string]$state.DhcpClientService.State -eq 'Stopped') {
                Stop-Service -Name 'Dhcp' -ErrorAction Stop
            }
        } catch {
            $restoreFailures++
            Write-VainConnectivityLog ("Could not restore DHCP Client service state: {0}" -f $_.Exception.Message) 'WARN'
        }
    }

    foreach ($registrySnapshot in @($state.RegistryValues)) {
        try {
            Set-VainRegistryValueFromSnapshot -Snapshot $registrySnapshot
        } catch {
            $restoreFailures++
            Write-VainConnectivityLog ("Could not restore registry value {0}\\{1}: {2}" -f $registrySnapshot.Path,$registrySnapshot.Name,$_.Exception.Message) 'WARN'
        }
    }

    if ($state.PowerSettings) {
        try {
            $power = $state.PowerSettings
            if ($power.HibernateWasEnabled) {
                & powercfg.exe /hibernate on | Out-Null
                if ($LASTEXITCODE -ne 0) { throw 'powercfg /hibernate on failed.' }
            }
            & powercfg.exe /setacvalueindex $power.SchemeGuid SUB_SLEEP STANDBYIDLE $power.StandbyAc | Out-Null
            if ($LASTEXITCODE -ne 0) { throw 'Could not restore AC standby timeout.' }
            & powercfg.exe /setdcvalueindex $power.SchemeGuid SUB_SLEEP STANDBYIDLE $power.StandbyDc | Out-Null
            if ($LASTEXITCODE -ne 0) { throw 'Could not restore DC standby timeout.' }
            & powercfg.exe /setactive $power.SchemeGuid | Out-Null
            if ($LASTEXITCODE -ne 0) { throw 'Could not re-apply the original active power scheme.' }
            if (-not $power.HibernateWasEnabled) {
                & powercfg.exe /hibernate off | Out-Null
            }
        } catch {
            $restoreFailures++
            Write-VainConnectivityLog ("Could not restore sleep/hibernation configuration: {0}" -f $_.Exception.Message) 'WARN'
        }
    }

    if ($restoreFailures -eq 0) {
        $archive = Join-Path $stateRoot ('state.restored-{0}.json' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
        Move-Item -LiteralPath $stateFile -Destination $archive -Force -ErrorAction Stop
        Write-VainConnectivityLog ("Connectivity restore completed. Original state archived at $archive")
        exit 0
    }

    # Keep the original snapshot at state.json so a later -Restore run can retry
    # failed entries. Successful restore operations are idempotent.
    Write-VainConnectivityLog ("Connectivity restore had $restoreFailures failure(s); the original state file was retained for another restore attempt. See $logFile") 'WARN'
    exit 1
}

# Preserve original state and upgrade snapshots created by earlier helper revisions.
# Preserve the original state before changing any adapter or service. Re-running
# this script reuses the first snapshot and adds newly discovered target devices.
if (Test-Path -LiteralPath $stateFile) {
    try {
        $state = Get-Content -LiteralPath $stateFile -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
        Write-VainConnectivityLog 'Existing original-state snapshot found; preserving it for safe restoration.'
    } catch {
        Write-VainConnectivityLog ("Existing state file is unreadable; refusing to overwrite it: " + $_.Exception.Message) 'ERROR'
        exit 1
    }
} else {
    $state = [pscustomobject]@{
        SchemaVersion = 1
        CreatedUtc = [DateTime]::UtcNow.ToString('o')
        Devices = @()
        Adapters = @()
        Services = @()
        NetworkAdapters = @()
        DhcpClientService = $null
        RegistryValues = @()
        PowerSettings = $null
    }
}

foreach ($property in @(
    @{Name='NetworkAdapters';Value=@()},
    @{Name='DhcpClientService';Value=$null},
    @{Name='RegistryValues';Value=@()},
    @{Name='PowerSettings';Value=$null}
)) {
    if (-not $state.PSObject.Properties[$property.Name]) {
        $state | Add-Member -NotePropertyName $property.Name -NotePropertyValue $property.Value
    }
}

$knownDeviceIds = @{}
foreach ($item in @($state.Devices)) { $knownDeviceIds[[string]$item.InstanceId] = $true }
$knownAdapterIds = @{}
foreach ($item in @($state.Adapters)) { $knownAdapterIds[[string]$item.InterfaceGuid] = $true }
$knownServiceNames = @{}
foreach ($item in @($state.Services)) { $knownServiceNames[[string]$item.Name] = $true }

# Capture PnP enabled state (ConfigManagerErrorCode 0 = working, 22 = disabled).
$pnpCodes = @{}
try {
    Get-CimInstance -ClassName Win32_PnPEntity -ErrorAction Stop | ForEach-Object {
        if ($_.PNPDeviceID) { $pnpCodes[[string]$_.PNPDeviceID] = [int]$_.ConfigManagerErrorCode }
    }
} catch {
    Write-VainConnectivityLog ("Could not enumerate all PnP status codes: " + $_.Exception.Message) 'WARN'
}

$deviceCandidates = @()
try {
    foreach ($device in @(Get-PnpDevice -Class Net -ErrorAction SilentlyContinue)) {
        $name = [string]$device.FriendlyName
        $category = $null

        if ($name -match '(?i)^WAN Miniport') {
            $category = 'WAN Miniport'
        } elseif ($name -match '(?i)WWAN|Mobile Broadband|Cellular|LTE|5G|Mobile Network') {
            $category = 'WWAN'
        } elseif ($name -match '(?i)Wi-?Fi|Wireless|WLAN|802\.11') {
            $category = 'WLAN'
        } elseif ($name -match '(?i)Bluetooth|Personal Area Network|\bPAN\b') {
            $category = 'Bluetooth'
        }

        if (-not $category -or [string]::IsNullOrWhiteSpace([string]$device.InstanceId)) { continue }
        $instanceId = [string]$device.InstanceId
        $wasEnabled = if ($pnpCodes.ContainsKey($instanceId)) {
            $pnpCodes[$instanceId] -eq 0
        } else {
            [string]$device.Status -eq 'OK'
        }

        if ($wasEnabled -and -not $knownDeviceIds.ContainsKey($instanceId)) {
            $deviceCandidates += [pscustomobject]@{
                InstanceId = $instanceId
                FriendlyName = $name
                Class = [string]$device.Class
                Category = $category
                WasEnabled = $true
            }
            $knownDeviceIds[$instanceId] = $true
        }
    }
} catch {
    Write-VainConnectivityLog ("Network PnP device enumeration failed: " + $_.Exception.Message) 'WARN'
}

try {
    foreach ($device in @(Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue)) {
        $instanceId = [string]$device.InstanceId
        if ([string]::IsNullOrWhiteSpace($instanceId)) { continue }
        $wasEnabled = if ($pnpCodes.ContainsKey($instanceId)) {
            $pnpCodes[$instanceId] -eq 0
        } else {
            [string]$device.Status -eq 'OK'
        }

        if ($wasEnabled -and -not $knownDeviceIds.ContainsKey($instanceId)) {
            $deviceCandidates += [pscustomobject]@{
                InstanceId = $instanceId
                FriendlyName = [string]$device.FriendlyName
                Class = 'Bluetooth'
                Category = 'Bluetooth'
                WasEnabled = $true
            }
            $knownDeviceIds[$instanceId] = $true
        }
    }
} catch {
    Write-VainConnectivityLog ("Bluetooth PnP device enumeration failed: " + $_.Exception.Message) 'WARN'
}

# Match additional nonessential peripheral devices by PnP class and friendly name.
# Avoid generic USB, storage-controller, audio-controller and speaker matches.
try {
    foreach ($device in @(Get-PnpDevice -ErrorAction SilentlyContinue)) {
        $instanceId = [string]$device.InstanceId
        $name = [string]$device.FriendlyName
        $class = [string]$device.Class
        if ([string]::IsNullOrWhiteSpace($instanceId) -or [string]::IsNullOrWhiteSpace($name)) { continue }
        if ($knownDeviceIds.ContainsKey($instanceId)) { continue }

        $category = $null
        if (($class -match '(?i)^(SDHost|SD|SDStorageClass)$' -or
            $name -match '(?i)SD Host Controller|Card Reader|Cardreader|Secure Digital|SD/MMC|MMC/SD|Memory Card|UHS[- ]?[I1]|ExpressCard|Multi[- ]Card') -and
            $name -notmatch '(?i)Smart\s?Card') {
            $category = 'SD / Memory Card Reader'
        } elseif ($class -match '(?i)^SmartCardReader$' -or $name -match '(?i)Smart\s?Card|Smartcard') {
            $category = 'Smart Card Reader'
        } elseif ($class -match '(?i)^(Printer|PrintQueue)$' -or
            $name -match '(?i)Printer|Print Queue|Microsoft Print to PDF|Microsoft XPS Document Writer') {
            $category = 'Printer / Print Queue'
        } elseif ($name -match '(?i)Thunderbolt|USB4') {
            $category = 'Thunderbolt / USB4'
        } elseif ($name -match '(?i)Intel.*Display Audio|Display Audio.*Intel') {
            $category = 'Intel Display Audio'
        } elseif ($name -match '(?i)Bluetooth|\bBTH[A-Z0-9_]*' -or $instanceId -match '(?i)BTH') {
            $category = 'Bluetooth'
        } elseif ($name -match '(?i)Remote Desktop|RemoteFX|RDP Bus|Terminal Services|TS USB' -or $instanceId -match '(?i)RDPBUS') {
            $category = 'Remote Desktop / RDP'
        } elseif ($name -match '(?i)Hyper-V.*(Integration|Heartbeat|Time Synchronization|Data Exchange|Guest Service|Shutdown|VSS)') {
            $category = 'Hyper-V Integration'
        } elseif ($class -match '(?i)^Camera$' -or
            $name -match '(?i)Webcam|Integrated Camera|IR Camera|Front Camera|Rear Camera|USB Camera|Camera Module') {
            $category = 'Camera'
        } elseif ($name -match '(?i)Microphone|Mic Array|Mic In|Mic Device') {
            $category = 'Microphone / Capture Endpoint'
        }

        if (-not $category) { continue }

        $wasEnabled = if ($pnpCodes.ContainsKey($instanceId)) {
            $pnpCodes[$instanceId] -eq 0
        } else {
            [string]$device.Status -eq 'OK'
        }

        if ($wasEnabled) {
            $deviceCandidates += [pscustomobject]@{
                InstanceId = $instanceId
                FriendlyName = $name
                Class = $class
                Category = $category
                WasEnabled = $true
            }
            $knownDeviceIds[$instanceId] = $true
        }
    }
} catch {
    Write-VainConnectivityLog ("Peripheral PnP device enumeration failed: " + $_.Exception.Message) 'WARN'
}

# Capture matching network interfaces while preserving ordinary wired adapters.
$adapterCandidates = @()
try {
    $adapterCandidates = @(Get-NetAdapter -IncludeHidden -ErrorAction Stop |
        Where-Object {
            $identityText = ([string]$_.Name) + ' ' + ([string]$_.InterfaceDescription)
            $identityText -match '(?i)Wi-?Fi|Wireless|WLAN|802\.11|WAN Miniport|WWAN|Mobile Broadband|Cellular|LTE|Bluetooth|Personal Area Network|\bPAN\b'
        } |
        Where-Object { [string]$_.Status -notin @('Disabled', 'Not Present') } |
        ForEach-Object {
            $guid = [string]$_.InterfaceGuid
            if ($guid -and -not $knownAdapterIds.ContainsKey($guid)) {
                $knownAdapterIds[$guid] = $true
                [pscustomobject]@{
                    Name = [string]$_.Name
                    InterfaceGuid = $guid
                    InterfaceDescription = [string]$_.InterfaceDescription
                    Status = [string]$_.Status
                    WasEnabled = $true
                }
            }
        })
} catch {
    Write-VainConnectivityLog ("Network adapter enumeration failed: " + $_.Exception.Message) 'WARN'
}

# WLAN, cellular/WWAN, Bluetooth and remote-access/VPN services only.
# Core TCP/IP, DHCP, DNS, NLA, Base Filtering Engine and firewall services remain enabled.
$serviceNames = @(
    'WlanSvc', 'WwanSvc',
    'bthserv', 'BTAGService', 'BthAvctpSvc', 'A2dpSvc', 'BluetoothUserService',
    'RasMan', 'RasAuto', 'SstpSvc', 'IKEEXT', 'PolicyAgent', 'RemoteAccess',
    'SharedAccess', 'icssvc',
    'Spooler', 'Fax', 'PrintNotify', 'PrintWorkflowUserSvc',
    'PrintDeviceConfigurationService', 'PrintScanBrokerService',
    'FrameServer', 'FrameServerMonitor',
    'TbtService', 'ThunderboltService',
    'SCardSvr', 'ScDeviceEnum', 'SCPolicySvc',
    'TermService', 'SessionEnv', 'UmRdpService',
    'DiagTrack', 'dmwappushservice'
)
$serviceCandidates = @()
try {
    $allServices = @(Get-CimInstance -ClassName Win32_Service -ErrorAction Stop)
    foreach ($service in $allServices) {
        $isNamedTarget = $serviceNames -contains [string]$service.Name
        $isBluetoothUserService = [string]$service.Name -like 'BluetoothUserService_*'
        $isPrintUserService = [string]$service.Name -like 'PrintWorkflowUserSvc_*'
        $isVmicService = [string]$service.Name -match '(?i)^vmic'
        if (($isNamedTarget -or $isBluetoothUserService -or $isPrintUserService -or $isVmicService) -and -not $knownServiceNames.ContainsKey([string]$service.Name)) {
            $serviceCandidates += [pscustomobject]@{
                Name = [string]$service.Name
                DisplayName = [string]$service.DisplayName
                StartMode = [string]$service.StartMode
                State = [string]$service.State
            }
            $knownServiceNames[[string]$service.Name] = $true
        }
    }
} catch {
    Write-VainConnectivityLog ("Service enumeration failed: " + $_.Exception.Message) 'WARN'
}

# Snapshot active physical Ethernet interfaces before DHCP/DNS/NetBIOS changes.
$knownNetworkIndices = @{}
foreach ($item in @($state.NetworkAdapters)) { $knownNetworkIndices[[string]$item.InterfaceIndex] = $true }
$networkSnapshots = @()
try {
    $physicalAdapters = @(Get-NetAdapter -IncludeHidden -ErrorAction Stop |
        Where-Object {
            $_.HardwareInterface -and $_.Status -eq 'Up' -and
            (([string]$_.Name + ' ' + [string]$_.InterfaceDescription) -notmatch '(?i)Wi-?Fi|Wireless|WLAN|802\.11|WWAN|Cellular|Mobile Broadband|Bluetooth|WAN Miniport|vEthernet|Hyper-V Virtual|VPN|TAP|TUN|WireGuard|Loopback')
        })
    foreach ($adapter in $physicalAdapters) {
        $index = [int]$adapter.ifIndex
        if ($knownNetworkIndices.ContainsKey([string]$index)) { continue }
        $configuration = Get-CimInstance -ClassName Win32_NetworkAdapterConfiguration -Filter ("InterfaceIndex = {0}" -f $index) -ErrorAction Stop
        if (-not $configuration) { continue }

        $ipv4 = @()
        $subnets = @()
        $ipValues = @($configuration.IPAddress)
        $subnetValues = @($configuration.IPSubnet)
        for ($i = 0; $i -lt $ipValues.Count; $i++) {
            try {
                $parsed = [Net.IPAddress]::Parse([string]$ipValues[$i])
                if ($parsed.AddressFamily -eq [Net.Sockets.AddressFamily]::InterNetwork) {
                    $ipv4 += [string]$ipValues[$i]
                    if ($i -lt $subnetValues.Count) { $subnets += [string]$subnetValues[$i] }
                }
            } catch {}
        }
        $gateways = @($configuration.DefaultIPGateway | Where-Object {
            try { ([Net.IPAddress]::Parse([string]$_)).AddressFamily -eq [Net.Sockets.AddressFamily]::InterNetwork } catch { $false }
        })
        $dnsOutput = @(Get-DnsClientServerAddress -InterfaceIndex $index -AddressFamily IPv4 -ErrorAction SilentlyContinue)
        $dnsServers = @()
        if ($dnsOutput.Count -gt 0) { $dnsServers = @($dnsOutput[0].ServerAddresses | Where-Object { $_ }) }
        $dnsClient = Get-DnsClient -InterfaceIndex $index -ErrorAction SilentlyContinue
        $pm = Get-NetAdapterPowerManagement -Name $adapter.Name -ErrorAction SilentlyContinue | Select-Object -First 1
        $rss = Get-NetAdapterRss -Name $adapter.Name -ErrorAction SilentlyContinue | Select-Object -First 1
        $networkSnapshots += [pscustomobject]@{
            InterfaceIndex = $index
            Name = [string]$adapter.Name
            Description = [string]$adapter.InterfaceDescription
            DHCPEnabled = [bool]$configuration.DHCPEnabled
            IPAddress = @($ipv4)
            IPSubnet = @($subnets)
            DefaultIPGateway = @($gateways)
            DNSServerSearchOrder = @($dnsServers)
            TcpipNetbiosOptions = $configuration.TcpipNetbiosOptions
            FullDNSRegistrationEnabled = $configuration.FullDNSRegistrationEnabled
            DomainDNSRegistrationEnabled = $configuration.DomainDNSRegistrationEnabled
            RegisterThisConnectionsAddress = if ($dnsClient) { [bool]$dnsClient.RegisterThisConnectionsAddress } else { $null }
            UseSuffixWhenRegistering = if ($dnsClient) { [bool]$dnsClient.UseSuffixWhenRegistering } else { $null }
            DeviceSleepOnDisconnect = if ($pm) { [string]$pm.DeviceSleepOnDisconnect } else { $null }
            SelectiveSuspend = if ($pm) { [string]$pm.SelectiveSuspend } else { $null }
            D0PacketCoalescing = if ($pm) { [string]$pm.D0PacketCoalescing } else { $null }
            RssEnabled = if ($rss) { [bool]$rss.Enabled } else { $null }
        }
        $knownNetworkIndices[[string]$index] = $true
    }
} catch {
    Write-VainConnectivityLog ("Could not snapshot physical Ethernet settings: " + $_.Exception.Message) 'WARN'
}

if (-not $state.PSObject.Properties['NetworkAdapters']) { $state | Add-Member -NotePropertyName NetworkAdapters -NotePropertyValue @() }
if (-not $state.PSObject.Properties['DhcpClientService']) { $state | Add-Member -NotePropertyName DhcpClientService -NotePropertyValue $null }
if (-not $state.PSObject.Properties['RegistryValues']) { $state | Add-Member -NotePropertyName RegistryValues -NotePropertyValue @() }
if (-not $state.PSObject.Properties['PowerSettings']) { $state | Add-Member -NotePropertyName PowerSettings -NotePropertyValue $null }

if (-not $state.DhcpClientService) {
    try {
        $dhcpService = Get-CimInstance -ClassName Win32_Service -Filter "Name='Dhcp'" -ErrorAction Stop
        if ($dhcpService) {
            $state.DhcpClientService = [pscustomobject]@{
                StartMode = [string]$dhcpService.StartMode
                State = [string]$dhcpService.State
            }
        }
    } catch {
        Write-VainConnectivityLog ("Could not snapshot DHCP Client service: " + $_.Exception.Message) 'WARN'
    }
}

$ipv6RegistryTargets = @(
    @{Path='HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters';Name='DisabledComponents'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\TCPIP\v6Transition';Name='6to4_State'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\TCPIP\v6Transition';Name='ISATAP_State'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\TCPIP\v6Transition';Name='Teredo_State'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\TCPIP\v6Transition\IPHTTPS\IPHTTPSInterface';Name='IPHTTPS_ClientState'}
)

$registryTargets = @(
    $ipv6RegistryTargets
    @{Path='HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server';Name='fDenyTSConnections'},
    @{Path='HKLM:\SYSTEM\CurrentControlSet\Control\Remote Assistance';Name='fAllowToGetHelp'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection';Name='AllowTelemetry'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Error Reporting';Name='DisableWindowsErrorReporting'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppCompat';Name='AITEnable'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppCompat';Name='DisableInventory'},
    @{Path='HKLM:\SYSTEM\CurrentControlSet\Control\Power';Name='EnergyEstimationEnabled'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Privacy';Name='TailoredExperiencesWithDiagnosticDataEnabled'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects';Name='VisualFXSetting'},
    @{Path='HKCU:\Control Panel\Desktop\WindowMetrics';Name='MinAnimate'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize';Name='EnableTransparency'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';Name='TaskbarAnimations'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';Name='HideFileExt'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';Name='Hidden'}
)
$knownRegistryNames = @{}
foreach ($item in @($state.RegistryValues)) { $knownRegistryNames[([string]$item.Path + '|' + [string]$item.Name)] = $true }
foreach ($target in $registryTargets) {
    $key = [string]$target.Path + '|' + [string]$target.Name
    if (-not $knownRegistryNames.ContainsKey($key)) {
        $state.RegistryValues = @(@($state.RegistryValues) + (Get-VainRegistryValueSnapshot -Path $target.Path -Name $target.Name))
        $knownRegistryNames[$key] = $true
    }
}

if (-not $state.PowerSettings) {
    try { $state.PowerSettings = Get-VainPowerTimeoutSnapshot }
    catch { Write-VainConnectivityLog ("Could not snapshot sleep/hibernation; these options will be left unchanged: " + $_.Exception.Message) 'WARN' }
}

# Merge only new entries into the original snapshot, then flush it before changes.
$state.Devices = @(@($state.Devices) + $deviceCandidates)
$state.Adapters = @(@($state.Adapters) + $adapterCandidates)
$state.Services = @(@($state.Services) + $serviceCandidates)
$state.NetworkAdapters = @(@($state.NetworkAdapters) + $networkSnapshots)
try {
    Save-VainConnectivityState -State $state
} catch {
    Write-VainConnectivityLog ("Could not save restore state; refusing to disable connectivity: " + $_.Exception.Message) 'ERROR'
    exit 1
}

# Disable incoming Remote Desktop and Remote Assistance using documented reversible policy values.
$failures = 0
$registryChanges = @(
    # Local machine policy: disable the complete documented IPv6 feature mask and
    # Windows IPv6 transition technologies. Windows still requires its internal
    # IPv6 loopback/core TCP/IP stack; this does not remove Tcpip6.sys.
    @{Path='HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters';Name='DisabledComponents';Value=255;Type='DWord';Critical=$true},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\TCPIP\v6Transition';Name='6to4_State';Value='Disabled';Type='String';Critical=$true},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\TCPIP\v6Transition';Name='ISATAP_State';Value='Disabled';Type='String';Critical=$true},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\TCPIP\v6Transition';Name='Teredo_State';Value='Disabled';Type='String';Critical=$true},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\TCPIP\v6Transition\IPHTTPS\IPHTTPSInterface';Name='IPHTTPS_ClientState';Value='Disabled';Type='String';Critical=$true},
    @{Path='HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server';Name='fDenyTSConnections';Value=1;Type='DWord'},
    @{Path='HKLM:\SYSTEM\CurrentControlSet\Control\Remote Assistance';Name='fAllowToGetHelp';Value=0;Type='DWord'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection';Name='AllowTelemetry';Value=0;Type='DWord'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Error Reporting';Name='DisableWindowsErrorReporting';Value=1;Type='DWord'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppCompat';Name='AITEnable';Value=0;Type='DWord'},
    @{Path='HKLM:\SOFTWARE\Policies\Microsoft\Windows\AppCompat';Name='DisableInventory';Value=1;Type='DWord'},
    @{Path='HKLM:\SYSTEM\CurrentControlSet\Control\Power';Name='EnergyEstimationEnabled';Value=0;Type='DWord'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Privacy';Name='TailoredExperiencesWithDiagnosticDataEnabled';Value=0;Type='DWord'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects';Name='VisualFXSetting';Value=2;Type='DWord'},
    @{Path='HKCU:\Control Panel\Desktop\WindowMetrics';Name='MinAnimate';Value='0';Type='String'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize';Name='EnableTransparency';Value=0;Type='DWord'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';Name='TaskbarAnimations';Value=0;Type='DWord'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';Name='HideFileExt';Value=0;Type='DWord'},
    @{Path='HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';Name='Hidden';Value=1;Type='DWord'}
)
foreach ($change in $registryChanges) {
    try {
        New-Item -Path $change.Path -Force -ErrorAction Stop | Out-Null
        New-ItemProperty -LiteralPath $change.Path -Name $change.Name -Value $change.Value -PropertyType $change.Type -Force -ErrorAction Stop | Out-Null

        if ($change.Critical) {
            $verifyKey = Get-Item -LiteralPath $change.Path -ErrorAction Stop
            try {
                $actualValue = $verifyKey.GetValue($change.Name,$null,[Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
                $actualKind = $verifyKey.GetValueKind($change.Name).ToString()
            } finally { $verifyKey.Close() }

            if ($actualKind -ne [string]$change.Type -or [string]$actualValue -ne [string]$change.Value) {
                throw ("IPv6 policy read-back verification failed for '{0}\\{1}': expected {2} {3}, found {4} {5}." -f $change.Path,$change.Name,$change.Type,$change.Value,$actualKind,$actualValue)
            }
            Write-VainConnectivityLog ("IPv6 policy read-back verification succeeded: {0}\\{1} = {2}." -f $change.Path,$change.Name,$actualValue)
        } else {
            Write-VainConnectivityLog ("Applied {0}\\{1}." -f $change.Path,$change.Name)
        }
    } catch {
        $failures++
        Write-VainConnectivityLog ("Could not apply {0}\\{1}: {2}" -f $change.Path,$change.Name,$_.Exception.Message) 'WARN'

        if ($change.Critical) {
            $ipv6RestoreFailures = 0
            foreach ($target in $ipv6RegistryTargets) {
                $snapshot = @($state.RegistryValues | Where-Object {
                    [string]$_.Path -eq [string]$target.Path -and [string]$_.Name -eq [string]$target.Name
                } | Select-Object -First 1)
                if ($snapshot.Count -eq 0) { continue }
                try {
                    Set-VainRegistryValueFromSnapshot -Snapshot $snapshot[0]
                } catch {
                    $ipv6RestoreFailures++
                    Write-VainConnectivityLog ("Could not roll back partially applied IPv6 value {0}\\{1}: {2}" -f $target.Path,$target.Name,$_.Exception.Message) 'ERROR'
                }
            }
            Write-VainConnectivityLog ("Strict IPv6 policy application failed; attempted to restore every IPv6 registry value from the saved snapshot. Rollback failures={0}. Original state remains available at {1}." -f $ipv6RestoreFailures,$stateFile) 'ERROR'
            exit 1
        }
    }
}

Write-VainConnectivityLog 'IPv6 enforcement requested: DisabledComponents=0xFF plus Disabled 6to4, ISATAP, Teredo and IP-HTTPS machine policies.'
Write-VainConnectivityLog 'IPv6 remains required internally by Windows. Tcpip6.sys, iphlpsvc, TCP/IP, NDIS, DHCP, DNS and Windows Filtering Platform services/drivers are preserved; no adapter binding is forcibly removed.'
Write-VainConnectivityLog 'A Windows restart is required for DisabledComponents to take full effect. Microsoft warns that the 0xFF configuration can break Routing and Remote Access.'

# Set standby timeouts to Never and disable hibernation/Fast Startup.
if ($state.PowerSettings) {
    try {
        $power = $state.PowerSettings
        & powercfg.exe /setacvalueindex $power.SchemeGuid SUB_SLEEP STANDBYIDLE 0 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Could not set AC standby timeout to Never.' }
        & powercfg.exe /setdcvalueindex $power.SchemeGuid SUB_SLEEP STANDBYIDLE 0 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Could not set DC standby timeout to Never.' }
        & powercfg.exe /setactive $power.SchemeGuid | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Could not re-apply active power scheme.' }
        & powercfg.exe /hibernate off | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'powercfg /hibernate off failed.' }
        Write-VainConnectivityLog 'Disabled automatic sleep, hibernation, hybrid sleep and Fast Startup.'
    } catch {
        $failures++
        Write-VainConnectivityLog ("Could not apply sleep/hibernation policy: " + $_.Exception.Message) 'WARN'
    }
}

$disabledDevices = 0
$disabledAdapters = 0
$disabledServices = 0

foreach ($adapter in $adapterCandidates) {
    try {
        Disable-NetAdapter -Name $adapter.Name -IncludeHidden -Confirm:$false -ErrorAction Stop | Out-Null
        $disabledAdapters++
        Write-VainConnectivityLog ("Disabled network adapter: {0} ({1})" -f $adapter.Name, $adapter.InterfaceDescription)
    } catch {
        $failures++
        Write-VainConnectivityLog ("Could not disable network adapter {0}: {1}" -f $adapter.Name, $_.Exception.Message) 'WARN'
    }
}

foreach ($device in $deviceCandidates) {
    try {
        Disable-PnpDevice -InstanceId $device.InstanceId -Confirm:$false -ErrorAction Stop | Out-Null
        $disabledDevices++
        Write-VainConnectivityLog ("Disabled {0} PnP device: {1}" -f $device.Category, $device.FriendlyName)
    } catch {
        $failures++
        Write-VainConnectivityLog ("Could not disable PnP device {0}: {1}" -f $device.FriendlyName, $_.Exception.Message) 'WARN'
    }
}

# Disable startup first, then stop only the named services. Do not force-stop
# unrelated dependent services (for example, Windows Connection Manager).
foreach ($service in $serviceCandidates) {
    try {
        Set-Service -Name $service.Name -StartupType Disabled -ErrorAction Stop
    } catch {
        $failures++
        Write-VainConnectivityLog ("Could not disable service startup for {0}: {1}" -f $service.Name, $_.Exception.Message) 'WARN'
    }
}

$pendingServices = @($serviceCandidates)
for ($pass = 1; $pass -le 3 -and $pendingServices.Count -gt 0; $pass++) {
    $nextPendingServices = @()
    foreach ($service in $pendingServices) {
        try {
            $serviceController = Get-Service -Name $service.Name -ErrorAction Stop
            if ($serviceController.Status -ne 'Stopped') {
                Stop-Service -Name $service.Name -ErrorAction Stop
                $serviceController.Refresh()
                $serviceController.WaitForStatus('Stopped', [TimeSpan]::FromSeconds(5))
            }
            $disabledServices++
            Write-VainConnectivityLog ("Disabled service: {0} ({1})" -f $service.Name, $service.DisplayName)
        } catch {
            $current = Get-Service -Name $service.Name -ErrorAction SilentlyContinue
            if ($current -and $current.Status -eq 'Stopped') {
                $disabledServices++
                Write-VainConnectivityLog ("Stopped service: {0} ({1})" -f $service.Name, $service.DisplayName)
            } else {
                $nextPendingServices += $service
            }
        }
    }
    $pendingServices = @($nextPendingServices)
    if ($pendingServices.Count -gt 0) { Start-Sleep -Milliseconds 250 }
}

foreach ($service in $pendingServices) {
    $failures++
    $current = Get-Service -Name $service.Name -ErrorAction SilentlyContinue
    $currentState = if ($current) { [string]$current.Status } else { 'Missing' }
    Write-VainConnectivityLog ("Could not stop targeted service {0}; current state: {1}. It was not force-stopped." -f $service.Name, $currentState) 'WARN'
}

# Configure remaining active physical Ethernet NICs only. Wireless/WAN and virtual NICs
# are already disabled or excluded above, so this never changes their DNS configuration.
try {
    Set-Service -Name 'Dhcp' -StartupType Automatic -ErrorAction Stop
    Start-Service -Name 'Dhcp' -ErrorAction Stop
} catch {
    $failures++
    Write-VainConnectivityLog ("Could not enable/start DHCP Client service: " + $_.Exception.Message) 'WARN'
}

$networkApplied = 0
try {
    $remainingPhysicalAdapters = @(Get-NetAdapter -IncludeHidden -ErrorAction Stop |
        Where-Object {
            $_.HardwareInterface -and $_.Status -eq 'Up' -and
            (([string]$_.Name + ' ' + [string]$_.InterfaceDescription) -notmatch '(?i)Wi-?Fi|Wireless|WLAN|802\.11|WWAN|Cellular|Mobile Broadband|Bluetooth|WAN Miniport|vEthernet|Hyper-V Virtual|VPN|TAP|TUN|WireGuard|Loopback')
        })
    foreach ($adapter in $remainingPhysicalAdapters) {
        try {
            $configuration = Get-CimInstance -ClassName Win32_NetworkAdapterConfiguration -Filter ("InterfaceIndex = {0}" -f [int]$adapter.ifIndex) -ErrorAction Stop
            if (-not $configuration) { throw 'Network adapter configuration was not found.' }
            Invoke-VainWmiMethod -Instance $configuration -Method 'EnableDHCP' | Out-Null
            $configuration = Get-CimInstance -ClassName Win32_NetworkAdapterConfiguration -Filter ("InterfaceIndex = {0}" -f [int]$adapter.ifIndex) -ErrorAction Stop
            Invoke-VainWmiMethod -Instance $configuration -Method 'SetTcpipNetbios' -Arguments @{ TcpipNetbiosOptions = [uint32]2 } | Out-Null
            Set-DnsClientServerAddress -InterfaceIndex ([uint32]$adapter.ifIndex) -ServerAddresses @('94.140.14.14','94.140.14.15') -ErrorAction Stop
            Set-DnsClient -InterfaceIndex ([uint32]$adapter.ifIndex) -RegisterThisConnectionsAddress $true -UseSuffixWhenRegistering $true -ErrorAction Stop

            $verifyInterface = Get-NetIPInterface -InterfaceIndex ([uint32]$adapter.ifIndex) -AddressFamily IPv4 -ErrorAction Stop
            $verifyDns = @(Get-DnsClientServerAddress -InterfaceIndex ([uint32]$adapter.ifIndex) -AddressFamily IPv4 -ErrorAction Stop | Select-Object -ExpandProperty ServerAddresses)
            $verifyConfig = Get-CimInstance -ClassName Win32_NetworkAdapterConfiguration -Filter ("InterfaceIndex = {0}" -f [int]$adapter.ifIndex) -ErrorAction Stop
            if ([string]$verifyInterface.Dhcp -ne 'Enabled') { throw 'IPv4 DHCP read-back verification failed.' }
            if (@($verifyDns | Where-Object { $_ -in @('94.140.14.14','94.140.14.15') }).Count -ne 2) { throw 'DNS server read-back verification failed.' }
            if ([int]$verifyConfig.TcpipNetbiosOptions -ne 2) { throw 'NetBIOS-over-TCP/IP read-back verification failed.' }

            # Disable NIC selective sleep/low-power coalescing only where the driver exposes
            # these supported NetAdapter properties; preserve Wake-on-LAN and other offloads.
            try {
                Disable-NetAdapterPowerManagement -Name $adapter.Name -DeviceSleepOnDisconnect -SelectiveSuspend -D0PacketCoalescing -NoRestart -Confirm:$false -ErrorAction Stop | Out-Null
            } catch {
                Write-VainConnectivityLog ("NIC power-management properties not supported or not changeable on {0}: {1}" -f $adapter.Name,$_.Exception.Message) 'WARN'
            }
            try {
                $rssCurrent = Get-NetAdapterRss -Name $adapter.Name -ErrorAction Stop | Select-Object -First 1
                if ($rssCurrent -and -not [bool]$rssCurrent.Enabled) {
                    Set-NetAdapterRss -Name $adapter.Name -Enabled $true -NoRestart -Confirm:$false -ErrorAction Stop | Out-Null
                }
            } catch {
                Write-VainConnectivityLog ("RSS enablement not supported or not changeable on {0}: {1}" -f $adapter.Name,$_.Exception.Message) 'WARN'
            }
            $networkApplied++
            Write-VainConnectivityLog ("Configured {0}: DHCP, AdGuard DNS, NetBIOS disabled, DNS suffix registration enabled." -f $adapter.Name)
        } catch {
            $failures++
            Write-VainConnectivityLog ("Could not configure Ethernet adapter {0}: {1}" -f $adapter.Name,$_.Exception.Message) 'WARN'
        }
    }
} catch {
    $failures++
    Write-VainConnectivityLog ("Could not enumerate active physical Ethernet adapters: " + $_.Exception.Message) 'WARN'
}
if ($networkApplied -eq 0) {
    Write-VainConnectivityLog 'No active physical Ethernet adapter was found; DHCP/DNS/NetBIOS policy was not applied.' 'WARN'
}

Write-VainConnectivityLog ("Lockdown finished: adapters={0}, PnP devices={1}, services={2}, warnings={3}" -f $disabledAdapters, $disabledDevices, $disabledServices, $failures)
Write-VainConnectivityLog ('Restore command: powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -Restore')
Write-VainConnectivityLog 'Driver binaries and DriverStore packages are preserved; targeted optional PnP device instances are disabled, not uninstalled.'
Write-VainConnectivityLog 'Preserving platform-critical kernel drivers: ACPI/thermal (acpipagr, acpidev, acpipmi, acpitime, acpiex, wmiacpi), DPTF/Intel power and thermal (dptf_acp, dptf_cpu, esif_if, intelpmax, heci), battery/charging (battc, cmbatt, ucmucsiacpiclient), multimedia scheduling (mmcss), composite/user-mode driver buses (compositebus, umbus), Hyper-V core (vid), and NDIS virtual/network infrastructure.'
Write-VainConnectivityLog 'Smart-card, RDP, VMIC, BTH/Bluetooth, camera, microphone, Thunderbolt/USB4 and Intel Display Audio PnP instances are disabled selectively; shared software-component devices and driver services are not blanket-disabled.'
Write-VainConnectivityLog 'Windows Defender Firewall, Base Filtering Engine, Defender, Code Integrity, Secure Boot, UAC, TCP/IP, DNS, DHCP and core audio/storage/USB devices remain enabled.'
Write-VainConnectivityLog 'The IPv6 mask disables host interface functionality, not the Windows internal IPv6 loopback/core stack; do not disable Tcpip6.sys or the shared IP Helper service.'

if ($failures -gt 0) {
    Write-VainConnectivityLog ("Some targets could not be disabled. Review $logFile") 'WARN'
    exit 1
}

exit 0
