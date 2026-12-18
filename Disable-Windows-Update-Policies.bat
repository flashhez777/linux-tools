@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title FLASH - Disable Windows Update Policies
color 1F

echo.
echo  ============================================================
echo   FLASH - Disable Windows Update Policies
echo  ============================================================
echo.
echo  Applies reversible machine-wide Windows Update restrictions.
echo  Store automatic app updates and Delivery Optimization peer sharing
echo  are also disabled. A registry backup is created before changes.
echo.
echo  WARNING: Automatic security and feature update delivery is suspended.
echo  Use Restore-Windows-Update-Disable-Policies.bat to roll back.
echo.

:: Request elevation first so the protected ProgramData cache is writable.
fltmc >nul 2>&1
if errorlevel 1 (
    echo [INFO] Administrator permission is required. Requesting UAC...
    set "FLASH_SELF=%~f0"
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:FLASH_SELF -Verb RunAs"
    exit /b
)

:: Prefer the package-local helper, but verify it against the pinned release.
:: If the user downloaded only this BAT, bootstrap the exact helper to ProgramData.
set "FLASH_ENGINE_SHA256=afc92649207c45f9e93285240bd316c68512140561def844d6d2497b1c572268"
set "FLASH_ENGINE_URL=https://raw.githubusercontent.com/flashhez777/windows-tools/41f0e9da1bdcda414124b29b996363f2b090239e/WindowsUpdateDisablePolicyEngine.ps1"
set "FLASH_ENGINE_LOCAL=%~dp0WindowsUpdateDisablePolicyEngine.ps1"
set "FLASH_ENGINE_CACHE=%ProgramData%\FLASH\Tools\WindowsUpdateDisablePolicyEngine.ps1"
set "ENGINE=%FLASH_ENGINE_LOCAL%"

if not exist "%ENGINE%" (
    echo [WARN] The PowerShell helper is not beside this launcher.
    set "ENGINE=%FLASH_ENGINE_CACHE%"
) else (
    set "FLASH_ENGINE_CHECK=%ENGINE%"
    powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "try { $h=(Get-FileHash -LiteralPath $env:FLASH_ENGINE_CHECK -Algorithm SHA256 -ErrorAction Stop).Hash; if ($h -ieq $env:FLASH_ENGINE_SHA256) { exit 0 }; exit 1 } catch { exit 1 }" >nul 2>&1
    if errorlevel 1 (
        echo [WARN] The local helper failed SHA-256 verification. Using the pinned release copy.
        set "ENGINE=%FLASH_ENGINE_CACHE%"
    )
)

:: Verify a previously cached copy before reusing it.
if exist "%ENGINE%" (
    set "FLASH_ENGINE_CHECK=%ENGINE%"
    powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "try { $h=(Get-FileHash -LiteralPath $env:FLASH_ENGINE_CHECK -Algorithm SHA256 -ErrorAction Stop).Hash; if ($h -ieq $env:FLASH_ENGINE_SHA256) { exit 0 }; exit 1 } catch { exit 1 }" >nul 2>&1
    if errorlevel 1 (
        echo [WARN] The cached helper failed SHA-256 verification. Re-downloading it.
        del /f /q "%ENGINE%" >nul 2>&1
    )
)

:: Download only over HTTPS, force TLS 1.2, validate SHA-256, then publish atomically.
if not exist "%ENGINE%" (
    echo [INFO] Retrieving the verified Windows Update policy engine...
    set "FLASH_ENGINE_TARGET=%ENGINE%"
    powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $target=$env:FLASH_ENGINE_TARGET; $temp=Join-Path $env:TEMP ('WindowsUpdateDisablePolicyEngine.'+[guid]::NewGuid().ToString('N')+'.download'); try { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null; Invoke-WebRequest -Uri $env:FLASH_ENGINE_URL -OutFile $temp -UseBasicParsing -ErrorAction Stop; $actual=(Get-FileHash -LiteralPath $temp -Algorithm SHA256 -ErrorAction Stop).Hash; if ($actual -ine $env:FLASH_ENGINE_SHA256) { throw ('SHA-256 mismatch. Expected '+$env:FLASH_ENGINE_SHA256+'; received '+$actual) }; Move-Item -LiteralPath $temp -Destination $target -Force -ErrorAction Stop; Write-Host ('Verified helper installed: '+$target); exit 0 } catch { Write-Error $_; exit 1 } finally { Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue }"
    if errorlevel 1 (
        echo [ERROR] Could not download and verify WindowsUpdateDisablePolicyEngine.ps1.
        echo [INFO] Check HTTPS access to raw.githubusercontent.com and try the full repository ZIP.
        pause
        exit /b 2
    )
)

if not exist "%ENGINE%" (
    echo [ERROR] Verified helper is still missing: "%ENGINE%"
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
