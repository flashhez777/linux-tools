@Echo Off
SetLocal EnableExtensions DisableDelayedExpansion

REM ============================================================
REM FLASH NETWORK CONFIGURATION
REM AUTOMATIC DHCP + ADGUARD FAMILY DNS + NVIDIA ENDPOINT TESTS
REM ============================================================

REM ============================================================
REM 0. AUTOMATIC ADMINISTRATOR ELEVATION
REM ============================================================

FlTmC >Nul 2>&1
If ErrorLevel 1 (
    Set "FLASH_SCRIPT=%~f0"
    Echo.
    Echo ============================================================
    Echo FLASH NETWORK CONFIGURATION - UAC ELEVATION REQUIRED
    Echo ============================================================
    Echo Requesting Administrator privileges...
    Echo.

    PowerShell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$script = $env:FLASH_SCRIPT; $working = Split-Path -LiteralPath $script -Parent; $command = '/d /c ""' + $script + '""'; try { Start-Process -FilePath $env:ComSpec -ArgumentList $command -Verb RunAs -WorkingDirectory $working -ErrorAction Stop; exit 0 } catch { Write-Error $_; exit 1 }"

    If ErrorLevel 1 (
        Echo.
        Echo ERROR: Administrator elevation failed or was cancelled.
        Pause
        Exit /B 1
    )

    Exit /B 0
)

SetLocal EnableExtensions EnableDelayedExpansion

REM ============================================================
REM SETTINGS
REM ============================================================

Set "INTERFACE=Ethernet"

REM IPv4 ADDRESS, SUBNET MASK AND DEFAULT GATEWAY USE DHCP.
REM This keeps the router-provided network configuration automatic.

REM ADGUARD FAMILY PROTECTION DNS
Set "DNS1=94.140.14.15"
Set "DNS2=94.140.15.16"

REM NVIDIA DESTINATION ADDRESSES
REM These are remote destination IPs, NOT local addresses or gateways.
Set "NVIDIA1=80.250.103.92"
Set "NVIDIA2=80.250.103.123"

REM ============================================================
REM VALIDATE ALL CONFIGURED ADDRESSES
REM ============================================================

Set "_NotValidIP="

Call :IsValidIPv4 "%DNS1%"
Call :IsValidIPv4 "%DNS2%"
Call :IsValidIPv4 "%NVIDIA1%"
Call :IsValidIPv4 "%NVIDIA2%"

If Defined _NotValidIP GoTo :INVALID

REM ============================================================
REM VERIFY ADMINISTRATOR PRIVILEGES
REM ============================================================

FlTmC >Nul 2>&1
If ErrorLevel 1 (
    Echo ERROR: Administrator privileges are unavailable.
    Pause
    Exit /B 2
)

REM ============================================================
REM VERIFY NETWORK ADAPTER
REM ============================================================

Netsh Interface Show Interface | FindStr /I /C:"%INTERFACE%" >Nul
If ErrorLevel 1 (
    Echo.
    Echo ERROR: Network adapter "%INTERFACE%" was not found.
    Echo Check the INTERFACE setting near the top of this script.
    Pause
    Exit /B 3
)

REM ============================================================
REM DISPLAY TARGET CONFIGURATION
REM ============================================================

Echo.
Echo ============================================================
Echo FLASH NETWORK CONFIGURATION
Echo ============================================================
Echo.
Echo Administrator:        ENABLED
Echo Interface:            %INTERFACE%
Echo IPv4 Address:         AUTOMATIC DHCP
Echo Subnet Mask:          AUTOMATIC DHCP
Echo Default Gateway:      AUTOMATIC DHCP
Echo.
Echo Primary DNS:          %DNS1%
Echo Secondary DNS:        %DNS2%
Echo.
Echo NVIDIA Destination 1: %NVIDIA1%
Echo NVIDIA Destination 2: %NVIDIA2%
Echo.
Echo Adapter Restart:      ENABLED
Echo DHCP Renewal:         ENABLED
Echo DNS Cache Flush:      ENABLED
Echo NVIDIA ICMP Tests:    ENABLED
Echo.
Echo ============================================================
Echo.

REM ============================================================
REM 1. ENABLE AUTOMATIC DHCP FOR IPv4 ADDRESS AND GATEWAY
REM ============================================================

Echo [1/9] Checking and enabling Automatic DHCP for IPv4...

