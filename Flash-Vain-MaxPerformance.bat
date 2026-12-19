@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
title Flash VAIN - Maximum Performance (Explorer + Tasks + Debloat + Security)

rem ============================================================================
rem Flash VAIN YAML -> BAT conversion
rem Sources:
rem   Configuration/vain/10-explorer.yml
rem   Configuration/vain/07-scheduled-tasks.yml
rem   Configuration/vain/04-debloat.yml
rem   Configuration/vain/02-security.yml
rem
rem Visual-effects / appearance-only block from 10-explorer.yml is intentionally
rem excluded as requested. This file uses native CMD tools where possible.
rem PowerShell is used only for source PowerShell actions, AppX wildcard handling,
rem task-folder deletion, and registry strings that CMD cannot safely escape.
rem ============================================================================

if /i not "%~1"=="--elevated" (
    net session >nul 2>&1
    if errorlevel 1 (
        echo Requesting Administrator privileges...
        powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -ArgumentList '--elevated' -Verb RunAs"
        exit /b
    )
)

set "LOG=%~dp0Flash-VAIN-MaxPerformance.log"
echo ============================================================ > "%LOG%"
echo Flash VAIN configuration run - %DATE% %TIME% >> "%LOG%"
echo ============================================================ >> "%LOG%"

:MENU
cls
echo.
echo  FLASH VAIN - YAML TO BATCH CONVERSION
echo  ======================================
echo  1. Explorer and Windows responsiveness tweaks
echo  2. Scheduled-task changes (includes Windows Update tasks)
echo  3. Debloat (features, OneDrive, Edge and AppX removal)
echo  4. Security changes (Defender removal and UAC disable)
echo  5. Run ALL sections (each disruptive section asks again)
echo  6. Exit
echo.
choice /c 123456 /n /m "Select section: "
if errorlevel 6 exit /b 0
if errorlevel 5 goto ALL
if errorlevel 4 goto SECURITY
if errorlevel 3 goto DEBLOAT
if errorlevel 2 goto TASKS
if errorlevel 1 goto EXPLORER

:ALL
call :EXPLORER
call :TASKS
call :DEBLOAT
call :SECURITY
goto FINISH

:EXPLORER
cls
echo [1/4] Applying 10-explorer.yml (visual-effects block excluded)...
echo [Explorer] %DATE% %TIME%>>"%LOG%"

rem -- Explorer identity, cache and search
reg add "HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\Shell\Bags\AllFolders\Shell" /v "Logo" /t REG_SZ /d "imageres.dll,-3" /f >>"%LOG%" 2>&1
del /f /s /q /a "%LocalAppData%\Microsoft\Windows\Explorer\thumbcache_*.db" >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Search\Preferences" /v "WholeFileSystem" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1

rem -- Remote Desktop (source settings disable the RDP security layer and NLA; review before using on an exposed network)
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Terminal Server" /v "fDenyTSConnections" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp" /v "SecurityLayer" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp" /v "UserAuthentication" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- Notifications and Storage Sense
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Notifications\Settings\Windows.SystemToast.SecurityAndMaintenance" /v "Enabled" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Notifications\Settings\Windows.SystemToast.BackupReminder" /v "Enabled" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\Software\Policies\Microsoft\Windows\StorageSense" /v "AllowStorageSenseGlobal" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\StorageSense\Parameters\StoragePolicy" /v "04" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\StorageSense\Parameters\StoragePolicy" /v "01" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\WindowsRuntime\ActivatableClassId\ValueBanner.IdealStateFeatureControlProvider" /v "ActivationType" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- Accessibility flags and input settings (matches YAML)
reg add "HKCU\Control Panel\Accessibility\HighContrast" /v "Flags" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility\Keyboard Response" /v "Flags" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility\MouseKeys" /v "Flags" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility\StickyKeys" /v "Flags" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility\ToggleKeys" /v "Flags" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility\TimeOut" /v "Flags" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility\SoundSentry" /v "Flags" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Keyboard" /v "KeyboardDelay" /t REG_SZ /d "0" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Ease of Access" /v "selfscan" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Ease of Access" /v "selfvoice" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility\SoundSentry" /v "WindowsEffect" /t REG_SZ /d "0" /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility" /v "Warning Sounds" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility" /v "Sound on Activation" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility\MouseKeys" /v "MaximumSpeed" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Accessibility\MouseKeys" /v "TimeToMaximumSpeed" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\TabletTip\1.7" /v "DisablePrediction" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Policies\Microsoft\TabletTip\1.7" /v "DisablePrediction" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\WindowsInkWorkspace" /v "AllowSuggestedAppsInWindowsInkWorkspace" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- Background disk layout/optimization settings from source YAML
reg add "HKLM\SOFTWARE\Microsoft\Dfrg\BootOptimizeFunction" /v "Enable" /t REG_SZ /d "N" /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\OptimalLayout" /v "EnableAutoLayout" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\UserProfileEngagement" /v "ScoobeSystemSettingEnabled" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- Shutdown / sign-in / shell interaction
reg add "HKCU\Control Panel\Desktop" /v "HungAppTimeout" /t REG_SZ /d "2000" /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Desktop" /v "WaitToKillAppTimeOut" /t REG_SZ /d "2000" /f >>"%LOG%" 2>&1
reg add "HKLM\SYSTEM\CurrentControlSet\Control" /v "WaitToKillServiceTimeout" /t REG_SZ /d "2000" /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v "DisableAutomaticRestartSignOn" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Desktop" /v "WindowArrangementActive" /t REG_SZ /d "0" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Multimedia\Audio" /v "UserDuckingPreference" /t REG_DWORD /d 3 /f >>"%LOG%" 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p='Registry::HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\NamingTemplates'; New-Item -Path $p -Force|Out-Null; New-ItemProperty -Path $p -Name 'ShortcutNameTemplate' -Value ([char]34 + '%%s.lnk' + [char]34) -PropertyType String -Force|Out-Null" >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Serialize" /v "StartupDelayInMSec" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v "DelayedDesktopSwitchTimeout" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SYSTEM\CurrentControlSet\Control\BitLocker" /v "PreventDeviceEncryption" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\Appx" /v "AllowAutomaticAppArchiving" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications" /v "GlobalUserDisabled" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Search" /v "BackgroundAppGlobalToggle" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- Attachment warning bypass values are retained from YAML; this weakens downloaded-file protection.
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Policies\Associations" /v "LowRiskFileTypes" /t REG_SZ /d ".avi;.bat;.cmd;.exe;.htm;.html;.lnk;.mpg;.mpeg;.mov;.mp3;.mp4;.mkv;.msi;.m3u;.rar;.reg;.txt;.vbs;.wav;.zip;.7z;.ps1" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Attachments" /v "SaveZoneInformation" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings\Zones\3" /v "1806" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- Tips, SMB, File History, startup sound, maintenance
reg add "HKLM\SOFTWARE\Microsoft\PolicyManager\default\Settings\AllowOnlineTips" /v "value" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "AllowOnlineTips" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SYSTEM\CurrentControlSet\Services\LanmanWorkstation\Parameters" /v "DisableBandwidthThrottling" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\FileHistory" /v "Disabled" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\CloudContent" /v "DisableSoftLanding" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\EdgeUI" /v "DisableHelpSticker" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\EditionOverrides" /v "UserSetting_DisableStartupSound" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Schedule\Maintenance" /v "MaintenanceDisabled" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\Task Scheduler\Maintenance" /v "WakeUp" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\ScheduledDiagnostics" /v "EnabledExecution" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v "verbosestatus" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Desktop" /v "AutoEndTasks" /t REG_SZ /d "1" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "MultiTaskingAltTabFilter" /t REG_DWORD /d 3 /f >>"%LOG%" 2>&1

rem -- Autorun, hover and cloud content
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "NoAutorun" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\AutoplayHandlers" /v "DisableAutoplay" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "NoDriveTypeAutoRun" /t REG_DWORD /d 255 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\Explorer" /v "NoAutoplayfornonVolume" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "DisallowShaking" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "NoLowDiskSpaceChecks" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Desktop" /v "MenuShowDelay" /t REG_SZ /d "0" /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\CloudContent" /v "DisableCloudOptimizedContent" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\CloudContent" /v "DisableConsumerAccountStateContent" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\CloudContent" /v "DisableWindowsConsumerFeatures" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\WindowsMitigation" /v "UserPreference" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\Explorer" /v "DisableGraphRecentItems" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "DisablePreviewDesktop" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Feeds" /v "EnableFeeds" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Dsh" /v "AllowNewsAndInterests" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "SharingWizardOn" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ImmersiveShell" /v "SignInMode" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Chat" /v "ChatIcon" /t REG_DWORD /d 3 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "TaskbarMn" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced\TaskbarDeveloperSettings" /v "TaskbarEndTask" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "HideSCAMeetNow" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg delete "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\MultiTaskingView\AllUpView" /v "Enabled" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "ShowTaskViewButton" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "TaskbarAl" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg delete "HKCU\Software\Classes\Local Settings\Software\Microsoft\Windows\Shell\Bags\AllFolders\Shell" /v "FolderType" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "AutoCheckSelect" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "NoResolveSearch" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "NoResolveTrack" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer" /v "ShowCloudFilesInQuickAccess" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer" /v "MultipleInvokePromptMinimum" /t REG_DWORD /d 100 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer" /v "ShowFrequent" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer" /v "ShowRecent" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "Start_TrackDocs" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "ClearRecentDocsOnExit" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "NoRecentDocsHistory" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Policies\Microsoft\Windows\Explorer" /v "NoRemoteDestinations" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Desktop" /v "MouseHoverTime" /t REG_SZ /d "0" /f >>"%LOG%" 2>&1

