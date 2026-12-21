@echo off
setlocal EnableExtensions

title FLASH Noir - Native Windows Dark Theme

set "ENGINE=%~dp0WindowsNoirTheme.ps1"
if not exist "%ENGINE%" (
    echo [ERROR] WindowsNoirTheme.ps1 was not found beside this batch file.
    echo [INFO] Download the complete windows-tools repository or keep both files together.
    pause
    exit /b 2
)

if /i "%~1"=="restore" (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ENGINE%" -Restore
) else (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ENGINE%"
)

set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
    echo.
    echo [ERROR] FLASH Noir did not complete successfully. Exit code: %RESULT%
) else (
    echo.
    echo [DONE] FLASH Noir native dark-mode operation completed.
)
echo.
pause
endlocal & exit /b %RESULT%
