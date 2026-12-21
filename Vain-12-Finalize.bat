@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title Flash VAIN - Unified Native Setup

:: One AME-style guided entry point implemented entirely in native Batch/PowerShell.
:: Apply runs the 19-stage VAIN finalizer; Restore runs individually verified snapshot-backed helpers.
:: Flash-Vain-MaxPerformance.bat remains a compatibility forwarder.

:: Accept explicit actions so the selected operation survives UAC relaunch.
set "VAIN_ACTION="
if /i "%~1"=="--apply" (
    if not "%~2"=="" goto :VAIN_INVALID_ARGUMENT
    set "VAIN_ACTION=APPLY"
)
if /i "%~1"=="--restore" (
    if not "%~2"=="" goto :VAIN_INVALID_ARGUMENT
    set "VAIN_ACTION=RESTORE"
)
if defined VAIN_ACTION goto :VAIN_ACTION_SELECTED
if not "%~1"=="" goto :VAIN_INVALID_ARGUMENT

:VAIN_MENU
cls
echo.
echo ============================================================
echo  FLASH VAIN - UNIFIED NATIVE SETUP
echo ============================================================
echo.
echo  1. Apply the supported VAIN setup
echo  2. Restore saved gaming, connectivity and Windows component changes
echo  3. Exit
echo.
echo  One integrated launcher; native Batch and PowerShell only.
echo.
choice /c 123 /n /m "Select an action: "
if errorlevel 3 goto :VAIN_EXIT
if errorlevel 2 goto :VAIN_SELECT_RESTORE
if errorlevel 1 goto :VAIN_SELECT_APPLY
goto :VAIN_MENU

:VAIN_SELECT_RESTORE
set "VAIN_ACTION=RESTORE"
goto :VAIN_ACTION_SELECTED

:VAIN_SELECT_APPLY
set "VAIN_ACTION=APPLY"

:VAIN_ACTION_SELECTED
fltmc.exe >nul 2>&1
if errorlevel 1 goto :VAIN_REQUEST_ELEVATION
goto :VAIN_ADMIN

:VAIN_REQUEST_ELEVATION
echo [INFO] Requesting Administrator privileges through UAC...
set "VAI_FINALIZE_SCRIPT=%~f0"
set "VAI_FINALIZE_DIR=%~dp0"
set "VAI_FINALIZE_ACTION=%VAIN_ACTION%"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "try { $a='/d /c ""{0}" --{1}"' -f $env:VAI_FINALIZE_SCRIPT,$env:VAI_FINALIZE_ACTION; $p=Start-Process -FilePath $env:ComSpec -ArgumentList $a -Verb RunAs -WorkingDirectory $env:VAI_FINALIZE_DIR -Wait -PassThru; exit $p.ExitCode } catch { Write-Host ('[ERROR] Elevation was cancelled or failed: ' + $_.Exception.Message); exit 255 }"
set "VAIN_ELEVATED_EXIT=%ERRORLEVEL%"
if "%VAIN_ELEVATED_EXIT%"=="255" goto :VAIN_ELEVATION_CANCELLED
exit /b %VAIN_ELEVATED_EXIT%

:VAIN_ELEVATION_CANCELLED
echo [ERROR] Administrator elevation was cancelled or failed.
pause
exit /b 1

:VAIN_ADMIN

