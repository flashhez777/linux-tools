#requires -Version 5.1
[CmdletBinding()]
param(
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
$Root = Join-Path $env:ProgramData 'FLASH\IPv6AutomaticNetwork'
$LogFile = Join-Path $Root 'IPv6AutomaticNetwork.log'
$script:RebootRequired = $false

function Write-Log {
    param(
        [Parameter(Mandatory)]
        [string]$Message,
        [ValidateSet('INFO', 'WARN', 'ERROR')]
        [string]$Level = 'INFO'
    )

    $line = '[{0}] [{1}] {2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Level, $Message
    Write-Host $line

    if (-not $ValidateOnly) {
        try {
            New-Item -ItemType Directory -Path $Root -Force | Out-Null
            Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
        }
        catch {
            Write-Warning "Could not write the FLASH network log: $($_.Exception.Message)"
        }
    }
}

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-EligibleNetworkAdapters {
    $presentAdapters = @(
        Get-NetAdapter -IncludeHidden -ErrorAction Stop |
            Where-Object {
                $_.Status.ToString() -ne 'Not Present' -and
                $_.ifIndex -gt 0 -and
                $_.Name -notmatch '(?i)loopback' -and
                $_.InterfaceDescription -notmatch '(?i)loopback'
            } |
            Sort-Object -Property ifIndex, Name
    )

    $eligibleAdapters = @()
    foreach ($adapter in $presentAdapters) {
        # Get-NetAdapter also lists extension/miniport devices that do not
        # expose an IPv4 or IPv6 interface. They cannot be configured with
        # NetTCPIP and must not be counted as failed network interfaces.
        $ipInterfaces = @(
            Get-NetIPInterface -InterfaceIndex ([int]$adapter.ifIndex) -ErrorAction SilentlyContinue
        )

        if ($ipInterfaces.Count -eq 0) {
            Write-Log "Skipping adapter '$($adapter.Name)' (ifIndex $($adapter.ifIndex)): no IPv4 or IPv6 interface is registered."
            continue
        }

        $eligibleAdapters += $adapter
    }

    return @($eligibleAdapters)
}

function Get-IPv6AdapterBindings {
    param(
        [Parameter(Mandatory)]
        $Adapter
    )

    $interfaceDescription = [string]$Adapter.InterfaceDescription
    if ([string]::IsNullOrWhiteSpace($interfaceDescription)) {
        return @()
    }

    @(
        Get-NetAdapterBinding -InterfaceDescription $interfaceDescription -ComponentID 'ms_tcpip6' -IncludeHidden -ErrorAction Stop |
            Where-Object { [string]$_.Name -eq [string]$Adapter.Name }
    )
}

function Invoke-Netsh {
    param(
        [Parameter(Mandatory)]
        [string[]]$Arguments
    )

    $output = & "$env:SystemRoot\System32\netsh.exe" @Arguments 2>&1
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        $details = ($output | Out-String).Trim()
        throw "netsh $($Arguments -join ' ') failed with exit code $exitCode. $details"
    }
}

function Enable-IPv6SystemComponents {
    $parametersPath = 'HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters'
    $disabledComponents = $null

    if (Test-Path -LiteralPath $parametersPath) {
        $parameters = Get-ItemProperty -LiteralPath $parametersPath -ErrorAction Stop
        $value = $parameters.PSObject.Properties['DisabledComponents']
        if ($null -ne $value) {
            $disabledComponents = $value.Value
        }
    }

    if ($null -eq $disabledComponents) {
        Write-Log 'IPv6 DisabledComponents override is absent; Windows default keeps IPv6 components enabled.'
        return
    }

    if ([int64]$disabledComponents -ne 0) {
        New-Item -Path $parametersPath -Force | Out-Null
        New-ItemProperty -LiteralPath $parametersPath -Name 'DisabledComponents' -PropertyType DWord -Value 0 -Force | Out-Null
        $script:RebootRequired = $true
        Write-Log 'Reset the system-wide IPv6 DisabledComponents mask to 0 (all native IPv6 components enabled). A Windows restart is required for this registry change to take effect.' 'WARN'
    }
    else {
        Write-Log 'System-wide IPv6 DisabledComponents is already 0; no registry change is required.'
    }
}