rem -- Context-menu handler keys: !registryKey operations remove the named keys.
for %%K in (
 "HKCR\*\shellex\ContextMenuHandlers\Sharing"
 "HKCR\Directory\Background\shellex\ContextMenuHandlers\Sharing"
 "HKCR\Directory\shellex\ContextMenuHandlers\Sharing"
 "HKCR\Drive\shellex\ContextMenuHandlers\Sharing"
 "HKCR\LibraryFolder\background\shellex\ContextMenuHandlers\Sharing"
 "HKCR\UserLibraryFolder\shellex\ContextMenuHandlers\Sharing"
 "HKCR\Folder\ShellEx\ContextMenuHandlers\Library Location"
 "HKCR\AllFilesystemObjects\shellex\ContextMenuHandlers\ModernSharing"
 "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Desktop\NameSpace\DelegateFolders\{F5FB2C77-0E2F-4A16-A381-3E560C68BC83}"
 "HKCR\SystemFileAssociations\image\shell\print"
 "HKCR\batfile\shell\print"
 "HKCR\fonfile\shell\print"
 "HKCR\cmdfile\shell\print"
 "HKCR\htmlfile\shell\print"
 "HKCR\JSEFile\Shell\Print"
 "HKCR\otffile\shell\print"
 "HKCR\pfmfile\shell\print"
 "HKCR\regfile\shell\print"
 "HKCR\ttcfile\shell\print"
 "HKCR\ttffile\shell\print"
 "HKCR\VBEFile\Shell\Print"
 "HKCR\VBSFile\Shell\Print"
 "HKCR\WSFFile\Shell\Print"
 "HKCR\Folder\shellex\ContextMenuHandlers\PintoStartScreen"
 "HKCR\exefile\shellex\ContextMenuHandlers\PintoStartScreen"
 "HKCR\Microsoft.Website\ShellEx\ContextMenuHandlers\PintoStartScreen"
 "HKCR\mscfile\shellex\ContextMenuHandlers\PintoStartScreen"
 "HKCR\*\shell\pintohomefile"
 "HKCR\Folder\shell\pintohome"
 "HKCR\AllFilesystemObjects\shellex\ContextMenuHandlers\{596AB062-B4D2-4215-9F74-E9109B0A8153}"
 "HKCR\CLSID\{450D8FBA-AD25-11D0-98A8-0800361B1103}\shellex\ContextMenuHandlers\{596AB062-B4D2-4215-9F74-E9109B0A8153}"
 "HKCR\Directory\shellex\ContextMenuHandlers\{596AB062-B4D2-4215-9F74-E9109B0A8153}"
 "HKCR\Drive\shellex\ContextMenuHandlers\{596AB062-B4D2-4215-9F74-E9109B0A8153}"
 "HKCR\AllFilesystemObjects\shellex\PropertySheetHandlers\{596AB062-B4D2-4215-9F74-E9109B0A8153}"
 "HKCR\CLSID\{450D8FBA-AD25-11D0-98A8-0800361B1103}\shellex\PropertySheetHandlers\{596AB062-B4D2-4215-9F74-E9109B0A8153}"
 "HKCR\Directory\shellex\PropertySheetHandlers\{596AB062-B4D2-4215-9F74-E9109B0A8153}"
 "HKCR\Drive\shellex\PropertySheetHandlers\{596AB062-B4D2-4215-9F74-E9109B0A8153}"
 "HKCR\AllFilesystemObjects\shellex\ContextMenuHandlers\SendTo"
 "HKCR\UserLibraryFolder\shellex\ContextMenuHandlers\SendTo"
 "HKCR\CompressedFolder\ShellEx\ContextMenuHandlers\{b8cdcb65-b1bf-4b42-9428-1dfdb7ee92af}"
 "HKCR\SystemFileAssociations\.zip\ShellEx\ContextMenuHandlers\{b8cdcb65-b1bf-4b42-9428-1dfdb7ee92af}"
 "HKCR\.rtf\ShellNew"
) do reg delete "%%~K" /f >>"%LOG%" 2>&1

reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Shell Extensions\Blocked" /v "{1d27f844-3a1f-4410-85ac-14651078412d}" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32" /ve /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg delete "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer" /v "NoPreviousVersionsPage" /f >>"%LOG%" 2>&1
reg delete "HKCU\SOFTWARE\Policies\Microsoft\PreviousVersions" /v "DisableLocalPage" /f >>"%LOG%" 2>&1

rem -- Win10-style File Explorer adapters
reg add "HKCU\Software\Classes\CLSID\{2aa9162e-c906-4dd9-ad0b-3d24a8eef5a0}" /ve /t REG_SZ /d "CLSID_ItemsViewAdapter" /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Classes\CLSID\{2aa9162e-c906-4dd9-ad0b-3d24a8eef5a0}\InProcServer32" /ve /t REG_SZ /d "C:\Windows\System32\Windows.UI.FileExplorer.dll_" /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Classes\CLSID\{2aa9162e-c906-4dd9-ad0b-3d24a8eef5a0}\InProcServer32" /v "ThreadingModel" /t REG_SZ /d "Apartment" /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Classes\CLSID\{6480100b-5a83-4d1e-9f69-8ae5a88e9a33}" /ve /t REG_SZ /d "File Explorer Xaml Island View Adapter" /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Classes\CLSID\{6480100b-5a83-4d1e-9f69-8ae5a88e9a33}\InProcServer32" /ve /t REG_SZ /d "C:\Windows\System32\Windows.UI.FileExplorer.dll_" /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Classes\CLSID\{6480100b-5a83-4d1e-9f69-8ae5a88e9a33}\InProcServer32" /v "ThreadingModel" /t REG_SZ /d "Apartment" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Classes\CLSID\{F02C1A0D-BE21-4350-88B0-7367FC96EF3C}" /v "System.IsPinnedToNameSpaceTree" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Classes\CLSID\{F02C1A0D-BE21-4350-88B0-7367FC96EF3C}" /v "System.IsPinnedToNameSpaceTree" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Desktop\NameSpace\{e88865ea-0e1c-4e20-9aa6-edcd0212c87c}" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Classes\CLSID\{e88865ea-0e1c-4e20-9aa6-edcd0212c87c}" /v "System.IsPinnedToNameSpaceTree" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Desktop\NameSpace\{f874310e-b6b7-47dc-bc84-b9e6b38f5903}" /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Classes\CLSID\{f874310e-b6b7-47dc-bc84-b9e6b38f5903}" /v "System.IsPinnedToNameSpaceTree" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- Hide selected This PC folders
for %%G in ({31C0DD25-9439-4F12-BF41-7FF4EDA38722} {a0c69a99-21c8-4671-8703-7934162fcf1d} {7d83ee9b-2244-4e70-b1f5-5393042af1e4} {0ddd015d-b06c-45d5-8c4c-f59713854639} {35286a68-3c57-41a1-bbb1-0eae73d76c95} {f42ee2d3-909f-4907-8871-4c22fc0bf756} {B4BFCC3A-DB2C-424C-B029-7FE99A87C641}) do reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\FolderDescriptions\%%G\PropertyBag" /v "ThisPCPolicy" /t REG_SZ /d "Hide" /f >>"%LOG%" 2>&1

rem -- Developer, audio devices and Explorer preferences
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock" /v "AllowDevelopmentWithoutDevLicense" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Multimedia\Audio\DeviceCpl" /v "ShowDisconnectedDevices" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Multimedia\Audio\DeviceCpl" /v "ShowHiddenDevices" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\OperationStatusManager" /v "EnthusiastMode" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\CabinetState" /v "FullPath" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "NoInternetOpenWith" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "NoInternetOpenWith" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\Software\Policies\Microsoft\SearchCompanion" /v "DisableContentFileUpdates" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "LaunchTo" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1

rem -- Crash control (disables dump creation and some diagnostic logging)
reg add "HKLM\SYSTEM\CurrentControlSet\Control\CrashControl" /v "AutoReboot" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SYSTEM\CurrentControlSet\Control\CrashControl" /v "CrashDumpEnabled" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SYSTEM\CurrentControlSet\Control\CrashControl" /v "LogEvent" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SYSTEM\CurrentControlSet\Control\CrashControl" /v "DisplayParameters" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SYSTEM\CurrentControlSet\Control\CrashControl\StorageTelemetry" /v "DeviceDumpEnabled" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- Context-menu handler keys are deleted here, matching the YAML !registryKey actions.
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Shell Extensions\Blocked" /v "{7AD84985-87B4-4a16-BE58-8B72A5B390F7}" /t REG_SZ /d "" /f >>"%LOG%" 2>&1

