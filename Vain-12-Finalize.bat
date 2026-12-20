@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title Vain Playbook - 12 Finalize

:: Converted from flashhez/Vain-Playbook Configuration/vain/12-finalize.yml
:: Source revision: df70492bafc522c6adbfa1f077ec2e26d43cb038
:: Automatically request elevation. Approve the UAC prompt while signed in
:: to the Windows account whose HKCU settings and Desktop should be configured.
:: If a different administrator account is used for UAC credentials, HKCU will
:: belong to that administrator account instead of the original standard user.

fltmc.exe >nul 2>&1
if errorlevel 1 (
    echo [INFO] Requesting Administrator privileges through UAC...
    set "VAI_FINALIZE_SCRIPT=%~f0"
    set "VAI_FINALIZE_DIR=%~dp0"
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "try { $p = Start-Process -FilePath $env:ComSpec -ArgumentList ('/d /c ""{0}""' -f $env:VAI_FINALIZE_SCRIPT) -Verb RunAs -WorkingDirectory $env:VAI_FINALIZE_DIR -Wait -PassThru; exit $p.ExitCode } catch { Write-Host ('[ERROR] Elevation was cancelled or failed: ' + $_.Exception.Message); exit 1 }"
    if errorlevel 1 (
        echo [ERROR] Administrator elevation did not complete successfully.
        pause
        exit /b 1
    )
    exit /b 0
)

set "PLAYBOOK_COMMIT=df70492bafc522c6adbfa1f077ec2e26d43cb038"
set "ASSET_COMMIT=c2f898e94f8eb1cfd0fb4182f92f2804ee445048"
set "ASSET_BASE_URL=https://raw.githubusercontent.com/flashhez777/windows-tools/%ASSET_COMMIT%/Executables"
set "ASSET_DIR=%~dp0Executables"
if not exist "%ASSET_DIR%" set "ASSET_DIR=%ProgramData%\Vain\Assets"
set "FTA_FILE=%ASSET_DIR%\SetFileTypeAssociation.ps1"
set "POWERPLAN_FILE=%ASSET_DIR%\vain.pow"
set "POWERPLAN_GIT_SHA1=5956fa3ec20035ce3e1506f4ba93c86b8942ed7c"
set "USERPIC_FILE=%ASSET_DIR%\user.png"
set "BLANKICON_FILE=%ASSET_DIR%\blank.ico"
set "RUNASTI_FILE=%ASSET_DIR%\RunAsTi.reg"
set "HOSTS_FILE=%ASSET_DIR%\hosts"
set "WALLPAPER_FILE=%ASSET_DIR%\wallpaper.jpg"
set "CONFIG_HELPER=%ASSET_DIR%\Apply-VainConfiguration.ps1"
set "GAMING_PROFILE_HELPER=%ASSET_DIR%\Apply-VainGamingProfile.ps1"
set "KERNEL_SYMBOLS_FILE=%ASSET_DIR%\Inspect-VainKernelSymbols.js"
set "COMMON_APPS_HELPER=%ASSET_DIR%\Install-VainCommonApps.ps1"
set "NPP_INSTALLER=%ASSET_DIR%\NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat"
set "CONNECTIVITY_HELPER=%ASSET_DIR%\Disable-VainConnectivity.ps1"
set "PROFILE_VERIFY_HELPER=%ASSET_DIR%\Verify-VainPlaybookProfiles.ps1"
set "VAIN_PROFILE_DIR=%ASSET_DIR%\Configuration\vain"
set "VAIN_PROFILE_BASE_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Configuration/vain"
set "CONFIG_HELPER_GIT_SHA1=700d3568c71616cec70c36e88e67bf47f6ca1c09"
set "GAMING_PROFILE_HELPER_GIT_SHA1=365da01b2d899ccfa0b13df33321e25b567c1fce"
set "TIMER_HELPER_GIT_SHA1=be773b78721f086a4f5a0835a387457a975d87a6"
set "MEMDRAIN_HELPER_GIT_SHA1=907e2f598d3f573668a6815864fb0dc3881ea532"
set "KERNEL_SYMBOLS_GIT_SHA1=b4aae4833a0f96e80cb8af6eb72ce2bd277a8053"
set "CONNECTIVITY_HELPER_GIT_SHA1=96f7c06150dadc057c45930fe31c34ffdec742a4"
set "CONNECTIVITY_HELPER_TEMP=%TEMP%\Disable-VainConnectivity-%RANDOM%.ps1"
set "PROFILE_VERIFY_HELPER_GIT_SHA1=a3b60566460bb08bbb3a68c881c9ef4161d8f259"
set "CONFIG_HELPER_TEMP=%TEMP%\Apply-VainConfiguration-%RANDOM%.ps1"
set "GAMING_HELPER_TEMP=%TEMP%\Apply-VainGamingProfile-%RANDOM%.ps1"
set "TIMER_HELPER_TEMP=%TEMP%\Invoke-VainDynamicTimerResolution-%RANDOM%.ps1"
set "MEMDRAIN_HELPER_TEMP=%TEMP%\Invoke-VainMemDrain-%RANDOM%.ps1"
set "KERNEL_SYMBOLS_TEMP=%TEMP%\Inspect-VainKernelSymbols-%RANDOM%.js"
set "PROFILE_VERIFY_HELPER_TEMP=%TEMP%\Verify-VainPlaybookProfiles-%RANDOM%.ps1"
set "UPDATER_URL=https://raw.githubusercontent.com/flashhez/VainTools/main/VainUpdater.exe"
set "UPDATER_FILE=%TEMP%\VainUpdater.exe"
set "VAIN_DIR=C:\Program Files\vain"
set "VAIN_VIEWER_PATH=C:\Program Files\vain\VainViewer.exe"
set "VAIN_VIEWER_URL=https://github.com/flashhez/VainViewer/releases/download/v1.0.2/VainViewer.exe"
set "VAIN_VIEWER_TEMP=%TEMP%\VainViewer-v1.0.2.exe"
set "VAIN_VIEWER_SHA256=276b51064757a26940ac6ecde7abac4c6da1aa948bbd480e881cc3551b1811a8"
set "WALLPAPER_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Executables/wallpaper.jpg"