function Get-AdapterIPInterfaces {
    param(
        [Parameter(Mandatory)]
        $Adapter
    )

    $interfaceIndex = [int]$Adapter.ifIndex
    $ipv4Interfaces = @()
    $ipv6Interfaces = @()

    try {
        $ipv4Interfaces = @(Get-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -ErrorAction Stop)
    }
    catch {
        Write-Log "IPv4 interface query failed for '$($Adapter.Name)': $($_.Exception.Message)" 'WARN'
    }

    try {
        $ipv6Interfaces = @(Get-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -ErrorAction Stop)
    }
    catch {
        Write-Log "IPv6 interface query failed for '$($Adapter.Name)': $($_.Exception.Message)" 'WARN'
    }

    [pscustomobject]@{
        IPv4 = $ipv4Interfaces
        IPv6 = $ipv6Interfaces
    }
}

function Invoke-AdapterSetting {
    param(
        [Parameter(Mandatory)]
        [string]$AdapterName,
        [Parameter(Mandatory)]
        [string]$Operation,
        [Parameter(Mandatory)]
        [scriptblock]$Action
    )

    Write-Log "Configuring $Operation on '$AdapterName'."
    try {
        & $Action | Out-Null
        return $true
    }
    catch {
        Write-Log "$Operation failed on '$AdapterName': $($_.Exception.Message)" 'WARN'
        return $false
    }
}

function Set-AdapterIPv4Configuration {
    param(
        [Parameter(Mandatory)]
        $Adapter
    )

    $interfaceIndex = [int]$Adapter.ifIndex
    $adapterName = [string]$Adapter.Name

    Write-Log "Configuring IPv4 DHCP on '$adapterName'."
    Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -Dhcp Enabled -ErrorAction Stop

    foreach ($policyStore in @('ActiveStore', 'PersistentStore')) {
        Write-Log "Cleaning IPv4 static addresses and default routes from '$adapterName' ($policyStore)."
        $manualIPv4Addresses = @(
            Get-NetIPAddress -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -PolicyStore $policyStore -ErrorAction SilentlyContinue |
                Where-Object {
                    [string]$_.PrefixOrigin -eq 'Manual' -and
                    $_.IPAddress -notmatch '^(?i)127\.'
                }
        )

        foreach ($address in $manualIPv4Addresses) {
            Remove-NetIPAddress -InterfaceIndex $interfaceIndex -IPAddress $address.IPAddress -PolicyStore $policyStore -Confirm:$false -ErrorAction Stop
            Write-Log "Removed manually configured IPv4 address $($address.IPAddress)/$($address.PrefixLength) from '$adapterName' ($policyStore)."
        }

        $manualIPv4DefaultRoutes = @(
            Get-NetRoute -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0' -PolicyStore $policyStore -ErrorAction SilentlyContinue |
                Where-Object { [string]$_.Protocol -eq 'NetMgmt' }
        )

        foreach ($route in $manualIPv4DefaultRoutes) {
            Remove-NetRoute -InterfaceIndex $interfaceIndex -DestinationPrefix '0.0.0.0/0' -NextHop $route.NextHop -PolicyStore $policyStore -Confirm:$false -ErrorAction Stop
            Write-Log "Removed manually configured IPv4 default route via $($route.NextHop) from '$adapterName' ($policyStore)."
        }
    }

    Write-Log "Verifying IPv4 DHCP on '$adapterName'."
    $ipv4 = Get-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -ErrorAction Stop
    if ([string]$ipv4.Dhcp -ne 'Enabled') {
        throw "IPv4 DHCP could not be verified on '$adapterName'."
    }
}

