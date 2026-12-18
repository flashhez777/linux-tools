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
echo  Disables update services and Update/Orchestrator/Medic scheduled tasks
echo  where Windows permits, plus policies and service-scoped firewall blocks.
echo  A full policy/service/task/firewall restore point is saved before changes.
echo.
echo  WARNING: Automatic security/feature updates are suspended. BITS and DoSvc
echo  are shared services; protected components may reject disablement.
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

:: Prefer a package-local helper. All helper copies are SHA-256 verified.
:: A missing helper is recovered from the immutable merged release commit.
set "FLASH_ENGINE_SHA256=bcb4796aefac6bd3f57e5f985d2c30a133dbd00f97798565c86d5386890afd66"
set "FLASH_ENGINE_URL=https://raw.githubusercontent.com/flashhez777/windows-tools/09ad59858b629f5960c91bc3d9ebb937bf97b84d/WindowsUpdateDisablePolicyEngine.ps1"
set "FLASH_ENGINE_LOCAL=%~dp0WindowsUpdateDisablePolicyEngine.ps1"
set "FLASH_ENGINE_CACHE=%ProgramData%\FLASH\Tools\WindowsUpdateDisablePolicyEngine.ps1"
set "ENGINE=%FLASH_ENGINE_LOCAL%"

if exist "%ENGINE%" goto :VERIFY_LOCAL
set "ENGINE=%FLASH_ENGINE_CACHE%"
goto :VERIFY_CACHE

:VERIFY_LOCAL
set "FLASH_ENGINE_CHECK=%ENGINE%"
powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; try { $hash=Get-FileHash -LiteralPath $env:FLASH_ENGINE_CHECK -Algorithm SHA256 -ErrorAction Stop; if ($hash.Hash -ieq $env:FLASH_ENGINE_SHA256) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto :RUN_ENGINE
echo [WARN] Local helper failed SHA-256 verification. Switching to the pinned release copy.
set "ENGINE=%FLASH_ENGINE_CACHE%"

:VERIFY_CACHE
if not exist "%ENGINE%" goto :DOWNLOAD_ENGINE
set "FLASH_ENGINE_CHECK=%ENGINE%"
powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; try { $hash=Get-FileHash -LiteralPath $env:FLASH_ENGINE_CHECK -Algorithm SHA256 -ErrorAction Stop; if ($hash.Hash -ieq $env:FLASH_ENGINE_SHA256) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto :RUN_ENGINE
echo [WARN] Cached helper failed SHA-256 verification. Re-downloading it.
del /f /q "%ENGINE%" >nul 2>&1

:DOWNLOAD_ENGINE
echo [INFO] Retrieving the verified Windows Update policy engine...
set "FLASH_ENGINE_TARGET=%ENGINE%"
powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $target=$env:FLASH_ENGINE_TARGET; $temp=$target+'.download'; try { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $parent=Split-Path -Parent $target; New-Item -ItemType Directory -Path $parent -Force | Out-Null; Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue; Invoke-WebRequest -Uri $env:FLASH_ENGINE_URL -OutFile $temp -UseBasicParsing -ErrorAction Stop; $hash=Get-FileHash -LiteralPath $temp -Algorithm SHA256 -ErrorAction Stop; if ($hash.Hash -ine $env:FLASH_ENGINE_SHA256) { throw 'Downloaded helper failed SHA-256 integrity verification.' }; Move-Item -LiteralPath $temp -Destination $target -Force -ErrorAction Stop; Write-Host 'Verified helper installed.'; exit 0 } catch { Write-Error $_; exit 1 } finally { Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue }"
if errorlevel 1 goto :DOWNLOAD_FAILED
if not exist "%ENGINE%" goto :DOWNLOAD_FAILED
goto :RUN_ENGINE

:DOWNLOAD_FAILED
echo [ERROR] Could not download and verify WindowsUpdateDisablePolicyEngine.ps1.
echo [INFO] Check HTTPS access to raw.githubusercontent.com and try the full repository ZIP.
pause
exit /b 2

:RUN_ENGINE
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
) else if "%RESULT%"=="4" (
    echo [WARNING] The policy/firewall layer was applied, but some update services,
    echo [WARNING] scheduled tasks, or active update workers remain. Review the log.
    echo [INFO] A backup is available for rollback with the Restore launcher.
) else (
    echo [ERROR] The operation failed. Review the PowerShell output and log.
)
echo.
pause
exit /b %RESULT%
