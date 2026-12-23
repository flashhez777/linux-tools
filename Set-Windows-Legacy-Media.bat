@echo off
setlocal EnableExtensions EnableDelayedExpansion
title FLASH - Windows Legacy Media Installer
color 07

rem FLASH native batch installer. It relies on inbox Windows command-line utilities.
set "SCRIPT_VERSION=2.2.0"
set "DISM=%SystemRoot%\System32\dism.exe"
set "REG=%SystemRoot%\System32\reg.exe"
set "FINDSTR=%SystemRoot%\System32\findstr.exe"
set "SCHTASKS=%SystemRoot%\System32\schtasks.exe"
set "ICACLS=%SystemRoot%\System32\icacls.exe"
set "TIMEOUT=%SystemRoot%\System32\timeout.exe"
set "CURL=%SystemRoot%\System32\curl.exe"
set "BITSADMIN=%SystemRoot%\System32\bitsadmin.exe"
set "CERTUTIL=%SystemRoot%\System32\certutil.exe"

rem Fixed upstream versions and published SHA-2 digests prevent executing moving or tampered downloads.
set "DX_URL=https://download.microsoft.com/download/8/4/a/84a35bf1-dafe-4ae8-82af-ad2ae20b6b14/directx_Jun2010_redist.exe"
set "DX_SHA512=04c6347e6db6cff037a1292a88bf062c3e4042fb265a665afdbe7616aed7936f4955a35637a86c30332731762e0052b6f5c721f9fe7682d147e0965a7fb77a63"
set "VCREDIST_VERSION=v0.107.0"
set "VCREDIST_SHA256_X86_X64=1990ebb978d80b7a2abdd76fa6562f5969e39b775dc4a846ca9398a354d27b6b"
set "VCREDIST_SHA256_X86=22c656ca8243d7a58d4e253e4373d244c2ae7ae5c5c85529aa4d73f7fc180bd"
set "VCREDIST_SHA256_ARM64=9fe33bc4521fa565dcb87c7cf7bafb8c442c12c6de21df242d0ea57c2af43bd6"
set "REGVIEW="
if defined ProgramFiles(x86) set "REGVIEW=/reg:64"

set "SKIP_DIRECTX=0"
set "SKIP_VCREDIST=0"
set "NETFX_SOURCE_PATH="
set "RESTART_REQUIRED=0"
set "FAILURES=0"
set "WARNINGS=0"
set "PHOTO_MACHINE=0"
set "WMP_MACHINE=0"
set "PHOTO_USER=0"
set "WMP_USER=0"
set "PHOTO_READY=0"
set "WMP_READY=0"
set "WMP_RESTART=0"
set "MEDIA_PACK_READY=0"
set "MEDIA_PACK_RESTART=0"
set "FEATURE_PENDING=0"
set "CAPABILITY_PENDING=0"
set "NETFX_READY=0"
set "POLICY_SUPPORTED=0"

if /i "%~1"=="--system-register-photo" goto :SystemRegisterPhoto
if /i "%~1"=="--system-register-wmp" goto :SystemRegisterWmp
if /i "%~1"=="--validate" goto :ValidateOnly
call :ParseArguments %*
if errorlevel 1 goto :ArgumentFailure

call :RequireAdministrator
if errorlevel 1 goto :ExitFailure

call :Main
set "FINAL_EXIT=!ERRORLEVEL!"
endlocal & exit /b %FINAL_EXIT%

:ValidateOnly
echo [FLASH] Native batch validation mode
if not exist "%DISM%" (
    echo [FLASH ERROR] DISM was not found: "%DISM%"
    endlocal & exit /b 2
)
if not exist "%REG%" (
    echo [FLASH ERROR] REG.EXE was not found: "%REG%"
    endlocal & exit /b 2
)
if not exist "%FINDSTR%" (
    echo [FLASH ERROR] FINDSTR.EXE was not found: "%FINDSTR%"
    endlocal & exit /b 2
)
if not exist "%SCHTASKS%" (
    echo [FLASH ERROR] SCHTASKS.EXE was not found: "%SCHTASKS%"
    endlocal & exit /b 2
)
if not exist "%ICACLS%" (
    echo [FLASH ERROR] ICACLS.EXE was not found: "%ICACLS%"
    endlocal & exit /b 2
)
if not exist "%TIMEOUT%" (
    echo [FLASH ERROR] TIMEOUT.EXE was not found: "%TIMEOUT%"
    endlocal & exit /b 2
)
if not exist "%CERTUTIL%" (
    echo [FLASH ERROR] CERTUTIL.EXE was not found: "%CERTUTIL%"
    endlocal & exit /b 2
)
if not exist "%CURL%" if not exist "%BITSADMIN%" (
    echo [FLASH ERROR] Neither CURL.EXE nor BITSADMIN.EXE is available for package downloads.
    endlocal & exit /b 2
)
echo [FLASH] Required inbox Windows tools are present.
set "LOG=NUL"
echo [FLASH] Checking Windows build detection without changing system settings.
call :DetectWindowsVersion
if errorlevel 1 (
    echo [FLASH ERROR] Windows build detection failed in validation mode.
    endlocal & exit /b 2
)
echo [FLASH] Detected Windows build !BUILD!, edition !EDITION!, version !DISPLAY_VERSION!.
echo [FLASH] No registry or Windows component changes were made.
endlocal & exit /b 0

:SystemRegisterPhoto
set "SYSTEM_REG_DIR=%ProgramData%\FLASH\WindowsLegacyMedia\SystemRegistration"
set "LOG=%ProgramData%\FLASH\Logs\Windows-Legacy-Media-SystemRegistration.log"
"%SystemRoot%\System32\whoami.exe" /user 2>nul | "%FINDSTR%" /c:"S-1-5-18" >nul
if errorlevel 1 (
    >>"%LOG%" echo [FLASH ERROR] Photo Viewer worker refused to run because the process is not LocalSystem.
    exit /b 5
)
set "PHOTODLL="
if not exist "!SYSTEM_REG_DIR!\photo.path" exit /b 2
set /p PHOTODLL=<"!SYSTEM_REG_DIR!\photo.path"
if not defined PHOTODLL exit /b 2
set "REG_OK=1"
call :Log "SYSTEM worker registering Windows Photo Viewer machine-wide."
call :RegisterPhotoScope "HKLM\SOFTWARE" "HKLM\SOFTWARE\Classes"
if "!REG_OK!"=="1" (
    >"!SYSTEM_REG_DIR!\photo.result" echo SUCCESS
    exit /b 0
)
>"!SYSTEM_REG_DIR!\photo.result" echo FAILED
exit /b 1

:SystemRegisterWmp
set "SYSTEM_REG_DIR=%ProgramData%\FLASH\WindowsLegacyMedia\SystemRegistration"
set "LOG=%ProgramData%\FLASH\Logs\Windows-Legacy-Media-SystemRegistration.log"
"%SystemRoot%\System32\whoami.exe" /user 2>nul | "%FINDSTR%" /c:"S-1-5-18" >nul
if errorlevel 1 (
    >>"%LOG%" echo [FLASH ERROR] Windows Media Player worker refused to run because the process is not LocalSystem.
    exit /b 5
)
set "WMP_EXE="
if not exist "!SYSTEM_REG_DIR!\wmp.path" exit /b 2
set /p WMP_EXE=<"!SYSTEM_REG_DIR!\wmp.path"
if not defined WMP_EXE exit /b 2
set "REG_OK=1"
call :Log "SYSTEM worker registering Windows Media Player Legacy machine-wide."
call :RegisterWmpScope "HKLM\SOFTWARE" "HKLM\SOFTWARE\Classes"
if "!REG_OK!"=="1" (
    >"!SYSTEM_REG_DIR!\wmp.result" echo SUCCESS
    exit /b 0
)
>"!SYSTEM_REG_DIR!\wmp.result" echo FAILED
exit /b 1

:ParseArguments
if "%~1"=="" exit /b 0
if /i "%~1"=="--skip-directx" (
    set "SKIP_DIRECTX=1"
    shift
    goto :ParseArguments
)
if /i "%~1"=="--install-directx" (
    set "SKIP_DIRECTX=0"
    shift
    goto :ParseArguments
)
if /i "%~1"=="--skip-vcredist" (
    set "SKIP_VCREDIST=1"
    shift
    goto :ParseArguments
)
if /i "%~1"=="--install-vcredist" (
    set "SKIP_VCREDIST=0"
    shift
    goto :ParseArguments
)
if /i "%~1"=="--netfx-source" (
    if "%~2"=="" (
        echo [FLASH ERROR] --netfx-source requires a path to the matching ISO sources\sxs folder.
        exit /b 1
    )
    set "NETFX_SOURCE_PATH=%~2"
    shift
    shift
    goto :ParseArguments
)
echo [FLASH ERROR] Unknown argument: %~1
echo [FLASH] Supported arguments: --skip-directx, --install-directx, --skip-vcredist, --install-vcredist and --netfx-source "D:\sources\sxs"
exit /b 1