# IPv6 has its own DHCPv6 state. Router Advertisements provide SLAAC addressing and the IPv6 default route.
function Set-AdapterIPv6Configuration {
    param(
        [Parameter(Mandatory)]
        $Adapter
    )

    $interfaceIndex = [int]$Adapter.ifIndex
    $adapterName = [string]$Adapter.Name
    $failedSettings = New-Object 'System.Collections.Generic.List[string]'

    Write-Log "Checking IPv6 protocol binding on '$adapterName'."
    $bindings = @(Get-IPv6AdapterBindings -Adapter $Adapter)
    if ($bindings.Count -eq 0) {
        throw "No IPv6 protocol binding (ms_tcpip6) was found for '$adapterName' ($($Adapter.InterfaceDescription))."
    }

    $disabledBindings = @($bindings | Where-Object { -not $_.Enabled })
    if ($disabledBindings.Count -gt 0) {
        Enable-NetAdapterBinding -InputObject $disabledBindings -Confirm:$false -ErrorAction Stop
    }

    $bindings = @(Get-IPv6AdapterBindings -Adapter $Adapter)
    if ($bindings.Count -eq 0 -or @($bindings | Where-Object { -not $_.Enabled }).Count -gt 0) {
        throw "The IPv6 protocol binding (ms_tcpip6) remains disabled or unavailable on '$adapterName'."
    }

    $ipv6Interfaces = @(Get-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -ErrorAction SilentlyContinue)
    if ($ipv6Interfaces.Count -eq 0) {
        throw "IPv6 binding is enabled, but Windows has not registered an IPv6 IP interface for '$adapterName'."
    }

    if (-not (Invoke-AdapterSetting -AdapterName $adapterName -Operation 'IPv6 DHCPv6' -Action {
        Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -Dhcp Enabled -ErrorAction Stop
    })) {
        $failedSettings.Add('DHCPv6')
    }

    if (-not (Invoke-AdapterSetting -AdapterName $adapterName -Operation 'IPv6 Router Discovery' -Action {
        Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -RouterDiscovery Enabled -ErrorAction Stop
    })) {
        $failedSettings.Add('Router Discovery')
    }

    if (-not (Invoke-AdapterSetting -AdapterName $adapterName -Operation 'IPv6 managed-address configuration' -Action {
        Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -ManagedAddressConfiguration Enabled -ErrorAction Stop
    })) {
        $failedSettings.Add('ManagedAddressConfiguration')
    }

    if (-not (Invoke-AdapterSetting -AdapterName $adapterName -Operation 'IPv6 other-stateful configuration' -Action {
        Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -OtherStatefulConfiguration Enabled -ErrorAction Stop
    })) {
        $failedSettings.Add('OtherStatefulConfiguration')
    }

    Write-Log "Verifying IPv6 DHCPv6 and Router Discovery on '$adapterName'."
    try {
        $ipv6 = Get-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -ErrorAction Stop
        if ([string]$ipv6.Dhcp -ne 'Enabled') { $failedSettings.Add('DHCPv6 verification') }
        if ([string]$ipv6.RouterDiscovery -ne 'Enabled') { $failedSettings.Add('Router Discovery verification') }
        if ([string]$ipv6.ManagedAddressConfiguration -ne 'Enabled') { $failedSettings.Add('Managed-address verification') }
        if ([string]$ipv6.OtherStatefulConfiguration -ne 'Enabled') { $failedSettings.Add('Other-stateful verification') }
    }
    catch {
        $failedSettings.Add("IPv6 verification: $($_.Exception.Message)")
    }

    # RDNSS (RFC 6106) support is optional and independent of core DHCPv6/RA configuration.
    if ([Environment]::OSVersion.Version.Build -ge 16299) {
        try {
            Invoke-Netsh -Arguments @(
                'interface', 'ipv6', 'set', 'interface',
                "interface=$interfaceIndex",
                'rabaseddnsconfig=enabled',
                'store=persistent'
            )
        }
        catch {
            Write-Log "RA-based DNS setting could not be applied to '$adapterName': $($_.Exception.Message)" 'WARN'
        }
    }
    else {
        Write-Log "This Windows build does not expose RA-based DNS configuration; DHCPv6-provided DNS remains enabled on '$adapterName'." 'WARN'
    }

    foreach ($policyStore in @('ActiveStore', 'PersistentStore')) {
        Write-Log "Cleaning IPv6 static addresses and default routes from '$adapterName' ($policyStore)."
        $manualIPv6Addresses = @(
            Get-NetIPAddress -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -PolicyStore $policyStore -ErrorAction SilentlyContinue |
                Where-Object {
                    [string]$_.PrefixOrigin -eq 'Manual' -and
                    $_.IPAddress -ne '::1' -and
                    $_.IPAddress -notmatch '^(?i)fe80:'
                }
        )

        foreach ($address in $manualIPv6Addresses) {
            Remove-NetIPAddress -InterfaceIndex $interfaceIndex -IPAddress $address.IPAddress -PolicyStore $policyStore -Confirm:$false -ErrorAction Stop
            Write-Log "Removed manually configured IPv6 address $($address.IPAddress)/$($address.PrefixLength) from '$adapterName' ($policyStore)."
        }

        $manualIPv6DefaultRoutes = @(
            Get-NetRoute -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -DestinationPrefix '::/0' -PolicyStore $policyStore -ErrorAction SilentlyContinue |
                Where-Object { [string]$_.Protocol -eq 'NetMgmt' }
        )

        foreach ($route in $manualIPv6DefaultRoutes) {
            Remove-NetRoute -InterfaceIndex $interfaceIndex -DestinationPrefix '::/0' -NextHop $route.NextHop -PolicyStore $policyStore -Confirm:$false -ErrorAction Stop
            Write-Log "Removed manually configured IPv6 default route via $($route.NextHop) from '$adapterName' ($policyStore)."
        }
    }

    if ($failedSettings.Count -gt 0) {
        Write-Log ("IPv6 configuration on '{0}' is partial. Unavailable or unverified settings: {1}" -f $adapterName, ($failedSettings -join ', ')) 'WARN'
        return $false
    }

    return $true
}