echo.
echo ============================================================
echo  VAIN PLAYBOOK - 12 FINALIZE
echo ============================================================

:: Prepare VAIN Playbook assets from immutable revisions.
echo.
echo [1/18] Preparing VAIN assets and all 13 source profiles...
if not exist "%ASSET_DIR%" md "%ASSET_DIR%" >nul 2>&1
for %%F in (vain.pow SetFileTypeAssociation.ps1 user.png blank.ico RunAsTi.reg hosts Apply-VainConfiguration.ps1 Apply-VainGamingProfile.ps1 Invoke-VainDynamicTimerResolution.ps1 Invoke-VainMemDrain.ps1 Inspect-VainKernelSymbols.js Apply-VainUserPicture.ps1 Install-VainCommonApps.ps1 NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat Disable-VainConnectivity.ps1 Verify-VainPlaybookProfiles.ps1) do (
    if not exist "%ASSET_DIR%\%%F" (
        curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/%%F" -o "%ASSET_DIR%\%%F"
        if errorlevel 1 (
            echo [ERROR] Could not download VAIN asset %%F.
            exit /b 1
        )
    )
)
for %%F in (vain.pow SetFileTypeAssociation.ps1 user.png blank.ico RunAsTi.reg hosts Apply-VainConfiguration.ps1 Apply-VainGamingProfile.ps1 Invoke-VainDynamicTimerResolution.ps1 Invoke-VainMemDrain.ps1 Inspect-VainKernelSymbols.js Apply-VainUserPicture.ps1 Install-VainCommonApps.ps1 NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat Disable-VainConnectivity.ps1 Verify-VainPlaybookProfiles.ps1) do (
    if not exist "%ASSET_DIR%\%%F" (
        echo [ERROR] Required VAIN asset is missing: %%F
        exit /b 1
    )
)

