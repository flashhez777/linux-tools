@echo off
setlocal EnableExtensions
chcp 65001 >nul
title FLASH - Enable Windows Update, Drivers and Microsoft Update
color 1F

echo.
echo  ============================================================
echo   FLASH - Enable Windows Update, Drivers and Microsoft Update
echo  ============================================================
echo.
echo  Enables the public Windows Update service for quality, feature,
echo  driver and other updates. Enables Microsoft Update products,
echo  supported optional updates, and automatic update installation.
echo.
echo  Uses the normal public release channel. It does not enroll this PC
echo  in Windows Insider preview builds or bypass Microsoft's safeguards.
echo.

:: Request elevation.
fltmc >nul 2>&1
if errorlevel 1 (
    echo [INFO] Administrator permission is required. Requesting UAC...
    powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

set "ENGINE=%~dp0WindowsUpdatePolicyEngine.ps1"
set "REGFILE=%~dp0Enable-Windows-Update-Policies.reg"

if not exist "%ENGINE%" (
    echo [ERROR] Missing helper: WindowsUpdatePolicyEngine.ps1
    pause
    exit /b 2
)

if not exist "%REGFILE%" (
    echo [ERROR] Missing registry file: Enable-Windows-Update-Policies.reg
    pause
    exit /b 2
)

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ENGINE%" -Mode Apply -RegistryFile "%REGFILE%"
set "RESULT=%ERRORLEVEL%"

echo.
if "%RESULT%"=="0" (
    echo [SUCCESS] Windows Update policies have been configured.
    echo [INFO] A scan was requested. Check Settings for available updates.
    start "" "ms-settings:windowsupdate"
) else if "%RESULT%"=="3" (
    echo [SKIPPED] Organization or WSUS management was detected. No changes were made.
) else (
    echo [ERROR] The operation reported an error. Review the PowerShell output above.
)
echo.
pause
exit /b %RESULT%
