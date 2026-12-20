@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title Flash VAIN - Guided AME-free setup

:: One guided entry point for the supported, native VAIN workflow.
:: This launcher deliberately does not execute the old irreversible debloat/security batch actions.

fltmc.exe >nul 2>&1
if errorlevel 1 goto :VAIN_REQUEST_ELEVATION
goto :VAIN_ADMIN

:VAIN_REQUEST_ELEVATION
echo [INFO] Requesting Administrator privileges through UAC...
set "VAIN_LAUNCHER=%~f0"
set "VAIN_LAUNCHER_DIR=%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "try { $a='/d /c ""{0}""' -f $env:VAIN_LAUNCHER; $p=Start-Process -FilePath $env:ComSpec -ArgumentList $a -Verb RunAs -WorkingDirectory $env:VAIN_LAUNCHER_DIR -Wait -PassThru; exit $p.ExitCode } catch { Write-Host ('[ERROR] Elevation was cancelled or failed: ' + $_.Exception.Message); exit 255 }"
set "VAIN_ELEVATED_EXIT=%ERRORLEVEL%"
if "%VAIN_ELEVATED_EXIT%"=="255" goto :VAIN_ELEVATION_CANCELLED
exit /b %VAIN_ELEVATED_EXIT%

:VAIN_ELEVATION_CANCELLED
echo [ERROR] Administrator elevation was cancelled or failed.
pause
exit /b 1

:VAIN_ADMIN
:VAIN_MENU
cls
echo.
echo ============================================================
echo  FLASH VAIN - GUIDED NATIVE SETUP
echo ============================================================
echo.
echo  1. Apply the supported VAIN setup
echo  2. Restore saved gaming and connectivity changes
echo  3. Exit
echo.
echo  Native Batch/PowerShell setup; no external wizard or package runtime.
echo.
choice /c 123 /n /m "Select an action: "
if errorlevel 3 goto :VAIN_EXIT
if errorlevel 2 goto :VAIN_RESTORE
if errorlevel 1 goto :VAIN_APPLY
goto :VAIN_MENU

:VAIN_APPLY
if not exist "%~dp0Vain-12-Finalize.bat" (
    echo [ERROR] Vain-12-Finalize.bat is missing beside this launcher.
    pause
    goto :VAIN_MENU
)
echo.
echo [WARNING] The final connectivity stage can disable Wi-Fi, Bluetooth, cellular and VPN connectivity.
echo [INFO] Ordinary wired Ethernet is preserved by the connectivity helper.
echo [INFO] Do not run this through a remote connection that depends on a link being disabled.
choice /c YN /n /m "Run the supported VAIN setup now? [Y/N] "
if errorlevel 2 goto :VAIN_MENU

call "%~dp0Vain-12-Finalize.bat"
set "VAIN_APPLY_EXIT=%ERRORLEVEL%"
if "%VAIN_APPLY_EXIT%"=="0" (
    echo [DONE] VAIN setup completed without reported warnings.
) else if "%VAIN_APPLY_EXIT%"=="2" (
    echo [WARNING] VAIN setup completed with warnings. Review the finalizer output.
) else (
    echo [ERROR] VAIN setup returned exit code %VAIN_APPLY_EXIT%.
)
pause
goto :VAIN_MENU

:VAIN_RESTORE
set "VAIN_RESTORE_FAILED=0"
echo.
echo [INFO] Restoring the two VAIN components that maintain explicit rollback snapshots.
echo [INFO] Each restore runs even if the other component reports a failure.
echo.
if exist "%~dp0Executables\Apply-VainGamingProfile.ps1" (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Executables\Apply-VainGamingProfile.ps1" -Restore
    if errorlevel 1 set "VAIN_RESTORE_FAILED=1"
) else (
    echo [ERROR] Apply-VainGamingProfile.ps1 is missing.
    set "VAIN_RESTORE_FAILED=1"
)
if exist "%~dp0Executables\Disable-VainConnectivity.ps1" (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Executables\Disable-VainConnectivity.ps1" -Restore
    if errorlevel 1 set "VAIN_RESTORE_FAILED=1"
) else (
    echo [ERROR] Disable-VainConnectivity.ps1 is missing.
    set "VAIN_RESTORE_FAILED=1"
)
if "%VAIN_RESTORE_FAILED%"=="0" (
    echo [DONE] Both snapshot-backed restore operations reported success.
) else (
    echo [WARNING] One or more restore operations failed. Keep the saved state files and review the errors above.
)
echo [INFO] This restore covers only the saved gaming and connectivity snapshots.
echo [INFO] It does not uninstall applications or reverse every general Windows, OEM, file-association or power-plan change.
pause
goto :VAIN_MENU

:VAIN_EXIT
endlocal
exit /b 0
