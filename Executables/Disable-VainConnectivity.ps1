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

function Write-VainConnectivityLog {
    param([string]$Message, [string]$Level = 'INFO')
    $line = '[{0}] [{1}] {2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Level, $Message
    Write-Host $line
    try { Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8 } catch {}
}

function Test-VainAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Save-VainConnectivityState {
    param($State)
    $tempFile = $stateFile + '.tmp'
    $json = $State | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($tempFile, $json, [System.Text.UTF8Encoding]::new($false))
    Move-Item -LiteralPath $tempFile -Destination $stateFile -Force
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

New-Item -Path $stateRoot -ItemType Directory -Force | Out-Null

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

    $archive = Join-Path $stateRoot ('state.restored-{0}.json' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Move-Item -LiteralPath $stateFile -Destination $archive -Force
    if ($restoreFailures -eq 0) {
        Write-VainConnectivityLog ("Connectivity restore completed. Original state archived at $archive")
        exit 0
    }

    Write-VainConnectivityLog ("Connectivity restore completed with $restoreFailures warning(s). See $logFile") 'WARN'
    exit 1
}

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
        if ($class -match '(?i)^(SDHost|SD|SDStorageClass)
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
    'FrameServer', 'FrameServerMonitor'
)
$serviceCandidates = @()
try {
    $allServices = @(Get-CimInstance -ClassName Win32_Service -ErrorAction Stop)
    foreach ($service in $allServices) {
        $isNamedTarget = $serviceNames -contains [string]$service.Name
        $isBluetoothUserService = [string]$service.Name -like 'BluetoothUserService_*'
        $isPrintUserService = [string]$service.Name -like 'PrintWorkflowUserSvc_*'
        if (($isNamedTarget -or $isBluetoothUserService -or $isPrintUserService) -and -not $knownServiceNames.ContainsKey([string]$service.Name)) {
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

# Merge only new entries into the original snapshot, then flush it before changes.
$state.Devices = @(@($state.Devices) + $deviceCandidates)
$state.Adapters = @(@($state.Adapters) + $adapterCandidates)
$state.Services = @(@($state.Services) + $serviceCandidates)
try {
    Save-VainConnectivityState -State $state
} catch {
    Write-VainConnectivityLog ("Could not save restore state; refusing to disable connectivity: " + $_.Exception.Message) 'ERROR'
    exit 1
}

$failures = 0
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

Write-VainConnectivityLog ("Lockdown finished: adapters={0}, PnP devices={1}, services={2}, warnings={3}" -f $disabledAdapters, $disabledDevices, $disabledServices, $failures)
Write-VainConnectivityLog ('Restore command: powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -Restore')
Write-VainConnectivityLog 'Driver binaries and DriverStore packages are preserved; only adapter devices and targeted services are disabled.'
Write-VainConnectivityLog 'Wired network adapters and core Windows networking services were not targeted.'

if ($failures -gt 0) {
    Write-VainConnectivityLog ("Some targets could not be disabled. Review $logFile") 'WARN'
    exit 1
}

exit 0
 -or
            $name -match '(?i)SD Host Controller|Card Reader|Cardreader|Secure Digital|SD/MMC|MMC/SD|Memory Card|UHS[- ]?[I1]|ExpressCard|Multi[- ]Card') {
            $category = 'SD / Memory Card Reader'
        } elseif ($class -match '(?i)^(Printer|PrintQueue)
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
    'SharedAccess', 'icssvc'
)
$serviceCandidates = @()
try {
    $allServices = @(Get-CimInstance -ClassName Win32_Service -ErrorAction Stop)
    foreach ($service in $allServices) {
        $isNamedTarget = $serviceNames -contains [string]$service.Name
        $isBluetoothUserService = [string]$service.Name -like 'BluetoothUserService_*'
        if (($isNamedTarget -or $isBluetoothUserService) -and -not $knownServiceNames.ContainsKey([string]$service.Name)) {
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

# Merge only new entries into the original snapshot, then flush it before changes.
$state.Devices = @(@($state.Devices) + $deviceCandidates)
$state.Adapters = @(@($state.Adapters) + $adapterCandidates)
$state.Services = @(@($state.Services) + $serviceCandidates)
try {
    Save-VainConnectivityState -State $state
} catch {
    Write-VainConnectivityLog ("Could not save restore state; refusing to disable connectivity: " + $_.Exception.Message) 'ERROR'
    exit 1
}

$failures = 0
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

Write-VainConnectivityLog ("Lockdown finished: adapters={0}, PnP devices={1}, services={2}, warnings={3}" -f $disabledAdapters, $disabledDevices, $disabledServices, $failures)
Write-VainConnectivityLog ('Restore command: powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -Restore')
Write-VainConnectivityLog 'Driver binaries and DriverStore packages are preserved; only adapter devices and targeted services are disabled.'
Write-VainConnectivityLog 'Wired network adapters and core Windows networking services were not targeted.'

if ($failures -gt 0) {
    Write-VainConnectivityLog ("Some targets could not be disabled. Review $logFile") 'WARN'
    exit 1
}

exit 0
 -or
            $name -match '(?i)Printer|Print Queue|Microsoft Print to PDF|Microsoft XPS Document Writer') {
            $category = 'Printer / Print Queue'
        } elseif ($name -match '(?i)Thunderbolt|USB4') {
            $category = 'Thunderbolt / USB4'
        } elseif ($class -match '(?i)^Camera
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
    'SharedAccess', 'icssvc'
)
$serviceCandidates = @()
try {
    $allServices = @(Get-CimInstance -ClassName Win32_Service -ErrorAction Stop)
    foreach ($service in $allServices) {
        $isNamedTarget = $serviceNames -contains [string]$service.Name
        $isBluetoothUserService = [string]$service.Name -like 'BluetoothUserService_*'
        if (($isNamedTarget -or $isBluetoothUserService) -and -not $knownServiceNames.ContainsKey([string]$service.Name)) {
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

# Merge only new entries into the original snapshot, then flush it before changes.
$state.Devices = @(@($state.Devices) + $deviceCandidates)
$state.Adapters = @(@($state.Adapters) + $adapterCandidates)
$state.Services = @(@($state.Services) + $serviceCandidates)
try {
    Save-VainConnectivityState -State $state
} catch {
    Write-VainConnectivityLog ("Could not save restore state; refusing to disable connectivity: " + $_.Exception.Message) 'ERROR'
    exit 1
}

$failures = 0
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

Write-VainConnectivityLog ("Lockdown finished: adapters={0}, PnP devices={1}, services={2}, warnings={3}" -f $disabledAdapters, $disabledDevices, $disabledServices, $failures)
Write-VainConnectivityLog ('Restore command: powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -Restore')
Write-VainConnectivityLog 'Driver binaries and DriverStore packages are preserved; only adapter devices and targeted services are disabled.'
Write-VainConnectivityLog 'Wired network adapters and core Windows networking services were not targeted.'

if ($failures -gt 0) {
    Write-VainConnectivityLog ("Some targets could not be disabled. Review $logFile") 'WARN'
    exit 1
}

exit 0
 -or
            $name -match '(?i)Webcam|Integrated Camera|IR Camera|Front Camera|Rear Camera|USB Camera|Camera Module') {
            $category = 'Camera'
        } elseif ($name -match '(?i)Microphone|Mic Array|\bMic\b') {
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
    'SharedAccess', 'icssvc'
)
$serviceCandidates = @()
try {
    $allServices = @(Get-CimInstance -ClassName Win32_Service -ErrorAction Stop)
    foreach ($service in $allServices) {
        $isNamedTarget = $serviceNames -contains [string]$service.Name
        $isBluetoothUserService = [string]$service.Name -like 'BluetoothUserService_*'
        if (($isNamedTarget -or $isBluetoothUserService) -and -not $knownServiceNames.ContainsKey([string]$service.Name)) {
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

# Merge only new entries into the original snapshot, then flush it before changes.
$state.Devices = @(@($state.Devices) + $deviceCandidates)
$state.Adapters = @(@($state.Adapters) + $adapterCandidates)
$state.Services = @(@($state.Services) + $serviceCandidates)
try {
    Save-VainConnectivityState -State $state
} catch {
    Write-VainConnectivityLog ("Could not save restore state; refusing to disable connectivity: " + $_.Exception.Message) 'ERROR'
    exit 1
}

$failures = 0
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

Write-VainConnectivityLog ("Lockdown finished: adapters={0}, PnP devices={1}, services={2}, warnings={3}" -f $disabledAdapters, $disabledDevices, $disabledServices, $failures)
Write-VainConnectivityLog ('Restore command: powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -Restore')
Write-VainConnectivityLog 'Driver binaries and DriverStore packages are preserved; only adapter devices and targeted services are disabled.'
Write-VainConnectivityLog 'Wired network adapters and core Windows networking services were not targeted.'

if ($failures -gt 0) {
    Write-VainConnectivityLog ("Some targets could not be disabled. Review $logFile") 'WARN'
    exit 1
}

exit 0
