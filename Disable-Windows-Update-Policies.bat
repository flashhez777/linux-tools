@echo off
setlocal EnableExtensions
chcp 65001 >nul
title FLASH - Disable Windows Update Policies
color 1F

echo.
echo  ============================================================
echo   FLASH - Disable Windows Update Policies
echo  ============================================================
echo.
echo  This applies machine-wide Windows Update restrictions, disables
echo  Store automatic app updates, and disables Delivery Optimization
echo  peer sharing. A registry backup is created before any changes.
echo.
echo  WARNING: Windows security and quality updates will be blocked.
echo  Use Restore-Windows-Update-Disable-Policies.bat to roll back.
echo.

:: Request elevation without changing Windows Update services or tasks.
fltmc >nul 2>&1
if errorlevel 1 (
    echo [INFO] Administrator permission is required. Requesting UAC...
    set "FLASH_SELF=%~f0"
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:FLASH_SELF -Verb RunAs"
    exit /b
)

set "ENGINE=%~dp0WindowsUpdateDisablePolicyEngine.ps1"
if not exist "%ENGINE%" (
    echo [ERROR] Missing helper: WindowsUpdateDisablePolicyEngine.ps1
    pause
    exit /b 2
)

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ENGINE%" -Mode Disable
set "RESULT=%ERRORLEVEL%"

echo.
if "%RESULT%"=="0" (
    echo [SUCCESS] Windows Update disable policies were applied.
    echo [INFO] Review the backup location and README before continuing.
) else if "%RESULT%"=="3" (
    echo [SKIPPED] A domain, Entra ID, or WSUS-managed configuration was detected.
    echo [INFO] No registry changes were made.
) else (
    echo [ERROR] The operation failed. Review the PowerShell output and log.
)
echo.
pause
exit /b %RESULT%
