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
::   Battery, ACPI, thermal, chipset and core system devices are preserved.
::   Optional PnP devices require individual confirmation and exact-name matches.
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
echo It will PRESERVE battery, ACPI, thermal, chipset and core system devices.
echo Optional Device Manager targets require individual confirmation.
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
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Get-PnpDevice -ErrorAction SilentlyContinue | Select-Object Status,Class,FriendlyName,InstanceId,Problem,Manufacturer | Export-Csv -LiteralPath '%BACKUP%\PnP-Device-Inventory.csv' -NoTypeInformation -Encoding UTF8; Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue | Select-Object Name,DisplayName,State,StartMode,PathName | Export-Csv -LiteralPath '%BACKUP%\System-Driver-Inventory.csv' -NoTypeInformation -Encoding UTF8" >>"%LOG%" 2>&1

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
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$d = Get-PnpDevice -Class Bluetooth -PresentOnly -ErrorAction SilentlyContinue; if ($d) { $d | Disable-PnpDevice -Confirm:$false -ErrorAction Continue } else { Write-Output 'No present Bluetooth PnP devices found.' }" >>"%LOG%" 2>&1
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
    battc.sys
    cmbatt.sys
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
    UcmUcsiAcpiClient.sys
    intelpmt
    intelpmax
    ndu
    svsvc
) do call :ReportProtected "%%~D"

:: Friendly names contain spaces, so check each as a complete argument.
call :ReportProtected "Lenovo PM Device"
call :ReportProtected "Intel(R) Thermal Subsystem - 02F9"
call :ReportProtected "Programmable interrupt controller"
call :ReportProtected "System CMOS/real time clock"
call :ReportProtected "System timer"
call :ReportProtected "UMBus Root Bus Enumerator"
call :ReportUnknownDriver "W10x64.sys"

echo.
echo Checking Hyper-V PnP devices...
call :DisableDevice "NDIS Virtual Network Adapter Enumerator"
call :DisableDevice "Microsoft Hyper-V Virtualization Infrastructure Driver"
call :DisableDevice "Microsoft Hypervisor Service"

:: Optional, exact-friendly-name Device Manager targets.
:: These are not treated as universally useless; each has a dedicated prompt.
echo.
echo [OPTIONAL DEVICE MANAGER TARGETS]
echo The following selections can remove device-specific functionality.
choice /C YN /N /M "Disable Intel(R) Gaussian Mixture Model - 1911? [Y/N]: "
if not errorlevel 2 call :DisableDevice "Intel(R) Gaussian Mixture Model - 1911"
choice /C YN /N /M "Disable Lenovo Fn and Function Keys? Hotkeys may stop working. [Y/N]: "
if not errorlevel 2 call :DisableDevice "Lenovo Fn and Function Keys"
choice /C YN /N /M "Disable Lenovo Smart Standby? Sleep/standby behavior may change. [Y/N]: "
if not errorlevel 2 call :DisableDevice "Lenovo Smart Standby"
choice /C YN /N /M "Disable Remote Desktop Device Redirector Bus? RDP redirection may stop. [Y/N]: "
if not errorlevel 2 call :DisableDevice "Remote Desktop Device Redirector Bus"
choice /C YN /N /M "Disable System speaker device? Legacy system beep may stop. [Y/N]: "
if not errorlevel 2 call :DisableDevice "System speaker"
choice /C YN /N /M "Disable Microsoft Kernel Debug Network Adapter (kdnic.sys)? KDNET network debugging will stop. [Y/N]: "
if not errorlevel 2 (
    call :DisableDevice "Microsoft Kernel Debug Network Adapter"
    call :DisableService "kdnic"
)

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
echo - Battery drivers battc.sys/cmbatt.sys, ACPI, DPTF/DTT, DPST, UCSI,
echo   Intel thermal and core system devices are detected and preserved.
echo - Lenovo PM Device is preserved; Lenovo identifies it as part of its
echo   power/battery driver support.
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
echo PnP inventory: "%BACKUP%\PnP-Device-Inventory.csv"
echo Driver inventory: "%BACKUP%\System-Driver-Inventory.csv"
echo Disabled device snapshot: "%BACKUP%\PnP-DisabledDevices.csv"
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
set "FLASH_DEVICE_NAME=%~1"
set "FLASH_DEVICE_CSV=%BACKUP%\PnP-DisabledDevices.csv"
echo [PNP EXACT MATCH] %DEVICE%
>>"%LOG%" echo.
>>"%LOG%" echo [PNP DEVICE - EXACT FRIENDLY NAME] %DEVICE%
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$Name = $env:FLASH_DEVICE_NAME; $Csv = $env:FLASH_DEVICE_CSV; $devs = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -eq $Name }); if ($devs.Count -eq 0) { Write-Output ('[NOT PRESENT - SKIPPED] ' + $Name); exit 0 }; foreach ($d in $devs) { $row = [pscustomobject]@{ FriendlyName=$d.FriendlyName; InstanceId=$d.InstanceId; Class=$d.Class; Status=$d.Status; DisabledAt=(Get-Date).ToString('o') }; if (Test-Path -LiteralPath $Csv) { $row | Export-Csv -LiteralPath $Csv -NoTypeInformation -Append -Encoding UTF8 } else { $row | Export-Csv -LiteralPath $Csv -NoTypeInformation -Encoding UTF8 }; try { Disable-PnpDevice -InstanceId $d.InstanceId -Confirm:$false -ErrorAction Stop; Write-Output ('[DISABLE REQUESTED] ' + $d.FriendlyName + ' | ' + $d.InstanceId) } catch { Write-Output ('[DISABLE FAILED] ' + $d.FriendlyName + ' | ' + $_.Exception.Message) } }" >>"%LOG%" 2>&1
exit /b 0

:ReportProtected
set "ITEM=%~1"
echo [PROTECTED CHECK] %ITEM%
>>"%LOG%" echo.
>>"%LOG%" echo [PROTECTED DRIVER OR DEVICE CHECK] %ITEM%
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$item = '%ITEM%'; $drivers = @(Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue | Where-Object { $_.Name -ieq $item -or $_.PathName -like ('*' + $item + '*') }); $devices = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -ieq $item }); foreach ($d in $drivers) { Write-Output ('[DRIVER PRESERVED] ' + $d.Name + ' | ' + $d.PathName + ' | ' + $d.State) }; foreach ($d in $devices) { Write-Output ('[DEVICE PRESERVED] ' + $d.FriendlyName + ' | ' + $d.InstanceId + ' | ' + $d.Status) }; if ($drivers.Count -eq 0 -and $devices.Count -eq 0) { Write-Output ('[NOT FOUND BY EXACT NAME/PATH] ' + $item) }" >>"%LOG%" 2>&1
exit /b 0

:ReportUnknownDriver
set "ITEM=%~1"
echo [REVIEW ONLY - UNKNOWN DRIVER] %ITEM% - no changes will be made.
>>"%LOG%" echo.
>>"%LOG%" echo [REVIEW ONLY - UNKNOWN DRIVER] %ITEM%
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$item = '%ITEM%'; $drivers = @(Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue | Where-Object { $_.PathName -like ('*' + $item + '*') -or $_.Name -ieq $item }); if ($drivers.Count -gt 0) { $drivers | Format-List Name,DisplayName,State,StartMode,PathName | Out-String | Write-Output } else { Write-Output ('[NOT FOUND IN LOADED SYSTEM DRIVERS] ' + $item) }" >>"%LOG%" 2>&1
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
