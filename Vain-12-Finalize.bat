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

set "VAI_FINALIZE_ARGS="
if /i "%~1"=="/aggressive-cleanup" set "VAI_FINALIZE_ARGS=/aggressive-cleanup"

fltmc.exe >nul 2>&1
if errorlevel 1 (
    echo [INFO] Requesting Administrator privileges through UAC...
    set "VAI_FINALIZE_SCRIPT=%~f0"
    set "VAI_FINALIZE_DIR=%~dp0"
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "try { if($env:VAI_FINALIZE_ARGS){$a='/d /c ""{0}" {1}"' -f $env:VAI_FINALIZE_SCRIPT,$env:VAI_FINALIZE_ARGS}else{$a='/d /c ""{0}""' -f $env:VAI_FINALIZE_SCRIPT}; $p=Start-Process -FilePath $env:ComSpec -ArgumentList $a -Verb RunAs -WorkingDirectory $env:VAI_FINALIZE_DIR -Wait -PassThru; exit $p.ExitCode } catch { Write-Host ('[ERROR] Elevation was cancelled or failed: ' + $_.Exception.Message); exit 1 }"
    if errorlevel 1 (
        echo [ERROR] Administrator elevation did not complete successfully.
        pause
        exit /b 1
    )
    exit /b 0
)

set "PLAYBOOK_COMMIT=df70492bafc522c6adbfa1f077ec2e26d43cb038"
set "ASSET_COMMIT=33454bc8035fb0a4dd04091729f0302f7822fd12"
set "ASSET_BASE_URL=https://raw.githubusercontent.com/flashhez777/windows-tools/%ASSET_COMMIT%/Executables"
set "ASSET_DIR=%~dp0Executables"
if not exist "%ASSET_DIR%" set "ASSET_DIR=%ProgramData%\Vain\Assets"
set "ASSET_STAGE_DIR=%TEMP%\Vain-12-Finalize-%RANDOM%-%RANDOM%"
set "ASSET_VERIFY_HELPER=%ASSET_DIR%\Verify-VainAssets.ps1"
set "ASSET_VERIFY_HELPER_TEMP=%TEMP%\Verify-VainAssets-%RANDOM%-%RANDOM%.ps1"
set "ASSET_VERIFY_HELPER_GIT_SHA1=0ca17b9ba0c42c2bc07c8b16da702e01e5a836c9"
set "FTA_FILE=%ASSET_DIR%\SetFileTypeAssociation.ps1"
set "POWERPLAN_FILE=%ASSET_DIR%\vain.pow"
set "POWERPLAN_STAGE_FILE=%ASSET_STAGE_DIR%\vain.pow"
set "POWERPLAN_GIT_SHA1=5956fa3ec20035ce3e1506f4ba93c86b8942ed7c"
set "POWERPLAN_SOURCE_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Executables/vain.pow"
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
set "VAIN_PROFILE_STAGE_DIR=%ASSET_STAGE_DIR%\Configuration\vain"
set "VAIN_PROFILE_BASE_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Configuration/vain"
set "CONFIG_HELPER_GIT_SHA1=a277d58e7cd7385a72ab0049b2a56ba77b2fe806"
set "GAMING_PROFILE_HELPER_GIT_SHA1=a2f0d6fb176b339203efeb5cceb679af967827b8"
set "TIMER_HELPER_GIT_SHA1=be773b78721f086a4f5a0835a387457a975d87a6"
set "MEMDRAIN_HELPER_GIT_SHA1=907e2f598d3f573668a6815864fb0dc3881ea532"
set "KERNEL_SYMBOLS_GIT_SHA1=b4aae4833a0f96e80cb8af6eb72ce2bd277a8053"
set "CONNECTIVITY_HELPER_GIT_SHA1=96f7c06150dadc057c45930fe31c34ffdec742a4"
set "PROFILE_VERIFY_HELPER_GIT_SHA1=a3b60566460bb08bbb3a68c881c9ef4161d8f259"
set "CONNECTIVITY_HELPER_TEMP=%TEMP%\Disable-VainConnectivity-%RANDOM%-%RANDOM%.ps1"
set "CONFIG_HELPER_TEMP=%TEMP%\Apply-VainConfiguration-%RANDOM%-%RANDOM%.ps1"
set "GAMING_HELPER_TEMP=%TEMP%\Apply-VainGamingProfile-%RANDOM%-%RANDOM%.ps1"
set "TIMER_HELPER_TEMP=%TEMP%\Invoke-VainDynamicTimerResolution-%RANDOM%-%RANDOM%.ps1"
set "MEMDRAIN_HELPER_TEMP=%TEMP%\Invoke-VainMemDrain-%RANDOM%-%RANDOM%.ps1"
set "KERNEL_SYMBOLS_TEMP=%TEMP%\Inspect-VainKernelSymbols-%RANDOM%-%RANDOM%.js"
set "VAIN_TOOLS_COMMIT=9f63f864e092b46ad802d89e65f1481af483a069"
set "UPDATER_URL=https://raw.githubusercontent.com/flashhez/VainTools/%VAIN_TOOLS_COMMIT%/VainUpdater.exe"
set "UPDATER_GIT_BLOB_SHA1=64d32fd0e0cd1c6d1393e36a06b6422c03235097"
set "UPDATER_FILE=%TEMP%\VainUpdater-%RANDOM%-%RANDOM%.exe"
set "VAIN_DIR=%ProgramFiles%\vain"
set "VAIN_VIEWER_PATH=%VAIN_DIR%\VainViewer.exe"
set "VAIN_VIEWER_URL=https://github.com/flashhez/VainViewer/releases/download/v1.0.2/VainViewer.exe"
set "VAIN_VIEWER_TEMP=%TEMP%\VainViewer-v1.0.2-%RANDOM%-%RANDOM%.exe"
set "VAIN_VIEWER_SHA256=276b51064757a26940ac6ecde7abac4c6da1aa948bbd480e881cc3551b1811a8"
set "WALLPAPER_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Executables/wallpaper.jpg"
if /i "%~1"=="/aggressive-cleanup" (
    set "VAIN_AGGRESSIVE_CLEANUP=1"
) else (
    set "VAIN_AGGRESSIVE_CLEANUP=0"
)
set "VAIN_WARNINGS=0"
echo.
echo ============================================================
echo  VAIN PLAYBOOK - 12 FINALIZE
echo ============================================================

