@echo off
setlocal EnableExtensions
set "SCRIPT=%~dp0MrRobotDesktop.ps1"
if not exist "%SCRIPT%" (
  echo [FLASH ERROR] MrRobotDesktop.ps1 was not found beside this launcher.
  pause
  exit /b 2
)
set "MODE=%~1"
if /i "%MODE%"=="restore" (
  powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" -Restore
) else if /i "%MODE%"=="--validate" (
  powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" -ValidateOnly
) else (
  powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%"
)
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo [FLASH ERROR] Mr. Robot desktop customization failed with exit code %RC%.
exit /b %RC%
