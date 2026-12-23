@echo off
setlocal EnableExtensions EnableDelayedExpansion
title FLASH - Windows Legacy Media Installer
color 07

rem FLASH native batch installer. It relies on inbox Windows command-line utilities.
set "SCRIPT_VERSION=2.1.0"
set "DISM=%SystemRoot%\System32\dism.exe"
set "REG=%SystemRoot%\System32\reg.exe"
set "FINDSTR=%SystemRoot%\System32\findstr.exe"
set "SCHTASKS=%SystemRoot%\System32\schtasks.exe"
set "ICACLS=%SystemRoot%\System32\icacls.exe"
set "TIMEOUT=%SystemRoot%\System32\timeout.exe"
set "REGVIEW="
if defined ProgramFiles(x86) set "REGVIEW=/reg:64"

set "SKIP_DIRECTX=1"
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
echo [FLASH] Supported arguments: --skip-directx, --install-directx and --netfx-source "D:\sources\sxs"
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
    call :Log "Optional DirectX June 2010 installation was skipped. It is not downloaded or executed automatically."
    exit /b 0
)
call :Log "DirectX June 2010 is an optional legacy component. Opening Microsoft's official Download Center for manual review."
call :Log "Do not bypass Windows Defender or add exclusions for this package. FLASH does not download or execute it."
start "" "https://www.microsoft.com/en-us/download/details.aspx?id=8109"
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
