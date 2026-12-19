@echo off
setlocal EnableExtensions EnableDelayedExpansion
 title Disable Hyper-V and Windows Virtualization

:: ================================================================
:: Disable-Windows-Virtualization-Full.bat
:: Windows 10 / Windows 11 - run as Administrator
:: This disables Windows virtualization components and VBS settings.
:: It does NOT disable Intel VT-x / AMD-V in UEFI/BIOS.
:: ================================================================

:: Elevate automatically
fltmc >nul 2>&1
if errorlevel 1 (
    echo Requesting Administrator privileges...
    powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

set "LOG=%~dp0Disable-Windows-Virtualization-Full.log"
>"%LOG%" echo Disable Windows virtualization log - %DATE% %TIME%

cls
echo ================================================================
echo       DISABLING HYPER-V AND WINDOWS VIRTUALIZATION
echo ================================================================
echo.
echo Log: "%LOG%"
echo.

:: Back up current BCD and relevant registry keys before changing them.
echo [BACKUP] Exporting current boot configuration and registry settings...
bcdedit.exe /export "%~dp0BCD-before-virtualization-disable"
reg.exe export "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" "%~dp0DeviceGuard-before.reg" /y >nul 2>&1
reg.exe export "HKLM\SYSTEM\CurrentControlSet\Control\Lsa" "%~dp0Lsa-before.reg" /y >nul 2>&1
reg.exe export "HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard" "%~dp0DeviceGuard-Policy-before.reg" /y >nul 2>&1

:: ----------------------------------------------------------------
:: 1. Stop and disable every service/driver supplied by the user,
::    plus the main Hyper-V, Host Compute, WSL and container services.
:: ----------------------------------------------------------------
echo.
echo [1/6] Stopping and disabling Hyper-V and virtualization services...
for %%S in (
    vmbushid
    HvHost
    vmickvpexchange
    storflt
    Vid
    hvservice
    vmbus
    HyperVideo
    gencounter
    vmicguestinterface
    vmicshutdown
    hyperkbd
    bttflt
    vmgid
    vmicheartbeat
    vmicvmsession
    vmicrdv
    vmictimesync
    vmicvss
    vpci
    storqosflt
    ndisvirtualbus
    vmms
    vmcompute
    WslService
    LxssManager
    hns
) do call :DisableService "%%~S"

:: ----------------------------------------------------------------
:: 2. Disable hypervisor and Virtual Secure Mode at boot.
:: Include the requested "vm no" command; it may be rejected by
:: Windows because it is not a documented BCDEdit /set element.
:: ----------------------------------------------------------------
echo.
echo [2/6] Updating Windows boot configuration...
call :RunCommand bcdedit.exe /set {current} hypervisorlaunchtype off
call :RunCommand bcdedit.exe /set {current} vm no
call :RunCommand bcdedit.exe /set {current} vsmlaunchtype Off

:: ----------------------------------------------------------------
:: 3. Disable Hyper-V, WSL2, Windows Hypervisor Platform, Sandbox,
::    Windows Containers and other optional virtualization features.
:: Missing/not-applicable feature names are logged and skipped.
:: ----------------------------------------------------------------
echo.
echo [3/6] Disabling Windows optional virtualization features...
for %%F in (
    Microsoft-Hyper-V-All
    Microsoft-Hyper-V
    Microsoft-Hyper-V-Hypervisor
    Microsoft-Hyper-V-Services
    Microsoft-Hyper-V-Tools-All
    Microsoft-Hyper-V-Management-PowerShell
    Microsoft-Hyper-V-Management-Clients
    HypervisorPlatform
    VirtualMachinePlatform
    Microsoft-Windows-Subsystem-Linux
    Containers
    Containers-DisposableClientVM
    Windows-Defender-ApplicationGuard
    IsolatedUserMode
) do call :DisableFeature "%%~F"

:: ----------------------------------------------------------------
:: 4. Disable Virtualization-Based Security, Memory Integrity/HVCI,
::    Credential Guard and their policy settings.
:: ----------------------------------------------------------------
echo.
echo [4/6] Disabling VBS, Memory Integrity and Credential Guard...
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" "EnableVirtualizationBasedSecurity" 0
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" "RequirePlatformSecurityFeatures" 0
call :RegSet "HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard" "EnableVirtualizationBasedSecurity" 0
call :RegSet "HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard" "RequirePlatformSecurityFeatures" 0
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity" "Enabled" 0
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\CredentialGuard" "Enabled" 0
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\Lsa" "LsaCfgFlags" 0
call :RegSet "HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard" "LsaCfgFlags" 0

:: ----------------------------------------------------------------
:: 5. Disable the exact Hyper-V-related PnP devices from the source.
:: ----------------------------------------------------------------
echo.
echo [5/6] Disabling Hyper-V-related Plug and Play devices...
call :DisableDevice "NDIS Virtual Network Adapter Enumerator"
call :DisableDevice "Microsoft Hyper-V Virtualization Infrastructure Driver"
call :DisableDevice "Microsoft Hypervisor Service"

:: ----------------------------------------------------------------
:: 6. Report status and restart requirement.
:: ----------------------------------------------------------------
echo.
echo [6/6] Final checks...
echo.
echo Current hypervisor boot setting:
bcdedit.exe /enum {current} | findstr.exe /i "hypervisorlaunchtype vsmlaunchtype"
echo.
echo VBS registry setting:
reg.exe query "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" /v EnableVirtualizationBasedSecurity 2>nul
 echo.
echo ================================================================
echo                    OPERATION FINISHED
echo ================================================================
echo.
echo A restart is required before the boot and feature changes take effect.
echo Some items may be skipped if they are absent from this Windows edition.
echo The requested BCDEdit "vm no" option may be rejected as unsupported.
echo.
echo IMPORTANT:
echo - This script cannot switch off Intel VT-x / AMD-V in BIOS/UEFI.
echo - Credential Guard or Memory Integrity protected by UEFI Lock may
 echo   require the documented physical-presence recovery procedure.
echo - Disabling these protections reduces Windows security and can stop
 echo   WSL2, Docker/containers, Windows Sandbox and virtualization apps.
echo.
echo Full command output is saved in:
echo "%LOG%"
echo.
pause
endlocal
exit /b 0

:: =========================== SUBROUTINES =========================

:DisableService
set "SVC=%~1"
sc.exe query "%SVC%" >nul 2>&1
if errorlevel 1 (
    echo [NOT INSTALLED] %SVC%
    >>"%LOG%" echo [NOT INSTALLED] %SVC%
    exit /b 0
)
echo [DISABLE] %SVC%
>>"%LOG%" echo.
>>"%LOG%" echo [SERVICE] %SVC%
sc.exe stop "%SVC%" >>"%LOG%" 2>&1
sc.exe config "%SVC%" start= disabled >>"%LOG%" 2>&1
exit /b 0

:DisableFeature
set "FEATURE=%~1"
echo [DISM] %FEATURE%
>>"%LOG%" echo.
>>"%LOG%" echo [FEATURE] %FEATURE%
dism.exe /Online /Disable-Feature /FeatureName:"%FEATURE%" /NoRestart >>"%LOG%" 2>&1
if errorlevel 1 (
    echo   [SKIPPED / NOT ENABLED / NOT AVAILABLE] %FEATURE%
) else (
    echo   [DISABLE REQUESTED] %FEATURE%
)
exit /b 0

:RegSet
set "REGKEY=%~1"
set "REGVAL=%~2"
set "REGDATA=%~3"
echo [REGISTRY] %REGVAL% = %REGDATA%
>>"%LOG%" echo.
>>"%LOG%" echo [REGISTRY] %REGKEY% - %REGVAL% = %REGDATA%
reg.exe add "%REGKEY%" /v "%REGVAL%" /t REG_DWORD /d %REGDATA% /f >>"%LOG%" 2>&1
exit /b 0

:DisableDevice
set "DEVICE=%~1"
echo [PNP] %DEVICE%
>>"%LOG%" echo.
>>"%LOG%" echo [PNP DEVICE] %DEVICE%
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$d = Get-PnpDevice -FriendlyName '%DEVICE%' -ErrorAction SilentlyContinue; if ($d) { $d | Disable-PnpDevice -Confirm:$false -ErrorAction SilentlyContinue } else { Write-Output 'Device not present' }" >>"%LOG%" 2>&1
exit /b 0

:RunCommand
>>"%LOG%" echo.
>>"%LOG%" echo [COMMAND] %*
%* >>"%LOG%" 2>&1
if errorlevel 1 (
    echo [NOTICE] Command returned an error; see log: %*
) else (
    echo [OK] %*
)
exit /b 0