REM NETSH MAY RETURN A NONZERO EXIT CODE WHEN DHCP IS ALREADY ENABLED.
REM QUERY THE CURRENT STATE FIRST AND ONLY CHANGE IT WHEN NECESSARY.
PowerShell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$nic = Get-NetIPInterface -InterfaceAlias '%INTERFACE%' -AddressFamily IPv4 -ErrorAction Stop | Select-Object -First 1; if (-not $nic) { throw 'IPv4 interface was not found.' }; if ($nic.Dhcp -ne 'Enabled') { Set-NetIPInterface -InterfaceIndex $nic.InterfaceIndex -AddressFamily IPv4 -Dhcp Enabled -ErrorAction Stop }; $check = Get-NetIPInterface -InterfaceIndex $nic.InterfaceIndex -AddressFamily IPv4 -ErrorAction Stop; if ($check.Dhcp -ne 'Enabled') { throw 'DHCP did not become enabled.' }; Write-Output 'IPv4 DHCP is enabled.'"
If ErrorLevel 1 (
    Echo ERROR: Failed to enable or verify automatic IPv4 DHCP.
    Pause
    Exit /B 4
)

REM ============================================================
REM 2. CONFIGURE PRIMARY DNS
REM ============================================================

Echo.
Echo [2/9] Configuring AdGuard Family primary DNS...

Netsh Interface IPv4 Set DNSServers Name="%INTERFACE%" Source=Static Address=%DNS1% Register=None Validate=No
If ErrorLevel 1 (
    Echo ERROR: Failed to configure primary DNS.
    Pause
    Exit /B 5
)

REM ============================================================
REM 3. CONFIGURE SECONDARY DNS
REM ============================================================

Echo.
Echo [3/9] Configuring AdGuard Family secondary DNS...

Netsh Interface IPv4 Add DNSServers Name="%INTERFACE%" Address=%DNS2% Index=2 Validate=No
If ErrorLevel 1 (
    Echo ERROR: Failed to configure secondary DNS.
    Pause
    Exit /B 6
)

REM ============================================================
REM 4. VERIFY DHCP BEFORE RESTART
REM ============================================================

Echo.
Echo [4/9] Verifying automatic DHCP configuration...

PowerShell.exe -NoLogo -NoProfile -NonInteractive -Command "try { $dhcp = (Get-NetIPInterface -InterfaceAlias '%INTERFACE%' -AddressFamily IPv4 -ErrorAction Stop).Dhcp; if ($dhcp -eq 'Enabled') { exit 0 } else { exit 1 } } catch { exit 1 }"
If ErrorLevel 1 (
    Echo ERROR: Windows did not report IPv4 DHCP as enabled.
    Pause
    Exit /B 7
)

Echo IPv4 DHCP: ENABLED

REM ============================================================
REM 5. RESTART NETWORK ADAPTER
REM ============================================================

Echo.
Echo [5/9] Restarting network adapter "%INTERFACE%"...

Netsh Interface Set Interface Name="%INTERFACE%" Admin=Disabled
If ErrorLevel 1 (
    Echo ERROR: Failed to disable the network adapter.
    Pause
    Exit /B 8
)

Echo Adapter disabled. Waiting 3 seconds...
Timeout /T 3 /Nobreak >Nul

Netsh Interface Set Interface Name="%INTERFACE%" Admin=Enabled
If ErrorLevel 1 (
    Echo ERROR: Failed to re-enable the network adapter.
    Echo Please enable "%INTERFACE%" manually in Network Connections.
    Pause
    Exit /B 9
)

Echo Adapter successfully restarted.

REM ============================================================
REM 6. WAIT FOR NETWORK INITIALIZATION
REM ============================================================

Echo.
Echo [6/9] Waiting for Ethernet and DHCP initialization...
Timeout /T 5 /Nobreak >Nul

REM ============================================================
REM 7. RENEW DHCP LEASE
REM ============================================================

Echo.
Echo [7/9] Renewing DHCP lease...

IPConfig /Renew "%INTERFACE%"
If ErrorLevel 1 (
    Echo WARNING: DHCP renewal returned an error.
    Echo Check the Ethernet link and router DHCP service.
)

REM ============================================================
REM 8. FLUSH DNS RESOLVER CACHE
REM ============================================================

Echo.
Echo [8/9] Flushing Windows DNS resolver cache...

IPConfig /FlushDNS
If ErrorLevel 1 Echo WARNING: DNS cache flush reported an error.

REM ============================================================
REM 9. TEST NVIDIA DESTINATION ADDRESSES
REM ============================================================

Echo.
Echo [9/9] Testing NVIDIA destination IP addresses...

Call :TestNVIDIA "%NVIDIA1%"
Call :TestNVIDIA "%NVIDIA2%"

REM ============================================================
REM FINAL DHCP VERIFICATION
REM ============================================================

Echo.
Echo Verifying DHCP after adapter restart...