:: Refresh the configuration and profile-verifier helpers on every run.
:: This prevents an old ProgramData/checkout copy from hiding a newer fix.
echo [INFO] Refreshing pinned VAIN PowerShell helpers...
curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/Apply-VainConfiguration.ps1" -o "%CONFIG_HELPER_TEMP%"
if errorlevel 1 (
    echo [ERROR] Could not download the pinned VAIN configuration helper.
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:CONFIG_HELPER_TEMP; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:CONFIG_HELPER_GIT_SHA1){throw ('Apply-VainConfiguration.ps1 Git blob SHA-1 mismatch: '+$sha)}"
if errorlevel 1 (
    del /f /q "%CONFIG_HELPER_TEMP%" >nul 2>&1
    echo [ERROR] The downloaded VAIN configuration helper failed integrity verification.
    exit /b 1
)
move /y "%CONFIG_HELPER_TEMP%" "%CONFIG_HELPER%" >nul
if errorlevel 1 (
    echo [ERROR] Could not install the verified VAIN configuration helper.
    exit /b 1
)
:: Refresh and integrity-check the connectivity/peripheral helper as well.
curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/Disable-VainConnectivity.ps1" -o "%CONNECTIVITY_HELPER_TEMP%"
if errorlevel 1 (
    echo [ERROR] Could not download the pinned VAIN connectivity helper.
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:CONNECTIVITY_HELPER_TEMP; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:CONNECTIVITY_HELPER_GIT_SHA1){throw ('Disable-VainConnectivity.ps1 Git blob SHA-1 mismatch: '+$sha)}"
if errorlevel 1 (
    del /f /q "%CONNECTIVITY_HELPER_TEMP%" >nul 2>&1
    echo [ERROR] The downloaded connectivity helper failed integrity verification.
    exit /b 1
)
move /y "%CONNECTIVITY_HELPER_TEMP%" "%CONNECTIVITY_HELPER%" >nul
if errorlevel 1 (
    echo [ERROR] Could not install the verified connectivity helper.
    exit /b 1
)

curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/Verify-VainPlaybookProfiles.ps1" -o "%PROFILE_VERIFY_HELPER_TEMP%"
if errorlevel 1 (
    echo [ERROR] Could not download the pinned VAIN profile verifier.
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:PROFILE_VERIFY_HELPER_TEMP; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:PROFILE_VERIFY_HELPER_GIT_SHA1){throw ('Verify-VainPlaybookProfiles.ps1 Git blob SHA-1 mismatch: '+$sha)}"
if errorlevel 1 (
    del /f /q "%PROFILE_VERIFY_HELPER_TEMP%" >nul 2>&1
    echo [ERROR] The downloaded VAIN profile verifier failed integrity verification.
    exit /b 1
)
move /y "%PROFILE_VERIFY_HELPER_TEMP%" "%PROFILE_VERIFY_HELPER%" >nul
if errorlevel 1 (
    echo [ERROR] Could not install the verified VAIN profile verifier.
    exit /b 1
)

:: Refresh and integrity-check the gaming profile, dynamic timer, MemDrain and read-only kernel symbol helpers.
curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/Apply-VainGamingProfile.ps1" -o "%GAMING_HELPER_TEMP%"
if errorlevel 1 (echo [ERROR] Could not download VAIN gaming profile helper.& exit /b 1)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:GAMING_HELPER_TEMP; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:GAMING_PROFILE_HELPER_GIT_SHA1){throw ('Apply-VainGamingProfile.ps1 Git blob SHA-1 mismatch: '+$sha)}"
if errorlevel 1 (del /f /q "%GAMING_HELPER_TEMP%" >nul 2>&1 & echo [ERROR] Gaming helper integrity verification failed.& exit /b 1)
move /y "%GAMING_HELPER_TEMP%" "%GAMING_PROFILE_HELPER%" >nul
if errorlevel 1 (echo [ERROR] Could not install verified gaming helper.& exit /b 1)

curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/Invoke-VainDynamicTimerResolution.ps1" -o "%TIMER_HELPER_TEMP%"
if errorlevel 1 (echo [ERROR] Could not download VAIN timer helper.& exit /b 1)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:TIMER_HELPER_TEMP; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:TIMER_HELPER_GIT_SHA1){throw ('Invoke-VainDynamicTimerResolution.ps1 Git blob SHA-1 mismatch: '+$sha)}"
if errorlevel 1 (del /f /q "%TIMER_HELPER_TEMP%" >nul 2>&1 & echo [ERROR] Timer helper integrity verification failed.& exit /b 1)
move /y "%TIMER_HELPER_TEMP%" "%ASSET_DIR%\Invoke-VainDynamicTimerResolution.ps1" >nul
if errorlevel 1 (echo [ERROR] Could not install verified timer helper.& exit /b 1)

curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/Invoke-VainMemDrain.ps1" -o "%MEMDRAIN_HELPER_TEMP%"
if errorlevel 1 (echo [ERROR] Could not download VAIN MemDrain helper.& exit /b 1)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:MEMDRAIN_HELPER_TEMP; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:MEMDRAIN_HELPER_GIT_SHA1){throw ('Invoke-VainMemDrain.ps1 Git blob SHA-1 mismatch: '+$sha)}"
if errorlevel 1 (del /f /q "%MEMDRAIN_HELPER_TEMP%" >nul 2>&1 & echo [ERROR] MemDrain helper integrity verification failed.& exit /b 1)
move /y "%MEMDRAIN_HELPER_TEMP%" "%ASSET_DIR%\Invoke-VainMemDrain.ps1" >nul
if errorlevel 1 (echo [ERROR] Could not install verified MemDrain helper.& exit /b 1)

curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/Inspect-VainKernelSymbols.js" -o "%KERNEL_SYMBOLS_TEMP%"
if errorlevel 1 (echo [ERROR] Could not download read-only kernel symbol helper.& exit /b 1)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:KERNEL_SYMBOLS_TEMP; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:KERNEL_SYMBOLS_GIT_SHA1){throw ('Inspect-VainKernelSymbols.js Git blob SHA-1 mismatch: '+$sha)}"
if errorlevel 1 (del /f /q "%KERNEL_SYMBOLS_TEMP%" >nul 2>&1 & echo [ERROR] Kernel symbol helper integrity verification failed.& exit /b 1)
move /y "%KERNEL_SYMBOLS_TEMP%" "%KERNEL_SYMBOLS_FILE%" >nul
if errorlevel 1 (echo [ERROR] Could not install verified kernel symbol helper.& exit /b 1)

:: Fetch every official profile from the immutable VAIN Playbook revision.
:: The upstream licence does not permit this repository to mirror the YAML files.
echo [INFO] Downloading all 13 official VAIN YAML profiles for local review...
if not exist "%VAIN_PROFILE_DIR%" md "%VAIN_PROFILE_DIR%" >nul 2>&1
for %%F in (01-setup.yml 02-security.yml 03-apps.yml 04-debloat.yml 05-services.yml 06-performance.yml 07-scheduled-tasks.yml 08-tweaks.yml 09-privacy.yml 10-explorer.yml 11-system.yml 12-finalize.yml 13-network.yml) do (
    curl.exe -fL --retry 3 --silent --show-error "%VAIN_PROFILE_BASE_URL%/%%F" -o "%VAIN_PROFILE_DIR%\%%F"
    if errorlevel 1 (
        echo [ERROR] Could not download official VAIN profile %%F.
        exit /b 1
    )
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%PROFILE_VERIFY_HELPER%" -ProfileDirectory "%VAIN_PROFILE_DIR%"
if errorlevel 1 (
    echo [ERROR] One or more official VAIN YAML profiles failed integrity verification.
    exit /b 1
)

:: Verify the VAIN power-plan asset as a Git blob; refresh stale/corrupt local copies.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:POWERPLAN_FILE; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:POWERPLAN_GIT_SHA1){exit 1}"
if errorlevel 1 (
    echo [WARNING] Local vain.pow is missing or does not match the pinned asset. Downloading a fresh copy...
    del /f /q "%POWERPLAN_FILE%" >nul 2>&1
    curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/vain.pow" -o "%POWERPLAN_FILE%"
    if errorlevel 1 (
        echo [ERROR] Could not download the pinned vain.pow file.
        exit /b 1
    )
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:POWERPLAN_FILE; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:POWERPLAN_GIT_SHA1){throw ('vain.pow Git blob SHA-1 mismatch: '+$sha)}"
    if errorlevel 1 (
        echo [ERROR] Downloaded vain.pow failed its integrity check.
        exit /b 1
    )
)

