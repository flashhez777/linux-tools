@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Flash VAIN - Compatibility Launcher

if not exist "%~dp0Vain-12-Finalize.bat" (
    echo [ERROR] Vain-12-Finalize.bat is missing beside this compatibility launcher.
    exit /b 1
)

call "%~dp0Vain-12-Finalize.bat" %*
set "VAIN_EXIT_CODE=%ERRORLEVEL%"
endlocal & exit /b %VAIN_EXIT_CODE%