:: Stage fresh immutable assets and profiles away from the live cache.
echo.
echo [1/18] Downloading and verifying VAIN assets and all 13 source profiles...
if not exist "%ASSET_DIR%" md "%ASSET_DIR%" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Could not create the VAIN asset directory.
    goto :VAIN_FAIL
)
if not exist "%ASSET_STAGE_DIR%" md "%ASSET_STAGE_DIR%" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Could not create the temporary VAIN staging directory.
    goto :VAIN_FAIL
)
if not exist "%VAIN_PROFILE_STAGE_DIR%" md "%VAIN_PROFILE_STAGE_DIR%" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Could not create the temporary VAIN profile directory.
    goto :VAIN_FAIL
)

:: The verifier itself has a separate immutable Git blob pin.
curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/Verify-VainAssets.ps1" -o "%ASSET_VERIFY_HELPER_TEMP%"
if errorlevel 1 (
    echo [ERROR] Could not download the pinned VAIN asset verifier.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:ASSET_VERIFY_HELPER_TEMP; $b=[IO.File]::ReadAllBytes($f); $h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0); $p=New-Object byte[] ($h.Length+$b.Length); [Array]::Copy($h,0,$p,0,$h.Length); [Array]::Copy($b,0,$p,$h.Length,$b.Length); $sha=[BitConverter]::ToString(([Security.Cryptography.SHA1]::Create()).ComputeHash($p)).Replace('-','').ToLowerInvariant(); if($sha -ne $env:ASSET_VERIFY_HELPER_GIT_SHA1){throw ('Verify-VainAssets.ps1 Git blob SHA-1 mismatch: '+$sha)}"