function Set-AdapterAutomaticDNS {
    param(
        [Parameter(Mandatory)]
        $Adapter
    )

    Write-Log "Resetting DNS servers to automatic DHCP/RA configuration on '$($Adapter.Name)'."
    Set-DnsClientServerAddress -InterfaceIndex ([int]$Adapter.ifIndex) -ResetServerAddresses -ErrorAction Stop
}

try {
    Write-Host ''
    Write-Host '============================================================'
    Write-Host ' FLASH - IPv6 and Automatic Network Configuration'
    Write-Host '============================================================'
    Write-Host ''

    $adapters = @(Get-EligibleNetworkAdapters)
    if ($adapters.Count -eq 0) {
        throw 'No present, non-loopback adapters with an IPv4 or IPv6 interface were found.'
    }

    if ($ValidateOnly) {
        Write-Log "Validation only: discovered $($adapters.Count) present TCP/IP-capable adapter(s). No settings will be changed."
        foreach ($adapter in $adapters) {
            $bindingStatus = 'Unavailable'
            $ipv4Status = 'Unknown'
            $ipv6Status = 'Unknown'

            try {
                $bindings = @(Get-IPv6AdapterBindings -Adapter $adapter)
                if ($bindings.Count -gt 0) {
                    if (@($bindings | Where-Object { -not $_.Enabled }).Count -eq 0) {
                        $bindingStatus = 'Enabled'
                    }
                    else {
                        $bindingStatus = 'Disabled'
                    }
                }
            }
            catch {
                $bindingStatus = 'Query failed: ' + $_.Exception.Message
            }

            try {
                $ipv4State = Get-NetIPInterface -InterfaceIndex ([int]$adapter.ifIndex) -AddressFamily IPv4 -ErrorAction Stop
                $ipv4Status = [string]$ipv4State.Dhcp
            }
            catch {
                $ipv4Status = 'Unavailable'
            }

            try {
                $ipv6State = Get-NetIPInterface -InterfaceIndex ([int]$adapter.ifIndex) -AddressFamily IPv6 -ErrorAction Stop
                $ipv6Status = [string]$ipv6State.Dhcp
            }
            catch {
                $ipv6Status = 'Unavailable'
            }

            Write-Log ("Would configure: {0} (ifIndex {1}, status {2}; IPv6 binding: {3}; IPv4 DHCP: {4}; IPv6 DHCP: {5})" -f $adapter.Name, $adapter.ifIndex, $adapter.Status, $bindingStatus, $ipv4Status, $ipv6Status)
        }
        Write-Log 'Plan: enable ms_tcpip6; enable IPv4 DHCP and remove manual IPv4 addresses/default gateways; enable IPv6 DHCPv6/Router Discovery; reset DNS; preserve link-local IPv6 addresses.'
        exit 0
    }

    if (-not (Test-IsAdministrator)) {
        throw 'Administrator privileges are required. Run Enable-IPv6-Automatic-Network.bat.'
    }

    New-Item -ItemType Directory -Path $Root -Force | Out-Null
    Write-Log "Starting automatic network repair for $($adapters.Count) present adapter(s)."

    # DHCP Client is required for automatic IPv4 and DHCPv6 configuration.
    Set-Service -Name 'Dhcp' -StartupType Automatic -ErrorAction Stop
    $dhcpService = Get-Service -Name 'Dhcp' -ErrorAction Stop
    if ($dhcpService.Status -ne 'Running') {
        Start-Service -Name 'Dhcp' -ErrorAction Stop
    }

    Enable-IPv6SystemComponents


    $results = New-Object 'System.Collections.Generic.List[object]'
    foreach ($adapter in $adapters) {
        $adapterName = [string]$adapter.Name
        $ipInterfaces = Get-AdapterIPInterfaces -Adapter $adapter
        $ipv4Status = 'Unavailable'
        $ipv6Status = 'Unavailable'
        $dnsStatus = 'Not attempted'
        $ipv4Succeeded = $false
        $ipv6Succeeded = $false
        $adapterIssues = New-Object 'System.Collections.Generic.List[string]'

        if (@($ipInterfaces.IPv4).Count -gt 0) {
            try {
                Set-AdapterIPv4Configuration -Adapter $adapter
                $ipv4Status = 'Success'
                $ipv4Succeeded = $true
            }
            catch {
                $ipv4Status = 'Failed'
                $adapterIssues.Add("IPv4: $($_.Exception.Message)")
                Write-Log "IPv4 configuration failed on '$adapterName': $($_.Exception.Message)" 'ERROR'
            }
        }
        else {
            Write-Log "Skipping IPv4 configuration on '$adapterName': no IPv4 IP interface is registered." 'WARN'
        }

        try {
            $ipv6Succeeded = Set-AdapterIPv6Configuration -Adapter $adapter
            if ($ipv6Succeeded) {
                $ipv6Status = 'Success'
            }
            else {
                $ipv6Status = 'Partial'
                $adapterIssues.Add('One or more IPv6 settings could not be applied or verified.')
            }
        }
        catch {
            $message = $_.Exception.Message
            if ($message -match 'has not registered an IPv6 IP interface') {
                $ipv6Status = 'Unavailable'
                Write-Log "Skipping IPv6 configuration on '$adapterName': $message" 'WARN'
            }
            else {
                $ipv6Status = 'Failed'
                $adapterIssues.Add("IPv6: $message")
                Write-Log "IPv6 configuration failed on '$adapterName': $message" 'ERROR'
            }
        }

        if ($ipv4Succeeded -or $ipv6Succeeded) {
            try {
                Set-AdapterAutomaticDNS -Adapter $adapter
                $dnsStatus = 'Success'
            }
            catch {
                $dnsStatus = 'Failed'
                $adapterIssues.Add("DNS: $($_.Exception.Message)")
                Write-Log "DNS configuration failed on '$adapterName': $($_.Exception.Message)" 'ERROR'
            }
        }

        $status = 'Success'
        if ($adapterIssues.Count -gt 0) {
            if ($ipv4Succeeded -or $ipv6Succeeded) {
                $status = 'Partial'
            }
            else {
                $status = 'Failed'
            }
        }

        if ($status -eq 'Success') {
            Write-Log "Verified automatic network configuration on '$adapterName' (IPv4: $ipv4Status; IPv6: $ipv6Status; DNS: $dnsStatus)."
        }
        else {
            Write-Log "Adapter '$adapterName' completed with status $status (IPv4: $ipv4Status; IPv6: $ipv6Status; DNS: $dnsStatus)."
        }

        $results.Add([pscustomobject]@{
            Adapter = $adapterName
            IPv4 = $ipv4Status
            IPv6 = $ipv6Status
            DNS = $dnsStatus
            Status = $status
            Error = ($adapterIssues -join '; ')
        })
    }

    Write-Log 'Windows DHCP Client will acquire or renew leases automatically after the interface DHCP settings are enabled. No forced per-adapter ipconfig renewal is issued.'
    & "$env:SystemRoot\System32\ipconfig.exe" /flushdns | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Write-Log 'DNS cache flush reported a non-zero exit code.' 'WARN'
    }

    Write-Host ''
    Write-Host '==================== ADAPTER RESULTS ====================='
    $results | Format-Table -AutoSize | Out-Host
    $successCount = @($results | Where-Object { $_.Status -eq 'Success' }).Count
    $partialCount = @($results | Where-Object { $_.Status -eq 'Partial' }).Count
    $failedCount = @($results | Where-Object { $_.Status -eq 'Failed' }).Count
    Write-Log ("Completed: {0} succeeded, {1} partial, {2} failed." -f $successCount, $partialCount, $failedCount)

    if ($script:RebootRequired) {
        Write-Log 'Restart Windows to apply the system-wide IPv6 DisabledComponents change.' 'WARN'
    }

    if ($failedCount -gt 0 -or $partialCount -gt 0) {
        Write-Log "One or more adapters could not be fully configured. Review $LogFile." 'ERROR'
        exit 1
    }

    Write-Log 'Automatic network configuration completed. IPv6 connectivity still depends on router and ISP IPv6 support.'
    exit 0
}
catch {
    Write-Log $_.Exception.Message 'ERROR'
    exit 1
}