set "PLAYBOOK_COMMIT=df70492bafc522c6adbfa1f077ec2e26d43cb038"
set "ASSET_COMMIT=b78ccca7b5741a7af8213aadb18b568f99d81f67"
set "ASSET_BASE_URL=https://raw.githubusercontent.com/flashhez777/windows-tools/%ASSET_COMMIT%/Executables"
set "VAIN_ROOT=%ProgramData%\Vain"
set "VAIN_STAGING_ROOT=%VAIN_ROOT%\Staging"
set "ASSET_DIR=%VAIN_ROOT%\Assets"
set "GAMING_PROFILE_HELPER=%ASSET_DIR%\Apply-VainGamingProfile.ps1"
set "CONNECTIVITY_HELPER=%ASSET_DIR%\Disable-VainConnectivity.ps1"
set "SEARCH_HELPER=%ASSET_DIR%\Disable-VainWindowsSearch.ps1"
set "GAMING_PROFILE_HELPER_GIT_SHA1=dc39a996a1a7bfeef0250218fc02077bbb4555c2"
set "CONNECTIVITY_HELPER_GIT_SHA1=24fb3a1c36cb30ce373342b05785a8aa91ab08b4"
set "SEARCH_HELPER_GIT_SHA1=7414a3e75da456b48c53fb1d7ca5ff885d9d3dfb"
if /i "%VAIN_ACTION%"=="RESTORE" goto :VAIN_RESTORE
for /f %%G in ('powershell.exe -NoLogo -NoProfile -Command "[Guid]::NewGuid().ToString()"') do set "VAIN_STAGE_ID=%%G"
if not defined VAIN_STAGE_ID (
    echo [ERROR] Could not generate a unique VAIN staging identifier.
    goto :VAIN_FAIL
)
set "ASSET_STAGE_DIR=%VAIN_STAGING_ROOT%\Vain-12-Finalize-%VAIN_STAGE_ID%"
set "ASSET_VERIFY_HELPER=%ASSET_DIR%\Verify-VainAssets.ps1"
set "ASSET_VERIFY_HELPER_TEMP=%ASSET_STAGE_DIR%\Verify-VainAssets.download.ps1"
set "ASSET_VERIFY_HELPER_GIT_SHA1=c0237e6f0ef2fef147ddb4575a0224ce7b517c5a"
set "FTA_FILE=%ASSET_DIR%\SetFileTypeAssociation.ps1"
set "POWERPLAN_FILE=%ASSET_DIR%\vain.pow"
set "POWERPLAN_STAGE_FILE=%ASSET_STAGE_DIR%\vain.pow"
set "POWERPLAN_GIT_SHA1=5956fa3ec20035ce3e1506f4ba93c86b8942ed7c"
set "POWERPLAN_SOURCE_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Executables/vain.pow"
set "BLANKICON_FILE=%ASSET_DIR%\blank.ico"
set "RUNASTI_FILE=%ASSET_DIR%\RunAsTi.reg"
set "WALLPAPER_FILE=%ASSET_DIR%\wallpaper.jpg"
set "CONFIG_HELPER=%ASSET_DIR%\Apply-VainConfiguration.ps1"
set "COMMON_APPS_HELPER=%ASSET_DIR%\Install-VainCommonApps.ps1"
set "NPP_INSTALLER=%ASSET_DIR%\NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat"
set "CLEANUP_HELPER=%ASSET_DIR%\Remove-VainSetupArtifacts.ps1"
set "CLEANUP_HELPER_GIT_SHA1=55a0e166fb4e2d46dd53214fe5c12743afb392db"
set "VAIN_PROFILE_DIR=%ASSET_DIR%\Configuration\vain"
set "VAIN_PROFILE_STAGE_DIR=%ASSET_STAGE_DIR%\Configuration\vain"
set "VAIN_PROFILE_BASE_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Configuration/vain"
set "VAIN_TOOLS_COMMIT=9f63f864e092b46ad802d89e65f1481af483a069"
set "VAIN_TOOLS_STAGE_DIR=%ASSET_STAGE_DIR%\VainTools"
set "UPDATER_URL=https://raw.githubusercontent.com/flashhez/VainTools/%VAIN_TOOLS_COMMIT%/VainUpdater.exe"
set "UPDATER_GIT_BLOB_SHA1=64d32fd0e0cd1c6d1393e36a06b6422c03235097"
set "UPDATER_FILE=%ASSET_STAGE_DIR%\VainUpdater.exe"
set "VAIN_DIR=%ProgramFiles%\vain"
set "VAIN_VIEWER_PATH=%VAIN_DIR%\VainViewer.exe"
set "VAIN_VIEWER_URL=https://github.com/flashhez/VainViewer/releases/download/v1.0.2/VainViewer.exe"
set "VAIN_VIEWER_TEMP=%ASSET_STAGE_DIR%\VainViewer-v1.0.2.exe"
set "VAIN_VIEWER_SHA256=276b51064757a26940ac6ecde7abac4c6da1aa948bbd480e881cc3551b1811a8"
set "WALLPAPER_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Executables/wallpaper.jpg"
set "VAIN_WARNINGS=0"
echo.
echo ============================================================
echo  VAIN PLAYBOOK - 12 FINALIZE
echo ============================================================