rem -- CMD Here entries, .pow/.cab and file templates (complex %1/%V strings use PowerShell to avoid CMD expansion)
reg add "HKCR\Directory\shell\cmd_here" /ve /t REG_SZ /d "Open CMD here" /f >>"%LOG%" 2>&1
reg add "HKCR\Directory\shell\cmd_here" /v "Icon" /t REG_SZ /d "cmd.exe" /f >>"%LOG%" 2>&1
reg add "HKCR\Directory\shell\cmd_here" /v "SeparatorBefore" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCR\Directory\Background\shell\cmd_here" /ve /t REG_SZ /d "Open CMD here" /f >>"%LOG%" 2>&1
reg add "HKCR\Directory\Background\shell\cmd_here" /v "Icon" /t REG_SZ /d "cmd.exe" /f >>"%LOG%" 2>&1
reg add "HKCR\Directory\Background\shell\cmd_here" /v "SeparatorBefore" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCR\.pow" /ve /t REG_SZ /d "Power Plan" /f >>"%LOG%" 2>&1
reg add "HKCR\.pow" /v "FriendlyTypeName" /t REG_SZ /d "Power Plan" /f >>"%LOG%" 2>&1
reg add "HKCR\CABFolder\Shell\RunAs" /ve /t REG_SZ /d "Install" /f >>"%LOG%" 2>&1
reg add "HKCR\CABFolder\Shell\RunAs" /v "HasLUAShield" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCR\.reg\ShellNew" /v "NullFile" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCR\.bat\ShellNew" /v "NullFile" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCR\.ps1" /ve /t REG_SZ /d "Microsoft.PowerShellScript.1" /f >>"%LOG%" 2>&1
reg add "HKCR\.ps1\ShellNew" /v "NullFile" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCR\Microsoft.PowerShellScript.1" /ve /t REG_SZ /d "Windows PowerShell Script" /f >>"%LOG%" 2>&1
reg add "HKCR\Microsoft.PowerShellScript.1" /v "FriendlyTypeName" /t REG_SZ /d "Windows PowerShell Script" /f >>"%LOG%" 2>&1
reg add "HKCR\Directory\shell\runas" /ve /t REG_SZ /d "Take Ownership" /f >>"%LOG%" 2>&1
reg add "HKCR\Directory\shell\runas" /v "HasLUAShield" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCR\Directory\shell\runas" /v "NoWorkingDirectory" /t REG_SZ /d "" /f >>"%LOG%" 2>&1
reg add "HKCR\Directory\shell\runas\command" /v "IsolatedCommand" /t REG_SZ /d "cmd.exe /c takeown /f %%1 /r /d y && icacls %%1 /grant administrators:F" /f >>"%LOG%" 2>&1

reg add "HKCR\.pow\DefaultIcon" /ve /t REG_EXPAND_SZ /d "%%SystemRoot%%\System32\powercfg.cpl,-202" /f >>"%LOG%" 2>&1
reg add "HKCR\.reg\ShellNew" /v "ItemName" /t REG_EXPAND_SZ /d "%%systemroot%%\regedit.exe,-309" /f >>"%LOG%" 2>&1
reg add "HKCR\.bat\ShellNew" /v "ItemName" /t REG_EXPAND_SZ /d "%%systemroot%%\System32\acppage.dll,-6002" /f >>"%LOG%" 2>&1

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p='Registry::HKCR\Directory\shell\cmd_here\command'; New-Item -Path $p -Force|Out-Null; Set-Item -Path $p -Value ('cmd.exe /k cd /d ' + [char]34 + '%%1' + [char]34)" >>"%LOG%" 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p='Registry::HKCR\Directory\Background\shell\cmd_here\command'; New-Item -Path $p -Force|Out-Null; Set-Item -Path $p -Value ('cmd.exe /k cd /d ' + [char]34 + '%%V' + [char]34)" >>"%LOG%" 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p='Registry::HKCR\.pow\shell\Import\command'; New-Item -Path $p -Force|Out-Null; Set-Item -Path $p -Value ('powercfg /import ' + [char]34 + '%%1' + [char]34)" >>"%LOG%" 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p='Registry::HKCR\CABFolder\Shell\RunAs\Command'; New-Item -Path $p -Force|Out-Null; Set-Item -Path $p -Value ('cmd /k dism /online /add-package /packagepath:' + [char]34 + '%%1' + [char]34)" >>"%LOG%" 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p='Registry::HKCR\Directory\shell\runas\command'; New-Item -Path $p -Force|Out-Null; Set-Item -Path $p -Value 'cmd.exe /c takeown /f %%1 /r /d y && icacls %%1 /grant administrators:F'" >>"%LOG%" 2>&1

rem -- TrustedInstaller helper import is intentionally conditional. Place the original Vain-Playbook Executables\RunAsTi.reg beside this BAT to import it.
if exist "%~dp0RunAsTi.reg" reg import "%~dp0RunAsTi.reg" >>"%LOG%" 2>&1
if not exist "%~dp0RunAsTi.reg" echo [SKIPPED] RunAsTi.reg not found beside this BAT; TrustedInstaller context-menu entries were not installed.>>"%LOG%"

rem -- Audio schemes and USB alerts
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "New-ItemProperty -Path 'HKCU:\AppEvents\Schemes' -Name '(Default)' -Value '.None' -Force | Out-Null; Get-ChildItem -Path 'HKCU:\AppEvents\Schemes\Apps' | Get-ChildItem | Get-ChildItem | Where-Object { $_.PSChildName -eq '.Current' } | Set-ItemProperty -Name '(Default)' -Value ''" >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Shell\USB" /v "NotifyOnUsbErrors" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Shell\USB" /v "NotifyOnWeakCharger" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- All Tasks (God Mode) Control Panel
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\ControlPanel\NameSpace\{D15ED2E1-C75B-443c-BD7C-FC03B2F08C17}" /ve /t REG_SZ /d "All Tasks" /f >>"%LOG%" 2>&1
reg add "HKCR\CLSID\{D15ED2E1-C75B-443c-BD7C-FC03B2F08C17}" /ve /t REG_SZ /d "All Tasks" /f >>"%LOG%" 2>&1
reg add "HKCR\CLSID\{D15ED2E1-C75B-443c-BD7C-FC03B2F08C17}" /v "InfoTip" /t REG_SZ /d "View list of all Control Panel tasks" /f >>"%LOG%" 2>&1
reg add "HKCR\CLSID\{D15ED2E1-C75B-443c-BD7C-FC03B2F08C17}" /v "System.ControlPanel.Category" /t REG_SZ /d "5" /f >>"%LOG%" 2>&1
reg add "HKCR\CLSID\{D15ED2E1-C75B-443c-BD7C-FC03B2F08C17}\DefaultIcon" /ve /t REG_SZ /d "%%SystemRoot%%\System32\imageres.dll,-27" /f >>"%LOG%" 2>&1
reg add "HKCR\CLSID\{D15ED2E1-C75B-443c-BD7C-FC03B2F08C17}\Shell\Open\Command" /ve /t REG_SZ /d "explorer.exe shell:::{ED7BA470-8E54-465E-825C-99712043E01C}" /f >>"%LOG%" 2>&1

rem -- Explorer display / cache settings (non-visual-effects settings only)
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "Hidden" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "HideFileExt" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "UseCompactMode" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer" /v "Max Cached Icons" /t REG_SZ /d "4096" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer" /v "Max Cached Icons" /t REG_SZ /d "4096" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced" /v "DontUsePowerShellOnWinX" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\Software\Policies\Microsoft\PCHealth\HelpSvc" /v "Headlines" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Policies\Microsoft\Windows\CurrentVersion\AccountNotifications" /v "DisableAccountNotifications" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Themes" /v "ThemeChangesDesktopIcons" /t REG_SZ /d "0" /f >>"%LOG%" 2>&1

