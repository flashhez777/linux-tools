@echo off
setlocal EnableExtensions DisableDelayedExpansion

title FLASH - Windows 10/11 Display DPI Override (70%%)

set "REG_DESKTOP=HKCU\Control Panel\Desktop"
set "STATE_DIR=%LOCALAPPDATA%\FLASH\DisplayDPI70"
set "STATE_FILE=%STATE_DIR%\original-state.ini"

if /i "%~1"=="restore" goto :RESTORE
if /i "%~1"=="apply" goto :APPLY
if /i "%~1"=="help" goto :HELP
if not "%~1"=="" goto :USAGE
goto :APPLY

:APPLY
echo.
echo ============================================================
echo  FLASH - Windows 10/11 Display DPI Override
echo ============================================================
echo.
echo This applies an EXPERIMENTAL per-user 70%% DPI registry hint.
echo It requests one common DPI scale across all connected displays.
echo.
echo IMPORTANT:
echo   - 70%% is below the Windows-supported custom scaling range.
echo   - Windows may ignore this value or normalize it to 100%%.
echo   - App-specific DPI awareness can override system scaling.
echo   - Text size cannot be set below 100%% with Windows' native
echo     Accessibility ^> Text size control.
echo   - A sign-out is normally required to reload user DPI settings.
echo.
echo The operation changes only these values in the current user's
echo HKCU\Control Panel\Desktop key:
echo   LogPixels       = 67 DPI (about 69.8%%)
echo   Win8DpiScaling  = 1 (one scale factor for all displays)
echo.
echo No administrator elevation is required or requested.
echo.

if not defined LOCALAPPDATA (
    echo [ERROR] LOCALAPPDATA is not defined for this user.
    exit /b 2
)

set "WINBUILD="
for /f "tokens=3" %%B in ('reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v CurrentBuildNumber 2^>nul ^| findstr /i /c:"CurrentBuildNumber"') do set "WINBUILD=%%B"

if not defined WINBUILD (
    echo [ERROR] Could not identify the Windows build.
    exit /b 2
)

if %WINBUILD% LSS 10240 (
    echo [ERROR] This utility supports Windows 10 build 10240 and newer.
    exit /b 2
)

if exist "%STATE_FILE%" (
    echo [ERROR] A previous original-state snapshot already exists:
    echo         "%STATE_FILE%"
    echo.
    echo Restore the previous change before applying it again:
    echo   %~nx0 restore
    exit /b 3
)

set "OLD_LOGPIXELS_PRESENT=0"
set "OLD_LOGPIXELS_TYPE="
set "OLD_LOGPIXELS_DATA="
set "OLD_WIN8_PRESENT=0"
set "OLD_WIN8_TYPE="
set "OLD_WIN8_DATA="
set "UNSUPPORTED_TYPE="

for /f "tokens=1,2,3" %%A in ('reg query "%REG_DESKTOP%" /v LogPixels 2^>nul ^| findstr /i /c:"LogPixels"') do (
    if /i "%%B"=="REG_DWORD" (
        set "OLD_LOGPIXELS_PRESENT=1"
        set "OLD_LOGPIXELS_TYPE=%%B"
        set "OLD_LOGPIXELS_DATA=%%C"
    ) else (
        set "UNSUPPORTED_TYPE=LogPixels"
    )
)

for /f "tokens=1,2,3" %%A in ('reg query "%REG_DESKTOP%" /v Win8DpiScaling 2^>nul ^| findstr /i /c:"Win8DpiScaling"') do (
    if /i "%%B"=="REG_DWORD" (
        set "OLD_WIN8_PRESENT=1"
        set "OLD_WIN8_TYPE=%%B"
        set "OLD_WIN8_DATA=%%C"
    ) else (
        set "UNSUPPORTED_TYPE=Win8DpiScaling"
    )
)

if defined UNSUPPORTED_TYPE (
    echo [ERROR] %UNSUPPORTED_TYPE% exists with an unexpected registry type.
    echo         No settings were changed.
    exit /b 4
)

if not exist "%STATE_DIR%" mkdir "%STATE_DIR%" 2>nul
if not exist "%STATE_DIR%" (
    echo [ERROR] Could not create the per-user rollback directory.
    exit /b 5
)

(
    echo LOGPIXELS_PRESENT=%OLD_LOGPIXELS_PRESENT%
    echo LOGPIXELS_TYPE=%OLD_LOGPIXELS_TYPE%
    echo LOGPIXELS_DATA=%OLD_LOGPIXELS_DATA%
    echo WIN8_PRESENT=%OLD_WIN8_PRESENT%
    echo WIN8_TYPE=%OLD_WIN8_TYPE%
    echo WIN8_DATA=%OLD_WIN8_DATA%
) > "%STATE_FILE%"

