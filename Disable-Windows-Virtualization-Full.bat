@echo off
setlocal EnableExtensions DisableDelayedExpansion
title FLASH - Windows Virtualization, Telemetry and Optional Components

:: =====================================================================
:: Disable-Windows-Virtualization-Full.bat
:: Windows 10 / Windows 11 | Run as Administrator
::
:: Consolidates:
::   - Hyper-V / VBS / Memory Integrity / Credential Guard
::   - Selected telemetry and diagnostics services
::   - Optional background services
::   - Bluetooth (interactive, because Bluetooth input devices may stop)
::   - Printing and optional printing features
::
:: SAFETY:
::   Intel DPTF/DTT, ACPI, USB-C UCSI, Intel platform power drivers,
::   and other hardware-critical drivers are DETECTED and PRESERVED.
::   This script does not delete driver files or force-remove devices.
:: =====================================================================

:: Elevate automatically.
fltmc.exe >nul 2>&1
if errorlevel 1 (
    echo Requesting Administrator privileges...
    powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath ""%~f0"" -Verb RunAs"
    exit /b
)

:: Create a timestamped backup directory.
for /f %%I in ('powershell.exe -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "STAMP=%%I"
if not defined STAMP set "STAMP=%RANDOM%-%RANDOM%"
set "BACKUP=%~dp0Disable-Windows-Features-Backup-%STAMP%"
set "LOG=%~dp0Disable-Windows-Virtualization-Full.log"
md "%BACKUP%\Services" >nul 2>&1

>"%LOG%" echo FLASH Windows component configuration - %DATE% %TIME%
>>"%LOG%" echo Backup directory: "%BACKUP%"

cls
echo =====================================================================
echo   FLASH - WINDOWS VIRTUALIZATION / OPTIONAL COMPONENT CONFIGURATION
echo =====================================================================
echo.
echo This performs system-wide changes and requires a restart.
echo.
echo It will disable Hyper-V/VBS, selected diagnostics, optional services,
echo and printing components. Bluetooth device disabling is optional.
echo.
echo It will PRESERVE Intel DPTF/DTT, ACPI, UCSI, and platform power drivers.
echo.
echo Log:    "%LOG%"
echo Backup: "%BACKUP%"
echo.
choice /C YN /N /M "Continue with the configuration? [Y/N]: "
if errorlevel 2 (
    echo Cancelled.
    exit /b 0
)

:: ---------------------------------------------------------------------
:: 1. Back up boot configuration and security-related registry settings.
:: ---------------------------------------------------------------------
echo.
echo [1/8] Backing up BCD and registry settings...
bcdedit.exe /export "%BACKUP%\BCD-before-change" >>"%LOG%" 2>&1
reg.exe export "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" "%BACKUP%\DeviceGuard-before.reg" /y >>"%LOG%" 2>&1
reg.exe export "HKLM\SYSTEM\CurrentControlSet\Control\Lsa" "%BACKUP%\Lsa-before.reg" /y >>"%LOG%" 2>&1
reg.exe export "HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard" "%BACKUP%\DeviceGuard-Policy-before.reg" /y >>"%LOG%" 2>&1

:: ---------------------------------------------------------------------
:: 2. Disable Hyper-V and virtualization-related services/drivers.
:: ---------------------------------------------------------------------
echo.
echo [2/8] Disabling Hyper-V and virtualization services...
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

echo.
echo [2/8] Disabling hypervisor launch and Virtual Secure Mode...
call :RunCommand bcdedit.exe /set "{current}" hypervisorlaunchtype off
call :RunCommand bcdedit.exe /set "{current}" vsmlaunchtype off

:: ---------------------------------------------------------------------
:: 3. Disable optional Windows virtualization features.
:: ---------------------------------------------------------------------
echo.
echo [3/8] Disabling optional virtualization features...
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

:: ---------------------------------------------------------------------
:: 4. Disable VBS, Memory Integrity/HVCI and Credential Guard settings.
:: ---------------------------------------------------------------------
echo.
echo [4/8] Disabling VBS, Memory Integrity and Credential Guard...
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" "EnableVirtualizationBasedSecurity" 0
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard" "RequirePlatformSecurityFeatures" 0
call :RegSet "HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard" "EnableVirtualizationBasedSecurity" 0
call :RegSet "HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard" "RequirePlatformSecurityFeatures" 0
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity" "Enabled" 0
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\CredentialGuard" "Enabled" 0
call :RegSet "HKLM\SYSTEM\CurrentControlSet\Control\Lsa" "LsaCfgFlags" 0
call :RegSet "HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard" "LsaCfgFlags" 0

:: ---------------------------------------------------------------------
:: 5. Disable selected telemetry and diagnostics services.
::    Hardware drivers and unrelated kernel components are excluded.
:: ---------------------------------------------------------------------
echo.
echo [5/8] Disabling selected telemetry and diagnostics services...
for %%S in (
    WdiSystemHost
    WdiServiceHost
    troubleshootingsvc
    diagnosticshub.standardcollector.service
    diagsvc
    pla
    WerSvc
    diagtrack
    wercplsupport
    Wecsvc
    dps
    pcasvc
    dusmsvc
    DsSvc
) do call :DisableService "%%~S"

:: ---------------------------------------------------------------------
:: 6. Disable optional background services supplied in the request.
::    BitLocker, Cloud Files, UCPD and cloud identity are intentionally
::    retained because disabling them can break recovery, Files On-Demand,
::    Windows protections, or account sign-in functionality.
:: ---------------------------------------------------------------------
echo.
echo [6/8] Disabling selected optional Windows services...
for %%S in (
    ShellHWDetection
    SysMain
    Themes
    Beep
    WPCMonSvc
    MapsBroker
    CloudBackupRestoreSvc
    fhsvc
    semgrsvc
    wisvc
) do call :DisableService "%%~S"

call :DisableServicePattern "OneSyncSvc*"

echo [PRESERVED] BDESVC - BitLocker management service.
echo [PRESERVED] CldFlt - Cloud Files Filter driver.
echo [PRESERVED] UCPD - User Choice Protection component.
echo [PRESERVED] CloudIdSvc - cloud identity/sign-in component.
>>"%LOG%" echo [PRESERVED] BDESVC, CldFlt, UCPD, CloudIdSvc - intentionally not disabled.

:: ---------------------------------------------------------------------
:: 7. Optional Bluetooth disable and printing components.
:: ---------------------------------------------------------------------
echo.
echo [7/8] Bluetooth configuration...
echo Disabling Bluetooth can disconnect Bluetooth keyboards, mice,
echo headsets, controllers and other paired devices.
choice /C YN /N /M "Disable Bluetooth services AND Bluetooth PnP devices? [Y/N]: "
if errorlevel 2 goto :SkipBluetooth
call :DisableService "bthserv"
call :DisableServicePattern "BluetoothUserService*"
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$d = Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue; if ($d) { $d | Disable-PnpDevice -Confirm:$false -ErrorAction Continue } else { Write-Output 'No Bluetooth PnP devices found.' }" >>"%LOG%" 2>&1
echo [BLUETOOTH] Disable request completed; see log for device-level results.
>>"%LOG%" echo [BLUETOOTH] Requested disabling Bluetooth class devices.
:SkipBluetooth

echo.
echo [7/8] Disabling printing and scanning components...
for %%S in (
    spooler
    stisvc
    PrintNotify
    McpManagementService
    PrintScanBrokerService
    PrintDeviceConfigurationService
) do call :DisableService "%%~S"
call :DisableServicePattern "PrintWorkflowUserSvc*"

for %%F in (
    Printing-PrintToPDFServices-Features
    Printing-Foundation-Features
    Printing-Foundation-InternetPrinting-Client
) do call :DisableFeature "%%~F"

echo [PRESERVED] usbprint - USB printer driver is not forcibly disabled.
>>"%LOG%" echo [PRESERVED] usbprint - driver left unchanged.

:: ---------------------------------------------------------------------
:: 8. Detect and preserve hardware-critical/platform drivers.
:: ---------------------------------------------------------------------
echo.
echo [8/8] Checking hardware-critical drivers (detection only)...
echo These components are deliberately not disabled or removed.
for %%D in (
    ACPI
    acpidev
    acpiex
    acpipagr
    acpipmi
    AcpiPmi
    acpitime
    PRM
    bam
    dam
    wmiacpi
    dptf
    dptf_acpi
    dptf_cpu
    esif_if
    DPST
    UcmUcsiAcpiClient
    intelpmt
    intelpmax
    kdnic
    ndu
    svsvc
) do call :ReportProtected "%%~D"

echo.
echo Checking Hyper-V PnP devices...
call :DisableDevice "NDIS Virtual Network Adapter Enumerator"
call :DisableDevice "Microsoft Hyper-V Virtualization Infrastructure Driver"
call :DisableDevice "Microsoft Hypervisor Service"

:: ---------------------------------------------------------------------
:: Final report.
:: ---------------------------------------------------------------------
echo.
echo =====================================================================
echo                         CONFIGURATION FINISHED
echo =====================================================================
echo.
echo A Windows restart is required for boot, driver and feature changes.
echo.
echo IMPORTANT:
echo - Intel DPTF/DTT, DPST, ACPI, UCSI and Intel platform power drivers
echo   were detected only; they were NOT disabled.
echo - Disabling DPTF/DTT can cause overheating, instability or shutdowns.
echo - ACPI is involved in hardware enumeration and power management.
echo - UCSI supports USB-C connector and power-delivery management.
echo - Hyper-V/VBS changes reduce security and can disable WSL2, Docker,
echo   Windows Sandbox, Credential Guard and Memory Integrity.
echo - Printing changes disable print-to-PDF, printing and/or scanning
echo   features where those optional components are installed.
echo - Bluetooth devices are disabled only when confirmed above.
echo.
echo Service registry backups: "%BACKUP%\Services"
echo BCD and security registry backups: "%BACKUP%"
echo Log: "%LOG%"
echo.
echo Review the log before restarting.
echo.
pause
endlocal
exit /b 0

:: ============================ SUBROUTINES ============================

:DisableService
set "SVC=%~1"
sc.exe query "%SVC%" >nul 2>&1
if errorlevel 1 (
    echo [NOT INSTALLED] %SVC%
    >>"%LOG%" echo [NOT INSTALLED] %SVC%
    exit /b 0
)
call :BackupServiceKey "%SVC%"
echo [DISABLE SERVICE] %SVC%
>>"%LOG%" echo.
>>"%LOG%" echo [SERVICE] %SVC%
sc.exe stop "%SVC%" >>"%LOG%" 2>&1
sc.exe config "%SVC%" start= disabled >>"%LOG%" 2>&1
if errorlevel 1 (
    echo [FAILED / ACCESS DENIED] %SVC% - see log
    >>"%LOG%" echo [RESULT] Configuration failed for %SVC%
) else (
    echo [DISABLE REQUESTED] %SVC%
    >>"%LOG%" echo [RESULT] Disabled startup requested for %SVC%
)
exit /b 0

:DisableServicePattern
set "SVCPATTERN=%~1"
echo [SERVICE FAMILY] %SVCPATTERN%
>>"%LOG%" echo.
>>"%LOG%" echo [SERVICE FAMILY] %SVCPATTERN%
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$names = @(Get-Service -Name '%~1' -ErrorAction SilentlyContinue); if ($names.Count -eq 0) { Write-Output '[NOT INSTALLED] %~1' }; foreach ($s in $names) { $n = $s.Name; $k = 'HKLM\SYSTEM\CurrentControlSet\Services\' + $n; $f = Join-Path '%BACKUP%\Services' ($n + '.reg'); & reg.exe export $k $f /y | Out-Null; Stop-Service -Name $n -Force -ErrorAction SilentlyContinue; & sc.exe config $n start= disabled; Write-Output ('[DISABLE REQUESTED] ' + $n) }" >>"%LOG%" 2>&1
exit /b 0

:BackupServiceKey
set "SVC=%~1"
reg.exe query "HKLM\SYSTEM\CurrentControlSet\Services\%SVC%" /v Start >nul 2>&1
if not errorlevel 1 (
    reg.exe export "HKLM\SYSTEM\CurrentControlSet\Services\%SVC%" "%BACKUP%\Services\%SVC%.reg" /y >>"%LOG%" 2>&1
)
exit /b 0

:DisableFeature
set "FEATURE=%~1"
echo [DISM FEATURE] %FEATURE%
>>"%LOG%" echo.
>>"%LOG%" echo [FEATURE] %FEATURE%
dism.exe /Online /Disable-Feature /FeatureName:"%FEATURE%" /NoRestart >>"%LOG%" 2>&1
if errorlevel 1 (
    echo [SKIPPED / NOT ENABLED / NOT AVAILABLE] %FEATURE%
) else (
    echo [DISABLE REQUESTED] %FEATURE%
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

:ReportProtected
set "ITEM=%~1"
sc.exe query "%ITEM%" >nul 2>&1
if errorlevel 1 (
    echo [PRESERVED / NOT FOUND] %ITEM%
    >>"%LOG%" echo [PROTECTED DRIVER NOT FOUND] %ITEM%
) else (
    echo [PRESERVED] %ITEM%
    >>"%LOG%" echo [PROTECTED DRIVER DETECTED - NO CHANGE] %ITEM%
    sc.exe query "%ITEM%" >>"%LOG%" 2>&1
)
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
