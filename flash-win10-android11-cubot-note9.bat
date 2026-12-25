@echo off
setlocal
set "FLASH_ROOT=%LOCALAPPDATA%\FLASH\Windows10Android"
set "FLASH_PS1=%FLASH_ROOT%\flash-win10-android11-cubot-note9.ps1"
set "FLASH_URL=https://raw.githubusercontent.com/flashhez777/linux-tools/feature/win10-android-adb-cubot-note9-20261224/flash-win10-android11-cubot-note9.ps1"

if not exist "%FLASH_PS1%" (
    if not exist "%FLASH_ROOT%" mkdir "%FLASH_ROOT%"
    if errorlevel 1 (
        echo [ERROR] Could not create %FLASH_ROOT%.
        pause
        exit /b 1
    )
    echo [INFO] Downloading the FLASH Windows 10 Android installer...
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri '%FLASH_URL%' -OutFile '%FLASH_PS1%'"
    if errorlevel 1 (
        echo [ERROR] Could not download the PowerShell installer.
        del "%FLASH_PS1%" >nul 2>nul
        pause
        exit /b 1
    )
)
if not exist "%FLASH_PS1%" (
    echo [ERROR] The PowerShell installer is missing.
    pause
    exit /b 1
)

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%FLASH_PS1%" %*
set "FLASH_EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%FLASH_EXIT_CODE%"=="0" echo FLASH Android setup exited with code %FLASH_EXIT_CODE%.
pause
exit /b %FLASH_EXIT_CODE%