:: Stage fresh immutable assets and profiles away from the live cache.
echo.
echo [1/19] Downloading and verifying VAIN assets and all 13 source profiles...
:: Create isolated ProgramData directories before downloading or executing any helper.
:: Runtime assets are read/execute for Users but writable only by Administrators/SYSTEM.
:: Temporary downloads and staging are accessible only to Administrators/SYSTEM.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $admin=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'); $system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18'); $users=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-545'); function Set-VainDirectoryAcl([string]$path,[bool]$allowUsersRead){ if(Test-Path -LiteralPath $path){$item=Get-Item -LiteralPath $path -Force -ErrorAction Stop; if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0){throw ('Refusing reparse-point directory: '+$path)}; if(-not $item.PSIsContainer){throw ('Expected a directory: '+$path)} } else {New-Item -Path $path -ItemType Directory -Force -ErrorAction Stop | Out-Null}; $acl=Get-Acl -LiteralPath $path -ErrorAction Stop; $acl.SetAccessRuleProtection($true,$false); foreach($entry in @($acl.Access)){[void]$acl.RemoveAccessRuleSpecific($entry)}; $acl.SetOwner($admin); $inherit=[Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit; foreach($sid in @($admin,$system)){ $rule=[Security.AccessControl.FileSystemAccessRule]::new($sid,[Security.AccessControl.FileSystemRights]::FullControl,$inherit,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow); [void]$acl.AddAccessRule($rule) }; if($allowUsersRead){$rule=[Security.AccessControl.FileSystemAccessRule]::new($users,[Security.AccessControl.FileSystemRights]::ReadAndExecute,$inherit,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow);[void]$acl.AddAccessRule($rule)}; Set-Acl -LiteralPath $path -AclObject $acl -ErrorAction Stop; $check=Get-Acl -LiteralPath $path -ErrorAction Stop; if($check.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $admin.Value){throw ('Unexpected directory owner: '+$path)}; foreach($entry in @($check.Access)){ $sid=$entry.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value; $allowed=@($admin.Value,$system.Value); if($allowUsersRead){$allowed+= $users.Value}; if($sid -notin $allowed -or $entry.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow){throw ('Unexpected ACL entry on '+$path+': '+$entry.IdentityReference)} } }; Set-VainDirectoryAcl $env:VAIN_ROOT $true; Set-VainDirectoryAcl $env:ASSET_DIR $true; Set-VainDirectoryAcl $env:VAIN_STAGING_ROOT $false; if(Test-Path -LiteralPath $env:ASSET_STAGE_DIR){throw 'Unique VAIN staging directory already exists; refusing to reuse it.'}; Set-VainDirectoryAcl $env:ASSET_STAGE_DIR $false; $profileRoot=$env:ASSET_DIR; foreach($segment in @('Configuration','vain')){$profileRoot=Join-Path $profileRoot $segment; if(Test-Path -LiteralPath $profileRoot){$child=Get-Item -LiteralPath $profileRoot -Force -ErrorAction Stop; if(($child.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or -not $child.PSIsContainer){throw ('Unsafe VAIN profile destination: '+$profileRoot)}}else{New-Item -Path $profileRoot -ItemType Directory -Force -ErrorAction Stop | Out-Null}}; foreach($item in @(Get-ChildItem -LiteralPath $env:ASSET_DIR -Force -Recurse -ErrorAction Stop)){if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0){throw ('Reparse point inside VAIN assets: '+$item.FullName)}}; Write-Host 'Protected VAIN runtime, unique staging and profile paths; rejected reparse-point destinations.'"
if errorlevel 1 (
    echo [ERROR] Could not create or secure the VAIN assets and staging directories.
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

for %%F in (Apply-VainConfiguration.ps1 Apply-VainGamingProfile.ps1 Apply-VainUserPicture.ps1 Disable-VainConnectivity.ps1 Disable-VainWindowsSearch.ps1 Inspect-VainKernelSymbols.js Install-VainCommonApps.ps1 Invoke-VainDynamicTimerResolution.ps1 Invoke-VainMemDrain.ps1 NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat Remove-VainSetupArtifacts.ps1 RunAsTi.reg SetFileTypeAssociation.ps1 THIRD-PARTY-NOTICES.txt Verify-VainPlaybookProfiles.ps1 blank.ico hosts user.png) do (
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
for %%F in (Apply-VainConfiguration.ps1 Apply-VainGamingProfile.ps1 Apply-VainUserPicture.ps1 Disable-VainConnectivity.ps1 Disable-VainWindowsSearch.ps1 Inspect-VainKernelSymbols.js Install-VainCommonApps.ps1 Invoke-VainDynamicTimerResolution.ps1 Invoke-VainMemDrain.ps1 NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat Remove-VainSetupArtifacts.ps1 RunAsTi.reg SetFileTypeAssociation.ps1 THIRD-PARTY-NOTICES.txt Verify-VainPlaybookProfiles.ps1 Verify-VainAssets.ps1 blank.ico hosts user.png wallpaper.jpg) do (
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

:: Re-apply strict ACLs to every installed asset and reject reparse points.
:: Files moved from the staging directory retain the stage ACL until this step.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $admin=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'); $system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18'); $users=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-545'); function Set-VainAssetAcl([string]$path){$item=Get-Item -LiteralPath $path -Force -ErrorAction Stop; if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0){throw ('Refusing reparse-point asset: '+$path)}; $acl=Get-Acl -LiteralPath $path -ErrorAction Stop; $acl.SetAccessRuleProtection($true,$false); foreach($entry in @($acl.Access)){[void]$acl.RemoveAccessRuleSpecific($entry)}; $acl.SetOwner($admin); $inheritance = if ($item.PSIsContainer) {[Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit} else {[Security.AccessControl.InheritanceFlags]::None}; foreach($sid in @($admin,$system)){$rights=[Security.AccessControl.FileSystemRights]::FullControl;$rule=[Security.AccessControl.FileSystemAccessRule]::new($sid,$rights,$inheritance,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow);[void]$acl.AddAccessRule($rule)}; $rights=[Security.AccessControl.FileSystemRights]::ReadAndExecute;$rule=[Security.AccessControl.FileSystemAccessRule]::new($users,$rights,$inheritance,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow);[void]$acl.AddAccessRule($rule); Set-Acl -LiteralPath $path -AclObject $acl -ErrorAction Stop; $check=Get-Acl -LiteralPath $path -ErrorAction Stop; if($check.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $admin.Value){throw ('Unexpected VAIN asset owner: '+$path)}; foreach($entry in @($check.Access)){$sid=$entry.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value; if($sid -notin @($admin.Value,$system.Value,$users.Value) -or $entry.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow -or $entry.InheritanceFlags -ne $inheritance){throw ('Unexpected VAIN asset ACL or inheritance flags: '+$path+' '+$entry.IdentityReference)}}}; Set-VainAssetAcl $env:ASSET_DIR; $items=@(Get-ChildItem -LiteralPath $env:ASSET_DIR -Force -Recurse -ErrorAction Stop); foreach($item in $items){Set-VainAssetAcl $item.FullName}; Write-Host 'Verified VAIN installed asset tree: Administrators/SYSTEM full control, Users read/execute only.'"
if errorlevel 1 (
    echo [ERROR] VAIN installed asset ACL or reparse-point verification failed.
    goto :VAIN_FAIL
)

:: Install common software from 03-apps.yml; no browser-choice branch is selected.
echo.
echo [2/19] Installing common VAIN applications and runtimes...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%COMMON_APPS_HELPER%"
if errorlevel 1 (
    echo [WARNING] One or more common application installers reported an error.
    set /a VAIN_WARNINGS+=1
)

:: Apply 01-setup.yml, 06-performance.yml and common 03-apps.yml actions.
echo.
echo [3/19] Applying VAIN setup, performance and application configuration...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CONFIG_HELPER%" -AssetDirectory "%ASSET_DIR%" -WallpaperPath "%WALLPAPER_FILE%"
if errorlevel 1 (
    echo [ERROR] VAIN configuration helper returned an error.
    goto :VAIN_FAIL
)

:: Install blank.ico and configure Explorer's blank icon and .pow import association.
echo.
echo [4/19] Installing VAIN Explorer icon and .pow association...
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
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $root=[Microsoft.Win32.Registry]::ClassesRoot; foreach($path in @('.pow','.pow\DefaultIcon','.pow\shell\Import\command')){$key=$root.CreateSubKey($path); if(-not $key){throw ('Could not create ClassesRoot registry path '+$path)}; try{switch($path){'.pow'{$key.SetValue('','Power Plan',[Microsoft.Win32.RegistryValueKind]::String);$key.SetValue('FriendlyTypeName','Power Plan',[Microsoft.Win32.RegistryValueKind]::String)};'.pow\DefaultIcon'{$key.SetValue('',$env:SystemRoot+'\System32\powercfg.cpl,-202',[Microsoft.Win32.RegistryValueKind]::ExpandString)};'.pow\shell\Import\command'{$cmd='powercfg.exe /import '+[char]34+[char]37+'1'+[char]34;$key.SetValue('',$cmd,[Microsoft.Win32.RegistryValueKind]::String)}}}finally{$key.Dispose()}}; Write-Host 'The .pow file association was registered.'"
if errorlevel 1 (
    echo [ERROR] Could not configure the .pow file association.
    goto :VAIN_FAIL
)

:: Import the requested RunAsTI context-menu extension.
echo.
echo [5/19] Importing RunAsTI context-menu commands...
reg.exe import "%RUNASTI_FILE%"
if errorlevel 1 (
    echo [WARNING] RunAsTi.reg did not import successfully.
    set /a VAIN_WARNINGS+=1
)

:: Apply VAIN OEM identity settings from VAIN_OEM_Apply.reg.
echo.
echo [6/19] Applying VAIN OEM identity settings...
for %%A in ("HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation|Model|VAIN" "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation|Manufacturer|Flashhez" "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OEMInformation|SupportURL|https://vain.zone" "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion|EditionSubVersion|VAIN" "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion|RegisteredOrganization|VAIN") do (
    for /f "tokens=1,2,3 delims=|" %%K in ("%%~A") do (
        reg.exe add "%%~K" /v "%%~L" /t REG_SZ /d "%%~M" /f >nul
        if errorlevel 1 (
            echo [WARNING] Could not set optional VAIN OEM metadata value %%~L.
            set /a VAIN_WARNINGS+=1
        )
    )
)

:: Configure File Associations using the bundled playbook helper.
echo.
echo [7/19] Setting VAIN file associations...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%FTA_FILE%"
if errorlevel 1 (
    echo [ERROR] SetFileTypeAssociation.ps1 returned an error.
    goto :VAIN_FAIL
)

:: Apply the existing windows-tools Notepad++ installation/configuration method.
echo.
echo [8/19] Installing and configuring Notepad++ using windows-tools method...
call "%NPP_INSTALLER%" /silent
if errorlevel 1 (
    echo [WARNING] Notepad++ installer/configuration returned an error.
    set /a VAIN_WARNINGS+=1
)

:: Rebuild Perf Counters (both passes are part of the pinned upstream sequence).
echo.
echo [9/19] Rebuilding performance counters...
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
echo [10/19] Preparing Print Screen capture ownership for Vain Tools (applied with rollback in stage 12)...

:: Install Vain Tools from an immutable upstream revision.
echo.
echo [11/19] Downloading and installing Vain Tools...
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
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $p=Start-Process -FilePath $env:UPDATER_FILE -ArgumentList '/silent' -WindowStyle Hidden -Wait -PassThru; if($p.ExitCode -ne 0){throw ('VainUpdater.exe returned exit code '+$p.ExitCode)}; foreach($name in @('Vain Tools.exe','Vain Toolbox.exe','Vain Governor.exe','Vain Start.exe')){$path=Join-Path $env:VAIN_DIR $name; if(-not(Test-Path -LiteralPath $path -PathType Leaf)){throw ('Vain Tools installation did not produce '+$path)}}"
if errorlevel 1 (
    echo [ERROR] Vain Tools updater failed or did not install all required applications.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ASSET_VERIFY_HELPER%" -VainToolsDirectory "%VAIN_DIR%" -VainToolsStageDirectory "%VAIN_TOOLS_STAGE_DIR%" -InstallVainToolsComponents
if errorlevel 1 (
    echo [ERROR] One or more of the 35 pinned Vain Tools components could not be downloaded, installed or verified.
    goto :VAIN_FAIL
)

:: Apply the state-backed VAIN gaming profile, Thread Director rules and scheduled tools.
echo.
echo [12/19] Applying VAIN Governor, Thread Director and calibrated timer profile...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%GAMING_PROFILE_HELPER%"
if errorlevel 1 (
    echo [ERROR] VAIN gaming profile could not be applied or verified.
    echo [INFO] Roll back with Apply-VainGamingProfile.ps1 -Restore from an elevated PowerShell session.
    goto :VAIN_FAIL
)

:: Download VainViewer v1.0.2 and verify the publisher-provided release SHA-256.
echo.
echo [13/19] Installing VainViewer into C:\Program Files\vain...
curl.exe -fL --retry 3 --silent --show-error "%VAIN_VIEWER_URL%" -o "%VAIN_VIEWER_TEMP%"
if errorlevel 1 (
    echo [ERROR] Could not download VainViewer v1.0.2.
    goto :VAIN_FAIL
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $f=$env:VAIN_VIEWER_TEMP; if(-not(Test-Path -LiteralPath $f -PathType Leaf)){throw 'VainViewer download is missing.'}; $expected=$env:VAIN_VIEWER_SHA256; $actual=(Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash; if($actual -ne $expected){throw ('VainViewer SHA-256 mismatch. Expected '+$expected+' got '+$actual)}; New-Item -Path $env:VAIN_DIR -ItemType Directory -Force | Out-Null; Copy-Item -LiteralPath $f -Destination $env:VAIN_VIEWER_PATH -Force; if(-not(Test-Path -LiteralPath $env:VAIN_VIEWER_PATH -PathType Leaf)){throw 'VainViewer was not present at the destination after copy.'}; Write-Host ('VainViewer verified and installed: '+$env:VAIN_VIEWER_PATH)"
if errorlevel 1 (
    echo [ERROR] VainViewer could not be verified or installed.
    goto :VAIN_FAIL
)

:: Create Start Menu and Desktop links for Vain Tools, Vain Toolbox and Vain Viewer.
echo.
echo [14/19] Creating Vain shortcuts, including Vain Viewer...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $v=$env:VAIN_DIR; $p=Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs'; $d=[Environment]::GetFolderPath('Desktop'); $w=New-Object -ComObject WScript.Shell; $apps=@(@{Name='Vain Toolbox';File='Vain Toolbox.exe'},@{Name='Vain Tools';File='Vain Tools.exe'},@{Name='Vain Viewer';File='VainViewer.exe'}); foreach($app in $apps){$exe=Join-Path $v $app.File; if(!(Test-Path -LiteralPath $exe)){throw ('Application executable not found: '+$exe)}; foreach($folder in @($p,$d)){New-Item -Path $folder -ItemType Directory -Force | Out-Null; $link=$w.CreateShortcut((Join-Path $folder ($app.Name+'.lnk'))); $link.TargetPath=$exe; $link.WorkingDirectory=$v; $link.Description=$app.Name; $link.Save(); if(!(Test-Path -LiteralPath (Join-Path $folder ($app.Name+'.lnk')))){throw ('Shortcut creation failed: '+$app.Name)}}}; Write-Host 'Created Vain Tools, Vain Toolbox and Vain Viewer shortcuts on the Desktop and Start Menu.'"
if errorlevel 1 (
    echo [ERROR] Could not create all Vain Desktop and Start Menu shortcuts.
    goto :VAIN_FAIL
)

:: Register Vain Tools in Task Scheduler for the current interactive user.
:: RunLevel Highest sets "Run with highest privileges".
echo.
echo [15/19] Registering Vain Tools in Task Scheduler with highest privileges...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $exe=Join-Path $env:VAIN_DIR 'Vain Tools.exe'; if(-not (Test-Path -LiteralPath $exe)){throw ('Vain Tools executable not found: '+$exe)}; $identity=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name; $dir=Split-Path -Path $exe -Parent; $action=New-ScheduledTaskAction -Execute $exe -WorkingDirectory $dir; $trigger=New-ScheduledTaskTrigger -AtLogOn -User $identity; $principal=New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Highest; $settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew; Register-ScheduledTask -TaskName 'Vain Tools' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Launch Vain Tools at user logon with highest available privileges.' -Force | Out-Null; $task=Get-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; if($task.Principal.RunLevel -ne 'Highest'){throw 'Task verification failed: RunLevel is not Highest.'}; if($task.Principal.LogonType -notin @('Interactive','InteractiveToken')){throw ('Task verification failed: unexpected logon type '+$task.Principal.LogonType)}; Write-Host ('Registered Vain Tools logon task for '+$identity+' (Highest privileges).')"
if errorlevel 1 (
    echo [ERROR] Could not register or verify the Vain Tools scheduled task.
    goto :VAIN_FAIL
)

:: Cleanup is scoped to artifacts created by the VAIN conversion. The shared exit path
:: removes them after stage 19 so it also catches logs created by the timer/connectivity tools.
echo.
echo [16/19] Preparing VAIN-owned log, backup, temporary and cache cleanup...
echo [INFO] VAIN-generated logs, rollback exports, profile cache and installer temporary files are removed at final exit.
echo [INFO] Windows Event Logs and Volume Shadow Copies are preserved.

:: Restart Windows Explorer and verify the interactive Vain Tools process is live.
echo.
echo [17/19] Restarting Windows Explorer and launching Vain Tools...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $explorers=Get-Process -Name explorer -ErrorAction SilentlyContinue; if($explorers){$explorers | Stop-Process -Force; $explorers | Wait-Process -Timeout 10 -ErrorAction SilentlyContinue}; Start-Sleep -Seconds 2; Start-Process -FilePath (Join-Path $env:WINDIR 'explorer.exe'); Start-Sleep -Seconds 4; Start-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; $process=$null; for($i=0;$i -lt 15;$i++){$process=Get-Process -Name 'Vain Tools' -ErrorAction SilentlyContinue | Select-Object -First 1; if($process){break}; Start-Sleep -Seconds 1}; if(-not $process){throw 'The Vain Tools process did not remain running after the scheduled task launch.'}; $task=Get-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; if($task.State -notin @('Running','Ready')){throw ('Unexpected Vain Tools task state: '+$task.State)}; Write-Host ('Vain Tools process verified (PID '+$process.Id+').')"
if errorlevel 1 (
    echo [ERROR] Explorer restart or Vain Tools process launch failed.
    echo [INFO] Check Task Scheduler Library - Vain Tools.
    goto :VAIN_FAIL
)

:: Remove the standalone Search engine/index, Media Player and Notepad components.
:: The helper archives index and per-app data for the Restore menu before removal.
echo.
echo [18/19] Removing Windows Search, Windows Media Player Legacy/UWP and Notepad classic/UWP components...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SEARCH_HELPER%"
set "VAIN_COMPONENT_EXIT=%ERRORLEVEL%"
if "%VAIN_COMPONENT_EXIT%"=="1" (
    echo [WARNING] One or more Windows Search/media-player/Notepad components could not be removed.
    echo [INFO] The component helper retained its original state and rollback archive where possible.
    set /a VAIN_WARNINGS+=1
)
if "%VAIN_COMPONENT_EXIT%"=="2" (
    echo [WARNING] Windows component removal is pending a restart; the Restore snapshot was retained.
    set /a VAIN_WARNINGS+=1
)

:: Disable wireless, WAN Miniport, WWAN and Bluetooth only after all downloads and
:: application setup are complete. This remains the last Apply stage.
echo.
echo [19/19] Disabling optional peripherals/RDP/VM integration; configuring Ethernet, DNS, sleep and hibernation...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CONNECTIVITY_HELPER%"
if errorlevel 1 (
    echo [WARNING] Some peripheral/network/power targets could not be configured.
    echo [INFO] Connectivity rollback state is retained because this stage was incomplete.
    set /a VAIN_WARNINGS+=1
) else (
    echo [INFO] Optional peripheral/RDP/VM integration lockdown and Ethernet policy completed.
)

echo.
if "%VAIN_WARNINGS%"=="0" (
    set "VAIN_EXIT_CODE=0"
) else (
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
if defined CLEANUP_HELPER if exist "%CLEANUP_HELPER%" (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ASSET_VERIFY_HELPER%" -FilePath "%CLEANUP_HELPER%" -ExpectedGitBlobSha1 "%CLEANUP_HELPER_GIT_SHA1%"
    if errorlevel 1 (
        echo [WARNING] Cleanup helper failed its integrity check; generated VAIN artifacts were not purged.
        if "%VAIN_EXIT_CODE%"=="0" set "VAIN_EXIT_CODE=2"
    ) else (
        :: Keep the gaming/connectivity snapshots because the unified Restore menu consumes them.
        powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%CLEANUP_HELPER%" -AssetDirectory "%ASSET_DIR%"
        if errorlevel 1 (
            echo [WARNING] Some VAIN-generated artifacts could not be removed.
            if "%VAIN_EXIT_CODE%"=="0" set "VAIN_EXIT_CODE=2"
        )
    )
) else (
    echo [WARNING] VAIN cleanup helper is missing; only temporary installer files were removed.
    if "%VAIN_EXIT_CODE%"=="0" set "VAIN_EXIT_CODE=2"
)
if "%VAIN_EXIT_CODE%"=="0" (
    echo [DONE] VAIN finalization completed. Generated logs, temporary files and caches were cleaned; rollback snapshots were preserved for Restore.
    echo [INFO] Runtime helper assets and the active VAIN power-plan GUID marker were preserved.
) else if "%VAIN_EXIT_CODE%"=="2" (
    echo [DONE] VAIN finalization completed with warnings. Temporary files and generated logs/cache were cleaned; rollback snapshots were retained.
) else (
    echo [ERROR] VAIN finalization stopped. Temporary files and generated logs/cache were cleaned; rollback snapshots were retained.
)
pause
endlocal & exit /b %VAIN_EXIT_CODE%

:VAIN_RESTORE
echo.
echo ============================================================
echo  RESTORE SAVED VAIN SETTINGS
echo ============================================================
echo.
echo [INFO] Windows Search and index state, media-player and Notepad restore use saved component snapshots.
echo [INFO] Restoring gaming, connectivity and Windows Search/media-player/Notepad snapshots independently.
echo [INFO] Every helper is Git-blob verified, copied into a protected staging directory, and verified again before execution.
set "VAIN_RESTORE_FAILED=0"
set "VAIN_GAMING_RESTORE_HELPER=%GAMING_PROFILE_HELPER%"
set "VAIN_CONNECTIVITY_RESTORE_HELPER=%CONNECTIVITY_HELPER%"
set "VAIN_SEARCH_RESTORE_HELPER=%SEARCH_HELPER%"
if not exist "%VAIN_GAMING_RESTORE_HELPER%" set "VAIN_GAMING_RESTORE_HELPER=%~dp0Executables\Apply-VainGamingProfile.ps1"
if not exist "%VAIN_CONNECTIVITY_RESTORE_HELPER%" set "VAIN_CONNECTIVITY_RESTORE_HELPER=%~dp0Executables\Disable-VainConnectivity.ps1"
if not exist "%VAIN_SEARCH_RESTORE_HELPER%" set "VAIN_SEARCH_RESTORE_HELPER=%~dp0Executables\Disable-VainWindowsSearch.ps1"

call :Copy-VerifiedRestoreHelper "%VAIN_GAMING_RESTORE_HELPER%" "%GAMING_PROFILE_HELPER_GIT_SHA1%"
if errorlevel 1 (
    set "VAIN_GAMING_RESTORE_HELPER=%~dp0Executables\Apply-VainGamingProfile.ps1"
    call :Copy-VerifiedRestoreHelper "%VAIN_GAMING_RESTORE_HELPER%" "%GAMING_PROFILE_HELPER_GIT_SHA1%"
)
if errorlevel 1 (
    echo [ERROR] No trusted Apply-VainGamingProfile.ps1 copy passed its Git-blob check.
    set "VAIN_RESTORE_FAILED=1"
) else (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%VAIN_VERIFIED_RESTORE_HELPER%" -Restore
    if errorlevel 1 (
        echo [WARNING] Gaming-profile restore failed; its snapshot was retained where possible.
        set "VAIN_RESTORE_FAILED=1"
    )
    if exist "%VAIN_VERIFIED_RESTORE_HELPER%" del /f /q "%VAIN_VERIFIED_RESTORE_HELPER%" >nul 2>&1
)

call :Copy-VerifiedRestoreHelper "%VAIN_CONNECTIVITY_RESTORE_HELPER%" "%CONNECTIVITY_HELPER_GIT_SHA1%"
if errorlevel 1 (
    set "VAIN_CONNECTIVITY_RESTORE_HELPER=%~dp0Executables\Disable-VainConnectivity.ps1"
    call :Copy-VerifiedRestoreHelper "%VAIN_CONNECTIVITY_RESTORE_HELPER%" "%CONNECTIVITY_HELPER_GIT_SHA1%"
)
if errorlevel 1 (
    echo [ERROR] No trusted Disable-VainConnectivity.ps1 copy passed its Git-blob check.
    set "VAIN_RESTORE_FAILED=1"
) else (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%VAIN_VERIFIED_RESTORE_HELPER%" -Restore
    if errorlevel 1 (
        echo [WARNING] Connectivity restore failed; its snapshot was retained for another attempt.
        set "VAIN_RESTORE_FAILED=1"
    )
    if exist "%VAIN_VERIFIED_RESTORE_HELPER%" del /f /q "%VAIN_VERIFIED_RESTORE_HELPER%" >nul 2>&1
)

call :Copy-VerifiedRestoreHelper "%VAIN_SEARCH_RESTORE_HELPER%" "%SEARCH_HELPER_GIT_SHA1%"
if errorlevel 1 (
    set "VAIN_SEARCH_RESTORE_HELPER=%~dp0Executables\Disable-VainWindowsSearch.ps1"
    call :Copy-VerifiedRestoreHelper "%VAIN_SEARCH_RESTORE_HELPER%" "%SEARCH_HELPER_GIT_SHA1%"
)
if errorlevel 1 (
    echo [ERROR] No trusted Disable-VainWindowsSearch.ps1 copy passed its Git-blob check.
    set "VAIN_RESTORE_FAILED=1"
) else (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%VAIN_VERIFIED_RESTORE_HELPER%" -Restore
    if errorlevel 1 (
        echo [WARNING] Windows Search/media-player/Notepad restore failed; its snapshots were retained for retry.
        set "VAIN_RESTORE_FAILED=1"
    )
    if exist "%VAIN_VERIFIED_RESTORE_HELPER%" del /f /q "%VAIN_VERIFIED_RESTORE_HELPER%" >nul 2>&1
)

if exist "%VAIN_ROOT%\RestoreStaging" rmdir /s /q "%VAIN_ROOT%\RestoreStaging" >nul 2>&1
if "%VAIN_RESTORE_FAILED%"=="0" (
    echo [DONE] All snapshot-backed restore helpers reported success.
    set "VAIN_EXIT_CODE=0"
) else (
    echo [WARNING] One or more restore operations failed. Keep the saved state files and review the errors above.
    set "VAIN_EXIT_CODE=1"
)
echo [INFO] This restores only saved gaming, connectivity and Windows Search/media-player/Notepad state.
echo [INFO] It does not uninstall other applications or reverse every general Windows, OEM, file-association or power-plan change.
pause
goto :VAIN_EXIT

:Copy-VerifiedRestoreHelper
set "VAIN_VERIFY_SOURCE=%~1"
set "VAIN_VERIFY_SHA1=%~2"
set "VAIN_RESTORE_HELPER_ID="
set "VAIN_RESTORE_STAGE=%VAIN_ROOT%\RestoreStaging"
for /f %%G in ('powershell.exe -NoLogo -NoProfile -Command "[Guid]::NewGuid().ToString()"') do set "VAIN_RESTORE_HELPER_ID=%%G"
if not defined VAIN_RESTORE_HELPER_ID exit /b 1
set "VAIN_VERIFIED_RESTORE_HELPER=%VAIN_RESTORE_STAGE%\restore-%VAIN_RESTORE_HELPER_ID%.ps1"
if not exist "%VAIN_VERIFY_SOURCE%" exit /b 1
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; function Get-VainGitBlobSha1([string]$Path){$b=[IO.File]::ReadAllBytes($Path);$h=[Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $b.Length)+[char]0);$p=New-Object byte[] ($h.Length+$b.Length);[Array]::Copy($h,0,$p,0,$h.Length);[Array]::Copy($b,0,$p,$h.Length,$b.Length);$a=[Security.Cryptography.SHA1]::Create();try{[BitConverter]::ToString($a.ComputeHash($p)).Replace('-','').ToLowerInvariant()}finally{$a.Dispose()}}; $source=$env:VAIN_VERIFY_SOURCE; $expected=$env:VAIN_VERIFY_SHA1; if((Get-VainGitBlobSha1 $source) -ne $expected){throw ('Restore helper Git-blob mismatch: '+$source)}; $root=$env:VAIN_RESTORE_STAGE; if(Test-Path -LiteralPath $root){$i=Get-Item -LiteralPath $root -Force;if(($i.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0){throw 'Restore staging path is a reparse point.'}}else{New-Item -Path $root -ItemType Directory -Force | Out-Null}; $admin=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-544');$system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18');$acl=Get-Acl -LiteralPath $root;$acl.SetAccessRuleProtection($true,$false);foreach($e in @($acl.Access)){[void]$acl.RemoveAccessRuleSpecific($e)};$acl.SetOwner($admin);$inherit=[Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit;foreach($sid in @($admin,$system)){$rule=[Security.AccessControl.FileSystemAccessRule]::new($sid,[Security.AccessControl.FileSystemRights]::FullControl,$inherit,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow);[void]$acl.AddAccessRule($rule)};Set-Acl -LiteralPath $root -AclObject $acl;Copy-Item -LiteralPath $source -Destination $env:VAIN_VERIFIED_RESTORE_HELPER -Force -ErrorAction Stop;if((Get-VainGitBlobSha1 $env:VAIN_VERIFIED_RESTORE_HELPER) -ne $expected){throw 'The protected restore-helper copy failed its Git-blob verification.'};Write-Host ('Verified and staged restore helper: '+$env:VAIN_VERIFIED_RESTORE_HELPER)"
if errorlevel 1 (
    if exist "%VAIN_VERIFIED_RESTORE_HELPER%" del /f /q "%VAIN_VERIFIED_RESTORE_HELPER%" >nul 2>&1
    exit /b 1
)
exit /b 0

:VAIN_INVALID_ARGUMENT
echo [ERROR] Unsupported VAIN argument. Use --apply, --restore, or run without arguments for the menu.
pause
exit /b 64

:VAIN_EXIT
if not defined VAIN_EXIT_CODE set "VAIN_EXIT_CODE=0"
endlocal & exit /b %VAIN_EXIT_CODE%