:: wallpaper.jpg is downloaded from the exact VAIN Playbook source revision.
if not exist "%WALLPAPER_FILE%" (
    curl.exe -fL --retry 3 --silent --show-error "%WALLPAPER_URL%" -o "%WALLPAPER_FILE%"
    if errorlevel 1 (
        echo [ERROR] Could not download the VAIN wallpaper.
        exit /b 1
    )
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:WALLPAPER_FILE; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne '633142fab00807251f36f4e695ca2b4339ef25cf'){throw ('VAIN wallpaper SHA-1 mismatch: '+$sha)}; Write-Host ('Wallpaper verified: '+$sha)"
if errorlevel 1 (
    echo [ERROR] VAIN wallpaper integrity verification failed.
    del /f /q "%WALLPAPER_FILE%" >nul 2>&1
    exit /b 1
)

:: Install common software from 03-apps.yml; no browser-choice branch is selected.
echo.
echo [2/18] Installing common VAIN applications and runtimes...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%COMMON_APPS_HELPER%"
if errorlevel 1 echo [WARNING] One or more common application installers reported an error.

:: Apply 01-setup.yml, 06-performance.yml and common 03-apps.yml actions.
echo.
echo [3/18] Applying VAIN setup, performance and application configuration...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CONFIG_HELPER%" -AssetDirectory "%ASSET_DIR%" -WallpaperPath "%WALLPAPER_FILE%"
if errorlevel 1 (
    echo [ERROR] VAIN configuration helper returned an error.
    pause
    exit /b 1
)

