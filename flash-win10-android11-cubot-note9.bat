@echo off
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0flash-win10-android11-cubot-note9.ps1" %*
set "FLASH_EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%FLASH_EXIT_CODE%"=="0" echo FLASH Android setup exited with code %FLASH_EXIT_CODE%.
pause
exit /b %FLASH_EXIT_CODE%
