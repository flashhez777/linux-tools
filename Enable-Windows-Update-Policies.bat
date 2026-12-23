@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title FLASH - Enable Windows Update and Insider Servicing
color 1F

set "INSIDER_CHANNEL=%~1"
if not defined INSIDER_CHANNEL set "INSIDER_CHANNEL=All"

echo.
echo  ============================================================
echo   FLASH - Enable Windows Update and Insider Servicing
echo  ============================================================
echo.
echo  Enables public Windows Update sources for quality, feature,
echo  driver and other updates, Microsoft Update and automatic updates.
echo  Default channel: All (current Experimental preview track).
echo  On supported Windows 11 builds, the Insider setup page opens after apply.
echo  You must still link your registered Microsoft account and accept terms.
echo.
echo  Canary and Dev now map to Experimental. Beta and ReleasePreview
echo  are separate choices. A PC can use only one preview channel.
echo  Windows 10 uses the public channel only.
echo.

:: Request elevation and preserve the selected channel.
fltmc >nul 2>&1
if errorlevel 1 (
    echo [INFO] Administrator permission is required. Requesting UAC...
    set "FLASH_SELF=%~f0"
    set "FLASH_CHANNEL=%INSIDER_CHANNEL%"
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:FLASH_SELF -ArgumentList $env:FLASH_CHANNEL -Verb RunAs"
    exit /b
)

set "REGFILE=%~dp0Enable-Windows-Update-Policies.reg"
if not exist "%REGFILE%" (
    echo [ERROR] Missing registry file: Enable-Windows-Update-Policies.reg
    pause
    exit /b 2
)

:: Prefer a package-local helper. Verify every copy before execution.
:: A missing or altered helper is recovered from this immutable commit.
set "FLASH_ENGINE_SHA256=7f027a977bc7c449291b54a1beffe25ad3a904a2678669aec49537d20259905a"
set "FLASH_ENGINE_URL=https://raw.githubusercontent.com/flashhez777/windows-tools/b4a139653928a56a2549f4118300b1c10c8689b8/WindowsUpdatePolicyEngine.ps1"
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

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ENGINE%" -Mode Apply -RegistryFile "%REGFILE%" -InsiderChannel "%INSIDER_CHANNEL%"
set "RESULT=%ERRORLEVEL%"

echo.
if "%RESULT%"=="0" (
    echo [SUCCESS] Windows Update policies have been configured.
    echo [INFO] Review the selected channel and eligibility notes above.
    if /I "%INSIDER_CHANNEL%"=="Public" goto :OPEN_WINDOWS_UPDATE
    set "FLASH_BUILD="
    for /f "tokens=3" %%B in ('reg.exe query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v CurrentBuildNumber 2^>nul') do set "FLASH_BUILD=%%B"
    if not defined FLASH_BUILD goto :OPEN_WINDOWS_UPDATE
    if %FLASH_BUILD% LSS 22000 goto :OPEN_WINDOWS_UPDATE
    echo [ACTION REQUIRED] Finish Windows Insider enrollment in Settings.
    echo [INFO] Select Get started, link your registered Microsoft account, and accept program terms.
    start "" "ms-settings:windowsinsiderprogram"
    goto :SETTINGS_OPENED
:OPEN_WINDOWS_UPDATE
    start "" "ms-settings:windowsupdate"
:SETTINGS_OPENED
) else if "%RESULT%"=="3" (
    echo [SKIPPED] Organization or WSUS management was detected. No changes were made.
) else (
    echo [ERROR] The operation reported an error. Review the PowerShell output above.
)
echo.
pause
exit /b %RESULT%