:: Install blank.ico and configure Explorer's blank icon and .pow import association.
echo.
echo [4/18] Installing VAIN Explorer icon and .pow association...
copy /y "%BLANKICON_FILE%" "%SystemRoot%\System32\blank.ico" >nul
if errorlevel 1 (
    echo [ERROR] Could not copy blank.ico into System32.
    exit /b 1
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Icons" /v "29" /t REG_SZ /d "%SystemRoot%\System32\blank.ico" /f >nul
if errorlevel 1 (
    echo [ERROR] Could not configure the Explorer Shell Icons override.
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$root=[Microsoft.Win32.Registry]::ClassesRoot; $k=$root.CreateSubKey('.pow'); $k.SetValue('','Power Plan',[Microsoft.Win32.RegistryValueKind]::String); $k.SetValue('FriendlyTypeName','Power Plan',[Microsoft.Win32.RegistryValueKind]::String); $k.Dispose(); $k=$root.CreateSubKey('.pow\DefaultIcon'); $k.SetValue('',$env:SystemRoot+'\System32\powercfg.cpl,-202',[Microsoft.Win32.RegistryValueKind]::ExpandString); $k.Dispose(); $k=$root.CreateSubKey('.pow\shell\Import\command'); $cmd='powercfg.exe /import '+[char]34+[char]37+'1'+[char]34; $k.SetValue('',$cmd,[Microsoft.Win32.RegistryValueKind]::String); $k.Dispose()"
if errorlevel 1 (
    echo [ERROR] Could not configure the .pow file association.
    exit /b 1
)

:: Import the requested RunAsTI context-menu extension.
echo.
echo [5/18] Importing RunAsTI context-menu commands...
reg.exe import "%RUNASTI_FILE%"
if errorlevel 1 echo [WARNING] RunAsTi.reg did not import successfully.

:: Apply VAIN OEM identity settings from VAIN_OEM_Apply.reg.
echo.
echo [6/18] Applying VAIN OEM identity settings...
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation" /v "Model" /t REG_SZ /d "VAIN" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set OEMInformation Model.
    exit /b 1
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation" /v "Manufacturer" /t REG_SZ /d "Flashhez" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set OEMInformation Manufacturer.
    exit /b 1
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation" /v "SupportURL" /t REG_SZ /d "https://vain.zone" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set OEMInformation SupportURL.
    exit /b 1
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v "EditionSubVersion" /t REG_SZ /d "VAIN" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set EditionSubVersion.
    exit /b 1
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v "RegisteredOrganization" /t REG_SZ /d "VAIN" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set RegisteredOrganization.
    exit /b 1
)

:: Configure File Associations using the bundled playbook helper.
echo.
echo [7/18] Setting VAIN file associations...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%FTA_FILE%"
if errorlevel 1 (
    echo [ERROR] SetFileTypeAssociation.ps1 returned an error.
    pause
    exit /b 1
)

:: Apply the existing windows-tools Notepad++ installation/configuration method.
echo.
echo [8/18] Installing and configuring Notepad++ using windows-tools method...
call "%NPP_INSTALLER%"
if errorlevel 1 echo [WARNING] Notepad++ installer/configuration returned an error.

:: Rebuild Perf Counters
echo.
echo [9/18] Rebuilding performance counters...
lodctr.exe /r
lodctr.exe /r
winmgmt.exe /resyncperf

:: Print Screen ownership is configured and snapshotted by the VAIN gaming profile in stage 12.
echo.
echo [10/18] Preparing Print Screen capture ownership for Vain Tools (applied with rollback in stage 12)...

:: Install Vain Tools
echo.
echo [11/18] Downloading and installing Vain Tools...
curl.exe -fL --retry 3 --silent --show-error "%UPDATER_URL%" -o "%UPDATER_FILE%"
if errorlevel 1 (
    echo [ERROR] Could not download VainUpdater.exe. Aborting.
    exit /b 1
)
start "" /wait "%UPDATER_FILE%" /silent

:: Apply the state-backed VAIN gaming profile, Thread Director rules and scheduled tools.
echo.
echo [12/18] Applying VAIN Governor, Thread Director and calibrated timer profile...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%GAMING_PROFILE_HELPER%" -DisableHyperV -DisableWindowsSearch -ForceGamingCpuPolicy
if errorlevel 1 (
    echo [ERROR] VAIN gaming profile could not be applied or verified.
    echo [INFO] Roll back with Apply-VainGamingProfile.ps1 -Restore from an elevated PowerShell session.
    pause
    exit /b 1
)

:: Download VainViewer v1.0.2 and verify the publisher-provided release SHA-256.
echo.
echo [13/18] Installing VainViewer into C:\Program Files\vain...
curl.exe -fL --retry 3 --silent --show-error "%VAIN_VIEWER_URL%" -o "%VAIN_VIEWER_TEMP%"
if errorlevel 1 (
    echo [ERROR] Could not download VainViewer v1.0.2.
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:VAIN_VIEWER_TEMP; $expected=$env:VAIN_VIEWER_SHA256; $actual=(Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash; if($actual -ne $expected){throw ('VainViewer SHA-256 mismatch. Expected '+$expected+' got '+$actual)}; New-Item -Path $env:VAIN_DIR -ItemType Directory -Force | Out-Null; Copy-Item -LiteralPath $f -Destination $env:VAIN_VIEWER_PATH -Force; Write-Host ('VainViewer verified and installed: '+$env:VAIN_VIEWER_PATH)"
if errorlevel 1 (
    echo [ERROR] VainViewer could not be verified or installed.
    exit /b 1
)

:: Create Start Menu and Desktop links for Vain Tools, Vain Toolbox and Vain Viewer.
:: This creates Vain Toolbox.lnk, Vain Tools.lnk and Vain Viewer.lnk on the Desktop.
echo.
echo [14/18] Creating Vain shortcuts, including Vain Viewer...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $v=$env:VAIN_DIR; $p=Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs'; $d=[Environment]::GetFolderPath('Desktop'); $w=New-Object -ComObject WScript.Shell; $apps=@(@{Name='Vain Toolbox';File='Vain Toolbox.exe'},@{Name='Vain Tools';File='Vain Tools.exe'},@{Name='Vain Viewer';File='VainViewer.exe'}); foreach($app in $apps){$exe=Join-Path $v $app.File; if(!(Test-Path -LiteralPath $exe)){throw ('Application executable not found: '+$exe)}; foreach($folder in @($p,$d)){New-Item -Path $folder -ItemType Directory -Force | Out-Null; $link=$w.CreateShortcut((Join-Path $folder ($app.Name+'.lnk'))); $link.TargetPath=$exe; $link.WorkingDirectory=$v; $link.Description=$app.Name; $link.Save(); if(!(Test-Path -LiteralPath (Join-Path $folder ($app.Name+'.lnk')))){throw ('Shortcut creation failed: '+$app.Name)}}}; Write-Host 'Created Vain Tools, Vain Toolbox and Vain Viewer shortcuts on the Desktop and Start Menu.'"
if errorlevel 1 (
    echo [ERROR] Could not create all Vain Desktop shortcuts.
    pause
    exit /b 1
)
if errorlevel 1 (
    echo [ERROR] Could not create the Vain Toolbox Desktop shortcut.
    echo [INFO] Confirm Vain Tools is installed in "%ProgramFiles%\vain".
    pause
    exit /b 1
)

:: Register Vain Tools in Task Scheduler for the current interactive user.
:: RunLevel Highest sets "Run with highest privileges".
echo.
echo [15/18] Registering Vain Tools in Task Scheduler with highest privileges...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $exe=Join-Path $env:ProgramFiles 'vain\Vain Tools.exe'; if(-not (Test-Path -LiteralPath $exe)){throw ('Vain Tools executable not found: '+$exe)}; $identity=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name; $dir=Split-Path -Path $exe -Parent; $action=New-ScheduledTaskAction -Execute $exe -WorkingDirectory $dir; $trigger=New-ScheduledTaskTrigger -AtLogOn -User $identity; $principal=New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Highest; $settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew; Register-ScheduledTask -TaskName 'Vain Tools' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Launch Vain Tools at user logon with highest available privileges.' -Force | Out-Null; $task=Get-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; if($task.Principal.RunLevel -ne 'Highest'){throw 'Task verification failed: RunLevel is not Highest.'}; if($task.Principal.LogonType -notin @('Interactive','InteractiveToken')){throw ('Task verification failed: unexpected logon type '+$task.Principal.LogonType)}; Write-Host ('Registered Vain Tools logon task for '+$identity+' (Highest privileges).')"
if errorlevel 1 (
    echo [ERROR] Could not register or verify the Vain Tools scheduled task.
    pause
    exit /b 1
)

:: Cleanup
echo.
echo [16/18] Cleaning up (this removes all shadow copies and clears all event logs)...
if exist "%SystemDrive%\PerfLogs" rmdir /s /q "%SystemDrive%\PerfLogs"
if exist "%SystemDrive%\inetpub" rmdir /s /q "%SystemDrive%\inetpub"
del /f /s /q "%WINDIR%\Temp\*" >nul 2>&1
vssadmin.exe delete shadows /all /quiet >nul 2>&1
for /f "delims=" %%i in ('wevtutil.exe el 2^>nul') do wevtutil.exe cl "%%i" >nul 2>&1

:: Restart Windows Explorer after installation/configuration, then launch Vain Tools immediately.
echo.
echo [17/18] Restarting Windows Explorer and launching Vain Tools...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $explorers=Get-Process -Name explorer -ErrorAction SilentlyContinue; if($explorers){$explorers | Stop-Process -Force; $explorers | Wait-Process -Timeout 10 -ErrorAction SilentlyContinue}; Start-Sleep -Seconds 2; Start-Process -FilePath (Join-Path $env:WINDIR 'explorer.exe'); Start-Sleep -Seconds 4; Start-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; Start-Sleep -Seconds 2; $info=Get-ScheduledTaskInfo -TaskName 'Vain Tools' -ErrorAction Stop; Write-Host ('Vain Tools task launched. Last task result: '+$info.LastTaskResult)"
if errorlevel 1 (
    echo [ERROR] Explorer restart or Vain Tools task launch failed.
    echo [INFO] The scheduled logon task may still be configured. Check Task Scheduler Library - Vain Tools.
    pause
    exit /b 1
)

:: Disable wireless, WAN Miniport, WWAN and Bluetooth connectivity only after all
:: installation downloads and the Vain Tools launch are complete.
echo.
echo [18/18] Disabling optional peripherals/RDP/VM integration; configuring Ethernet, DNS, sleep and hibernation...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CONNECTIVITY_HELPER%"
if errorlevel 1 (
    echo [WARNING] Some peripheral/network/power targets could not be configured.
    echo [INFO] See "%ProgramData%\Vain\ConnectivityLockdown\connectivity.log".
) else (
    echo [INFO] Optional peripheral/RDP/VM integration lockdown and Ethernet policy completed.
)
echo [INFO] Wired networking remains enabled. Restore with:
echo powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%CONNECTIVITY_HELPER%" -Restore

echo.
echo [DONE] VAIN finalization and connectivity lockdown completed.
echo.
pause
endlocal
exit /b 0
