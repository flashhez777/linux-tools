@echo off
setlocal EnableExtensions
chcp 65001 >nul
title FLASH - Restore Windows Update Policies
color 1F

echo.
echo  ============================================================
echo   FLASH - Restore Windows Update Policy Backup
echo  ============================================================
echo.
echo  Restores the registry state captured before the disable tool ran.
echo  When multiple backups exist, the newest is selected by default.
echo.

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

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ENGINE%" -Mode Restore
set "RESULT=%ERRORLEVEL%"

echo.
if "%RESULT%"=="0" (
    echo [SUCCESS] The saved registry state was restored.
    echo [INFO] Open Settings and run Windows Update manually.
) else (
    echo [ERROR] Restore did not complete successfully. Review the log.
)
echo.
pause
exit /b %RESULT%
