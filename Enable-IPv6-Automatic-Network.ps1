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
    @(
        Get-NetAdapter -IncludeHidden -ErrorAction Stop |
            Where-Object {
                $_.Status.ToString() -ne 'Not Present' -and
                $_.ifIndex -gt 0 -and
                $_.Name -notmatch '(?i)loopback' -and
                $_.InterfaceDescription -notmatch '(?i)loopback'
            } |
            Sort-Object -Property ifIndex, Name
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

function Set-AdapterAutomaticNetworkConfiguration {
    param(
        [Parameter(Mandatory)]
        $Adapter
    )

    $interfaceIndex = [int]$Adapter.ifIndex
    $adapterName = [string]$Adapter.Name
    Write-Log "Processing adapter '$adapterName' (ifIndex $interfaceIndex)."

    # Adapter aliases can contain literal wildcard characters (for example,
    # "Local Area Connection* 1"). Get-NetAdapterBinding -Name interprets those
    # characters as wildcard syntax. Query by the non-wildcard interface
    # description, then select the exact adapter alias in PowerShell.
    $interfaceDescription = [string]$Adapter.InterfaceDescription
    if ([string]::IsNullOrWhiteSpace($interfaceDescription)) {
        throw "Adapter '$adapterName' has no interface description; its IPv6 binding cannot be identified safely."
    }

    $bindings = @(
        Get-NetAdapterBinding -InterfaceDescription $interfaceDescription -ComponentID 'ms_tcpip6' -IncludeHidden -ErrorAction Stop |
            Where-Object { [string]$_.Name -eq $adapterName }
    )

    if ($bindings.Count -eq 0) {
        throw "No IPv6 protocol binding (ms_tcpip6) was found for '$adapterName' ($interfaceDescription)."
    }

    $disabledBindings = @($bindings | Where-Object { -not $_.Enabled })
    if ($disabledBindings.Count -gt 0) {
        Enable-NetAdapterBinding -InputObject $disabledBindings -Confirm:$false -ErrorAction Stop
    }

    $bindings = @(
        Get-NetAdapterBinding -InterfaceDescription $interfaceDescription -ComponentID 'ms_tcpip6' -IncludeHidden -ErrorAction Stop |
            Where-Object { [string]$_.Name -eq $adapterName }
    )
    if ($bindings.Count -eq 0 -or @($bindings | Where-Object { -not $_.Enabled }).Count -gt 0) {
        throw "The IPv6 protocol binding (ms_tcpip6) remains disabled or unavailable on '$adapterName'."
    }

    # Set IPv4 address, subnet mask and default gateway back to DHCP.
    # Only invoke netsh when DHCP is currently disabled. On some Windows builds,
    # netsh returns exit code 1 with "DHCP is already enabled" even though the
    # requested state is already correct; treating that as a failure is not idempotent.
    $ipv4Before = Get-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -ErrorAction Stop
    if ([string]$ipv4Before.Dhcp -ne 'Enabled') {
        Invoke-Netsh -Arguments @(
            'interface', 'ipv4', 'set', 'address',
            ('name=' + $interfaceIndex),
            'source=dhcp'
        )
        Write-Log "Enabled IPv4 DHCP and cleared any static IPv4 address/default gateway on '$adapterName'."
    }
    else {
        Write-Log "Adapter '$adapterName' already has IPv4 DHCP enabled; no netsh reset is needed."
    }

    Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -Dhcp Enabled -ErrorAction Stop
    $ipv4 = Get-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv4 -ErrorAction Stop
    if ([string]$ipv4.Dhcp -ne 'Enabled') {
        throw "IPv4 DHCP could not be verified on '$adapterName'."
    }

    # IPv6 uses its own DHCPv6 state and Router Advertisements (SLAAC/default route).
    Set-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -Dhcp Enabled -RouterDiscovery Enabled -ManagedAddressConfiguration Enabled -OtherStatefulConfiguration Enabled -ErrorAction Stop
    $ipv6 = Get-NetIPInterface -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -ErrorAction Stop
    if (
        [string]$ipv6.Dhcp -ne 'Enabled' -or
        [string]$ipv6.RouterDiscovery -ne 'Enabled' -or
        [string]$ipv6.ManagedAddressConfiguration -ne 'Enabled' -or
        [string]$ipv6.OtherStatefulConfiguration -ne 'Enabled'
    ) {
        throw "IPv6 DHCPv6, managed-address, other-stateful, or Router Discovery configuration could not be verified on '$adapterName'."
    }

    # Windows 10 version 1709+ supports DNS Recursive Server options in IPv6
    # Router Advertisements (RDNSS / RFC 6106). Keep this persistent per adapter.
    if ([Environment]::OSVersion.Version.Build -ge 16299) {
        Invoke-Netsh -Arguments @(
            'interface', 'ipv6', 'set', 'interface',
            "interface=$interfaceIndex",
            'rabaseddnsconfig=enabled',
            'store=persistent'
        )
    }
    else {
        Write-Log "This Windows build does not expose RA-based DNS configuration; DHCPv6-provided DNS remains enabled on '$adapterName'." 'WARN'
    }

    # Remove manually pinned global IPv6 addresses so the router can supply
    # an address/prefix through SLAAC or DHCPv6. Keep IPv6 link-local addresses.
    $manualIPv6Addresses = @(
        Get-NetIPAddress -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -ErrorAction SilentlyContinue |
            Where-Object {
                [string]$_.PrefixOrigin -eq 'Manual' -and
                $_.IPAddress -ne '::1' -and
                $_.IPAddress -notmatch '^(?i)fe80:'
            }
    )

    foreach ($address in $manualIPv6Addresses) {
        Remove-NetIPAddress -InterfaceIndex $interfaceIndex -IPAddress $address.IPAddress -Confirm:$false -ErrorAction Stop
        Write-Log "Removed manually configured IPv6 address $($address.IPAddress)/$($address.PrefixLength) from '$adapterName'."
    }

    # Remove only manually managed IPv6 default routes. Router-advertised and
    # DHCP-managed routes are retained and can be learned again automatically.
    $manualIPv6DefaultRoutes = @(
        Get-NetRoute -InterfaceIndex $interfaceIndex -AddressFamily IPv6 -DestinationPrefix '::/0' -ErrorAction SilentlyContinue |
            Where-Object { [string]$_.Protocol -eq 'NetMgmt' }
    )

    foreach ($route in $manualIPv6DefaultRoutes) {
        Remove-NetRoute -InterfaceIndex $interfaceIndex -DestinationPrefix '::/0' -NextHop $route.NextHop -Confirm:$false -ErrorAction Stop
        Write-Log "Removed manually configured IPv6 default route via $($route.NextHop) from '$adapterName'."
    }

    # Reset both address-family DNS lists to the servers supplied by DHCP/RA.
    Set-DnsClientServerAddress -InterfaceIndex $interfaceIndex -ResetServerAddresses -ErrorAction Stop

    Write-Log "Verified automatic IPv4 DHCP, IPv6 DHCPv6/Router Discovery, managed and other-stateful configuration, RA-based DNS where supported, and automatic DNS on '$adapterName'."
}

try {
    Write-Host ''
    Write-Host '============================================================'
    Write-Host ' FLASH - IPv6 and Automatic Network Configuration'
    Write-Host '============================================================'
    Write-Host ''

    $adapters = @(Get-EligibleNetworkAdapters)
    if ($adapters.Count -eq 0) {
        throw 'No present, non-loopback network adapters were found.'
    }

    if ($ValidateOnly) {
        Write-Log "Validation only: discovered $($adapters.Count) present, non-loopback adapter(s). No settings will be changed."
        foreach ($adapter in $adapters) {
            Write-Log ("Would configure: {0} (ifIndex {1}, status {2})" -f $adapter.Name, $adapter.ifIndex, $adapter.Status)
        }
        Write-Log 'Plan: enable ms_tcpip6; set IPv4 address/gateway and IPv6 DHCPv6/Router Discovery to automatic; reset DNS; preserve link-local IPv6 addresses.'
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
        try {
            Set-AdapterAutomaticNetworkConfiguration -Adapter $adapter
            $results.Add([pscustomobject]@{
                Adapter = $adapter.Name
                Status = 'Success'
                Error = ''
            })
        }
        catch {
            $message = $_.Exception.Message
            Write-Log "Adapter '$($adapter.Name)' failed: $message" 'ERROR'
            $results.Add([pscustomobject]@{
                Adapter = $adapter.Name
                Status = 'Failed'
                Error = $message
            })
        }
    }

    Write-Log 'Requesting DHCP renewals and refreshing the DNS resolver cache.'
    & "$env:SystemRoot\System32\ipconfig.exe" /renew | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Write-Log 'IPv4 DHCP renewal reported a non-zero exit code. Disconnected adapters or unavailable DHCP servers may be responsible.' 'WARN'
    }

    & "$env:SystemRoot\System32\ipconfig.exe" /renew6 | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Write-Log 'IPv6 DHCP renewal reported a non-zero exit code. The router or ISP may not offer DHCPv6; Router Advertisements/SLAAC can still provide IPv6 configuration.' 'WARN'
    }

    & "$env:SystemRoot\System32\ipconfig.exe" /flushdns | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Write-Log 'DNS cache flush reported a non-zero exit code.' 'WARN'
    }

    Write-Host ''
    Write-Host '==================== ADAPTER RESULTS ====================='
    $results | Format-Table -AutoSize | Out-Host
    $successCount = @($results | Where-Object { $_.Status -eq 'Success' }).Count
    $failedCount = @($results | Where-Object { $_.Status -eq 'Failed' }).Count
    Write-Log ("Completed: {0} succeeded, {1} failed." -f $successCount, $failedCount)

    if ($script:RebootRequired) {
        Write-Log 'Restart Windows to apply the system-wide IPv6 DisabledComponents change.' 'WARN'
    }

    if ($failedCount -gt 0) {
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