rem -- The source YAML renames the computer to VAIN; ask before doing so.
choice /c YN /n /m "Rename this PC to VAIN as in the YAML? [Y/N] "
if errorlevel 2 goto EXPLORER_NORENAME
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "if ((Get-CimInstance Win32_ComputerSystem).Name -ne 'VAIN') { Rename-Computer -NewName 'VAIN' -Force }" >>"%LOG%" 2>&1
:EXPLORER_NORENAME
reg add "HKCU\Console\%SystemRoot%_system32_cmd.exe" /v "FontWeight" /t REG_DWORD /d 700 /f >>"%LOG%" 2>&1
reg add "HKCU\Console\%SystemRoot%_system32_cmd.exe" /v "WindowAlpha" /t REG_DWORD /d 239 /f >>"%LOG%" 2>&1
reg add "HKCU\Console\%SystemRoot%_system32_cmd.exe" /v "CursorType" /t REG_DWORD /d 2 /f >>"%LOG%" 2>&1
reg add "HKCU\Console\%SystemRoot%_system32_cmd.exe" /v "TerminalScrolling" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Console\%SystemRoot%_system32_cmd.exe" /v "FontSize" /t REG_DWORD /d 1179648 /f >>"%LOG%" 2>&1
reg add "HKCU\Control Panel\Desktop" /v "ForegroundLockTimeout" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "SettingsPageVisibility" /t REG_SZ /d "hide:home;privacy-automaticfiledownloads;privacy-feedback;windowsinsider;deviceusage;maps;otherusers;findmydevice;windowsdefender;quiethours;powersleep;batterysaver;batterysaver-settings;storagesense;storagepolicies;savelocations;project;crossdevice;mobile-devices;network-dialup;videoplayback;search-permissions;cortana-windowssearch;privacy-speech;privacy-speechtyping;privacy-activityhistory;recovery;troubleshoot;privacy-general;pen;personalization-textinput" /f >>"%LOG%" 2>&1

rem Intentionally omitted from YAML's final visual/QoL block: animation/visual effects, transparency,
rem DWM effects, accent palette/theme colors, UserPreferencesMask, blank.ico and Shell Icons visual changes.
echo [Explorer] completed >>"%LOG%"
echo Explorer section complete.
exit /b 0

:TASKS
cls
echo [2/4] Applying 07-scheduled-tasks.yml...
echo [ScheduledTasks] %DATE% %TIME%>>"%LOG%"
echo WARNING: This disables numerous update, maintenance, recovery, storage and diagnostics tasks.
choice /c YN /n /m "Continue with scheduled-task changes? [Y/N] "
if errorlevel 2 exit /b 0

for %%T in (
 "\Microsoft\Windows\Sysmain\ResPriStaticDbSync"
 "\Microsoft\Windows\Application Experience\SdbinstMergeDbTask"
 "\Microsoft\Windows\PushToInstall\Registration"
 "\Microsoft\Windows\NetTrace\GatherNetworkInfo"
 "\Microsoft\Windows\WaaSMedic\PerformRemediation"
 "\Microsoft\Windows\Storage Tiers Management\Storage Tiers Management Initialization"
 "\Microsoft\Windows\SpacePort\SpaceAgentTask"
 "\Microsoft\Windows\Autochk\Proxy"
 "\Microsoft\Windows\Kernel\La57Cleanup"
 "\Microsoft\Windows\Task Manager\Interactive"
 "\Microsoft\Windows\ReFsRedupSvc\Initialization"
 "\Microsoft\Windows\DUSM\dusmtask"
 "\Microsoft\Windows\Printing\EduPrintProv"
 "\Microsoft\Windows\Printing\PrintJobCleanupTask"
 "\Microsoft\Windows\USB\Usb-Notifications"
 "\Microsoft\Windows\SpacePort\SpaceManagerTask"
 "\Microsoft\Windows\Flighting\OneSettings\RefreshCache"
 "\Microsoft\Windows\Containers\CmCleanup"
 "\Microsoft\Windows\ApplicationData\CleanupTemporaryState"
 "\Microsoft\Windows\Security\Pwdless\IntelligentPwdlessTask"
 "\Microsoft\Windows\Input\LocalUserSyncDataAvailable"
 "\Microsoft\Windows\Setup\SetupCleanupTask"
 "\Microsoft\Windows\Sysmain\WsSwapAssessmentTask"
 "\Microsoft\Windows\Chkdsk\ProactiveScan"
 "\Microsoft\Windows\PerformanceTrace\RequestTrace"
 "\Microsoft\Windows\Flighting\FeatureConfig\UsageDataReceiver"
 "\Microsoft\Windows\UPnP\UPnPHostConfig"
 "\Microsoft\Windows\UpdateOrchestrator\Schedule Work"
 "\Microsoft\Windows\Active Directory Rights Management Services Client\AD RMS Rights Policy Template Management (Manual)"
 "\Microsoft\Windows\Feedback\Siuf\DmClient"
 "\Microsoft\Windows\Feedback\Siuf\DmClientOnScenarioDownload"
 "\Microsoft\Windows\input\InputSettingsRestoreDataAvailable"
 "\Microsoft\Windows\Sustainability\SustainabilityTelemetry"
 "\Microsoft\Windows\Flighting\FeatureConfig\ReconcileFeatures"
 "\Microsoft\Windows\ExploitGuard\ExploitGuard MDM policy Refresh"
 "\Microsoft\Windows\BitLocker\BitLocker MDM policy Refresh"
 "\Microsoft\Windows\BitLocker\BitLocker Encrypt All Drives"
 "\Microsoft\Windows\UpdateOrchestrator\Schedule Scan Static Task"
 "\Microsoft\Windows\UpdateOrchestrator\Schedule Scan"
 "\Microsoft\Windows\Sustainability\PowerGridForecastTask"
 "\Microsoft\Windows\CloudRestore\Restore"
 "\Microsoft\Windows\Input\syncpensettings"
 "\Microsoft\Windows\Input\TouchPadSyncDataAvailable"
 "\Microsoft\Windows\Input\MouseSyncDataAvailable"
 "\Microsoft\Windows\Input\PenSyncDataAvailable"
 "\Microsoft\Windows\Speech\SpeechModelDownloadTask"
 "\Microsoft\Windows\EDP\StorageCardEncryption Task"
 "\Microsoft\Windows\RecoveryEnvironment\VerifyWinRE"
 "\Microsoft\Windows\DiskFootprint\StorageSense"
 "\Microsoft\Windows\Shell\ThemesSyncedImageDownload"
 "\Microsoft\Windows\Flighting\FeatureConfig\UsageDataReporting"
 "\Microsoft\Windows\Flighting\FeatureConfig\UsageDataFlushing"
 "\Microsoft\Windows\Flighting\FeatureConfig\BootstrapUsageDataReporting"
 "\Microsoft\Windows\Location\Notifications"
 "\Microsoft\Windows\Maps\MapsToastTask"
 "\Microsoft\Windows\RetailDemo\CleanupOfflineContent"
 "\Microsoft\Windows\FileHistory\File History (maintenance mode)"
 "\Microsoft\Windows\Data Integrity Scan\Data Integrity Scan for Crash Recovery"
 "\Microsoft\Windows\Data Integrity Scan\Data Integrity Scan"
 "\Microsoft\Windows\AppListBackup\Backup"
 "\Microsoft\Windows\CloudRestore\Backup"
 "\Microsoft\Windows\AppListBackup\BackupNonMaintenance"
 "\Microsoft\Windows\Diagnosis\Scheduled"
 "\Microsoft\Windows\AppxDeploymentClient\UCPD velocity"
 "\Microsoft\Windows\Application Experience\PcaPatchDbTask"
 "\Microsoft\Windows\InstallService\ScanForUpdates"
 "\Microsoft\Windows\InstallService\ScanForUpdatesAsUser"
 "\Microsoft\Windows\WindowsUpdate\Scheduled Start"
 "\Microsoft\Windows\DiskDiagnostic\Microsoft-Windows-DiskDiagnosticDataCollector"
 "\Microsoft\Windows\DiskFootprint\Diagnostics"
 "\Microsoft\Windows\Maintenance\WinSAT"
 "\Microsoft\Windows\MemoryDiagnostic\RunFullMemoryDiagnostic"
 "\Microsoft\Windows\Shell\IndexerAutomaticMaintenance"
 "\Microsoft\Windows\Shell\FamilySafetyMonitor"
 "\Microsoft\Windows\Shell\FamilySafetyRefreshTask"
 "\Microsoft\Windows\PI\Sqm-Tasks"
 "\Microsoft\Windows\Registry\RegIdleBackup"
 "\Microsoft\Windows\StateRepository\MaintenanceTasks"
 "\Microsoft\Windows\ApplicationData\appuriverifierdaily"
 "\Microsoft\Windows\Location\WindowsActionDialog"
 "\Microsoft\Windows\ApplicationData\appuriverifierinstall"
 "\Microsoft\Windows\BrokerInfrastructure\BgTaskRegistrationMaintenanceTask"
 "\Microsoft\Windows\Defrag\ScheduledDefrag"
 "\Microsoft\Windows\Device Setup\Metadata Refresh"
 "\Microsoft\Windows\InstallService\SmartRetry"
 "\Microsoft\Windows\Management\Provisioning\Cellular"
 "\Microsoft\Windows\MemoryDiagnostic\ProcessMemoryDiagnosticEvents"
 "\Microsoft\Windows\PushToInstall\LoginCheck"
 "\Microsoft\Windows\Ras\MobilityManager"
 "\Microsoft\Windows\CloudExperienceHost\CreateObjectTask"
 "\Microsoft\Windows\ApplicationData\DsSvcCleanup"
 "\Microsoft\Windows\Application Experience\StartupAppTask"
 "\Microsoft\Windows\Data Integrity Scan\Data Integrity Check And Scan"
 "\Microsoft\Windows\WDI\ResolutionHost"
 "\Microsoft\Windows\Windows Error Reporting\QueueReporting"
 "\Microsoft\Windows\SettingSync\BackgroundUploadTask"
 "\Microsoft\Windows\SettingSync\NetworkStateChangeTask"
 "\Microsoft\Windows\Shell\sSyncedImageDownload"
 "\Microsoft\Windows\RemoteAssistance\RemoteAssistanceTask"
 "\Microsoft\Windows\Wininet\CacheTask"
 "\Microsoft\Windows\Management\Provisioning\Logon"
 "\Microsoft\Windows\Printing\PrinterCleanupTask"
 "\Microsoft\Windows\Diagnosis\RecommendedTroubleshootingScanner"
 "\Microsoft\Windows\DiskDiagnostic\Microsoft-Windows-DiskDiagnosticResolver"
 "\Microsoft\Windows\WindowsUpdate\Refresh Group Policy Cache"
 "\Microsoft\Windows\UpdateOrchestrator\Schedule Wake To Work"
 "\Microsoft\Windows\UpdateOrchestrator\Start Oobe Expedite Work"
 "\Microsoft\Windows\WlanSvc\CDSSync"
 "\Microsoft\Windows\UpdateOrchestrator\Report Policies"
 "\Microsoft\Windows\UpdateOrchestrator\UUS Failover Task"
 "\Microsoft\Windows\UpdateOrchestrator\StartOobeAppsScanAfterUpdate"
 "\Microsoft\Windows\UpdateOrchestrator\StartOobeAppsScan_LicenseAccepted"
) do schtasks.exe /Change /TN "%%~T" /DISABLE >>"%LOG%" 2>&1

