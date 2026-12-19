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
set "FTA_URL=https://raw.githubusercontent.com/flashhez/Vain-Playbook/%PLAYBOOK_COMMIT%/Executables/SetFileTypeAssociation.ps1"
set "FTA_FILE=%TEMP%\SetFileTypeAssociation.ps1"
set "UPDATER_URL=https://raw.githubusercontent.com/flashhez/VainTools/main/VainUpdater.exe"
set "UPDATER_FILE=%TEMP%\VainUpdater.exe"

echo.
echo ============================================================
echo  VAIN PLAYBOOK - 12 FINALIZE
echo ============================================================

:: Apply VAIN_OEM_Apply.reg (equivalent registry commands)
echo.
echo [1/9] Applying VAIN OEM identity settings...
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

:: Configure File Associations
echo.
echo [2/9] Setting file associations...
curl.exe -fL --retry 3 --silent --show-error "%FTA_URL%" -o "%FTA_FILE%"
if errorlevel 1 (
    echo [ERROR] Could not download SetFileTypeAssociation.ps1. Aborting.
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%FTA_FILE%"
if errorlevel 1 echo [WARNING] File-association helper returned an error.

:: Rebuild Perf Counters
echo.
echo [3/9] Rebuilding performance counters...
lodctr.exe /r
lodctr.exe /r
winmgmt.exe /resyncperf

:: Disable PrintScreen Snipping shortcut
echo.
echo [4/9] Applying keyboard setting...
reg.exe add "HKCU\Control Panel\Keyboard" /v "PrintScreenKeyForSnippingEnabled" /t REG_DWORD /d 0 /f >nul

:: Install Vain Tools
echo.
echo [5/9] Downloading and installing Vain Tools...
curl.exe -fL --retry 3 --silent --show-error "%UPDATER_URL%" -o "%UPDATER_FILE%"
if errorlevel 1 (
    echo [ERROR] Could not download VainUpdater.exe. Aborting.
    exit /b 1
)
start "" /wait "%UPDATER_FILE%" /silent

:: Configure Vain Governor - disable boosting for listed background/system processes
echo.
echo [6/9] Applying Vain Governor process rules...
for %%P in (
    "ApplicationFrameHost.exe"
    "audiodg.exe"
    "ctfmon.exe"
    "Discord.exe"
    "dllhost.exe"
    "dwm.exe"
    "EABackgroundService.exe"
    "EACefSubProcess.exe"
    "EADesktop.exe"
    "EALocalHostSvc.exe"
    "explorer.exe"
    "fontdrvhost.exe"
    "GameInputRedistService.exe"
    "GameInputSvc.exe"
    "gamingservices.exe"
    "gamingservicesnet.exe"
    "lsass.exe"
    "msedgewebview2.exe"
    "MSIAfterburner.exe"
    "NVDisplay.Container.exe"
    "NVIDIA Overlay.exe"
    "PerfWatson2.exe"
    "rundll32.exe"
    "RuntimeBroker.exe"
    "SearchHost.exe"
    "sihost.exe"
    "ShellExperienceHost.exe"
    "ShellHost.exe"
    "StartMenu.exe"
    "steam.exe"
    "steamservice.exe"
    "steamwebhelper.exe"
    "svchost.exe"
    "taskhostw.exe"
    "Vain Tools.exe"
    "Vain Governor.exe"
    "winlogon.exe"
    "winws.exe"
    "WMIADAP.exe"
    "WmiPrvSE.exe"
) do reg.exe add "HKCU\Software\VainGovernor\Profiles\1\Rules\%%~P" /v "BoostEnabled" /t REG_DWORD /d 0 /f >nul

:: DWM thread priorities
reg.exe add "HKCU\Software\VainGovernor\Profiles\1\Rules\dwm.exe\Threads\0" /v "MatchDescription" /t REG_SZ /d "DWM Kernel Sensor Thread" /f >nul
reg.exe add "HKCU\Software\VainGovernor\Profiles\1\Rules\dwm.exe\Threads\0" /v "Priority" /t REG_DWORD /d 15 /f >nul
reg.exe add "HKCU\Software\VainGovernor\Profiles\1\Rules\dwm.exe\Threads\1" /v "MatchDescription" /t REG_SZ /d "DWM Master Input Thread" /f >nul
reg.exe add "HKCU\Software\VainGovernor\Profiles\1\Rules\dwm.exe\Threads\1" /v "Priority" /t REG_DWORD /d 15 /f >nul

:: Thread Director: games (1 = Game)
for %%P in (
    "aces.exe"
    "AimLab_tb.exe"
    "BF2042.exe"
    "bf6.exe"
    "cod.exe"
    "cs2.exe"
    "deadlock.exe"
    "DeltaForceClient-Win64-Shipping.exe"
    "Discovery.exe"
    "dota2.exe"
    "EscapeFromTarkov.exe"
    "FC26.exe"
    "FortniteClient-Win64-Shipping.exe"
    "FPSAimTrainer-Win64-Shipping.exe"
    "HaloInfinite.exe"
    "HuntGame.exe"
    "League of Legends.exe"
    "Marvel-Win64-Shipping.exe"
    "osu!.exe"
    "Overwatch.exe"
    "PioneerGame.exe"
    "Polaris-Win64-Shipping.exe"
    "r5apex.exe"
    "r5apex_dx12.exe"
    "RainbowSix.exe"
    "RobloxPlayerBeta.exe"
    "RocketLeague.exe"
    "RustClient.exe"
    "SC2_x64.exe"
    "StreetFighter6.exe"
    "tf_win64.exe"
    "TslGame.exe"
    "VALORANT-Win64-Shipping.exe"
    "WorldOfTanks.exe"
) do reg.exe add "HKCU\Software\VainGovernor\Profiles\1\Rules\%%~P" /v "ThreadDirector" /t REG_DWORD /d 1 /f >nul

:: Thread Director: launchers/background processes (3 = Background)
for %%P in (
    "Battle.net.exe"
    "EpicGamesLauncher.exe"
    "EpicWebHelper.exe"
    "LeagueClient.exe"
    "LeagueClientUx.exe"
    "LeagueClientUxRender.exe"
    "Riot Client.exe"
    "RiotClientServices.exe"
    "UbisoftConnect.exe"
    "upc.exe"
) do reg.exe add "HKCU\Software\VainGovernor\Profiles\1\Rules\%%~P" /v "BoostEnabled" /t REG_DWORD /d 0 /f >nul

for %%P in (
    "Battle.net.exe"
    "EpicGamesLauncher.exe"
    "EpicWebHelper.exe"
    "LeagueClient.exe"
    "LeagueClientUx.exe"
    "LeagueClientUxRender.exe"
    "Riot Client.exe"
    "RiotClientServices.exe"
    "UbisoftConnect.exe"
    "upc.exe"
    "EABackgroundService.exe"
    "EACefSubProcess.exe"
    "EADesktop.exe"
    "EALocalHostSvc.exe"
    "steam.exe"
    "steamservice.exe"
    "steamwebhelper.exe"
) do reg.exe add "HKCU\Software\VainGovernor\Profiles\1\Rules\%%~P" /v "ThreadDirector" /t REG_DWORD /d 3 /f >nul

:: Vain Tools settings
reg.exe add "HKCU\Software\VainTools\Misc" /v "DwmMmcss" /t REG_DWORD /d 1 /f >nul
reg.exe add "HKCU\Software\VainTools\Misc" /v "LowLatencyAudio" /t REG_DWORD /d 1 /f >nul

reg.exe add "HKCU\Software\VainTools\Taskbar" /v "Enabled" /t REG_DWORD /d 1 /f >nul
reg.exe add "HKCU\Software\VainTools\Taskbar" /v "HideSeparator" /t REG_DWORD /d 1 /f >nul
reg.exe add "HKCU\Software\VainTools\Taskbar" /v "Color" /t REG_DWORD /d 2147483648 /f >nul

reg.exe add "HKCU\Software\VainTools\Screenshots" /v "Enabled" /t REG_DWORD /d 1 /f >nul
reg.exe add "HKCU\Software\VainTools\Screenshots" /v "SaveToFile" /t REG_DWORD /d 0 /f >nul
reg.exe add "HKCU\Software\VainTools\Screenshots" /v "SketchMode" /t REG_DWORD /d 0 /f >nul
reg.exe add "HKCU\Software\VainTools\Screenshots" /v "HotkeyVk" /t REG_DWORD /d 83 /f >nul
reg.exe add "HKCU\Software\VainTools\Screenshots" /v "HotkeyMods" /t REG_DWORD /d 12 /f >nul

reg.exe add "HKCU\Software\VainTools\Start" /v "Enabled" /t REG_DWORD /d 1 /f >nul
reg.exe add "HKCU\Software\VainTools\Start" /v "PowerOpen" /t REG_DWORD /d 1 /f >nul

reg.exe add "HKCU\Software\VainTools\Theme" /v "Palette" /t REG_DWORD /d 0 /f >nul
reg.exe add "HKCU\Software\VainTools\Windows" /v "Enabled" /t REG_DWORD /d 1 /f >nul
reg.exe add "HKCU\Software\VainGovernor" /v "SelectedProfile" /t REG_DWORD /d 1 /f >nul
reg.exe add "HKCU\Software\VainToolbox" /v "Theme" /t REG_DWORD /d 2 /f >nul
reg.exe add "HKCU\Software\VainGovernor\Settings" /v "Theme" /t REG_DWORD /d 0 /f >nul
reg.exe add "HKCU\Software\VainGovernor\Settings" /v "GuiRefreshMs" /t REG_DWORD /d 400 /f >nul
reg.exe add "HKCU\Software\VainGovernor\Settings" /v "TrayRefreshMs" /t REG_DWORD /d 3000 /f >nul

:: Create Start Menu shortcuts and an explicit Vain Toolbox Desktop shortcut
echo.
echo [7/9] Creating Vain shortcuts, including the Desktop shortcut...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $v=Join-Path $env:ProgramFiles 'vain'; $p=Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs'; $d=[Environment]::GetFolderPath('Desktop'); $w=New-Object -ComObject WScript.Shell; foreach($n in @('Vain Toolbox','Vain Tools')) { $exe=Join-Path $v ($n+'.exe'); if(Test-Path -LiteralPath $exe) { $l=$w.CreateShortcut((Join-Path $p ($n+'.lnk'))); $l.TargetPath=$exe; $l.WorkingDirectory=$v; $l.Save() } }; $toolbox=Join-Path $v 'Vain Toolbox.exe'; if(!(Test-Path -LiteralPath $toolbox)) { throw ('Vain Toolbox executable was not found: '+$toolbox) }; $shortcut=$w.CreateShortcut((Join-Path $d 'Vain Toolbox.lnk')); $shortcut.TargetPath=$toolbox; $shortcut.WorkingDirectory=$v; $shortcut.Description='Vain Toolbox'; $shortcut.Save(); if(!(Test-Path -LiteralPath (Join-Path $d 'Vain Toolbox.lnk'))) { throw 'Failed to create Vain Toolbox Desktop shortcut.' }; Write-Host ('Created Desktop shortcut: '+(Join-Path $d 'Vain Toolbox.lnk'))"
if errorlevel 1 (
    echo [ERROR] Could not create the Vain Toolbox Desktop shortcut.
    echo [INFO] Confirm Vain Tools is installed in "%ProgramFiles%\vain".
    pause
    exit /b 1
)

:: Register Vain Tools in Task Scheduler for the current interactive user.
:: RunLevel Highest sets "Run with highest privileges".
echo.
echo [8/10] Registering Vain Tools in Task Scheduler with highest privileges...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $exe=Join-Path $env:ProgramFiles 'vain\Vain Tools.exe'; if(-not (Test-Path -LiteralPath $exe)){throw ('Vain Tools executable not found: '+$exe)}; $identity=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name; $dir=Split-Path -Path $exe -Parent; $action=New-ScheduledTaskAction -Execute $exe -WorkingDirectory $dir; $trigger=New-ScheduledTaskTrigger -AtLogOn -User $identity; $principal=New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Highest; $settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew; Register-ScheduledTask -TaskName 'Vain Tools' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Launch Vain Tools at user logon with highest available privileges.' -Force | Out-Null; $task=Get-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; if($task.Principal.RunLevel -ne 'Highest'){throw 'Task verification failed: RunLevel is not Highest.'}; if($task.Principal.LogonType -notin @('Interactive','InteractiveToken')){throw ('Task verification failed: unexpected logon type '+$task.Principal.LogonType)}; Write-Host ('Registered Vain Tools logon task for '+$identity+' (Highest privileges).')"
if errorlevel 1 (
    echo [ERROR] Could not register or verify the Vain Tools scheduled task.
    pause
    exit /b 1
)

:: Cleanup
echo.
echo [9/10] Cleaning up (this removes all shadow copies and clears all event logs)...
if exist "%SystemDrive%\PerfLogs" rmdir /s /q "%SystemDrive%\PerfLogs"
if exist "%SystemDrive%\inetpub" rmdir /s /q "%SystemDrive%\inetpub"
del /f /s /q "%WINDIR%\Temp\*" >nul 2>&1
vssadmin.exe delete shadows /all /quiet >nul 2>&1
for /f "delims=" %%i in ('wevtutil.exe el 2^>nul') do wevtutil.exe cl "%%i" >nul 2>&1

:: Restart Windows Explorer after installation/configuration, then launch Vain Tools immediately.
echo.
echo [10/10] Restarting Windows Explorer and launching Vain Tools...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $explorers=Get-Process -Name explorer -ErrorAction SilentlyContinue; if($explorers){$explorers | Stop-Process -Force; $explorers | Wait-Process -Timeout 10 -ErrorAction SilentlyContinue}; Start-Sleep -Seconds 2; Start-Process -FilePath (Join-Path $env:WINDIR 'explorer.exe'); Start-Sleep -Seconds 4; Start-ScheduledTask -TaskName 'Vain Tools' -ErrorAction Stop; Start-Sleep -Seconds 2; $info=Get-ScheduledTaskInfo -TaskName 'Vain Tools' -ErrorAction Stop; Write-Host ('Vain Tools task launched. Last task result: '+$info.LastTaskResult)"
if errorlevel 1 (
    echo [ERROR] Explorer restart or Vain Tools task launch failed.
    echo [INFO] The scheduled logon task may still be configured. Check Task Scheduler Library - Vain Tools.
    pause
    exit /b 1
)

echo.
echo [10/10] Finalization commands completed.
echo.
pause
endlocal
exit /b 0