if not exist "%STATE_FILE%" (
    echo [ERROR] Could not save the original registry values.
    exit /b 5
)

echo [1/2] Setting the requested DPI value...
reg add "%REG_DESKTOP%" /v LogPixels /t REG_DWORD /d 0x43 /f >nul
if errorlevel 1 goto :APPLY_FAILED

echo [2/2] Enabling one scale factor across all displays...
reg add "%REG_DESKTOP%" /v Win8DpiScaling /t REG_DWORD /d 0x1 /f >nul
if errorlevel 1 goto :APPLY_FAILED

reg query "%REG_DESKTOP%" /v LogPixels 2>nul | findstr /i /c:"0x43" >nul
if errorlevel 1 goto :APPLY_FAILED

reg query "%REG_DESKTOP%" /v Win8DpiScaling 2>nul | findstr /i /c:"0x1" >nul
if errorlevel 1 goto :APPLY_FAILED

echo.
echo [DONE] Both requested registry values were written and verified.
echo [BACKUP] Original values:
echo          "%STATE_FILE%"
echo.
echo [IMPORTANT] Registry verification does not prove that Windows
echo             accepted 70%% as an effective display scale. Windows
echo             documents 100%% as the minimum custom scale.
echo.
echo Sign out and sign back in to let Windows reload per-user DPI.
choice /C YN /N /M "Sign out now? [Y/N]: "
if errorlevel 2 goto :APPLY_COMPLETE
shutdown.exe /l
exit /b 0

:APPLY_COMPLETE
echo.
echo Sign out manually later, or restart Windows.
exit /b 0

:APPLY_FAILED
echo.
echo [ERROR] The registry write or verification failed.
echo [ROLLBACK] Restoring the saved original values...
call :RESTORE_STATE
if errorlevel 1 (
    echo [CRITICAL] Automatic rollback failed.
    echo             Keep this recovery file:
    echo             "%STATE_FILE%"
    echo             Run this script with the RESTORE argument.
    exit /b 6
)
del /q "%STATE_FILE%" >nul 2>&1
echo [DONE] Original values were restored.
exit /b 7

:RESTORE
echo.
echo ============================================================
echo  FLASH - Restore original display DPI values
echo ============================================================
echo.

if not exist "%STATE_FILE%" (
    echo [ERROR] No saved original-state snapshot was found.
    echo         Nothing was changed.
    exit /b 3
)

call :RESTORE_STATE
if errorlevel 1 (
    echo [ERROR] One or more values could not be restored.
    echo         The snapshot was kept for another attempt:
    echo         "%STATE_FILE%"
    exit /b 6
)

del /q "%STATE_FILE%" >nul 2>&1
if exist "%STATE_FILE%" (
    echo [WARNING] Registry values were restored, but the snapshot
    echo           file could not be deleted:
    echo           "%STATE_FILE%"
) else (
    rmdir "%STATE_DIR%" 2>nul
    echo [DONE] Original DPI values restored.
)
echo.
echo Sign out and sign back in to reload the restored DPI settings.
exit /b 0

:RESTORE_STATE
for /f "usebackq tokens=1,* delims==" %%A in ("%STATE_FILE%") do set "%%A=%%B"

if "%LOGPIXELS_PRESENT%"=="1" (
    reg add "%REG_DESKTOP%" /v LogPixels /t "%LOGPIXELS_TYPE%" /d "%LOGPIXELS_DATA%" /f >nul
    if errorlevel 1 exit /b 1
) else (
    reg query "%REG_DESKTOP%" /v LogPixels >nul 2>&1
    if not errorlevel 1 (
        reg delete "%REG_DESKTOP%" /v LogPixels /f >nul
        if errorlevel 1 exit /b 1
    )
)

if "%WIN8_PRESENT%"=="1" (
    reg add "%REG_DESKTOP%" /v Win8DpiScaling /t "%WIN8_TYPE%" /d "%WIN8_DATA%" /f >nul
    if errorlevel 1 exit /b 1
) else (
    reg query "%REG_DESKTOP%" /v Win8DpiScaling >nul 2>&1
    if not errorlevel 1 (
        reg delete "%REG_DESKTOP%" /v Win8DpiScaling /f >nul
        if errorlevel 1 exit /b 1
    )
)
exit /b 0

:HELP
echo Usage:
echo   %~nx0          Apply the experimental 70%% DPI registry hint
echo   %~nx0 apply    Apply the experimental 70%% DPI registry hint
echo   %~nx0 restore  Restore the two original registry values
echo   %~nx0 help     Show this help
echo.
echo Run as the Windows user whose display settings should change.
echo Administrator elevation is not required.
exit /b 0

:USAGE
echo [ERROR] Unknown argument: %~1
echo.
goto :HELP