rem YAML delete operations
for %%T in (
 "\Microsoft\Windows\Application Experience\MareBackup"
 "\Microsoft\Windows\UpdateOrchestrator\USO_UxBroker"
 "\Microsoft\Windows\Customer Experience Improvement Program\UsbCeip"
 "\Microsoft\Windows\Customer Experience Improvement Program\Consolidator"
 "\MicrosoftEdgeUpdateTaskMachineCore"
 "\MicrosoftEdgeUpdateTaskMachineUA"
) do schtasks.exe /Delete /TN "%%~T" /F >>"%LOG%" 2>&1

rem YAML deleteFolder operation: unregister tasks in DeviceDirectoryClient folder, then remove its scheduled-task folder.
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p='\Microsoft\Windows\DeviceDirectoryClient\'; Get-ScheduledTask -TaskPath $p -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false -ErrorAction SilentlyContinue; $f=Join-Path $env:windir 'System32\Tasks\Microsoft\Windows\DeviceDirectoryClient'; if(Test-Path -LiteralPath $f){Remove-Item -LiteralPath $f -Recurse -Force -ErrorAction SilentlyContinue}" >>"%LOG%" 2>&1

echo [ScheduledTasks] completed >>"%LOG%"
echo Scheduled-task section complete.
exit /b 0

:DEBLOAT
cls
echo [3/4] Applying 04-debloat.yml...
echo WARNING: This removes OneDrive data under the profile path and removes Windows components/apps.
choice /c YN /n /m "Continue with debloat? [Y/N] "
if errorlevel 2 exit /b 0
echo [Debloat] %DATE% %TIME%>>"%LOG%"

rem -- Enable DirectPlay; remove Steps Recorder; disable listed optional components
DISM.exe /Online /Enable-Feature /FeatureName:"DirectPlay" /NoRestart /All >>"%LOG%" 2>&1
DISM.exe /Online /Remove-Capability /CapabilityName:"App.StepsRecorder~~~~0.0.1.0" /NoRestart >>"%LOG%" 2>&1
DISM.exe /Online /Disable-Feature /FeatureName:"WindowsMediaPlayer" /NoRestart >>"%LOG%" 2>&1
DISM.exe /Online /Remove-Capability /CapabilityName:"Media.WindowsMediaPlayer~~~~0.0.12.0" /NoRestart >>"%LOG%" 2>&1
DISM.exe /Online /Disable-Feature /FeatureName:"MediaPlayback" /NoRestart >>"%LOG%" 2>&1
DISM.exe /Online /Disable-Feature /FeatureName:"SMBDirect" /NoRestart >>"%LOG%" 2>&1
DISM.exe /Online /Disable-Feature /FeatureName:"MSRDC-Infrastructure" /NoRestart >>"%LOG%" 2>&1
DISM.exe /Online /Disable-Feature /FeatureName:"Workfolders-client" /NoRestart >>"%LOG%" 2>&1
DISM.exe /Online /Disable-Feature /FeatureName:"WCF-Services45" /NoRestart >>"%LOG%" 2>&1
DISM.exe /Online /Disable-Feature /FeatureName:"WCF-TCP-PortSharing45" /NoRestart >>"%LOG%" 2>&1

rem -- OneDrive uninstall/removal from source YAML. The UserProfile\OneDrive directory may contain synced personal files.
if exist "%SystemRoot%\System32\OneDriveSetup.exe" "%SystemRoot%\System32\OneDriveSetup.exe" /uninstall >>"%LOG%" 2>&1
if exist "%SystemRoot%\SysWOW64\OneDriveSetup.exe" "%SystemRoot%\SysWOW64\OneDriveSetup.exe" /uninstall >>"%LOG%" 2>&1
for %%P in (
 "%ProgramData%\Microsoft OneDrive"
 "%UserProfile%\OneDrive"
 "%LocalAppData%\Microsoft\OneDrive"
 "%SystemRoot%\System32\OneDriveSetup.exe"
 "%SystemRoot%\SysWOW64\OneDriveSetup.exe"
) do (
  if exist "%%~P" (
    if exist "%%~P\." (rd /s /q "%%~P" >>"%LOG%" 2>&1) else del /f /q "%%~P" >>"%LOG%" 2>&1
  )
)
reg delete "HKCU\Software\Microsoft\OneDrive" /f >>"%LOG%" 2>&1
reg delete "HKCU\Software\WOW6432Node\Microsoft\OneDrive" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\BannerStore" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Explorer\BannerStore" /f >>"%LOG%" 2>&1
reg delete "HKCU\Environment" /v "OneDrive" /f >>"%LOG%" 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -like '*Oned*' } | Unregister-ScheduledTask -Confirm:$false -ErrorAction SilentlyContinue" >>"%LOG%" 2>&1

rem -- Microsoft Edge removal is separately confirmed because it can affect WebView2, links and Windows features.
choice /c YN /n /m "Also remove Microsoft Edge and Edge Update components? [Y/N] "
if errorlevel 2 goto DEBLOAT_NOEDGE

for %%S in (edgeupdate edgeupdatem MicrosoftEdgeElevationService) do sc.exe delete "%%S" >>"%LOG%" 2>&1
for %%P in (
 "%ProgramFiles(x86)%\Microsoft\EdgeUpdate"
 "%ProgramFiles(x86)%\Microsoft\EdgeCore"
 "%ProgramFiles(x86)%\Microsoft\Edge"
 "%ProgramFiles(x86)%\Microsoft\EdgeWebView"
 "%LocalAppData%\Microsoft\Edge"
 "%ProgramData%\Microsoft\EdgeUpdate"
 "%SystemRoot%\System32\config\systemprofile\AppData\Roaming\Microsoft\Internet Explorer\Quick Launch\Microsoft Edge.lnk"
 "%ProgramData%\Microsoft\Windows\Start Menu\Programs\Microsoft Edge.lnk"
 "%SystemDrive%\Users\Public\Desktop\Microsoft Edge.lnk"
 "%AppData%\Microsoft\Internet Explorer\Quick Launch\Microsoft Edge.lnk"
 "%AppData%\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar\Microsoft Edge.lnk"
) do if exist "%%~P" (if exist "%%~P\." (rd /s /q "%%~P" >>"%LOG%" 2>&1) else del /f /q "%%~P" >>"%LOG%" 2>&1)
del /f /q "%SystemRoot%\System32\Tasks\MicrosoftEdge*" >>"%LOG%" 2>&1

