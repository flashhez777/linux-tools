@echo off
setlocal EnableExtensions

rem Discord Phoenix + Sunbird unattended installer/updater for Windows 10/11.
rem Downloads the latest phoenix-installer release, verifies its SHA-256,
rem then invokes the documented non-interactive --install --yes mode.

title Discord Phoenix + Sunbird Installer
set "ARCH=amd64"
if /i "%PROCESSOR_ARCHITEW6432%"=="ARM64" set "ARCH=arm64"
if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "ARCH=arm64"

set "ASSET=phoenix-installer-windows-%ARCH%.exe"
set "BASE=https://github.com/ArthurSimin/phoenix-installer/releases/latest/download"
set "WORK=%TEMP%\phoenix-sunbird-%RANDOM%-%RANDOM%"
set "INSTALLER=%WORK%\%ASSET%"
set "CHECKSUMS=%WORK%\checksums.txt"

echo.
echo  Discord Phoenix + Sunbird
echo  -------------------------
echo  Downloading the latest installer for %ARCH%...

where curl.exe >nul 2>&1
if errorlevel 1 (
    echo  curl.exe was not found. Windows 10 1803 or newer is required.
    exit /b 1
)

mkdir "%WORK%" >nul 2>&1
if errorlevel 1 goto :download_failed

curl.exe --fail --location --silent --show-error --retry 3 --retry-delay 2 --output "%INSTALLER%" "%BASE%/%ASSET%"
if errorlevel 1 goto :download_failed

curl.exe --fail --location --silent --show-error --retry 3 --retry-delay 2 --output "%CHECKSUMS%" "%BASE%/checksums.txt"
if errorlevel 1 goto :download_failed

echo  Verifying installer SHA-256...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $asset='%ASSET%'; $exe='%INSTALLER%'; $sum='%CHECKSUMS%'; $line=Get-Content -LiteralPath $sum | Where-Object { $_ -match ('  ' + [regex]::Escape($asset) + '$') } | Select-Object -First 1; if (-not $line) { throw 'Installer checksum is missing.' }; $expected=($line -split '\s+')[0].ToLowerInvariant(); $actual=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant(); if ($actual -ne $expected) { throw 'Installer SHA-256 mismatch.' }; & $exe --install --yes; exit $LASTEXITCODE"
set "RC=%ERRORLEVEL%"

rmdir /s /q "%WORK%" >nul 2>&1

if not "%RC%"=="0" (
    echo.
    echo  Installation failed. Exit code: %RC%
    exit /b %RC%
)

echo.
echo  Installation/update completed successfully.
echo  Launch Discord Phoenix from the Sunbird shortcut.
exit /b 0

:download_failed
echo.
echo  Download failed. Check your internet connection, proxy, or firewall.
rmdir /s /q "%WORK%" >nul 2>&1
exit /b 1
