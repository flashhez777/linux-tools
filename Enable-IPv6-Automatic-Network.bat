@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title FLASH - IPv6 and Automatic Network Configuration
color 1F

set "ENGINE=%~dp0Enable-IPv6-Automatic-Network.ps1"

if not exist "%ENGINE%" (
    echo.
    echo [FLASH ERROR] Missing helper: Enable-IPv6-Automatic-Network.ps1
    echo Keep the BAT launcher and PowerShell helper in the same folder.
    echo.
    pause
    exit /b 2
)

if /I "%~1"=="--validate" goto VALIDATE

fltmc >nul 2>&1
if errorlevel 1 goto ELEVATE
goto RUN

:VALIDATE
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ENGINE%" -ValidateOnly
set "FLASH_RESULT=%ERRORLEVEL%"
exit /b %FLASH_RESULT%

:ELEVATE
echo.
echo ============================================================
echo FLASH NETWORK REPAIR - ADMINISTRATOR ELEVATION REQUIRED
echo ============================================================
echo Requesting Administrator privileges...
echo.
set "FLASH_ENGINE=%ENGINE%"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$engine = $env:FLASH_ENGINE; if ([string]::IsNullOrWhiteSpace($engine) -or -not (Test-Path -LiteralPath $engine -PathType Leaf)) { Write-Error 'The network repair engine path is empty or does not exist.'; exit 2 }; $engine = [System.IO.Path]::GetFullPath($engine); $arguments = '-NoLogo -NoProfile -ExecutionPolicy Bypass -File ' + [char]34 + $engine + [char]34; try { $process = Start-Process -FilePath 'powershell.exe' -ArgumentList $arguments -Verb RunAs -Wait -PassThru -ErrorAction Stop; exit $process.ExitCode } catch { Write-Error $_; exit 1 }"
set "FLASH_RESULT=%ERRORLEVEL%"
if not "%FLASH_RESULT%"=="0" (
    echo.
    echo [FLASH ERROR] Network repair did not complete. Exit code: %FLASH_RESULT%
    pause
)
exit /b %FLASH_RESULT%

:RUN
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ENGINE%"
set "FLASH_RESULT=%ERRORLEVEL%"
echo.
if "%FLASH_RESULT%"=="0" (
    echo [FLASH] Automatic IPv4 and IPv6 configuration completed.
) else (
    echo [FLASH ERROR] Network repair reported failures. Exit code: %FLASH_RESULT%
    echo Review %%ProgramData%%\FLASH\IPv6AutomaticNetwork\IPv6AutomaticNetwork.log
)
echo.
pause
exit /b %FLASH_RESULT%