rem -- Edge-related registry keys: source !registryKey actions remove the named keys.
rem -- !registryKey defaults to delete in AME YAML; remove the Edge-related keys.
for %%K in (
 "HKLM\SYSTEM\CurrentControlSet\Services\EventLog\Application\Edge"
 "HKLM\SYSTEM\CurrentControlSet\Services\EventLog\Application\edgeupdate"
 "HKLM\SYSTEM\CurrentControlSet\Services\EventLog\Application\edgeupdatem"
 "HKCR\AppID\ie_to_edge_bho.dll"
 "HKCR\AppID\{1FCBE96C-1697-43AF-9140-2897C7C69767}"
 "HKCR\AppID\{628ACE20-B77A-456F-A88D-547DB6CEEDD5}"
 "HKCR\AppID\{31575964-95F7-414B-85E4-0E9A93699E13}"
 "HKCR\CLSID\{1FCBE96C-1697-43AF-9140-2897C7C69767}"
 "HKCR\CLSID\{1FD49718-1D00-4B19-AF5F-070AF6D5D54C}"
 "HKCR\CLSID\{3A84F9C2-6164-485C-A7D9-4B27F8AC009E}"
 "HKCR\CLSID\{4A749F25-A9E2-4CBE-9859-CF7B15255E14}"
 "HKCR\CLSID\{628ACE20-B77A-456F-A88D-547DB6CEEDD5}"
 "HKCR\CLSID\{B54934CD-71A6-4698-BDC2-AFEA5B86504C}"
 "HKCR\https\shell"
 "HKCR\http\shell"
 "HKCR\ie_to_edge_bho.IEToEdgeBHO"
 "HKCR\ie_to_edge_bho.IEToEdgeBHO.1"
 "HKCR\Interface\{C9C2B807-7731-4F34-81B7-44FF7779522B}"
 "HKCR\microsoft-edge"
 "HKCR\MSEdgeHTM"
 "HKCR\MSEdgeMHT"
 "HKCR\MSEdgePDF"
 "HKCR\TypeLib\{C9C2B807-7731-4F34-81B7-44FF7779522B}"
 "HKCR\.pdf\ShellEx\{8895b1c6-b41f-4c1c-a562-0d564250836f}"
 "HKCU\Software\Microsoft\Active Setup\Installed Components\{9459C573-B17A-45AE-9F64-1857B5D58CEE}"
 "HKCU\Software\Microsoft\Edge"
 "HKCU\Software\Microsoft\EdgeUpdate"
 "HKLM\SOFTWARE\Clients\StartMenuInternet\Microsoft Edge"
 "HKLM\SOFTWARE\Microsoft\Active Setup\Installed Components\{9459C573-B17A-45AE-9F64-1857B5D58CEE}"
 "HKLM\SOFTWARE\Microsoft\Edge"
 "HKLM\SOFTWARE\Microsoft\EdgeUpdate"
 "HKLM\SOFTWARE\Microsoft\Internet Explorer\EdgeIntegration"
 "HKLM\SOFTWARE\Microsoft\Internet Explorer\Low Rights\ElevationPolicy\{c9abcf16-8dc2-4a95-bae3-24fd98f2ed29}"
 "HKLM\SOFTWARE\Microsoft\Internet Explorer\ProtocolExecute\microsoft-edge"
 "HKLM\SOFTWARE\Microsoft\MediaPlayer\ShimInclusionList\msedge.exe"
 "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"
 "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Browser Helper Objects\{1FD49718-1D00-4B19-AF5F-070AF6D5D54C}"
 "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Ext\PreApproved\{1FD49718-1D00-4B19-AF5F-070AF6D5D54C}"
 "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Microsoft Edge"
 "HKCR\WOW6432Node\AppID\ie_to_edge_bho.dll"
 "HKCR\WOW6432Node\AppID\{1FCBE96C-1697-43AF-9140-2897C7C69767}"
 "HKCR\WOW6432Node\AppID\{628ACE20-B77A-456F-A88D-547DB6CEEDD5}"
 "HKCR\WOW6432Node\AppID\{31575964-95F7-414B-85E4-0E9A93699E13}"
 "HKCR\WOW6432Node\CLSID\{1FCBE96C-1697-43AF-9140-2897C7C69767}"
 "HKCR\WOW6432Node\CLSID\{1FD49718-1D00-4B19-AF5F-070AF6D5D54C}"
 "HKCR\WOW6432Node\CLSID\{3A84F9C2-6164-485C-A7D9-4B27F8AC009E}"
 "HKCR\WOW6432Node\CLSID\{4A749F25-A9E2-4CBE-9859-CF7B15255E14}"
 "HKCR\WOW6432Node\CLSID\{628ACE20-B77A-456F-A88D-547DB6CEEDD5}"
 "HKCR\WOW6432Node\CLSID\{B54934CD-71A6-4698-BDC2-AFEA5B86504C}"
 "HKCR\WOW6432Node\https\shell"
 "HKCR\WOW6432Node\http\shell"
 "HKCR\WOW6432Node\ie_to_edge_bho.IEToEdgeBHO"
 "HKCR\WOW6432Node\ie_to_edge_bho.IEToEdgeBHO.1"
 "HKCR\WOW6432Node\Interface\{C9C2B807-7731-4F34-81B7-44FF7779522B}"
 "HKCR\WOW6432Node\microsoft-edge"
 "HKCR\WOW6432Node\MSEdgeHTM"
 "HKCR\WOW6432Node\MSEdgeMHT"
 "HKCR\WOW6432Node\MSEdgePDF"
 "HKCR\WOW6432Node\TypeLib\{C9C2B807-7731-4F34-81B7-44FF7779522B}"
 "HKCR\WOW6432Node\.pdf\ShellEx\{8895b1c6-b41f-4c1c-a562-0d564250836f}"
 "HKLM\SOFTWARE\WOW6432Node\Clients\StartMenuInternet\Microsoft Edge"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\Active Setup\Installed Components\{9459C573-B17A-45AE-9F64-1857B5D58CEE}"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\Edge"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\Internet Explorer\EdgeIntegration"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\Internet Explorer\Low Rights\ElevationPolicy\{c9abcf16-8dc2-4a95-bae3-24fd98f2ed29}"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\Internet Explorer\ProtocolExecute\microsoft-edge"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\MediaPlayer\ShimInclusionList\msedge.exe"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Explorer\Browser Helper Objects\{1FD49718-1D00-4B19-AF5F-070AF6D5D54C}"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Ext\PreApproved\{1FD49718-1D00-4B19-AF5F-070AF6D5D54C}"
 "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Microsoft Edge"
) do reg delete "%%~K" /f >>"%LOG%" 2>&1

rem -- Explicit Edge registry-value deletions, matching YAML operation: delete.
for %%V in (.html .htm .shtml .svg .webp .xhtml .xht .xml) do reg delete "HKCR\%%V\OpenWithProgIds" /v "MSEdgeHTM" /f >>"%LOG%" 2>&1
reg delete "HKCU\Software\RegisteredApplications" /v "Microsoft Edge" /f >>"%LOG%" 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\ApplicationAssociationToasts" /v "MSEdgeHTM_microsoft-edge" /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\EdgeUpdate" /v "IsEdgeStableUninstalled" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Internet Explorer\Capabilities\UrlAssociations" /v "https" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Internet Explorer\Capabilities\UrlAssociations" /v "http" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Internet Explorer\Main\EnterpriseMode" /v "MSEdgePath" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\ApplicationAssociationToasts" /v "MSEdgeHTM_microsoft-edge" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Media Center" /v "{3A84F9C2-6164-485C-A7D9-4B27F8AC009E}" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Ext\CLSID" /v "{1FD49718-1D00-4B19-AF5F-070AF6D5D54C}" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\PreviewHandlers" /v "{3A84F9C2-6164-485C-A7D9-4B27F8AC009E}" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\RegisteredApplications" /v "Microsoft Edge" /f >>"%LOG%" 2>&1
for %%V in (.html .htm .shtml .svg .webp .xhtml .xht .xml) do reg delete "HKCR\WOW6432Node\%%V\OpenWithProgIds" /v "MSEdgeHTM" /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate" /v "IsEdgeStableUninstalled" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Microsoft\Internet Explorer\Capabilities\UrlAssociations" /v "https" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Microsoft\Internet Explorer\Capabilities\UrlAssociations" /v "http" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Microsoft\Internet Explorer\Main\EnterpriseMode" /v "MSEdgePath" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\ApplicationAssociationToasts" /v "MSEdgeHTM_microsoft-edge" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Media Center" /v "{3A84F9C2-6164-485C-A7D9-4B27F8AC009E}" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Policies\Ext\CLSID" /v "{1FD49718-1D00-4B19-AF5F-070AF6D5D54C}" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\PreviewHandlers" /v "{3A84F9C2-6164-485C-A7D9-4B27F8AC009E}" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\WOW6432Node\RegisteredApplications" /v "Microsoft Edge" /f >>"%LOG%" 2>&1

rem -- Edge AppX and scheduled tasks
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p=@('*Edge.GameAssist*','*MicrosoftEdgeDevToolsClient*','*MicrosoftEdge.Stable*'); foreach($x in $p){Get-AppxPackage -AllUsers | Where-Object {$_.Name -like $x -or $_.PackageFamilyName -like $x} | ForEach-Object {try {Remove-AppxPackage -Package $_.PackageFullName -AllUsers -ErrorAction Stop}catch{}}; Get-AppxProvisionedPackage -Online | Where-Object {$_.DisplayName -like $x} | ForEach-Object {try {Remove-AppxProvisionedPackage -Online -PackageName $_.PackageName -ErrorAction Stop|Out-Null}catch{}}}; Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object {$_.TaskName -like '*MicrosoftEdgeUpdate*'} | Unregister-ScheduledTask -Confirm:$false -ErrorAction SilentlyContinue" >>"%LOG%" 2>&1
for %%K in (
 "HKLM\SOFTWARE\Microsoft\WindowsUpdate\Orchestrator\UScheduler_Oobe\DevHomeUpdate"
 "HKLM\SOFTWARE\Microsoft\WindowsUpdate\Orchestrator\UScheduler_Oobe\EdgeUpdate"
 "HKLM\SOFTWARE\Microsoft\WindowsUpdate\Orchestrator\UScheduler_Oobe\OutlookUpdate"
 "HKLM\SOFTWARE\Microsoft\WindowsUpdate\Orchestrator\UScheduler_Oobe\CrossDeviceUpdate"
) do reg delete "%%~K" /f >>"%LOG%" 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p='HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'; if(Test-Path $p){(Get-ItemProperty $p).PSObject.Properties | Where-Object {$_.Name -like 'MicrosoftEdge*'} | ForEach-Object {Remove-ItemProperty -Path $p -Name $_.Name -ErrorAction SilentlyContinue}}" >>"%LOG%" 2>&1
:DEBLOAT_NOEDGE