PowerShell.exe -NoLogo -NoProfile -NonInteractive -Command "try { $dhcp = (Get-NetIPInterface -InterfaceAlias '%INTERFACE%' -AddressFamily IPv4 -ErrorAction Stop).Dhcp; if ($dhcp -eq 'Enabled') { exit 0 } else { exit 1 } } catch { exit 1 }"
If ErrorLevel 1 (
    Echo ERROR: IPv4 DHCP verification failed after adapter restart.
    Pause
    Exit /B 10
)

REM ============================================================
REM VERIFY CONFIGURED DNS SERVERS
REM ============================================================

Echo.
Echo Verifying configured DNS server addresses...

PowerShell.exe -NoLogo -NoProfile -NonInteractive -Command "try { $servers = (Get-DnsClientServerAddress -InterfaceAlias '%INTERFACE%' -AddressFamily IPv4 -ErrorAction Stop).ServerAddresses; if (($servers -contains '%DNS1%') -and ($servers -contains '%DNS2%')) { exit 0 } else { exit 1 } } catch { exit 1 }"
If ErrorLevel 1 (
    Echo ERROR: The expected DNS server list could not be verified.
    Pause
    Exit /B 11
)

REM ============================================================
REM DISPLAY FINAL CONFIGURATION
REM ============================================================

Echo.
Echo ============================================================
Echo FINAL NETWORK CONFIGURATION
Echo ============================================================
Echo.
Echo Administrator:         ENABLED
Echo IPv4 DHCP:             ENABLED
Echo Adapter Restart:       COMPLETED
Echo Primary DNS:           %DNS1%
Echo Secondary DNS:         %DNS2%
Echo NVIDIA Endpoint 1:     %NVIDIA1%
Echo NVIDIA Endpoint 2:     %NVIDIA2%
Echo.
Echo NVIDIA tests are ICMP diagnostics only. A failed ping can mean
Echo that the remote endpoint blocks ICMP; it does not prove that
Echo the associated application service is unavailable.
Echo.

Echo ============================================================
Echo ETHERNET IPv4 CONFIGURATION
Echo ============================================================
Netsh Interface IPv4 Show Config Name="%INTERFACE%"

Echo.
Echo ============================================================
Echo DNS SERVER CONFIGURATION
Echo ============================================================
Netsh Interface IPv4 Show DNSServers Name="%INTERFACE%"

Echo.
Echo ============================================================
Echo COMPLETE IP CONFIGURATION
Echo ============================================================
IPConfig /All

Echo.
Echo ============================================================
Echo NETWORK CONFIGURATION COMPLETED
Echo ============================================================
Echo.
Pause
Exit /B 0

REM ============================================================
REM NVIDIA DESTINATION CONNECTIVITY TEST
REM ============================================================

:TestNVIDIA
Echo.
Echo Testing NVIDIA destination: %~1
Ping -n 2 -w 1200 %~1 >Nul 2>&1
If ErrorLevel 1 (
    Echo RESULT: No ICMP response from %~1.
    Echo The host may block ping; application connectivity is not proven either way.
) Else (
    Echo RESULT: ICMP response received from %~1.
)
Exit /B 0

REM ============================================================
REM STRICT IPv4 ADDRESS VALIDATION
REM ============================================================

:IsValidIPv4
Set "IP_CHECK=%~1"
If Not Defined IP_CHECK (
    Set "_NotValidIP=1"
    Exit /B 1
)

Echo(!IP_CHECK!|FindStr /R /X "[0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*" >Nul
If ErrorLevel 1 (
    Set "_NotValidIP=1"
    Exit /B 1
)

For /F "Tokens=1-4 Delims=." %%A In ("!IP_CHECK!") Do (
    Call :CheckOctet %%A
    Call :CheckOctet %%B
    Call :CheckOctet %%C
    Call :CheckOctet %%D
)
Exit /B 0

REM ============================================================
REM IPv4 OCTET VALIDATION
REM ============================================================

:CheckOctet
Set "OCTET=%~1"
If Not Defined OCTET (
    Set "_NotValidIP=1"
    Exit /B 1
)

Echo(%OCTET%|FindStr /R /X "[0-9][0-9]*" >Nul
If ErrorLevel 1 (
    Set "_NotValidIP=1"
    Exit /B 1
)

If %OCTET% GTR 255 (
    Set "_NotValidIP=1"
    Exit /B 1
)
Exit /B 0

REM ============================================================
REM INVALID ADDRESS HANDLER
REM ============================================================

:INVALID
Echo.
Echo ERROR: One or more configured IPv4 addresses are invalid.
Echo No network configuration changes were applied.
Pause
Exit /B 1