if errorlevel 1 (
    echo [ERROR] VAIN asset verifier failed its own integrity check.
    goto :VAIN_FAIL
)

for %%F in (Apply-VainConfiguration.ps1 Apply-VainGamingProfile.ps1 Apply-VainUserPicture.ps1 Disable-VainConnectivity.ps1 Inspect-VainKernelSymbols.js Install-VainCommonApps.ps1 Invoke-VainDynamicTimerResolution.ps1 Invoke-VainMemDrain.ps1 NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat RunAsTi.reg SetFileTypeAssociation.ps1 THIRD-PARTY-NOTICES.txt Verify-VainPlaybookProfiles.ps1 blank.ico hosts user.png) do (
    curl.exe -fL --retry 3 --silent --show-error "%ASSET_BASE_URL%/%%F" -o "%ASSET_STAGE_DIR%\%%F"
    if errorlevel 1 (
        echo [ERROR] Could not download pinned VAIN asset %%F.
        goto :VAIN_FAIL
    )
)
curl.exe -fL --retry 3 --silent --show-error "%POWERPLAN_SOURCE_URL%" -o "%POWERPLAN_STAGE_FILE%"
if errorlevel 1 (
    echo [ERROR] Could not download vain.pow from the pinned Vain-Playbook repository revision.
    goto :VAIN_FAIL
)
curl.exe -fL --retry 3 --silent --show-error "%WALLPAPER_URL%" -o "%ASSET_STAGE_DIR%\wallpaper.jpg"
if errorlevel 1 (
    echo [ERROR] Could not download the pinned VAIN wallpaper.
    goto :VAIN_FAIL
)

