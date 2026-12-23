@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title FLASH - Restore Windows Update Policy Backup
color 1F

echo.
echo  ============================================================
echo   FLASH - Restore Windows Update Policy Backup
echo  ============================================================
echo.
echo  This restores the registry snapshot created by the enable tool.
echo  You can choose a restore point; ENTER selects the newest one.
echo  The helper is hash-verified and can be retrieved automatically.
echo.

:: Request elevation before accessing the protected ProgramData cache.
fltmc >nul 2>&1
if errorlevel 1 (
    echo [INFO] Administrator permission is required. Requesting UAC...
    set "FLASH_SELF=%~f0"
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:FLASH_SELF -Verb RunAs"
    exit /b
)

:: Prefer a package-local helper. Verify every copy before execution.
:: A missing or altered helper is recovered from this immutable commit.
set "FLASH_ENGINE_SHA256=0a52ed45c5ce0ae7dd67d34758ff1bcf10a7e2bc6e773105a1a15129ebe870d4"
set "FLASH_ENGINE_URL=https://raw.githubusercontent.com/flashhez777/windows-tools/a6884a23ef6517e1ab3bf0fb74437565aad3a0cd/WindowsUpdatePolicyEngine.ps1"
set "FLASH_ENGINE_LOCAL=%~dp0WindowsUpdatePolicyEngine.ps1"
set "FLASH_ENGINE_CACHE=%ProgramData%\FLASH\Tools\WindowsUpdatePolicyEngine.ps1"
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
echo [ERROR] Could not download and verify WindowsUpdatePolicyEngine.ps1.
echo [INFO] Check HTTPS access to raw.githubusercontent.com and try the full repository ZIP.
pause
exit /b 2

:RUN_ENGINE
if not exist "%ENGINE%" (
    echo [ERROR] Verified helper is still missing: "%ENGINE%"
    pause
    exit /b 2
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ENGINE%" -Mode Restore
set "RESULT=%ERRORLEVEL%"

echo.
if not "%RESULT%"=="0" echo [ERROR] Restore did not complete successfully.
pause
exit /b %RESULT%