rem -- Save installed AppX package families before removals (source YAML oldpackages.txt behaviour)
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "(Get-AppxPackage).PackageFamilyName | Out-File (Join-Path ([Environment]::GetFolderPath('Windows')) 'oldpackages.txt') -Encoding utf8" >>"%LOG%" 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Get-Process -Name 'msteams*' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue" >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Communications" /v "ConfigureChatAutoInstall" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- AppX package removals from the YAML. Family patterns and app-name patterns are applied to installed and provisioned packages.
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$family=@('Microsoft.AVCEncoderVideoExtension*','Microsoft.AV1VideoExtension*','MicrosoftWindows.UndockedDevKit*','Microsoft.MPEG2VideoExtension*','Microsoft.ApplicationCompatibilityEnhancements*','Microsoft.Windows.StartMenuExperienceHost*','Microsoft.HEIFImageExtension*','Microsoft.HEVCVideoExtension*','Microsoft.VP9VideoExtensions*','MicrosoftTeams*','MSTeams*','*Microsoft.Copilot*','*StartExperiencesApp*','Clipchamp.Clipchamp*','Microsoft.WindowsTerminal*','MicrosoftWindows.LKG.AccountsService*','MicrosoftWindows.LKG.RulesEngine*','MicrosoftWindows.LKG.TwinSxS*','MicrosoftWindows.LKG.Search*','Microsoft.WebpImageExtension*','Microsoft.WebMediaExtensions*','Microsoft.RawImageExtension*','Microsoft.HEIFImageExtension*','*WidgetsPlatformRuntime*','*MicrosoftWindows.LKG.DesktopSpotlight*','Microsoft.Windows.AugLoop.CBS*','*MicrosoftWindows.LKG.IrisService*','*MicrosoftWindows.LKG.SpeechRuntime*','*ContentDeliveryManager*','*Microsoft.ECApp*','*Windows.CBSPreview*','*Tasbar*','*Microsoft.Lockapp*','*Microsoft.BioEnrollment*','*c5e2524a-ea46-4f67-841f-6a9465d9d515*','*F46D4000-FD22-4DB4-AC8E-4E1DDDE828FE*','*Microsoft.Windows.SecureAssessmentBrowser*','*Microsoft.Windows.AssignedAccessLockApp*','*NarratorQuickStart*','*Microsoft.AsyncTextService*','*XGpuEjectDialog*','*PeopleExperienceHost*','*MicrosoftWindows.Client.AIX*','*ParentalControls*','*Microsoft.Windows.CallingShellApp*','*MicrosoftWindows.CrossDevice*','OutlookForWindows*','MicrosoftCorporationII.QuickAssist*','Microsoft.ScreenSketch*','Disney.37853FC22B2CE*','SpotifyAB.SpotifyMusic*','Microsoft.549981C3F5F10*','microsoft.windowscommunicationsapps*','Microsoft.MSPaint*','Microsoft.Getstarted*','Microsoft.ZuneVideo*','MicrosoftCorporationII.MicrosoftFamily*','Microsoft.MixedReality.Portal*','Microsoft.Windows.DevHome*','Microsoft.BingWeather*','Microsoft.BingSearch*','Microsoft.Windows.Photos*','Microsoft.BingNews*','Microsoft.OutlookForWindows*','Microsoft.GetHelp*','Microsoft.Microsoft3DViewer*','Microsoft.MicrosoftOfficeHub*','Microsoft.MicrosoftSolitaireCollection*','Microsoft.MicrosoftStickyNotes*','Microsoft.Office.OneNote*','Microsoft.People*','Microsoft.PowerAutomateDesktop*','Microsoft.SkypeApp*','Microsoft.Todos*','Microsoft.WindowsAlarms*','Microsoft.WindowsCamera*','Microsoft.WindowsFeedbackHub*','Microsoft.WindowsMaps*','Microsoft.WindowsSoundRecorder*','Microsoft.*MicrosoftWindows.Client.AIX*','MicrosoftWindows.Client.CoreAI*','*Livtop*','*InpApp*','*Speion*','*Voiess*','*Filons*','MicrosoftWindows.Client.WebExperience*','*CredDialogHost*','*AsyncTextService*','*PinningConfirmationDialog*','*client.oobe*','*client.photon*','*OOBENetworkCaptivePortal*','*OOBENetworkConnectionFlow*','*CapturePicker*'); $apps=@('*CortanaUI*','*CortanaUIFullTrustApp*','*ScreenClipping*','*WindowsBackup*','*DesktopSpotlight*','*IrisService*','*CopilotNudges*','*CrossDeviceResume*','*FamilyValueProp*','*WebExperienceHost*','*PackageMetadata','*Global.AppListBackup*','*Global.DesktopStickerEditor*','*DesktopStickerEditorCentennial*','*Global.DesktopVisual*','*Global.LiveCaptionsDesktop*','*LogonWebHost*','*VisualAssist*','*Global.FeatureDiscoverability*','*Global.MicrosoftGraphRecentItemsManager*','*Global.PersonaCardManager*','*Global.RulesEngine*','*Global.WindowsMigration*','*MiniSearchUI*','*FESearchUI*','*Global.SpeechRecognizerExtension*','*Global.TwinSxS*','*Global.SpeechSynthesizerExtension*','*Global.ValueBanner*','*Global.WindowsPeopleExperience*','*Global.ExperienceExtensions*','*Global.WsxPackManager*','*Global.BackupBanner*','*Global.VoiceAccessHost*','*Global.VoiceAccessPlugin*','*CrossDeviceResumeApp*','*Global.DragTray*','*Global.LockCanvas*','*Global.WidgetDataModel*','*Global.WidgetPicker*','*Global.WidgetViewUWP*','*Global.WidgetViewWinUI3*','*Global.wsw*','*ActionRuntime*','*Global.ActionUI*','*Global.ActionUi.Common*','*SoftLanding*','*DiscoveryHub*','*DiscoveryHubWidgetHost*','*Global.PeopleExperiencePlatform*','*Global.PeopleWidget*','*Global.WindowsPersonaCard*','*Global.AccountDialog*','*Global.Accounts*','*SettingsModelService*','*Global.StartMenu*'); foreach($pat in $family){Get-AppxPackage -AllUsers | Where-Object {$_.PackageFamilyName -like $pat -or $_.Name -like $pat} | ForEach-Object {try {Remove-AppxPackage -Package $_.PackageFullName -AllUsers -ErrorAction Stop}catch{}}; Get-AppxProvisionedPackage -Online | Where-Object {$_.DisplayName -like $pat} | ForEach-Object {try {Remove-AppxProvisionedPackage -Online -PackageName $_.PackageName -ErrorAction Stop|Out-Null}catch{}}}; foreach($pat in $apps){Get-AppxPackage -AllUsers | Where-Object {$_.Name -like $pat -or $_.PackageFamilyName -like $pat} | ForEach-Object {try {Remove-AppxPackage -Package $_.PackageFullName -AllUsers -ErrorAction Stop}catch{}}; Get-AppxProvisionedPackage -Online | Where-Object {$_.DisplayName -like $pat} | ForEach-Object {try {Remove-AppxProvisionedPackage -Online -PackageName $_.PackageName -ErrorAction Stop|Out-Null}catch{}}}; foreach($n in @('Microsoft.YourPhone*','MicrosoftTeams*','Microsoft.Windows.DevHome*','MicrosoftWindows.CrossDevice*')){Get-AppxPackage -AllUsers -Name $n | ForEach-Object {try {Remove-AppxPackage -Package $_.PackageFullName -AllUsers -ErrorAction Stop}catch{}}; Get-AppxProvisionedPackage -Online | Where-Object {$_.DisplayName -like $n} | ForEach-Object {try {Remove-AppxProvisionedPackage -Online -PackageName $_.PackageName -ErrorAction Stop|Out-Null}catch{}}}; $w=[Environment]::GetFolderPath('Windows'); $old=Join-Path $w 'oldpackages.txt'; if(Test-Path $old){$before=Get-Content $old; $after=(Get-AppxPackage).PackageFamilyName; Compare-Object -ReferenceObject $before -DifferenceObject $after | Where-Object {$_.SideIndicator -eq '<='} | ForEach-Object {New-Item -Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Appx\AppxAllUserStore\Deprovisioned' -Name $_.InputObject -Force -ErrorAction SilentlyContinue|Out-Null}; Remove-Item $old -Force -ErrorAction SilentlyContinue}" >>"%LOG%" 2>&1

rem -- Clear cache for the four package name patterns in YAML.
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p=@('*MicrosoftWindows.Client.CBS*','*Microsoft.Windows.Search*','*Microsoft.Windows.SecHealthUI*','*StartMenuExperienceHost*'); foreach($x in $p){Get-AppxPackage -AllUsers | Where-Object {$_.Name -like $x} | ForEach-Object {$d=Join-Path $env:LOCALAPPDATA ('Packages\'+$_.PackageFamilyName); foreach($r in @('AC\INetCache','TempState','LocalCache')){$q=Join-Path $d $r; if(Test-Path $q){Remove-Item $q -Recurse -Force -ErrorAction SilentlyContinue}}}}" >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications\MicrosoftWindows.Client.CBS_cw5n1h2txyewy" /v "Disabled" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications\MicrosoftWindows.Client.CBS_cw5n1h2txyewy" /v "DisabledByUser" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1

echo [Debloat] completed >>"%LOG%"
echo Debloat section complete. A restart is recommended.
exit /b 0

:SECURITY
cls
echo [4/4] Applying 02-security.yml...
echo WARNING: This removes Defender components and disables UAC. This is a major security reduction.
echo It can leave the PC less protected and can break Windows Security and servicing.
choice /c YN /n /m "Type Y to continue with Defender removal and UAC disable? [Y/N] "
if errorlevel 2 exit /b 0
echo [Security] %DATE% %TIME%>>"%LOG%"

rem -- Stop processes named in YAML (best effort).
for %%P in (NisSrv SecurityHealthHost SecurityHealthService SecurityHealthSystray SkypeBackgroundHost MsMpEng msiexec smartscreen) do taskkill /f /im "%%P.exe" >>"%LOG%" 2>&1

rem -- Remove selected Security Health AppX packages.
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p=@('*SecHealthUI*','Microsoft.Windows.Apprep.ChxApp*'); foreach($x in $p){Get-AppxPackage -AllUsers | Where-Object {$_.PackageFamilyName -like $x -or $_.Name -like $x} | ForEach-Object {try {Remove-AppxPackage -Package $_.PackageFullName -AllUsers -ErrorAction Stop}catch{}}; Get-AppxProvisionedPackage -Online | Where-Object {$_.DisplayName -like $x} | ForEach-Object {try {Remove-AppxProvisionedPackage -Online -PackageName $_.PackageName -ErrorAction Stop|Out-Null}catch{}}}" >>"%LOG%" 2>&1

rem -- Defender / SmartScreen policy values from YAML.
reg add "HKLM\SOFTWARE\Policies\Microsoft\Microsoft Antimalware\Real-Time Protection" /v "DisableScanOnRealtimeEnable" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Microsoft Antimalware\Real-Time Protection" /v "DisableOnAccessProtection" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows Defender\Real-Time Protection" /v "DisableScanOnRealtimeEnable" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows Defender\Real-Time Protection" /v "DisableBehaviorMonitoring" /t REG_DWORD /d 1 /f >>"%LOG%" 2>&1
reg add "HKLM\Software\Policies\Microsoft\MicrosoftEdge\PhishingFilter" /v "EnabledV9" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\Software\Policies\Microsoft\Windows\System" /v "EnableSmartScreen" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

rem -- Delete Defender and security service registry keys as requested by YAML.
for %%K in (
 "HKLM\SYSTEM\CurrentControlSet\Services\Sense"
 "HKLM\SYSTEM\CurrentControlSet\Services\WinDefend"
 "HKLM\SYSTEM\CurrentControlSet\Services\MsSecCore"
 "HKLM\SYSTEM\CurrentControlSet\Services\wscsvc"
 "HKLM\SYSTEM\CurrentControlSet\Services\WdFilter"
 "HKLM\SYSTEM\CurrentControlSet\Services\WdBoot"
 "HKLM\SYSTEM\CurrentControlSet\Services\WdNisDrv"
 "HKLM\SYSTEM\CurrentControlSet\Services\WdNisSvc"
 "HKLM\SYSTEM\CurrentControlSet\Services\MsSecWfp"
 "HKLM\SYSTEM\CurrentControlSet\Services\MsSecFlt"
 "HKLM\SYSTEM\CurrentControlSet\Services\wtd"
 "HKLM\SYSTEM\CurrentControlSet\Services\webthreatdefusersvc"
 "HKLM\SYSTEM\CurrentControlSet\Services\webthreatdefsvc"
 "HKLM\SYSTEM\CurrentControlSet\Services\SecurityHealthService"
) do reg delete "%%~K" /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\WTDS\Components" /v "ServiceEnabled" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Edge" /v "SmartScreenEnabled" /t REG_SZ /d "0" /f >>"%LOG%" 2>&1
reg add "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\AppHost" /v "EnableWebContentEvaluation" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer" /v "SmartScreenEnabled" /t REG_SZ /d "Off" /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows Defender\Spynet" /v "SubmitSamplesConsent" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows Defender\Spynet" /v "SpyNetReporting" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run" /v "SecurityHealth" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run" /v "WindowsDefender" /f >>"%LOG%" 2>&1

rem -- Delete the listed Defender/security files and directories. Best effort; protected files may resist deletion.
for %%P in (
 "%SystemRoot%\System32\SecurityHealthSystray.exe"
 "%SystemRoot%\System32\SecurityHealthService.exe"
 "%SystemRoot%\System32\SecurityHealthAgent.dll"
 "%SystemRoot%\System32\SecurityHealthHost.exe"
 "%SystemRoot%\System32\SecurityHealthCore.dll"
 "%SystemRoot%\System32\SecurityHealthProxyStub.dll"
 "%SystemRoot%\System32\SecurityHealthUdk.dll"
 "%ProgramW6432%\Windows Defender"
 "%ProgramData%\Microsoft\Windows Defender"
 "%ProgramFiles(x86)%\Windows Defender"
 "%SystemRoot%\System32\drivers\WdNisDrv.sys"
 "%ProgramW6432%\Windows Defender Advanced Threat Protection"
 "%SystemDrive%\ProgramData\Microsoft\Windows Defender Advanced Threat Protection"
 "%ProgramW6432%\Microsoft Update Health Tools"
 "%ProgramW6432%\PCHealthCheck"
 "%SystemRoot%\System32\smartscreen.exe"
 "%SystemRoot%\System32\smartscreenps.dll"
) do if exist "%%~P" (
  takeown /f "%%~P" /r /d Y >>"%LOG%" 2>&1
  icacls "%%~P" /grant Administrators:F /t /c >>"%LOG%" 2>&1
  if exist "%%~P\." (rd /s /q "%%~P" >>"%LOG%" 2>&1) else del /f /q "%%~P" >>"%LOG%" 2>&1
)

rem -- Delete these update-health component keys, matching YAML !registryKey actions.
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\UpdateHealthTools" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\rempl" /f >>"%LOG%" 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\CloudManagedUpdate" /f >>"%LOG%" 2>&1

rem -- Delete Defender scheduled tasks.
for %%T in (
 "\Microsoft\Windows\Windows Defender\Windows Defender Cache Maintenance"
 "\Microsoft\Windows\Windows Defender\Windows Defender Cleanup"
 "\Microsoft\Windows\Windows Defender\Windows Defender Scheduled Scan"
 "\Microsoft\Windows\Windows Defender\Windows Defender Verification"
) do schtasks.exe /Delete /TN "%%~T" /F >>"%LOG%" 2>&1

rem -- Remove Defender shell extensions (explicit delete operations).
for %%K in (
 "HKLM\SOFTWARE\Classes\*\ShellEx\ContextMenuHandlers\EPP"
 "HKLM\SOFTWARE\Classes\Drive\ShellEx\ContextMenuHandlers\EPP"
 "HKLM\SOFTWARE\Classes\Directory\ShellEx\ContextMenuHandlers\EPP"
) do reg delete "%%~K" /f >>"%LOG%" 2>&1
DISM.exe /Online /Disable-Feature /FeatureName:"Windows-Defender-Default-Definitions" /NoRestart >>"%LOG%" 2>&1

rem -- Disable UAC and the luafv driver as in YAML. A reboot is required for full effect.
sc.exe config luafv start= disabled >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v "EnableLUA" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v "PromptOnSecureDesktop" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v "ConsentPromptBehaviorAdmin" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v "ValidateAdminCodeSignatures" /t REG_DWORD /d 0 /f >>"%LOG%" 2>&1

echo [Security] completed >>"%LOG%"
echo Security section complete. Reboot required; Windows protections have been disabled/removed.
exit /b 0

:FINISH
echo.
echo All selected sections have finished. Review:
echo %LOG%
echo A reboot is recommended after applying system, task, feature, or security changes.
pause
exit /b 0