for %%F in (01-setup.yml 02-security.yml 03-apps.yml 04-debloat.yml 05-services.yml 06-performance.yml 07-scheduled-tasks.yml 08-tweaks.yml 09-privacy.yml 10-explorer.yml 11-system.yml 12-finalize.yml 13-network.yml) do (
    curl.exe -fL --retry 3 --silent --show-error "%VAIN_PROFILE_BASE_URL%/%%F" -o "%VAIN_PROFILE_STAGE_DIR%\%%F"
    if errorlevel 1 (
        echo [ERROR] Could not download official VAIN profile %%F.
        goto :VAIN_FAIL
    )
)

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ASSET_VERIFY_HELPER_TEMP%" -FilePath "%POWERPLAN_STAGE_FILE%" -ExpectedGitBlobSha1 "%POWERPLAN_GIT_SHA1%"
if errorlevel 1 (
    echo [ERROR] Upstream Vain-Playbook vain.pow failed Git blob verification.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ASSET_VERIFY_HELPER_TEMP%" -AssetDirectory "%ASSET_STAGE_DIR%"
if errorlevel 1 (
    echo [ERROR] One or more staged VAIN assets failed Git blob verification.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ASSET_STAGE_DIR%\Verify-VainPlaybookProfiles.ps1" -ProfileDirectory "%VAIN_PROFILE_STAGE_DIR%"
if errorlevel 1 (
    echo [ERROR] One or more official VAIN YAML profiles failed integrity verification.
    goto :VAIN_FAIL
)

move /y "%ASSET_VERIFY_HELPER_TEMP%" "%ASSET_STAGE_DIR%\Verify-VainAssets.ps1" >nul
if errorlevel 1 (
    echo [ERROR] Could not stage the verified VAIN asset verifier.
    goto :VAIN_FAIL
)
for %%F in (Apply-VainConfiguration.ps1 Apply-VainGamingProfile.ps1 Apply-VainUserPicture.ps1 Disable-VainConnectivity.ps1 Inspect-VainKernelSymbols.js Install-VainCommonApps.ps1 Invoke-VainDynamicTimerResolution.ps1 Invoke-VainMemDrain.ps1 NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat RunAsTi.reg SetFileTypeAssociation.ps1 THIRD-PARTY-NOTICES.txt Verify-VainPlaybookProfiles.ps1 Verify-VainAssets.ps1 blank.ico hosts user.png wallpaper.jpg) do (
    move /y "%ASSET_STAGE_DIR%\%%F" "%ASSET_DIR%\%%F" >nul
    if errorlevel 1 (
        echo [ERROR] Could not promote verified VAIN asset %%F.
        goto :VAIN_FAIL
    )
)
if not exist "%VAIN_PROFILE_DIR%" md "%VAIN_PROFILE_DIR%" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Could not create the final VAIN profile directory.
    goto :VAIN_FAIL
)
for %%F in (01-setup.yml 02-security.yml 03-apps.yml 04-debloat.yml 05-services.yml 06-performance.yml 07-scheduled-tasks.yml 08-tweaks.yml 09-privacy.yml 10-explorer.yml 11-system.yml 12-finalize.yml 13-network.yml) do (
    move /y "%VAIN_PROFILE_STAGE_DIR%\%%F" "%VAIN_PROFILE_DIR%\%%F" >nul
    if errorlevel 1 (
        echo [ERROR] Could not promote verified VAIN profile %%F.
        goto :VAIN_FAIL
    )
)
move /y "%POWERPLAN_STAGE_FILE%" "%POWERPLAN_FILE%" >nul
if errorlevel 1 (
    echo [ERROR] Could not install the verified upstream Vain-Playbook power plan.
    goto :VAIN_FAIL
)
echo [INFO] Installed vain.pow directly from Vain-Playbook revision %PLAYBOOK_COMMIT%.
echo [INFO] Verified all staged assets and official profiles before replacing the cached copies.

:: Install common software from 03-apps.yml; no browser-choice branch is selected.
echo.
echo [2/18] Installing common VAIN applications and runtimes...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%COMMON_APPS_HELPER%"
if errorlevel 1 (
    echo [WARNING] One or more common application installers reported an error.
    set /a VAIN_WARNINGS+=1
)

:: Apply 01-setup.yml, 06-performance.yml and common 03-apps.yml actions.
echo.
echo [3/18] Applying VAIN setup, performance and application configuration...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CONFIG_HELPER%" -AssetDirectory "%ASSET_DIR%" -WallpaperPath "%WALLPAPER_FILE%"
if errorlevel 1 (
    echo [ERROR] VAIN configuration helper returned an error.
    goto :VAIN_FAIL
)

:: Install blank.ico and configure Explorer's blank icon and .pow import association.
echo.
echo [4/18] Installing VAIN Explorer icon and .pow association...
copy /y "%BLANKICON_FILE%" "%SystemRoot%\System32\blank.ico" >nul
if errorlevel 1 (
    echo [ERROR] Could not copy blank.ico into System32.
    goto :VAIN_FAIL
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Icons" /v "29" /t REG_SZ /d "%SystemRoot%\System32\blank.ico" /f >nul
if errorlevel 1 (
    echo [ERROR] Could not configure the Explorer Shell Icons override.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$root=[Microsoft.Win32.Registry]::ClassesRoot; $k=$root.CreateSubKey('.pow'); $k.SetValue('','Power Plan',[Microsoft.Win32.RegistryValueKind]::String); $k.SetValue('FriendlyTypeName','Power Plan',[Microsoft.Win32.RegistryValueKind]::String); $k.Dispose(); $k=$root.CreateSubKey('.pow\DefaultIcon'); $k.SetValue('',$env:SystemRoot+'\System32\powercfg.cpl,-202',[Microsoft.Win32.RegistryValueKind]::ExpandString); $k.Dispose(); $k=$root.CreateSubKey('.pow\shell\Import\command'); $cmd='powercfg.exe /import '+[char]34+[char]37+'1'+[char]34; $k.SetValue('',$cmd,[Microsoft.Win32.RegistryValueKind]::String); $k.Dispose()"
if errorlevel 1 (
    echo [ERROR] Could not configure the .pow file association.
    goto :VAIN_FAIL
)

:: Import the requested RunAsTI context-menu extension.
echo.
echo [5/18] Importing RunAsTI context-menu commands...
reg.exe import "%RUNASTI_FILE%"
if errorlevel 1 (
    echo [WARNING] RunAsTi.reg did not import successfully.
    set /a VAIN_WARNINGS+=1
)

:: Apply VAIN OEM identity settings from VAIN_OEM_Apply.reg.
echo.
echo [6/18] Applying VAIN OEM identity settings...
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation" /v "Model" /t REG_SZ /d "VAIN" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set OEMInformation Model.
    goto :VAIN_FAIL
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation" /v "Manufacturer" /t REG_SZ /d "Flashhez" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set OEMInformation Manufacturer.
    goto :VAIN_FAIL
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation" /v "SupportURL" /t REG_SZ /d "https://vain.zone" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set OEMInformation SupportURL.
    goto :VAIN_FAIL
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v "EditionSubVersion" /t REG_SZ /d "VAIN" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set EditionSubVersion.
    goto :VAIN_FAIL
)
reg.exe add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v "RegisteredOrganization" /t REG_SZ /d "VAIN" /f >nul
if errorlevel 1 (
    echo [ERROR] Failed to set RegisteredOrganization.
    goto :VAIN_FAIL
)

:: Configure File Associations using the bundled playbook helper.
echo.
echo [7/18] Setting VAIN file associations...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%FTA_FILE%"
if errorlevel 1 (
    echo [ERROR] SetFileTypeAssociation.ps1 returned an error.
    goto :VAIN_FAIL
)

:: Apply the existing windows-tools Notepad++ installation/configuration method.
echo.
echo [8/18] Installing and configuring Notepad++ using windows-tools method...
call "%NPP_INSTALLER%"
if errorlevel 1 (
    echo [WARNING] Notepad++ installer/configuration returned an error.
    set /a VAIN_WARNINGS+=1
)

:: Rebuild Perf Counters (both passes are part of the pinned upstream sequence).
echo.
echo [9/18] Rebuilding performance counters...
for /l %%I in (1,1,2) do (
    lodctr.exe /r
    if errorlevel 1 (
        echo [WARNING] Performance counter rebuild pass %%I failed.
        set /a VAIN_WARNINGS+=1
    )
)
winmgmt.exe /resyncperf
if errorlevel 1 (
    echo [WARNING] WMI performance counter resynchronization failed.
    set /a VAIN_WARNINGS+=1
)

:: Print Screen ownership is configured and snapshotted by the VAIN gaming profile in stage 12.
echo.
echo [10/18] Preparing Print Screen capture ownership for Vain Tools (applied with rollback in stage 12)...

:: Install Vain Tools from an immutable upstream revision.
echo.
echo [11/18] Downloading and installing Vain Tools...
curl.exe -fL --retry 3 --silent --show-error "%UPDATER_URL%" -o "%UPDATER_FILE%"
if errorlevel 1 (
    echo [ERROR] Could not download the pinned VainUpdater.exe.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ASSET_VERIFY_HELPER%" -FilePath "%UPDATER_FILE%" -ExpectedGitBlobSha1 "%UPDATER_GIT_BLOB_SHA1%"
if errorlevel 1 (
    echo [ERROR] VainUpdater.exe failed Git blob integrity verification.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $p=Start-Process -FilePath $env:UPDATER_FILE -ArgumentList '/silent' -Wait -PassThru; if($p.ExitCode -ne 0){throw ('VainUpdater.exe returned exit code '+$p.ExitCode)}; foreach($name in @('Vain Tools.exe','Vain Toolbox.exe','Vain Governor.exe','Vain Start.exe')){$path=Join-Path $env:VAIN_DIR $name; if(-not(Test-Path -LiteralPath $path -PathType Leaf)){throw ('Vain Tools installation did not produce '+$path)}}"
if errorlevel 1 (
    echo [ERROR] Vain Tools updater failed or did not install all required applications.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ASSET_VERIFY_HELPER%" -VainToolsDirectory "%VAIN_DIR%"
if errorlevel 1 (
    echo [ERROR] Installed Vain Tools files do not match the pinned Vain Tools 2.0.8 release.
    goto :VAIN_FAIL
)

:: Apply the state-backed VAIN gaming profile, Thread Director rules and scheduled tools.
echo.
echo [12/18] Applying VAIN Governor, Thread Director and calibrated timer profile...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%GAMING_PROFILE_HELPER%"
if errorlevel 1 (
    echo [ERROR] VAIN gaming profile could not be applied or verified.
    echo [INFO] Roll back with Apply-VainGamingProfile.ps1 -Restore from an elevated PowerShell session.
    goto :VAIN_FAIL
)

:: Download VainViewer v1.0.2 and verify the publisher-provided release SHA-256.
echo.
echo [13/18] Installing VainViewer into C:\Program Files\vain...
curl.exe -fL --retry 3 --silent --show-error "%VAIN_VIEWER_URL%" -o "%VAIN_VIEWER_TEMP%"
if errorlevel 1 (
    echo [ERROR] Could not download VainViewer v1.0.2.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$f=$env:VAIN_VIEWER_TEMP; $expected=$env:VAIN_VIEWER_SHA256; $actual=(Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash; if($actual -ne $expected){throw ('VainViewer SHA-256 mismatch. Expected '+$expected+' got '+$actual)}; New-Item -Path $env:VAIN_DIR -ItemType Directory -Force | Out-Null; Copy-Item -LiteralPath $f -Destination $env:VAIN_VIEWER_PATH -Force; Write-Host ('VainViewer verified and installed: '+$env:VAIN_VIEWER_PATH)"
if errorlevel 1 (
    echo [ERROR] VainViewer could not be verified or installed.
    goto :VAIN_FAIL
)

:: Create Start Menu and Desktop links for Vain Tools, Vain Toolbox and Vain Viewer.
echo.
echo [14/18] Creating Vain shortcuts, including Vain Viewer...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $v=$env:VAIN_DIR; $p=Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs'; $d=[Environment]::GetFolderPath('Desktop'); $w=New-Object -ComObject WScript.Shell; $apps=@(@{Name='Vain Toolbox';File='Vain Toolbox.exe'},@{Name='Vain Tools';File='Vain Tools.exe'},@{Name='Vain Viewer';File='VainViewer.exe'}); foreach($app in $apps){$exe=Join-Path $v $app.File; if(!(Test-Path -LiteralPath $exe)){throw ('Application executable not found: '+$exe)}; foreach($folder in @($p,$d)){New-Item -Path $folder -ItemType Directory -Force | Out-Null; $link=$w.CreateShortcut((Join-Path $folder ($app.Name+'.lnk'))); $link.TargetPath=$exe; $link.WorkingDirectory=$v; $link.Description=$app.Name; $link.Save(); if(!(Test-Path -LiteralPath (Join-Path $folder ($app.Name+'.lnk')))){throw ('Shortcut creation failed: '+$app.Name)}}}; Write-Host 'Created Vain Tools, Vain Toolbox and Vain Viewer shortcuts on the Desktop and Start Menu.'"
if errorlevel 1 (
    echo [ERROR] Could not create all Vain Desktop and Start Menu shortcuts.
    goto :VAIN_FAIL
)

:: Register Vain Tools in Task Scheduler for the current interactive user.
:: RunLevel Highest sets "Run with highest privileges".
echo.
echo [15/18] Registering Vain Tools in Task Scheduler with highest privileges...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $exe=Join-Path $env:ProgramFiles 'vain\Vain Tools.exe'; if(-not (Test-Path -LiteralPath $exe)){throw ('Vain Tools executable not found: '+$exe)}; $identity=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name; $dir=Split-Path -Path $exe -Parent; $action=New-ScheduledTaskAction -Execute $exe -WorkingDirectory $dir; $trigger=New-ScheduledTaskTrigger -AtLogOn -User $identity; $principal=New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Highest; $settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew; Register-ScheduledTask -TaskName 'Vain Tools' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Launch Vain Tools at user logon with highest available privileges.' -Force | Out-Null; $task=Get-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; if($task.Principal.RunLevel -ne 'Highest'){throw 'Task verification failed: RunLevel is not Highest.'}; if($task.Principal.LogonType -notin @('Interactive','InteractiveToken')){throw ('Task verification failed: unexpected logon type '+$task.Principal.LogonType)}; Write-Host ('Registered Vain Tools logon task for '+$identity+' (Highest privileges).')"
if errorlevel 1 (
    echo [ERROR] Could not register or verify the Vain Tools scheduled task.
    goto :VAIN_FAIL
)

:: Irreversible cleanup is opt-in and requires a second interactive confirmation.
echo.
echo [16/18] Optional destructive VAIN cleanup...
echo [INFO] Critical event logs and shadow copies are preserved by default.
if "%VAIN_AGGRESSIVE_CLEANUP%"=="1" (
    echo [WARNING] This removes PerfLogs, inetpub, Windows Temp files, every shadow copy and all event logs.
    choice.exe /C YN /D N /T 30 /M "Confirm irreversible cleanup? [Y/N]"
    if errorlevel 2 (
        echo [INFO] Destructive cleanup skipped.
    ) else (
        if exist "%SystemDrive%\PerfLogs" (
            rmdir /s /q "%SystemDrive%\PerfLogs"
            if errorlevel 1 (
                echo [WARNING] Could not remove %SystemDrive%\PerfLogs.
                set /a VAIN_WARNINGS+=1
            )
        )
        if exist "%SystemDrive%\inetpub" (
            rmdir /s /q "%SystemDrive%\inetpub"
            if errorlevel 1 (
                echo [WARNING] Could not remove %SystemDrive%\inetpub.
                set /a VAIN_WARNINGS+=1
            )
        )
        del /f /s /q "%WINDIR%\Temp\*" >nul 2>&1
        if errorlevel 1 (
            echo [WARNING] Some Windows Temp files could not be removed.
            set /a VAIN_WARNINGS+=1
        )
        vssadmin.exe delete shadows /all /quiet >nul 2>&1
        if errorlevel 1 (
            echo [WARNING] Shadow-copy cleanup failed or no removable shadow copies were present.
            set /a VAIN_WARNINGS+=1
        )
        for /f "delims=" %%i in ('wevtutil.exe el 2^>nul') do (
            wevtutil.exe cl "%%i" >nul 2>&1
            if errorlevel 1 set /a VAIN_WARNINGS+=1
        )
    )
) else (
    echo [INFO] Pass /aggressive-cleanup to request the destructive cleanup option.
)

:: Restart Windows Explorer and verify the interactive Vain Tools process is live.
echo.
echo [17/18] Restarting Windows Explorer and launching Vain Tools...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $explorers=Get-Process -Name explorer -ErrorAction SilentlyContinue; if($explorers){$explorers | Stop-Process -Force; $explorers | Wait-Process -Timeout 10 -ErrorAction SilentlyContinue}; Start-Sleep -Seconds 2; Start-Process -FilePath (Join-Path $env:WINDIR 'explorer.exe'); Start-Sleep -Seconds 4; Start-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; $process=$null; for($i=0;$i -lt 15;$i++){$process=Get-Process -Name 'Vain Tools' -ErrorAction SilentlyContinue | Select-Object -First 1; if($process){break}; Start-Sleep -Seconds 1}; if(-not $process){throw 'The Vain Tools process did not remain running after the scheduled task launch.'}; $task=Get-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; if($task.State -notin @('Running','Ready')){throw ('Unexpected Vain Tools task state: '+$task.State)}; Write-Host ('Vain Tools process verified (PID '+$process.Id+').')"
if errorlevel 1 (
    echo [ERROR] Explorer restart or Vain Tools process launch failed.
    echo [INFO] Check Task Scheduler Library - Vain Tools.
    goto :VAIN_FAIL
)

:: Disable wireless, WAN Miniport, WWAN and Bluetooth connectivity only after all
:: installation downloads and the Vain Tools launch are complete.
echo.
echo [18/18] Disabling optional peripherals/RDP/VM integration; configuring Ethernet, DNS, sleep and hibernation...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CONNECTIVITY_HELPER%"
if errorlevel 1 (
    echo [WARNING] Some peripheral/network/power targets could not be configured.
    echo [INFO] See "%ProgramData%\Vain\ConnectivityLockdown\connectivity.log".
    set /a VAIN_WARNINGS+=1
) else (
    echo [INFO] Optional peripheral/RDP/VM integration lockdown and Ethernet policy completed.
)
echo [INFO] Wired networking remains enabled. Restore with:
echo powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%CONNECTIVITY_HELPER%" -Restore

echo.
if "%VAIN_WARNINGS%"=="0" (
    echo [DONE] VAIN finalization and connectivity lockdown completed without reported warnings.
    set "VAIN_EXIT_CODE=0"
) else (
    echo [DONE] VAIN finalization completed with %VAIN_WARNINGS% warning(s). Review the output and logs before relying on all components.
    set "VAIN_EXIT_CODE=2"
)
goto :VAIN_CLEANUP

:VAIN_FAIL
set "VAIN_EXIT_CODE=1"
echo [ERROR] VAIN finalization stopped. Completed changes may remain; review the output and use component-specific rollback where available.

:VAIN_CLEANUP
if defined ASSET_STAGE_DIR if exist "%ASSET_STAGE_DIR%" rmdir /s /q "%ASSET_STAGE_DIR%" >nul 2>&1
if defined ASSET_VERIFY_HELPER_TEMP if exist "%ASSET_VERIFY_HELPER_TEMP%" del /f /q "%ASSET_VERIFY_HELPER_TEMP%" >nul 2>&1
if defined UPDATER_FILE if exist "%UPDATER_FILE%" del /f /q "%UPDATER_FILE%" >nul 2>&1
if defined VAIN_VIEWER_TEMP if exist "%VAIN_VIEWER_TEMP%" del /f /q "%VAIN_VIEWER_TEMP%" >nul 2>&1
if defined CONFIG_HELPER_TEMP if exist "%CONFIG_HELPER_TEMP%" del /f /q "%CONFIG_HELPER_TEMP%" >nul 2>&1
if defined GAMING_HELPER_TEMP if exist "%GAMING_HELPER_TEMP%" del /f /q "%GAMING_HELPER_TEMP%" >nul 2>&1
if defined TIMER_HELPER_TEMP if exist "%TIMER_HELPER_TEMP%" del /f /q "%TIMER_HELPER_TEMP%" >nul 2>&1
if defined MEMDRAIN_HELPER_TEMP if exist "%MEMDRAIN_HELPER_TEMP%" del /f /q "%MEMDRAIN_HELPER_TEMP%" >nul 2>&1
if defined KERNEL_SYMBOLS_TEMP if exist "%KERNEL_SYMBOLS_TEMP%" del /f /q "%KERNEL_SYMBOLS_TEMP%" >nul 2>&1
if defined CONNECTIVITY_HELPER_TEMP if exist "%CONNECTIVITY_HELPER_TEMP%" del /f /q "%CONNECTIVITY_HELPER_TEMP%" >nul 2>&1
endlocal & exit /b %VAIN_EXIT_CODE%