:ArgumentFailure
echo.
echo [FLASH ERROR] Invalid command-line arguments.
pause
endlocal & exit /b 2

:RequireAdministrator
fltmc >nul 2>&1
if not errorlevel 1 exit /b 0

echo [FLASH] Administrator permission is required. Requesting UAC approval...
set "ELEVATE_VBS=%TEMP%\FLASH-LegacyMedia-Elevate-%RANDOM%.vbs"
>"%ELEVATE_VBS%" echo Set UAC = CreateObject("Shell.Application")
>>"%ELEVATE_VBS%" echo UAC.ShellExecute "%ComSpec%", "/d /c """"%~f0"" %*", "", "runas", 1
if exist "%SystemRoot%\System32\cscript.exe" (
    "%SystemRoot%\System32\cscript.exe" //nologo "%ELEVATE_VBS%"
    set "ELEVATE_RC=!ERRORLEVEL!"
) else (
    set "ELEVATE_RC=1"
)
del "%ELEVATE_VBS%" >nul 2>&1
if not "!ELEVATE_RC!"=="0" (
    echo [FLASH ERROR] Could not request administrator permission.
    echo [FLASH] Right-click this BAT file and select Run as administrator.
    pause
    exit /b 1
)
exit /b 1

:Main
set "LOG_DIR=%ProgramData%\FLASH\Logs"
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%" >nul 2>&1
if not exist "%LOG_DIR%" (
    echo [FLASH ERROR] Could not create the log directory: "%LOG_DIR%"
    pause
    exit /b 1
)
set "LOG=%LOG_DIR%\Windows-Legacy-Media-Setup-%RANDOM%-%RANDOM%.log"
set "DISM_LOG=%LOG_DIR%\Windows-Legacy-Media-DISM-%RANDOM%-%RANDOM%.log"
set "TEMP_QUERY=%TEMP%\FLASH-LegacyMedia-%RANDOM%.tmp"
set "CAPABILITY_LIST=%TEMP%\FLASH-LegacyMedia-Capabilities-%RANDOM%.tmp"
set "XML_DIR=%ProgramData%\FLASH\WindowsLegacyMedia"
set "XML_PATH=%XML_DIR%\DefaultAssociations.xml"

call :Log "Starting FLASH Windows Legacy Media Installer v%SCRIPT_VERSION%."
call :Log "The installer uses native Windows command-line tools only."
call :DetectWindowsVersion
if errorlevel 1 goto :MainFailure
call :Log "Detected Windows edition !EDITION!, version !DISPLAY_VERSION!, build !BUILD!."

call :InstallNetFx3
if errorlevel 1 goto :MainFailure

call :Log "Enabling Windows Legacy Components."
call :EnableFeature LegacyComponents OPTIONAL
if errorlevel 1 (
    call :Warn "LegacyComponents is not exposed or could not be enabled on this image."
) else (
    call :Log "LegacyComponents is ready."
)
call :EnableFeature DirectPlay REQUIRED
if errorlevel 1 (
    call :Fail "DirectPlay could not be enabled."
    goto :MainFailure
)

call :EnableMediaComponents
if errorlevel 1 goto :MainFailure

call :RegisterPhotoViewer
if errorlevel 1 (
    call :Warn "Windows Photo Viewer could not be registered. Image associations will be omitted."
) else (
    call :Log "Windows Photo Viewer registration completed."
)

if "!WMP_READY!"=="1" (
    call :RegisterWindowsMediaPlayer
    if errorlevel 1 (
        if "!WMP_RESTART!"=="1" (
            call :Warn "Windows Media Player Legacy registration may complete after the required restart."
        ) else (
            call :Fail "Windows Media Player Legacy could not be registered."
        )
    )
)

call :WriteDefaultAssociations

rem Keep dependency installations independent so one failure does not block the other.
call :InstallDirectX
call :InstallVCRedist

call :Log "Installer operation sequence completed."
if "!RESTART_REQUIRED!"=="1" (
    echo.
    echo [FLASH WARNING] Restart Windows before relying on newly installed components.
)
echo.
echo [FLASH] Log: "%LOG%"
echo [FLASH] DISM log: "%DISM_LOG%"
if not "!WARNINGS!"=="0" echo [FLASH WARNING] Warnings: !WARNINGS!
if not "!FAILURES!"=="0" (
    echo [FLASH ERROR] Failed operations: !FAILURES!
    goto :MainFailure
)
echo [FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.
exit /b 0

:DetectWindowsVersion
set "EDITION="
set "BUILD="
set "DISPLAY_VERSION="
set "REGVIEW_NAME=default"
if defined REGVIEW set "REGVIEW_NAME=64-bit"
call :Log "Reading Windows version metadata from the registry (!REGVIEW_NAME! view)."

rem CurrentBuildNumber is the canonical build value; retain CurrentBuild as a fallback.
for /f "tokens=1,2,*" %%A in ('"%REG%" query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v CurrentBuildNumber !REGVIEW! 2^>nul') do if /i "%%A"=="CurrentBuildNumber" set "BUILD=%%C"
if not defined BUILD (
    for /f "tokens=1,2,*" %%A in ('"%REG%" query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v CurrentBuild !REGVIEW! 2^>nul') do if /i "%%A"=="CurrentBuild" set "BUILD=%%C"
)
for /f "tokens=1,2,*" %%A in ('"%REG%" query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v EditionID !REGVIEW! 2^>nul') do if /i "%%A"=="EditionID" set "EDITION=%%C"
for /f "tokens=1,2,*" %%A in ('"%REG%" query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v DisplayVersion !REGVIEW! 2^>nul') do if /i "%%A"=="DisplayVersion" set "DISPLAY_VERSION=%%C"

if not defined BUILD (
    call :Log "CurrentBuildNumber and CurrentBuild are unavailable; trying BuildLabEx."
    for /f "tokens=1,2,*" %%A in ('"%REG%" query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v BuildLabEx !REGVIEW! 2^>nul') do if /i "%%A"=="BuildLabEx" for /f "tokens=1 delims=." %%D in ("%%C") do set "BUILD=%%D"
)

if not defined BUILD (
    call :Log "Registry build values are unavailable; trying the native CMD VER version."
    for /f "tokens=2 delims=[]" %%A in ('ver') do for /f "tokens=3 delims=." %%B in ("%%A") do set "BUILD=%%B"
)

if not defined BUILD (
    call :Log "All build lookups failed; recording registry query results and CMD VER output."
    >>"%LOG%" echo --- CurrentBuildNumber registry query ---
    "%REG%" query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v CurrentBuildNumber !REGVIEW! >>"%LOG%" 2>&1
    >>"%LOG%" echo --- CurrentBuild registry query ---
    "%REG%" query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v CurrentBuild !REGVIEW! >>"%LOG%" 2>&1
    >>"%LOG%" echo --- BuildLabEx registry query ---
    "%REG%" query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v BuildLabEx !REGVIEW! >>"%LOG%" 2>&1
    >>"%LOG%" echo --- CMD VER fallback ---
    ver >>"%LOG%" 2>&1
    call :Fail "Could not determine the Windows build from the registry or CMD VER."
    exit /b 1
)

echo(!BUILD!|"%FINDSTR%" /r "^[0-9][0-9]*$" >nul
if errorlevel 1 (
    call :Fail "The detected Windows build value is not numeric: !BUILD!."
    exit /b 1
)
if not defined EDITION set "EDITION=Unknown"
if not defined DISPLAY_VERSION set "DISPLAY_VERSION=Unknown"
exit /b 0

:InstallNetFx3
call :IsNetFxInstalled
if "!NETFX_READY!"=="1" (
    call :Log ".NET Framework 3.5 is already installed."
    exit /b 0
)

if !BUILD! GEQ 28000 (
    call :Warn "Windows 11 build 28000 or later no longer exposes .NET Framework 3.5 as a DISM feature."
    echo.
    echo [FLASH] Opening Microsoft's version-specific .NET Framework 3.5 installer page.
    echo [FLASH] Install the Windows 11 26H1 standalone package, then return here.
    start "" "https://learn.microsoft.com/dotnet/framework/install/dotnet-35-windows-11"
    pause
    call :IsNetFxInstalled
    if "!NETFX_READY!"=="1" (
        call :Log ".NET Framework 3.5 was detected after the standalone installer."
        exit /b 0
    )
    call :Fail ".NET Framework 3.5 is still not detected. Complete Microsoft's standalone installation and rerun this BAT."
    exit /b 1
)

call :Log "Enabling .NET Framework 3.5 through the inbox NetFx3 Windows feature."
call :EnableFeature NetFx3 REQUIRED
if errorlevel 1 (
    call :Fail ".NET Framework 3.5 could not be enabled. Check Windows Update, WSUS and the DISM log."
    exit /b 1
)
call :IsNetFxInstalled
if "!NETFX_READY!"=="1" exit /b 0
if "!RESTART_REQUIRED!"=="1" (
    call :Warn ".NET Framework 3.5 installation is pending a restart; verification is deferred."
    exit /b 0
)
call :Fail "Windows did not report .NET Framework 3.5 as installed after DISM completed."
exit /b 1

:IsNetFxInstalled
set "NETFX_READY=0"
"%REG%" query "HKLM\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5" /v Install 2>nul | "%FINDSTR%" /i /c:"0x1" >nul
if not errorlevel 1 set "NETFX_READY=1"
exit /b 0

:EnableMediaComponents
call :Log "Enabling Windows media playback components."
call :EnableFeature MediaPlayback OPTIONAL
if errorlevel 1 call :Warn "MediaPlayback is not exposed or could not be enabled on this image."

set "IS_N_EDITION=0"
if /i "!EDITION:~-1!"=="N" set "IS_N_EDITION=1"

rem Prefer the actual installed executable over assumptions about a build or capability name.
set "WMP_EXE="
if exist "%ProgramFiles%\Windows Media Player\wmplayer.exe" set "WMP_EXE=%ProgramFiles%\Windows Media Player\wmplayer.exe"
if not defined WMP_EXE if defined ProgramFiles(x86) if exist "%ProgramFiles(x86)%\Windows Media Player\wmplayer.exe" set "WMP_EXE=%ProgramFiles(x86)%\Windows Media Player\wmplayer.exe"
if defined WMP_EXE (
    set "WMP_READY=1"
    call :Log "Windows Media Player Legacy executable is already present; skipping media-pack installation."
)

if "!IS_N_EDITION!"=="1" if "!WMP_READY!"=="0" call :InstallMediaFeaturePack

if "!WMP_READY!"=="0" (
    call :EnableFeature WindowsMediaPlayer OPTIONAL
    if not errorlevel 1 (
        set "WMP_READY=1"
        if "!FEATURE_PENDING!"=="1" set "WMP_RESTART=1"
    ) else (
        call :InstallWmpCapability
        if not errorlevel 1 set "WMP_READY=1"
    )
)

if "!WMP_READY!"=="0" (
    if "!IS_N_EDITION!"=="1" if "!MEDIA_PACK_RESTART!"=="1" (
        call :Warn "The Media Feature Pack needs a restart. Windows Media Player Legacy will be checked again after restarting."
        set "WMP_READY=1"
        set "WMP_RESTART=1"
    )
)
if "!WMP_READY!"=="0" (
    call :Fail "Windows Media Player Legacy is not exposed as an optional feature or Feature on Demand capability."
    exit /b 1
)

if not defined WMP_EXE if "!IS_N_EDITION!"=="1" set "WMP_RESTART=1"
if not defined WMP_EXE (
    if "!WMP_RESTART!"=="1" (
        call :Warn "wmplayer.exe is not visible yet. Restart Windows and rerun the BAT to finish registration."
    ) else (
        call :Fail "Windows Media Player Legacy was reported by servicing but wmplayer.exe was not found."
        exit /b 1
    )
)
exit /b 0
:InstallMediaFeaturePack
call :Log "Discovering the Media Feature Pack from the capabilities exposed by this Windows image."
call :DiscoverCapability "Media.MediaFeaturePack"
if not defined FOUND_CAPABILITY (
    call :Warn "This Windows image does not advertise Media.MediaFeaturePack as a DISM capability. No unlisted capability name will be guessed."
    call :PromptForMediaFeaturePack
    exit /b 0
)
call :Log "Windows servicing reported Media Feature Pack capability: !FOUND_CAPABILITY!."
call :GetCapabilityState "!FOUND_CAPABILITY!"
if /i "!CAPABILITY_STATE!"=="UNKNOWN" (
    call :Warn "DISM did not recognize the discovered Media Feature Pack capability state. Falling back to Windows Optional Features without attempting an unverified add."
    call :PromptForMediaFeaturePack
    exit /b 0
)
set "MEDIA_PACK_PREVIOUS_STATE=!CAPABILITY_STATE!"
call :EnableCapability "!FOUND_CAPABILITY!" "Windows Media Feature Pack"
if errorlevel 1 (
    call :Warn "DISM could not install the discovered Media Feature Pack capability. Falling back to Windows Optional Features."
    call :PromptForMediaFeaturePack
    exit /b 0
)
set "MEDIA_PACK_READY=1"
if "!CAPABILITY_PENDING!"=="1" set "MEDIA_PACK_RESTART=1"
if /i not "!MEDIA_PACK_PREVIOUS_STATE!"=="Installed" (
    set "MEDIA_PACK_RESTART=1"
    set "RESTART_REQUIRED=1"
    call :Warn "The Media Feature Pack was serviced. Restart Windows to complete its installation."
)
exit /b 0
:PromptForMediaFeaturePack
set "MEDIA_PACK_RESTART=1"
set "RESTART_REQUIRED=1"
call :Warn "Media Feature Pack installation is deferred to the supported Windows Optional Features interface."
echo.
echo [FLASH] Open Settings and install Media Feature Pack:
echo [FLASH] Settings - Apps - Optional features - Add a feature.
echo [FLASH] On Windows 10 1909 and later, Microsoft distributes this pack as an Optional Feature.
echo [FLASH] Complete the installation, return here, and press any key.
echo [FLASH] Restart Windows when this installer finishes, then run it again to complete WMP registration.
start "" "ms-settings:optionalfeatures"
pause
call :Log "Media Feature Pack installation was deferred. Windows Media Player registration will be retried after restart."
exit /b 0
:InstallWmpCapability
call :Log "Checking the Windows Media Player Legacy Feature on Demand capability."
call :DiscoverCapability "Media.WindowsMediaPlayer"
if not defined FOUND_CAPABILITY (
    call :Warn "DISM did not list a Windows Media Player Legacy capability."
    exit /b 1
)
call :EnableCapability "!FOUND_CAPABILITY!" "Windows Media Player Legacy"
if errorlevel 1 exit /b 1
set "WMP_READY=1"
if "!CAPABILITY_PENDING!"=="1" set "WMP_RESTART=1"
exit /b 0
:DiscoverCapability
set "FOUND_CAPABILITY="
"%DISM%" /Online /English /Get-Capabilities /Format:Table /LogPath:"%DISM_LOG%" > "%CAPABILITY_LIST%" 2>&1
if errorlevel 1 (
    type "%CAPABILITY_LIST%" >>"%LOG%"
    call :Warn "DISM could not enumerate Windows capabilities. No guessed capability name will be sent to DISM."
    exit /b 1
)
for /f "tokens=1 delims=|" %%A in ('"%FINDSTR%" /i /c:"%~1" "%CAPABILITY_LIST%"') do if not defined FOUND_CAPABILITY set "FOUND_CAPABILITY=%%A"
for /f "tokens=* delims= " %%A in ("!FOUND_CAPABILITY!") do set "FOUND_CAPABILITY=%%A"
if defined FOUND_CAPABILITY (
    call :Log "Discovered capability identity: !FOUND_CAPABILITY!."
) else (
    call :Log "No capability matching %~1 is present in the DISM capability inventory."
)
exit /b 0
:EnableCapability
set "CAPABILITY_PENDING=0"
call :GetCapabilityState "%~1"
if /i "!CAPABILITY_STATE!"=="Installed" (
    call :Log "%~2 is already installed."
    exit /b 0
)
if /i "!CAPABILITY_STATE!"=="Install Pending" (
    call :Warn "%~2 installation is already pending a restart."
    set "RESTART_REQUIRED=1"
    set "CAPABILITY_PENDING=1"
    exit /b 0
)
if /i "!CAPABILITY_STATE!"=="UNKNOWN" (
    call :Warn "DISM could not verify capability %~1. Skipping Add-Capability rather than sending an unverified identity."
    exit /b 1
)
call :Log "Installing capability %~1."
"%DISM%" /Online /English /Add-Capability /CapabilityName:"%~1" /NoRestart /LogPath:"%DISM_LOG%"
set "DISM_RC=!ERRORLEVEL!"
if "!DISM_RC!"=="3010" set "CAPABILITY_PENDING=1"
if "!DISM_RC!"=="1641" set "CAPABILITY_PENDING=1"
if "!CAPABILITY_PENDING!"=="1" set "RESTART_REQUIRED=1"
if not "!DISM_RC!"=="0" if not "!DISM_RC!"=="3010" if not "!DISM_RC!"=="1641" (
    call :Warn "DISM capability installation failed with exit code !DISM_RC!."
    exit /b 1
)
call :GetCapabilityState "%~1"
if /i "!CAPABILITY_STATE!"=="Installed" exit /b 0
if /i "!CAPABILITY_STATE!"=="Install Pending" (
    set "RESTART_REQUIRED=1"
    set "CAPABILITY_PENDING=1"
    exit /b 0
)
if "!CAPABILITY_PENDING!"=="1" exit /b 0
call :Warn "Windows did not confirm the requested capability as installed."
exit /b 1
:GetCapabilityState
set "CAPABILITY_STATE=UNKNOWN"
"%DISM%" /Online /English /Get-CapabilityInfo /CapabilityName:"%~1" /LogPath:"%DISM_LOG%" > "%TEMP_QUERY%" 2>&1
if errorlevel 1 (
    type "%TEMP_QUERY%" >>"%LOG%"
    exit /b 0
)
for /f "tokens=1,* delims=:" %%A in ('"%FINDSTR%" /i /c:"State :" "%TEMP_QUERY%"') do set "CAPABILITY_STATE=%%B"
for /f "tokens=* delims= " %%A in ("!CAPABILITY_STATE!") do set "CAPABILITY_STATE=%%A"
del "%TEMP_QUERY%" >nul 2>&1
exit /b 0

:GetFeatureState
set "FEATURE_STATE=UNKNOWN"
"%DISM%" /Online /English /Get-FeatureInfo /FeatureName:"%~1" /LogPath:"%DISM_LOG%" > "%TEMP_QUERY%" 2>&1
if errorlevel 1 (
    type "%TEMP_QUERY%" >>"%LOG%"
    exit /b 0
)
for /f "tokens=1,* delims=:" %%A in ('"%FINDSTR%" /i /c:"State :" "%TEMP_QUERY%"') do set "FEATURE_STATE=%%B"
for /f "tokens=* delims= " %%A in ("!FEATURE_STATE!") do set "FEATURE_STATE=%%A"
del "%TEMP_QUERY%" >nul 2>&1
exit /b 0

:EnableFeature
set "FEATURE_PENDING=0"
call :GetFeatureState "%~1"
if /i "!FEATURE_STATE!"=="Enabled" (
    call :Log "%~1 is already enabled."
    exit /b 0
)
if /i "!FEATURE_STATE!"=="Enable Pending" (
    call :Warn "%~1 is already pending a restart."
    set "RESTART_REQUIRED=1"
    set "FEATURE_PENDING=1"
    exit /b 0
)
if /i "!FEATURE_STATE!"=="UNKNOWN" call :Warn "Windows did not report optional feature %~1."
call :Log "Enabling Windows feature %~1."
set "USE_NETFX_SOURCE=0"
if /i "%~1"=="NetFx3" if defined NETFX_SOURCE_PATH set "USE_NETFX_SOURCE=1"
if "!USE_NETFX_SOURCE!"=="1" (
    if not exist "%NETFX_SOURCE_PATH%" (
        call :Warn "The supplied NetFx3 source folder does not exist: %NETFX_SOURCE_PATH%"
        exit /b 1
    )
    "%DISM%" /Online /English /Enable-Feature /FeatureName:"%~1" /All /NoRestart /Source:"%NETFX_SOURCE_PATH%" /LimitAccess /LogPath:"%DISM_LOG%"
) else (
    "%DISM%" /Online /English /Enable-Feature /FeatureName:"%~1" /All /NoRestart /LogPath:"%DISM_LOG%"
)
set "DISM_RC=!ERRORLEVEL!"
if "!DISM_RC!"=="3010" set "FEATURE_PENDING=1"
if "!DISM_RC!"=="1641" set "FEATURE_PENDING=1"
if "!FEATURE_PENDING!"=="1" set "RESTART_REQUIRED=1"
if not "!DISM_RC!"=="0" if not "!DISM_RC!"=="3010" if not "!DISM_RC!"=="1641" (
    call :Warn "DISM could not enable %~1. Exit code: !DISM_RC!."
    exit /b 1
)
call :GetFeatureState "%~1"
if /i "!FEATURE_STATE!"=="Enabled" exit /b 0
if /i "!FEATURE_STATE!"=="Enable Pending" (
    set "RESTART_REQUIRED=1"
    set "FEATURE_PENDING=1"
    exit /b 0
)
if "!FEATURE_PENDING!"=="1" exit /b 0
call :Warn "Windows did not confirm feature %~1 as enabled."
exit /b 1

:RegisterPhotoViewer
call :Log "Registering Windows Photo Viewer."
set "PHOTODLL="
if exist "%ProgramFiles%\Windows Photo Viewer\PhotoViewer.dll" set "PHOTODLL=%ProgramFiles%\Windows Photo Viewer\PhotoViewer.dll"
if not defined PHOTODLL if defined ProgramFiles(x86) if exist "%ProgramFiles(x86)%\Windows Photo Viewer\PhotoViewer.dll" set "PHOTODLL=%ProgramFiles(x86)%\Windows Photo Viewer\PhotoViewer.dll"
if not defined PHOTODLL (
    call :Warn "PhotoViewer.dll was not found in this Windows image."
    exit /b 1
)
set "REG_OK=1"
call :RegisterPhotoScope "HKLM\SOFTWARE" "HKLM\SOFTWARE\Classes"
if "!REG_OK!"=="1" (
    set "PHOTO_MACHINE=1"
    call :Log "Windows Photo Viewer registered machine-wide from the elevated administrator context."
    exit /b 0
)
call :Warn "Elevated machine-wide Photo Viewer registration had registry errors. Retrying under NT AUTHORITY\SYSTEM."
call :RunSystemRegistration PHOTO
if not errorlevel 1 (
    set "PHOTO_MACHINE=1"
    call :Log "SYSTEM registration succeeded for Windows Photo Viewer."
    exit /b 0
)
call :Warn "SYSTEM-level Photo Viewer registration did not complete. Retrying for the current user; see the SYSTEM registration log for registry diagnostics."
set "REG_OK=1"
call :RegisterPhotoScope "HKCU\Software" "HKCU\Software\Classes"
if "!REG_OK!"=="1" (
    set "PHOTO_USER=1"
    call :Log "Windows Photo Viewer registered for the current user."
    exit /b 0
)
call :Warn "Windows Photo Viewer current-user registry registration also failed."
exit /b 1
:RegisterPhotoScope
set "APP_ROOT=%~1"
set "CLASS_ROOT=%~2"
set "REG_DATA=Windows Photo Viewer"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities" "ApplicationName" "REG_SZ"
set "REG_DATA=View and print pictures using Windows Photo Viewer."
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities" "ApplicationDescription" "REG_SZ"
set "REG_DATA=\"%PHOTODLL%\",-1"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities" "ApplicationIcon" "REG_SZ"
set "REG_DATA=Software\Microsoft\Windows Photo Viewer\Capabilities"
call :RegValue "%APP_ROOT%\RegisteredApplications" "Windows Photo Viewer" "REG_SZ"

set "PHOTO_OPEN=\"%SystemRoot%\System32\rundll32.exe\" \"%PHOTODLL%\", ImageView_Fullscreen \"%%1\""
set "REG_DATA=PhotoViewer.FileAssoc.Bitmap"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".bmp" "REG_SZ"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".dib" "REG_SZ"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".ico" "REG_SZ"
set "REG_DATA=PhotoViewer.FileAssoc.Tiff"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".gif" "REG_SZ"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".tif" "REG_SZ"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".tiff" "REG_SZ"
set "REG_DATA=PhotoViewer.FileAssoc.JFIF"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".jfif" "REG_SZ"
set "REG_DATA=PhotoViewer.FileAssoc.Jpeg"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".jpe" "REG_SZ"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".jpeg" "REG_SZ"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".jpg" "REG_SZ"
set "REG_DATA=PhotoViewer.FileAssoc.Wdp"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".jxr" "REG_SZ"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".wdp" "REG_SZ"
set "REG_DATA=PhotoViewer.FileAssoc.Png"
call :RegValue "%APP_ROOT%\Microsoft\Windows Photo Viewer\Capabilities\FileAssociations" ".png" "REG_SZ"

call :RegisterPhotoProgID "PhotoViewer.FileAssoc.Bitmap"
call :RegisterPhotoProgID "PhotoViewer.FileAssoc.Tiff"
call :RegisterPhotoProgID "PhotoViewer.FileAssoc.JFIF"
call :RegisterPhotoProgID "PhotoViewer.FileAssoc.Jpeg"
call :RegisterPhotoProgID "PhotoViewer.FileAssoc.Wdp"
call :RegisterPhotoProgID "PhotoViewer.FileAssoc.Png"
set "REG_DATA=Windows Photo Viewer"
call :RegValue "%CLASS_ROOT%\Applications\photoviewer.dll\shell\open" "MuiVerb" "REG_SZ"
set "REG_DATA=%PHOTO_OPEN%"
call :RegValue "%CLASS_ROOT%\Applications\photoviewer.dll\shell\open\command" "" "REG_SZ"
set "REG_DATA={FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}"
call :RegValue "%CLASS_ROOT%\Applications\photoviewer.dll\shell\open\DropTarget" "Clsid" "REG_SZ"
for %%E in (.bmp .dib .gif .ico .jfif .jpe .jpeg .jpg .jxr .png .tif .tiff .wdp) do (
    set "REG_DATA="
    call :RegValue "%CLASS_ROOT%\Applications\photoviewer.dll\SupportedTypes" "%%E" "REG_SZ"
)
exit /b 0

:RegisterPhotoProgID
set "PROGID=%~1"
set "REG_DATA=Windows Photo Viewer image"
call :RegDefault "%CLASS_ROOT%\!PROGID!" "REG_SZ"
set "REG_DATA=1"
call :RegValue "%CLASS_ROOT%\!PROGID!" "ImageOptionFlags" "REG_DWORD"
set "REG_DATA=Windows Photo Viewer image"
call :RegValue "%CLASS_ROOT%\!PROGID!" "FriendlyTypeName" "REG_SZ"
set "REG_DATA=\"%PHOTODLL%\",-1"
call :RegDefault "%CLASS_ROOT%\!PROGID!\DefaultIcon" "REG_SZ"
set "REG_DATA=%PHOTO_OPEN%"
call :RegDefault "%CLASS_ROOT%\!PROGID!\shell\open\command" "REG_SZ"
set "REG_DATA={FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}"
call :RegValue "%CLASS_ROOT%\!PROGID!\shell\open\DropTarget" "Clsid" "REG_SZ"
exit /b 0

:RegisterWindowsMediaPlayer
if not defined WMP_EXE exit /b 1
call :Log "Registering Windows Media Player Legacy handlers."
set "REG_OK=1"
call :RegisterWmpScope "HKLM\SOFTWARE" "HKLM\SOFTWARE\Classes"
if "!REG_OK!"=="1" (
    set "WMP_MACHINE=1"
    call :Log "Windows Media Player Legacy registered machine-wide from the elevated administrator context."
    exit /b 0
)
call :Warn "Elevated machine-wide Windows Media Player registration had registry errors. Retrying under NT AUTHORITY\SYSTEM."
call :RunSystemRegistration WMP
if not errorlevel 1 (
    set "WMP_MACHINE=1"
    call :Log "SYSTEM registration succeeded for Windows Media Player Legacy."
    exit /b 0
)
call :Warn "SYSTEM-level Windows Media Player registration did not complete. Retrying for the current user; see the SYSTEM registration log for registry diagnostics."
set "REG_OK=1"
call :RegisterWmpScope "HKCU\Software" "HKCU\Software\Classes"
if "!REG_OK!"=="1" (
    set "WMP_USER=1"
    call :Log "Windows Media Player Legacy registered for the current user."
    exit /b 0
)
call :Warn "Windows Media Player Legacy current-user registry registration also failed."
exit /b 1
:RegisterWmpScope
set "APP_ROOT=%~1"
set "CLASS_ROOT=%~2"
set "REG_DATA=Windows Media Player Legacy"
call :RegValue "%APP_ROOT%\FLASH\WindowsMediaPlayerLegacy\Capabilities" "ApplicationName" "REG_SZ"
set "REG_DATA=Play supported video files using Windows Media Player Legacy."
call :RegValue "%APP_ROOT%\FLASH\WindowsMediaPlayerLegacy\Capabilities" "ApplicationDescription" "REG_SZ"
set "REG_DATA=\"%WMP_EXE%\",0"
call :RegValue "%APP_ROOT%\FLASH\WindowsMediaPlayerLegacy\Capabilities" "ApplicationIcon" "REG_SZ"
set "REG_DATA=Software\FLASH\WindowsMediaPlayerLegacy\Capabilities"
call :RegValue "%APP_ROOT%\RegisteredApplications" "Windows Media Player Legacy" "REG_SZ"
set "REG_DATA=Windows Media Player Legacy"
call :RegValue "%CLASS_ROOT%\Applications\wmplayer.exe" "FriendlyAppName" "REG_SZ"

set "WMP_OPEN=\"%WMP_EXE%\" \"%%L\""
call :WmpAssociation ".asf" "ASF"
call :WmpAssociation ".asx" "ASX"
call :WmpAssociation ".avi" "AVI"
call :WmpAssociation ".dvr-ms" "DVR-MS"
call :WmpAssociation ".m1v" "M1V"
call :WmpAssociation ".m2ts" "M2TS"
call :WmpAssociation ".mpv2" "MPV2"
call :WmpAssociation ".m4v" "M4V"
call :WmpAssociation ".mov" "MOV"
call :WmpAssociation ".mp4" "MP4"
call :WmpAssociation ".mp4v" "MP4V"
call :WmpAssociation ".mpg" "MPG"
call :WmpAssociation ".mpeg" "MPEG"
call :WmpAssociation ".mpe" "MPE"
call :WmpAssociation ".wm" "WM"
call :WmpAssociation ".wmv" "WMV"
call :WmpAssociation ".wmx" "WMX"
call :WmpAssociation ".m3u" "M3U"
call :WmpAssociation ".wmd" "WMD"
call :WmpAssociation ".wax" "WAX"
call :WmpAssociation ".wvx" "WVX"
call :WmpAssociation ".wpl" "WPL"
call :WmpAssociation ".3g2" "3G2"
call :WmpAssociation ".3gp" "3GP"
call :WmpAssociation ".3gp2" "3GP2"
call :WmpAssociation ".3gpp" "3GPP"
call :WmpAssociation ".ivf" "IVF"
exit /b 0

:WmpAssociation
set "WMP_EXT=%~1"
set "WMP_SUFFIX=%~2"
set "PROGID=FLASH.WindowsMediaPlayer.!WMP_SUFFIX!"
set "REG_DATA=!PROGID!"
call :RegValue "%APP_ROOT%\FLASH\WindowsMediaPlayerLegacy\Capabilities\FileAssociations" "!WMP_EXT!" "REG_SZ"
set "REG_DATA="
call :RegValue "%CLASS_ROOT%\Applications\wmplayer.exe\SupportedTypes" "!WMP_EXT!" "REG_SZ"
set "REG_DATA=Windows Media Player Legacy video"
call :RegDefault "%CLASS_ROOT%\!PROGID!" "REG_SZ"
call :RegValue "%CLASS_ROOT%\!PROGID!" "FriendlyTypeName" "REG_SZ"
set "REG_DATA=wmplayer.exe"
call :RegValue "%CLASS_ROOT%\!PROGID!" "Application" "REG_SZ"
set "REG_DATA=\"%WMP_EXE%\",0"
call :RegDefault "%CLASS_ROOT%\!PROGID!\DefaultIcon" "REG_SZ"
set "REG_DATA=%WMP_OPEN%"
call :RegDefault "%CLASS_ROOT%\!PROGID!\shell\open\command" "REG_SZ"
exit /b 0

:RunSystemRegistration
set "SYSTEM_REG_DIR=%ProgramData%\FLASH\WindowsLegacyMedia\SystemRegistration"
set "SYSTEM_WORKER=!SYSTEM_REG_DIR!\Worker.bat"
if not exist "!SYSTEM_REG_DIR!" mkdir "!SYSTEM_REG_DIR!" >nul 2>&1
if not exist "!SYSTEM_REG_DIR!" (
    call :Warn "Could not create the SYSTEM registration workspace."
    exit /b 1
)
"%ICACLS%" "!SYSTEM_REG_DIR!" /inheritance:r /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" >nul 2>&1
if errorlevel 1 (
    call :Warn "Could not secure the SYSTEM registration workspace ACL."
    exit /b 1
)
copy /y "%~f0" "!SYSTEM_WORKER!" >nul 2>&1
if errorlevel 1 (
    call :Warn "Could not stage the SYSTEM registration worker."
    exit /b 1
)
"%ICACLS%" "!SYSTEM_WORKER!" /inheritance:r /grant:r "*S-1-5-18:F" "*S-1-5-32-544:F" >nul 2>&1
if errorlevel 1 (
    call :Warn "Could not secure the SYSTEM registration worker ACL."
    exit /b 1
)
if /i "%~1"=="PHOTO" (
    set "SYSTEM_SWITCH=--system-register-photo"
    set "SYSTEM_CONFIG=!SYSTEM_REG_DIR!\photo.path"
    set "SYSTEM_RESULT=!SYSTEM_REG_DIR!\photo.result"
    set "SYSTEM_SOURCE=!PHOTODLL!"
) else (
    set "SYSTEM_SWITCH=--system-register-wmp"
    set "SYSTEM_CONFIG=!SYSTEM_REG_DIR!\wmp.path"
    set "SYSTEM_RESULT=!SYSTEM_REG_DIR!\wmp.result"
    set "SYSTEM_SOURCE=!WMP_EXE!"
)
>"!SYSTEM_CONFIG!" echo(!SYSTEM_SOURCE!
if exist "!SYSTEM_RESULT!" del /q "!SYSTEM_RESULT!" >nul 2>&1
set "SYSTEM_TASK_NAME=FLASH-LegacyMedia-%~1-%RANDOM%-%RANDOM%"
set "SYSTEM_TASK_RUN=%ComSpec% /d /c ""!SYSTEM_WORKER!" !SYSTEM_SWITCH!""
call :Log "Creating a one-shot Task Scheduler job as NT AUTHORITY\SYSTEM for %~1 registration."
"%SCHTASKS%" /Create /TN "!SYSTEM_TASK_NAME!" /SC ONCE /ST 23:59 /RU SYSTEM /RL HIGHEST /TR "!SYSTEM_TASK_RUN!" /F >>"%LOG%" 2>&1
if errorlevel 1 (
    call :Warn "Task Scheduler could not create the temporary SYSTEM registration task."
    del /q "!SYSTEM_CONFIG!" "!SYSTEM_WORKER!" >nul 2>&1
    exit /b 1
)
"%SCHTASKS%" /Run /TN "!SYSTEM_TASK_NAME!" >>"%LOG%" 2>&1
if errorlevel 1 (
    call :Warn "Task Scheduler could not start the temporary SYSTEM registration task."
    "%SCHTASKS%" /Delete /TN "!SYSTEM_TASK_NAME!" /F >nul 2>&1
    del /q "!SYSTEM_CONFIG!" "!SYSTEM_WORKER!" >nul 2>&1
    exit /b 1
)
set "SYSTEM_WAIT=0"
:SystemRegistrationWait
if exist "!SYSTEM_RESULT!" goto :SystemRegistrationComplete
set /a SYSTEM_WAIT+=1
if !SYSTEM_WAIT! GEQ 45 goto :SystemRegistrationTimeout
"%TIMEOUT%" /t 1 /nobreak >nul 2>&1
goto :SystemRegistrationWait
:SystemRegistrationComplete
set "SYSTEM_RESULT_VALUE="
set /p SYSTEM_RESULT_VALUE=<"!SYSTEM_RESULT!"
"%SCHTASKS%" /Delete /TN "!SYSTEM_TASK_NAME!" /F >nul 2>&1
del /q "!SYSTEM_CONFIG!" "!SYSTEM_RESULT!" "!SYSTEM_WORKER!" >nul 2>&1
if /i "!SYSTEM_RESULT_VALUE!"=="SUCCESS" exit /b 0
call :Warn "The LocalSystem registry retry reported a failure. Review %ProgramData%\FLASH\Logs\Windows-Legacy-Media-SystemRegistration.log."
exit /b 1
:SystemRegistrationTimeout
call :Warn "The LocalSystem registry retry did not produce a result within 45 seconds. Review the SYSTEM registration log."
"%SCHTASKS%" /Delete /TN "!SYSTEM_TASK_NAME!" /F >nul 2>&1
del /q "!SYSTEM_CONFIG!" "!SYSTEM_WORKER!" >nul 2>&1
exit /b 1

:RegValue
"%REG%" add "%~1" /v "%~2" /t "%~3" /d "!REG_DATA!" /f !REGVIEW! >nul 2>&1
set "REG_ERROR=!ERRORLEVEL!"
if "!REG_ERROR!"=="0" exit /b 0
set "REG_OK=0"
if defined LOG >>"%LOG%" echo [REGISTRY ERROR] Registry operation failed: %~1 value %~2. Exit code: !REG_ERROR!.
exit /b 0

:RegDefault
"%REG%" add "%~1" /ve /t "%~2" /d "!REG_DATA!" /f !REGVIEW! >nul 2>&1
set "REG_ERROR=!ERRORLEVEL!"
if "!REG_ERROR!"=="0" exit /b 0
set "REG_OK=0"
if defined LOG >>"%LOG%" echo [REGISTRY ERROR] Registry operation failed: %~1 default value. Exit code: !REG_ERROR!.
exit /b 0

:WriteDefaultAssociations
if "!PHOTO_MACHINE!"=="0" if "!WMP_MACHINE!"=="0" (
    call :Warn "No machine-wide application registrations were created; machine default-association policy was not written."
    if "!PHOTO_USER!"=="1" start "" "ms-settings:defaultapps"
    if "!WMP_USER!"=="1" start "" "ms-settings:defaultapps"
    exit /b 0
)

if not exist "%XML_DIR%" mkdir "%XML_DIR%" >nul 2>&1
if not exist "%XML_DIR%" (
    call :Warn "Could not create the default-associations directory."
    exit /b 0
)
>"%XML_PATH%" echo ^<?xml version="1.0" encoding="UTF-8"?^>
>>"%XML_PATH%" echo ^<DefaultAssociations^>
if "!PHOTO_MACHINE!"=="1" (
    call :AppendAssociation ".bmp" "PhotoViewer.FileAssoc.Bitmap" "Windows Photo Viewer"
    call :AppendAssociation ".dib" "PhotoViewer.FileAssoc.Bitmap" "Windows Photo Viewer"
    call :AppendAssociation ".gif" "PhotoViewer.FileAssoc.Tiff" "Windows Photo Viewer"
    call :AppendAssociation ".ico" "PhotoViewer.FileAssoc.Bitmap" "Windows Photo Viewer"
    call :AppendAssociation ".jfif" "PhotoViewer.FileAssoc.JFIF" "Windows Photo Viewer"
    call :AppendAssociation ".jpe" "PhotoViewer.FileAssoc.Jpeg" "Windows Photo Viewer"
    call :AppendAssociation ".jpeg" "PhotoViewer.FileAssoc.Jpeg" "Windows Photo Viewer"
    call :AppendAssociation ".jpg" "PhotoViewer.FileAssoc.Jpeg" "Windows Photo Viewer"
    call :AppendAssociation ".jxr" "PhotoViewer.FileAssoc.Wdp" "Windows Photo Viewer"
    call :AppendAssociation ".png" "PhotoViewer.FileAssoc.Png" "Windows Photo Viewer"
    call :AppendAssociation ".tif" "PhotoViewer.FileAssoc.Tiff" "Windows Photo Viewer"
    call :AppendAssociation ".tiff" "PhotoViewer.FileAssoc.Tiff" "Windows Photo Viewer"
    call :AppendAssociation ".wdp" "PhotoViewer.FileAssoc.Wdp" "Windows Photo Viewer"
)
if "!WMP_MACHINE!"=="1" (
    call :AppendWmpAssociations
)
>>"%XML_PATH%" echo ^</DefaultAssociations^>
call :Log "Default-associations XML written to %XML_PATH%."
"%DISM%" /Online /English /Import-DefaultAppAssociations:"%XML_PATH%" /LogPath:"%DISM_LOG%"
set "DISM_RC=!ERRORLEVEL!"
if not "!DISM_RC!"=="0" call :Warn "DISM could not import the default-associations XML. Exit code: !DISM_RC!."

set "POLICY_SUPPORTED=0"
echo(!EDITION!|"%FINDSTR%" /i /c:"Professional" /c:"Enterprise" /c:"Education" >nul
if not errorlevel 1 set "POLICY_SUPPORTED=1"
if "!POLICY_SUPPORTED!"=="1" (
    set "REG_OK=1"
    set "REG_DATA=%XML_PATH%"
    call :RegValue "HKLM\SOFTWARE\Policies\Microsoft\Windows\System" "DefaultAssociationsConfiguration" "REG_SZ"
    if "!REG_OK!"=="1" (
        call :Log "Machine default-association policy configured for subsequent sign-ins."
    ) else (
        call :Warn "The machine default-association policy registry write failed."
    )
) else (
    call :Log "This Windows edition does not support the documented machine-wide default-associations policy. DISM-imported XML remains available for new profiles."
    call :Log "Existing users must choose defaults for this account in Settings > Apps > Default apps."
    start "" "ms-settings:defaultapps"
)
if "!PHOTO_USER!"=="1" start "" "ms-settings:defaultapps"
if "!WMP_USER!"=="1" start "" "ms-settings:defaultapps"
exit /b 0

:AppendAssociation
>>"%XML_PATH%" echo ^<Association Identifier="%~1" ProgId="%~2" ApplicationName="%~3" /^>
exit /b 0

:AppendWmpAssociations
call :AppendWmpAssociation ".asf" "ASF"
call :AppendWmpAssociation ".asx" "ASX"
call :AppendWmpAssociation ".avi" "AVI"
call :AppendWmpAssociation ".dvr-ms" "DVR-MS"
call :AppendWmpAssociation ".m1v" "M1V"
call :AppendWmpAssociation ".m2ts" "M2TS"
call :AppendWmpAssociation ".mpv2" "MPV2"
call :AppendWmpAssociation ".m4v" "M4V"
call :AppendWmpAssociation ".mov" "MOV"
call :AppendWmpAssociation ".mp4" "MP4"
call :AppendWmpAssociation ".mp4v" "MP4V"
call :AppendWmpAssociation ".mpg" "MPG"
call :AppendWmpAssociation ".mpeg" "MPEG"
call :AppendWmpAssociation ".mpe" "MPE"
call :AppendWmpAssociation ".wm" "WM"
call :AppendWmpAssociation ".wmv" "WMV"
call :AppendWmpAssociation ".wmx" "WMX"
call :AppendWmpAssociation ".m3u" "M3U"
call :AppendWmpAssociation ".wmd" "WMD"
call :AppendWmpAssociation ".wax" "WAX"
call :AppendWmpAssociation ".wvx" "WVX"
call :AppendWmpAssociation ".wpl" "WPL"
call :AppendWmpAssociation ".3g2" "3G2"
call :AppendWmpAssociation ".3gp" "3GP"
call :AppendWmpAssociation ".3gp2" "3GP2"
call :AppendWmpAssociation ".3gpp" "3GPP"
call :AppendWmpAssociation ".ivf" "IVF"
exit /b 0

:AppendWmpAssociation
set "PROGID=FLASH.WindowsMediaPlayer.%~2"
call :AppendAssociation "%~1" "!PROGID!" "Windows Media Player Legacy"
exit /b 0

:InstallDirectX
if "!SKIP_DIRECTX!"=="1" (
    call :Log "DirectX June 2010 redist was skipped by --skip-directx."
    exit /b 0
)
set "DX_PACKAGE_DIR=%ProgramData%\FLASH\Packages\DirectX-June2010"
set "DX_FILE=!DX_PACKAGE_DIR!\directx_Jun2010_redist.exe"
set "DX_EXTRACT_DIR=!DX_PACKAGE_DIR!\Extracted"
if not exist "!DX_PACKAGE_DIR!" mkdir "!DX_PACKAGE_DIR!" >nul 2>&1
if not exist "!DX_PACKAGE_DIR!" (
    call :Fail "Could not create the DirectX package cache."
    exit /b 0
)
call :SecurePackageDirectory "!DX_PACKAGE_DIR!"
if errorlevel 1 (
    call :Fail "Could not restrict the DirectX package cache to SYSTEM and Administrators."
    exit /b 0
)

rem Invalid cached binaries are removed; a deletion failure aborts before any execution.
if exist "!DX_FILE!" (
    call :CalculateHash "!DX_FILE!" SHA512
    if /i not "!HASH_VALUE!"=="!DX_SHA512!" (
        call :Warn "Cached DirectX June 2010 package failed SHA-512 validation; deleting it."
        del /q "!DX_FILE!" >nul 2>&1
        if exist "!DX_FILE!" (
            call :Fail "Could not remove the invalid cached DirectX package; refusing to execute it."
            exit /b 0
        )
    )
)
if not exist "!DX_FILE!" (
    set "DX_DOWNLOAD_TARGET=!DX_FILE!.partial"
    if exist "!DX_DOWNLOAD_TARGET!" del /q "!DX_DOWNLOAD_TARGET!" >nul 2>&1
    call :Log "Downloading official Microsoft DirectX End-User Runtimes (June 2010), version 9.29.1974.1."
    call :DownloadFile "!DX_URL!" "!DX_DOWNLOAD_TARGET!"
    if errorlevel 1 (
        call :Fail "DirectX June 2010 download failed. Check network access and the installer log."
        exit /b 0
    )
    call :CalculateHash "!DX_DOWNLOAD_TARGET!" SHA512
    if /i not "!HASH_VALUE!"=="!DX_SHA512!" (
        del /q "!DX_DOWNLOAD_TARGET!" >nul 2>&1
        call :Fail "DirectX June 2010 package SHA-512 validation failed; the file was not executed."
        exit /b 0
    )
    move /y "!DX_DOWNLOAD_TARGET!" "!DX_FILE!" >nul
    if errorlevel 1 (
        del /q "!DX_DOWNLOAD_TARGET!" >nul 2>&1
        call :Fail "Could not move the verified DirectX package into the cache."
        exit /b 0
    )
)
call :SecurePackageFile "!DX_FILE!"
if errorlevel 1 (
    call :Fail "Could not secure the verified DirectX package file."
    exit /b 0
)
call :CalculateHash "!DX_FILE!" SHA512
if /i not "!HASH_VALUE!"=="!DX_SHA512!" (
    call :Fail "Final DirectX SHA-512 verification failed; the package was not executed."
    exit /b 0
)
if exist "!DX_EXTRACT_DIR!" rmdir /s /q "!DX_EXTRACT_DIR!" >nul 2>&1
mkdir "!DX_EXTRACT_DIR!" >nul 2>&1
if not exist "!DX_EXTRACT_DIR!" (
    call :Fail "Could not create the DirectX extraction directory."
    exit /b 0
)
call :Log "Extracting the SHA-512-verified DirectX June 2010 redistributable."
start /wait "" "!DX_FILE!" /Q /T:"!DX_EXTRACT_DIR!" >>"%LOG%" 2>&1
set "DX_EXTRACT_RC=!ERRORLEVEL!"
if not "!DX_EXTRACT_RC!"=="0" (
    rmdir /s /q "!DX_EXTRACT_DIR!" >nul 2>&1
    call :Fail "DirectX June 2010 self-extraction failed. Exit code: !DX_EXTRACT_RC!."
    exit /b 0
)
if not exist "!DX_EXTRACT_DIR!\DXSETUP.exe" (
    rmdir /s /q "!DX_EXTRACT_DIR!" >nul 2>&1
    call :Fail "The verified DirectX package did not produce DXSETUP.exe."
    exit /b 0
)
call :Log "Installing DirectX June 2010 side-by-side runtime components using DXSETUP /silent."
start /wait "" "!DX_EXTRACT_DIR!\DXSETUP.exe" /silent >>"%LOG%" 2>&1
set "DX_SETUP_RC=!ERRORLEVEL!"
rmdir /s /q "!DX_EXTRACT_DIR!" >nul 2>&1
if "!DX_SETUP_RC!"=="0" (
    call :Log "DirectX June 2010 redistributable installation completed."
    exit /b 0
)
if "!DX_SETUP_RC!"=="3010" (
    set "RESTART_REQUIRED=1"
    call :Warn "DirectX June 2010 installed; a Windows restart is required."
    exit /b 0
)
if "!DX_SETUP_RC!"=="1641" (
    set "RESTART_REQUIRED=1"
    call :Warn "DirectX June 2010 installed and requested a restart."
    exit /b 0
)
call :Fail "DirectX June 2010 DXSETUP failed. Exit code: !DX_SETUP_RC!."
exit /b 0

:InstallVCRedist
if "!SKIP_VCREDIST!"=="1" (
    call :Log "Visual C++ Redistributable AIO installation was skipped by --skip-vcredist."
    exit /b 0
)
set "VCREDIST_ASSET=VisualCppRedist_AIO_x86_x64.exe"
set "VCREDIST_SHA256=!VCREDIST_SHA256_X86_X64!"
if /i "%PROCESSOR_ARCHITEW6432%"=="ARM64" (
    set "VCREDIST_ASSET=VisualCppRedist_AIO-arm64.exe"
    set "VCREDIST_SHA256=!VCREDIST_SHA256_ARM64!"
) else if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" (
    set "VCREDIST_ASSET=VisualCppRedist_AIO-arm64.exe"
    set "VCREDIST_SHA256=!VCREDIST_SHA256_ARM64!"
) else if /i "%PROCESSOR_ARCHITECTURE%"=="x86" if not defined PROCESSOR_ARCHITEW6432 (
    set "VCREDIST_ASSET=VisualCppRedist_AIO_x86only.exe"
    set "VCREDIST_SHA256=!VCREDIST_SHA256_X86!"
)
set "VCREDIST_URL=https://github.com/abbodi1406/vcredist/releases/download/%VCREDIST_VERSION%/!VCREDIST_ASSET!"
set "VCREDIST_DIR=%ProgramData%\FLASH\Packages\VCRedist-AIO"
set "VCREDIST_PATH=!VCREDIST_DIR!\!VCREDIST_ASSET!"
if not exist "!VCREDIST_DIR!" mkdir "!VCREDIST_DIR!" >nul 2>&1
if not exist "!VCREDIST_DIR!" (
    call :Fail "Could not create the Visual C++ Redistributable AIO package cache."
    exit /b 0
)
call :SecurePackageDirectory "!VCREDIST_DIR!"
if errorlevel 1 (
    call :Fail "Could not restrict the VC++ AIO package cache to SYSTEM and Administrators."
    exit /b 0
)

rem Invalid cached binaries are removed; a deletion failure aborts before any execution.
if exist "!VCREDIST_PATH!" (
    call :CalculateHash "!VCREDIST_PATH!" SHA256
    if /i not "!HASH_VALUE!"=="!VCREDIST_SHA256!" (
        call :Warn "Cached VC++ AIO package failed SHA-256 validation; deleting it."
        del /q "!VCREDIST_PATH!" >nul 2>&1
        if exist "!VCREDIST_PATH!" (
            call :Fail "Could not remove the invalid VC++ AIO package; refusing to execute it."
            exit /b 0
        )
    )
)
if not exist "!VCREDIST_PATH!" (
    set "VCREDIST_DOWNLOAD_TARGET=!VCREDIST_PATH!.partial"
    if exist "!VCREDIST_DOWNLOAD_TARGET!" del /q "!VCREDIST_DOWNLOAD_TARGET!" >nul 2>&1
    call :Log "Downloading abbodi1406 Visual C++ Redistributable AIO %VCREDIST_VERSION% (!VCREDIST_ASSET!)."
    call :DownloadFile "!VCREDIST_URL!" "!VCREDIST_DOWNLOAD_TARGET!"
    if errorlevel 1 (
        call :Fail "Visual C++ Redistributable AIO download failed. Check network access and the installer log."
        exit /b 0
    )
    call :CalculateHash "!VCREDIST_DOWNLOAD_TARGET!" SHA256
    if /i not "!HASH_VALUE!"=="!VCREDIST_SHA256!" (
        del /q "!VCREDIST_DOWNLOAD_TARGET!" >nul 2>&1
        call :Fail "Visual C++ AIO SHA-256 validation failed; the file was not executed."
        exit /b 0
    )
    move /y "!VCREDIST_DOWNLOAD_TARGET!" "!VCREDIST_PATH!" >nul
    if errorlevel 1 (
        del /q "!VCREDIST_DOWNLOAD_TARGET!" >nul 2>&1
        call :Fail "Could not move the verified VC++ AIO package into the cache."
        exit /b 0
    )
)
call :SecurePackageFile "!VCREDIST_PATH!"
if errorlevel 1 (
    call :Fail "Could not secure the verified VC++ AIO package file."
    exit /b 0
)
call :CalculateHash "!VCREDIST_PATH!" SHA256
if /i not "!HASH_VALUE!"=="!VCREDIST_SHA256!" (
    call :Fail "Final VC++ AIO SHA-256 verification failed; the package was not executed."
    exit /b 0
)
call :Log "Installing all applicable Visual C++ runtimes from the verified AIO package using /ai /gm2."
start /wait "" "!VCREDIST_PATH!" /ai /gm2 >>"%LOG%" 2>&1
set "VCREDIST_RC=!ERRORLEVEL!"
if "!VCREDIST_RC!"=="0" (
    call :Log "Visual C++ Redistributable AIO installation completed."
    exit /b 0
)
if "!VCREDIST_RC!"=="3010" (
    set "RESTART_REQUIRED=1"
    call :Warn "Visual C++ Redistributable AIO installed; a Windows restart is required."
    exit /b 0
)
if "!VCREDIST_RC!"=="1641" (
    set "RESTART_REQUIRED=1"
    call :Warn "Visual C++ Redistributable AIO installed and requested a restart."
    exit /b 0
)
call :Fail "Visual C++ Redistributable AIO installation failed. Exit code: !VCREDIST_RC!."
exit /b 0

:SecurePackageDirectory
"%ICACLS%" "%~1" /setowner "*S-1-5-32-544" /T /C >nul 2>&1
if errorlevel 1 exit /b 1
"%ICACLS%" "%~1" /reset /T /C >nul 2>&1
if errorlevel 1 exit /b 1
"%ICACLS%" "%~1" /inheritance:r /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" /T /C >nul 2>&1
if errorlevel 1 exit /b 1
exit /b 0

:SecurePackageFile
"%ICACLS%" "%~1" /setowner "*S-1-5-32-544" >nul 2>&1
if errorlevel 1 exit /b 1
"%ICACLS%" "%~1" /reset >nul 2>&1
if errorlevel 1 exit /b 1
"%ICACLS%" "%~1" /inheritance:r /grant:r "*S-1-5-18:F" "*S-1-5-32-544:F" >nul 2>&1
if errorlevel 1 exit /b 1
exit /b 0

:DownloadFile
set "DOWNLOAD_RC=1"
if exist "%CURL%" (
    call :Log "Downloading package with Windows curl.exe."
    "%CURL%" --fail --location --silent --show-error --retry 3 --connect-timeout 30 --output "%~2" "%~1" >>"%LOG%" 2>&1
    set "DOWNLOAD_RC=!ERRORLEVEL!"
) else if exist "%BITSADMIN%" (
    call :Log "curl.exe is unavailable; using the inbox BITSAdmin downloader."
    "%BITSADMIN%" /transfer "FLASH-LegacyMedia-%RANDOM%-%RANDOM%" /download /priority foreground "%~1" "%~2" >>"%LOG%" 2>&1
    set "DOWNLOAD_RC=!ERRORLEVEL!"
)
if not "!DOWNLOAD_RC!"=="0" (
    if exist "%~2" del /q "%~2" >nul 2>&1
    exit /b 1
)
if not exist "%~2" exit /b 1
exit /b 0

:CalculateHash
set "HASH_VALUE="
for /f "skip=1 delims=" %%H in ('"%CERTUTIL%" -hashfile "%~1" %~2 2^>nul ^| "%FINDSTR%" /r /v "^CertUtil:"') do if not defined HASH_VALUE set "HASH_VALUE=%%H"
set "HASH_VALUE=!HASH_VALUE: =!"
exit /b 0

:Log
echo [FLASH] %~1
if defined LOG >>"%LOG%" echo [%DATE% %TIME%] [FLASH] %~1
exit /b 0

:Warn
set /a WARNINGS+=1
echo [FLASH WARNING] %~1
if defined LOG >>"%LOG%" echo [%DATE% %TIME%] [FLASH WARNING] %~1
exit /b 0

:Fail
set /a FAILURES+=1
echo [FLASH ERROR] %~1
if defined LOG >>"%LOG%" echo [%DATE% %TIME%] [FLASH ERROR] %~1
exit /b 0

:MainFailure
echo.
echo [FLASH ERROR] Setup failed or did not complete successfully.
if defined LOG echo [FLASH] Main log: "%LOG%"
if defined DISM_LOG echo [FLASH] DISM log: "%DISM_LOG%"
echo [FLASH] Press Enter to close this window.
pause >nul
exit /b 1

:ExitFailure
endlocal & exit /b 1
