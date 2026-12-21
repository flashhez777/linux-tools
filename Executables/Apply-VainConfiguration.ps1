# VAIN Playbook 01-setup and common 03-apps conversion; unsafe legacy 06-performance is superseded.
# Generated from flashhez/Vain-Playbook revision df70492bafc522c6adbfa1f077ec2e26d43cb038.
# Mutually exclusive optional browser-install and browser-specific taskbar blocks are
# excluded until a browser choice is made.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$AssetDirectory,
    [Parameter(Mandatory=$true)][string]$WallpaperPath
)
$ErrorActionPreference = 'Continue'
$ConfirmPreference = 'None'
$PSDefaultParameterValues['*:Confirm'] = $false
$script:Applied=0
$script:Failed=0
$script:Skipped=0
$script:PowerPlanFailed = $false
try { $BuildNumber=[int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuildNumber } catch { $BuildNumber=0 }
$RegistryActionsJson = @'
[{"Group":"01-setup","Path":"HKLM\\SYSTEM\\CurrentControlSet\\Control\\CI\\Policy","Name":"VerifiedAndReputablePolicyState","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize","Name":"SystemUsesLightTheme","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize","Name":"AppsUseLightTheme","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKLM\\SOFTWARE\\Microsoft\\PowerShell\\1\\ShellIds\\Microsoft.PowerShell","Name":"ExecutionPolicy","Type":"REG_SZ","Data":"Unrestricted","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\PowerShell\\ModuleLogging","Name":"EnableModuleLogging","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\PowerShell\\ScriptBlockLogging","Name":"EnableScriptBlockLogging","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\PowerShell\\ScriptBlockLogging","Name":"EnableScriptBlockInvocationLogging","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCR\\Microsoft.PowerShellScript.1\\Shell","Name":"","Type":"REG_SZ","Data":"Open","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCR\\Microsoft.PowerShellScript.1\\Shell\\Open\\Command","Name":"","Type":"REG_EXPAND_SZ","Data":"\"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCR\\Microsoft.PowerShellScript.1\\Shell\\RunAs","Name":"HasLUAShield","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCR\\Microsoft.PowerShellScript.1\\Shell\\RunAs\\Command","Name":"","Type":"REG_EXPAND_SZ","Data":"\"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCR\\.psm1","Name":"","Type":"REG_SZ","Data":"Microsoft.PowerShellModule.1","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCR\\Microsoft.PowerShellModule.1\\Shell","Name":"","Type":"REG_SZ","Data":"Open","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\userNotificationListener","Name":"Value","Type":"REG_SZ","Data":"Deny","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\PushNotifications","Name":"ToastEnabled","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\CurrentVersion\\PushNotifications","Name":"NoCloudApplicationNotification","Type":"REG_DWORD","Data":"1","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"ShowSyncProviderNotifications","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Notifications\\Settings","Name":"NOC_GLOBAL_SETTING_ALLOW_NOTIFICATION_SOUND","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Notifications\\Settings","Name":"NOC_GLOBAL_SETTING_ALLOW_CRITICAL_TOASTS_ABOVE_LOCK","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"01-setup","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Notifications\\Settings","Name":"NOC_GLOBAL_SETTING_ALLOW_TOASTS_ABOVE_LOCK","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\7-Zip\\FM\\Columns","Name":"RootFolder","Type":"REG_BINARY","Data":"0100000000000000010000000400000001000000a0000000","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\7-Zip\\Options","Name":"ContextMenu","Type":"REG_DWORD","Data":"4903","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\7-Zip\\Options","Name":"ElimDupExtract","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.001","Name":"","Type":"REG_SZ","Data":"7-Zip.001","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.7z","Name":"","Type":"REG_SZ","Data":"7-Zip.7z","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.apfs","Name":"","Type":"REG_SZ","Data":"7-Zip.apfs","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.arj","Name":"","Type":"REG_SZ","Data":"7-Zip.arj","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.bz2","Name":"","Type":"REG_SZ","Data":"7-Zip.bz2","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.bzip2","Name":"","Type":"REG_SZ","Data":"7-Zip.bzip2","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.cab","Name":"","Type":"REG_SZ","Data":"7-Zip.cab","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.cpio","Name":"","Type":"REG_SZ","Data":"7-Zip.cpio","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.deb","Name":"","Type":"REG_SZ","Data":"7-Zip.deb","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.dmg","Name":"","Type":"REG_SZ","Data":"7-Zip.dmg","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.esd","Name":"","Type":"REG_SZ","Data":"7-Zip.esd","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.fat","Name":"","Type":"REG_SZ","Data":"7-Zip.fat","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.gz","Name":"","Type":"REG_SZ","Data":"7-Zip.gz","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.gzip","Name":"","Type":"REG_SZ","Data":"7-Zip.gzip","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.hfs","Name":"","Type":"REG_SZ","Data":"7-Zip.hfs","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.iso","Name":"","Type":"REG_SZ","Data":"7-Zip.iso","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.lha","Name":"","Type":"REG_SZ","Data":"7-Zip.lha","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.lzh","Name":"","Type":"REG_SZ","Data":"7-Zip.lzh","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.lzma","Name":"","Type":"REG_SZ","Data":"7-Zip.lzma","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.ntfs","Name":"","Type":"REG_SZ","Data":"7-Zip.ntfs","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.rar","Name":"","Type":"REG_SZ","Data":"7-Zip.rar","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.rpm","Name":"","Type":"REG_SZ","Data":"7-Zip.rpm","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.squashfs","Name":"","Type":"REG_SZ","Data":"7-Zip.squashfs","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.swm","Name":"","Type":"REG_SZ","Data":"7-Zip.swm","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.tar","Name":"","Type":"REG_SZ","Data":"7-Zip.tar","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.taz","Name":"","Type":"REG_SZ","Data":"7-Zip.taz","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.tbz","Name":"","Type":"REG_SZ","Data":"7-Zip.tbz","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.tbz2","Name":"","Type":"REG_SZ","Data":"7-Zip.tbz2","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.tgz","Name":"","Type":"REG_SZ","Data":"7-Zip.tgz","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.tpz","Name":"","Type":"REG_SZ","Data":"7-Zip.tpz","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.txz","Name":"","Type":"REG_SZ","Data":"7-Zip.txz","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.vhd","Name":"","Type":"REG_SZ","Data":"7-Zip.vhd","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.wim","Name":"","Type":"REG_SZ","Data":"7-Zip.wim","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.xar","Name":"","Type":"REG_SZ","Data":"7-Zip.xar","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.xz","Name":"","Type":"REG_SZ","Data":"7-Zip.xz","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.z","Name":"","Type":"REG_SZ","Data":"7-Zip.z","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\.zip","Name":"","Type":"REG_SZ","Data":"7-Zip.zip","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.001","Name":"","Type":"REG_SZ","Data":"001 Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.001\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,9","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.001\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.001\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.001\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.7z","Name":"","Type":"REG_SZ","Data":"7z Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.7z\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.7z\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.7z\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.7z\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.apfs","Name":"","Type":"REG_SZ","Data":"apfs Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.apfs\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,25","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.apfs\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.apfs\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.apfs\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.arj","Name":"","Type":"REG_SZ","Data":"arj Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.arj\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,4","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.arj\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.arj\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.arj\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bz2","Name":"","Type":"REG_SZ","Data":"bz2 Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bz2\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,2","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bz2\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bz2\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bz2\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bzip2","Name":"","Type":"REG_SZ","Data":"bzip2 Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bzip2\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,2","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bzip2\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bzip2\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.bzip2\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cab","Name":"","Type":"REG_SZ","Data":"cab Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cab\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,7","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cab\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cab\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cab\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cpio","Name":"","Type":"REG_SZ","Data":"cpio Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cpio\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,12","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cpio\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cpio\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.cpio\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.deb","Name":"","Type":"REG_SZ","Data":"deb Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.deb\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,11","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.deb\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.deb\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.deb\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.dmg","Name":"","Type":"REG_SZ","Data":"dmg Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.dmg\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,17","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.dmg\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.dmg\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.dmg\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.esd","Name":"","Type":"REG_SZ","Data":"esd Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.esd\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,15","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.esd\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.esd\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.esd\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.fat","Name":"","Type":"REG_SZ","Data":"fat Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.fat\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,21","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.fat\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.fat\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.fat\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gz","Name":"","Type":"REG_SZ","Data":"gz Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gz\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,14","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gz\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gz\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gz\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gzip","Name":"","Type":"REG_SZ","Data":"gzip Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gzip\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,14","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gzip\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gzip\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.gzip\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.hfs","Name":"","Type":"REG_SZ","Data":"hfs Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.hfs\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,18","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.hfs\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.hfs\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.hfs\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.iso","Name":"","Type":"REG_SZ","Data":"iso Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.iso\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,8","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.iso\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.iso\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.iso\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lha","Name":"","Type":"REG_SZ","Data":"lha Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lha\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,6","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lha\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lha\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lha\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzh","Name":"","Type":"REG_SZ","Data":"lzh Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzh\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,6","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzh\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzh\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzh\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzma","Name":"","Type":"REG_SZ","Data":"lzma Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzma\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,16","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzma\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzma\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.lzma\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.ntfs","Name":"","Type":"REG_SZ","Data":"ntfs Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.ntfs\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,22","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.ntfs\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.ntfs\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.ntfs\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rar","Name":"","Type":"REG_SZ","Data":"rar Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rar\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,3","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rar\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rar\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rar\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rpm","Name":"","Type":"REG_SZ","Data":"rpm Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rpm\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,10","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rpm\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rpm\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.rpm\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.squashfs","Name":"","Type":"REG_SZ","Data":"squashfs Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.squashfs\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,24","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.squashfs\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.squashfs\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.squashfs\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.swm","Name":"","Type":"REG_SZ","Data":"swm Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.swm\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,15","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.swm\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.swm\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.swm\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tar","Name":"","Type":"REG_SZ","Data":"tar Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tar\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,13","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tar\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tar\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tar\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.taz","Name":"","Type":"REG_SZ","Data":"taz Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.taz\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,5","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.taz\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.taz\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.taz\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz","Name":"","Type":"REG_SZ","Data":"tbz Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz2","Name":"","Type":"REG_SZ","Data":"tbz2 Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz2\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,2","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz2\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz2\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz2\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,2","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tbz\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tgz","Name":"","Type":"REG_SZ","Data":"tgz Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tgz\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,14","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tgz\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tgz\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tgz\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tpz","Name":"","Type":"REG_SZ","Data":"tpz Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tpz\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,14","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tpz\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tpz\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.tpz\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.txz","Name":"","Type":"REG_SZ","Data":"txz Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.txz\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,23","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.txz\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.txz\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.txz\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.vhd","Name":"","Type":"REG_SZ","Data":"vhd Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.vhd\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,20","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.vhd\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.vhd\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.vhd\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.wim","Name":"","Type":"REG_SZ","Data":"wim Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.wim\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,15","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.wim\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.wim\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.wim\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xar","Name":"","Type":"REG_SZ","Data":"xar Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xar\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,19","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xar\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xar\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xar\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xz","Name":"","Type":"REG_SZ","Data":"xz Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xz\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,23","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xz\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xz\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.xz\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.z","Name":"","Type":"REG_SZ","Data":"z Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.z\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,5","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.z\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.z\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.z\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.zip","Name":"","Type":"REG_SZ","Data":"zip Archive","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.zip\\DefaultIcon","Name":"","Type":"REG_SZ","Data":"C:\\Program Files\\7-Zip\\7z.dll,1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.zip\\shell","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.zip\\shell\\open","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Classes\\7-Zip.zip\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\Applications\\7zFM.exe\\shell\\open\\command","Name":"","Type":"REG_SZ","Data":"\"C:\\Program Files\\7-Zip\\7zFM.exe\" \"%1\"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\*\\OpenWithList\\7zFM.exe","Name":"","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Search","Name":"BingSearchEnabled","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\SearchSettings","Name":"IsAADCloudSearchEnabled","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\SearchSettings","Name":"IsDeviceSearchHistoryEnabled","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\SearchSettings","Name":"IsMSACloudSearchEnabled","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\SearchSettings","Name":"SafeSearchMode","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\Windows Search","Name":"ConnectedSearchUseWeb","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\Windows Search","Name":"DisableWebSearch","Type":"REG_DWORD","Data":"1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\Windows Search","Name":"EnableDynamicContentInWSB","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\SOFTWARE\\Policies\\Microsoft\\Windows\\Explorer","Name":"DisableSearchBoxSuggestions","Type":"REG_DWORD","Data":"1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Search","Name":"SearchboxTaskbarMode","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\SearchSettings","Name":"IsDynamicSearchBoxEnabled","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer","Name":"NoStartMenuMFUprogramsList","Type":"REG_DWORD","Data":"1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\Explorer","Name":"ShowOrHideMostUsedApps","Type":"REG_DWORD","Data":"2","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\Explorer","Name":"HideRecentlyAddedApps","Type":"REG_DWORD","Data":"1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\Explorer","Name":"HideRecommendedPersonalizedSites","Type":"REG_DWORD","Data":"1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\System","Name":"HideFastUserSwitching","Type":"REG_DWORD","Data":"1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"Start_IrisRecommendations","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"Start_AccountNotifications","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer","Name":"NoNetworkConnections","Type":"REG_DWORD","Data":"1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\Applications\\notepad.exe","Name":"NoOpenWith","Type":null,"Data":null,"BuildMin":null,"Operation":"delete"},{"Group":"03-apps","Path":"HKCR\\Applications\\notepad.exe\\DefaultIcon","Name":"","Type":"REG_EXPAND_SZ","Data":"%SystemRoot%\\System32\\imageres.dll,-102","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\SOFTWARE\\Microsoft\\Notepad","Name":"ShowStoreBanner","Type":"REG_DWORD","Data":"0","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCU\\SOFTWARE\\Microsoft\\Notepad","Name":"fWrapAround","Type":"REG_DWORD","Data":"1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\.txt\\ShellNew","Name":"ItemName","Type":"REG_EXPAND_SZ","Data":"@%SystemRoot%\\System32\\notepad.exe,-470","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\.txt\\ShellNew","Name":"NullFile","Type":"REG_SZ","Data":"","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\txtfilelegacy","Name":"","Type":"REG_SZ","Data":"Text Document","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\txtfilelegacy","Name":"EditFlags","Type":"REG_DWORD","Data":"2162688","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\txtfilelegacy","Name":"FriendlyTypeName","Type":"REG_EXPAND_SZ","Data":"@%SystemRoot%\\System32\\notepad.exe,-469","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\txtfilelegacy\\DefaultIcon","Name":"","Type":"REG_EXPAND_SZ","Data":"%SystemRoot%\\System32\\imageres.dll,-102","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\txtfilelegacy\\Shell\\Open\\Command","Name":"","Type":"REG_EXPAND_SZ","Data":"%SystemRoot%\\System32\\notepad.exe %1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inifile","Name":"","Type":"REG_SZ","Data":"Configuration Settings","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inifile","Name":"EditFlags","Type":"REG_DWORD","Data":"2097152","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inifile","Name":"FriendlyTypeName","Type":"REG_SZ","Data":"@%SystemRoot%\\System32\\shell32.dll,-10151","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inifile\\DefaultIcon","Name":"","Type":"REG_EXPAND_SZ","Data":"%SystemRoot%\\System32\\imageres.dll,-69","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inifile\\Shell\\Edit\\Command","Name":"","Type":"REG_EXPAND_SZ","Data":"%SystemRoot%\\System32\\notepad.exe %1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inifile\\Shell\\Open\\Command","Name":"","Type":"REG_EXPAND_SZ","Data":"%SystemRoot%\\System32\\notepad.exe %1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\.ini","Name":"","Type":"REG_SZ","Data":"inifile","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inffile","Name":"","Type":"REG_SZ","Data":"Setup Information","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inffile","Name":"FriendlyTypeName","Type":"REG_EXPAND_SZ","Data":"@%SystemRoot%\\System32\\setupapi.dll,-2000","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inffile\\DefaultIcon","Name":"","Type":"REG_EXPAND_SZ","Data":"%SystemRoot%\\System32\\imageres.dll,-69","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\inffile\\Shell\\Open\\Command","Name":"","Type":"REG_EXPAND_SZ","Data":"%SystemRoot%\\System32\\notepad.exe %1","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\.inf","Name":"","Type":"REG_SZ","Data":"inffile","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\.log","Name":"","Type":"REG_SZ","Data":"txtfilelegacy","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\.scp","Name":"","Type":"REG_SZ","Data":"txtfilelegacy","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\.wtx","Name":"","Type":"REG_SZ","Data":"txtfilelegacy","BuildMin":null,"Operation":"set"},{"Group":"03-apps","Path":"HKCR\\Microsoft.PowerShellScript.1\\Shell\\Edit\\Command","Name":"","Type":"REG_SZ","Data":"\"C:\\Windows\\System32\\notepad.exe\" \"%1\"","BuildMin":null,"Operation":"set"}]
'@
$RegistryKeyActionsJson = @'
[{"Group":"01-setup","Path":"HKCR\\.psm1\\OpenWithProgids","Operation":"add"},{"Group":"01-setup","Path":"HKCR\\.ps1\\OpenWithProgids","Operation":"add"},{"Group":"03-apps","Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Taskband","Operation":"add"},{"Group":"03-apps","Path":"HKCR\\*\\OpenWithList\\notepad.exe","Operation":"add"}]
'@
$RegistryActions = ConvertFrom-Json -InputObject $RegistryActionsJson
$RegistryKeyActions = ConvertFrom-Json -InputObject $RegistryKeyActionsJson

function Get-VainRegistryHive {
    param([string]$Name)
    switch ($Name.ToUpperInvariant()) {
        {$_ -in @('HKLM','HKEY_LOCAL_MACHINE')} { return [Microsoft.Win32.Registry]::LocalMachine }
        {$_ -in @('HKCU','HKEY_CURRENT_USER')} { return [Microsoft.Win32.Registry]::CurrentUser }
        {$_ -in @('HKCR','HKEY_CLASSES_ROOT')} { return [Microsoft.Win32.Registry]::ClassesRoot }
        {$_ -in @('HKU','HKEY_USERS')} { return [Microsoft.Win32.Registry]::Users }
        {$_ -in @('HKCC','HKEY_CURRENT_CONFIG')} { return [Microsoft.Win32.Registry]::CurrentConfig }
        default { throw "Unsupported registry hive: $Name" }
    }
}

function Invoke-VainRegistryKeyAction {
    param($Action)
    $parts = $Action.Path -split '\\', 2
    $hive = Get-VainRegistryHive $parts[0]
    $subPath = if ($parts.Count -gt 1) { $parts[1] } else { '' }
    if (-not $subPath) { throw 'Refusing to change an entire registry hive.' }
    if ($Action.Operation -eq 'delete') {
        $separator = $subPath.LastIndexOf('\')
        if ($separator -lt 0) { $parent = $hive; $leaf = $subPath }
        else { $parent = $hive.OpenSubKey($subPath.Substring(0,$separator),$true); $leaf = $subPath.Substring($separator+1) }
        if ($parent) {
            try { $parent.DeleteSubKeyTree($leaf,$false) }
            finally { if ($parent -ne $hive) { $parent.Dispose() } }
        }
    } else {
        $key = $hive.CreateSubKey($subPath)
        if ($key) { $key.Dispose() }
    }
}

function Convert-VainRegistryData {
    param($Action)
    switch ($Action.Type) {
        'REG_SZ' { return [string]$Action.Data }
        'REG_EXPAND_SZ' { return [string]$Action.Data }
        'REG_DWORD' {
            $number = [uint32]::Parse([string]$Action.Data,[Globalization.CultureInfo]::InvariantCulture)
            return [BitConverter]::ToInt32([BitConverter]::GetBytes($number),0)
        }
        'REG_QWORD' { return [long]::Parse([string]$Action.Data,[Globalization.CultureInfo]::InvariantCulture) }
        'REG_BINARY' {
            $hex = ([string]$Action.Data) -replace '\s',''
            if (($hex.Length % 2) -ne 0) { throw "Invalid REG_BINARY hex: $($Action.Path)" }
            $bytes = New-Object byte[] ($hex.Length / 2)
            for ($i=0; $i -lt $bytes.Length; $i++) { $bytes[$i] = [Convert]::ToByte($hex.Substring($i*2,2),16) }
            return ,$bytes
        }
        'REG_MULTI_SZ' { return ([string]$Action.Data).Split('|') }
        'REG_NONE' { return [byte[]]@() }
        default { throw "Unsupported registry type: $($Action.Type)" }
    }
}

function Invoke-VainRegistryValueAction {
    param($Action)
    if ($Action.BuildMin -and $BuildNumber -lt [int]$Action.BuildMin) { $script:Skipped++; return }
    $parts = $Action.Path -split '\\', 2
    $hive = Get-VainRegistryHive $parts[0]
    $subPath = if ($parts.Count -gt 1) { $parts[1] } else { '' }
    $key = $null
    try {
        $key = if ($subPath) { $hive.CreateSubKey($subPath) } else { $hive }
        if (-not $key) { throw "Could not open registry key: $($Action.Path)" }
        $name = [string]$Action.Name
        if ($Action.Operation -eq 'delete') {
            $key.DeleteValue($name,$false)
        } else {
            $value = Convert-VainRegistryData $Action
            $kind = [Microsoft.Win32.RegistryValueKind]::String
            switch ($Action.Type) {
                'REG_SZ' { $kind = [Microsoft.Win32.RegistryValueKind]::String }
                'REG_EXPAND_SZ' { $kind = [Microsoft.Win32.RegistryValueKind]::ExpandString }
                'REG_DWORD' { $kind = [Microsoft.Win32.RegistryValueKind]::DWord }
                'REG_QWORD' { $kind = [Microsoft.Win32.RegistryValueKind]::QWord }
                'REG_BINARY' { $kind = [Microsoft.Win32.RegistryValueKind]::Binary }
                'REG_MULTI_SZ' { $kind = [Microsoft.Win32.RegistryValueKind]::MultiString }
                'REG_NONE' { $kind = [Microsoft.Win32.RegistryValueKind]::None }
            }
            $key.SetValue($name,$value,$kind)
        }
        $script:Applied++
    } catch {
        $script:Failed++
        Write-Warning ("Registry operation failed [{0}] {1}\{2}: {3}" -f $Action.Group,$Action.Path,$Action.Name,$_.Exception.Message)
    } finally {
        if ($key -and $key -ne $hive) { $key.Dispose() }
    }
}


function Get-VainGitBlobSha1 {
    [CmdletBinding()]
    param([Parameter(Mandatory=$true)][byte[]]$Bytes)

    $header = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $Bytes.Length) + [char]0)
    $payload = New-Object byte[] ($header.Length + $Bytes.Length)
    [Array]::Copy($header,0,$payload,0,$header.Length)
    [Array]::Copy($Bytes,0,$payload,$header.Length,$Bytes.Length)
    $provider = [Security.Cryptography.SHA1]::Create()
    try {
        return [BitConverter]::ToString($provider.ComputeHash($payload)).Replace('-','').ToLowerInvariant()
    } finally {
        $provider.Dispose()
    }
}

function Get-VainPowerSchemeEntries {
    [CmdletBinding()]
    param([object[]]$Lines)

    $entries = @()
    $guidPattern = '[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}'
    $lambdaCharacter = [string][char]0x039B
    foreach ($line in $Lines) {
        $text = [string]$line
        $match = [regex]::Match($text,$guidPattern)
        if (-not $match.Success) { continue }

        $guid = $match.Value.ToLowerInvariant()
        $isActive = $text -match '\*\s*
        $schemeName = ($suffix -replace '^\(','') -replace '\)\s*\*?\s*$',''
        $schemeName = $schemeName.Trim()
        $normalizedName = [regex]::Replace($schemeName,'[^A-Za-z0-9\u039B]','').ToUpperInvariant()
        $isVain = $normalizedName -in @(
            'VAIN',
            'VAINV14',
            'VAINPLAYBOOK',
            ('V' + $lambdaCharacter + 'IN'),
            ('V' + $lambdaCharacter + 'INV14')
        )
        $entries += [pscustomobject]@{
            Guid = $guid
            Name = $schemeName
            IsActive = $isActive
            IsVain = $isVain
        }
    }
    return $entries
}

$powerPlan = Join-Path $AssetDirectory 'vain.pow'
$expectedPowerPlanGitSha1 = '5956fa3ec20035ce3e1506f4ba93c86b8942ed7c'
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $powerCfgPath = Join-Path $env:SystemRoot 'Sysnative\powercfg.exe'
} else {
    $powerCfgPath = Join-Path $env:SystemRoot 'System32\powercfg.exe'
}
$powerPlanImportDirectory = Join-Path $env:ProgramData 'Vain\PowerPlanImports'
$powerPlanGuidMarker = Join-Path $powerPlanImportDirectory 'active-vain-guid.txt'
$powerPlanImportFile = $null
$powerGuid = $null
$previousActiveGuid = $null
$existingVainGuid = $null
$importAttempted = $false
$importSucceeded = $false
$planListAvailable = $false
$knownVainGuids = @(
    '01010110-0110-0001-0110-100101101110',
    'e38432d7-2317-4218-8bd1-c13df3d06007'
)

if (Test-Path -LiteralPath $powerPlan -PathType Leaf) {
    try {
        if (-not (Test-Path -LiteralPath $powerCfgPath -PathType Leaf)) {
            throw ("powercfg.exe was not found at {0}." -f $powerCfgPath)
        }

        # Verify the canonical Vain-Playbook export before passing it to Windows.
        $powerPlan = (Resolve-Path -LiteralPath $powerPlan -ErrorAction Stop).Path
        $powerPlanBytes = [IO.File]::ReadAllBytes($powerPlan)
        if ($powerPlanBytes.Length -lt 1024) {
            throw 'vain.pow is unexpectedly small or truncated.'
        }
        $sourceSha1 = Get-VainGitBlobSha1 -Bytes $powerPlanBytes
        if ($sourceSha1 -ne $expectedPowerPlanGitSha1) {
            throw ("vain.pow Git blob SHA-1 mismatch. Expected {0}; got {1}." -f $expectedPowerPlanGitSha1,$sourceSha1)
        }

        if (-not (Test-Path -LiteralPath $powerPlanImportDirectory -PathType Container)) {
            New-Item -Path $powerPlanImportDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        }
        $powerPlanImportFile = Join-Path $powerPlanImportDirectory ('vain-' + [Guid]::NewGuid().ToString('N') + '.pow')
        [IO.File]::WriteAllBytes($powerPlanImportFile,$powerPlanBytes)
        $stagedBytes = [IO.File]::ReadAllBytes($powerPlanImportFile)
        $stagedSha1 = Get-VainGitBlobSha1 -Bytes $stagedBytes
        if ($stagedSha1 -ne $expectedPowerPlanGitSha1) {
            throw ("Staged vain.pow Git blob SHA-1 mismatch. Expected {0}; got {1}." -f $expectedPowerPlanGitSha1,$stagedSha1)
        }

        Write-Host ("Verified canonical VAIN power plan: {0} bytes; Git blob SHA-1 {1}." -f $stagedBytes.Length,$stagedSha1)

        # Enumerate registered schemes first. /getactivescheme fails on machines
        # where no scheme is currently active, but /list can still identify the
        # registered plans and its trailing '*' marks the active plan.
        $existingSchemes = @(& $powerCfgPath /list 2>&1)
        $listExitCode = $LASTEXITCODE
        if ($listExitCode -ne 0) {
            throw ("powercfg /list failed (exit {0}): {1}" -f $listExitCode,($existingSchemes -join ' '))
        }
        $planListAvailable = $true
        $entries = @(Get-VainPowerSchemeEntries -Lines $existingSchemes)
        $existingGuids = @($entries | ForEach-Object { $_.Guid })
        $activeEntries = @($entries | Where-Object { $_.IsActive })
        if ($activeEntries.Count -gt 1) {
            throw ("powercfg /list marked more than one scheme active: {0}" -f (($activeEntries | ForEach-Object { $_.Guid }) -join ', '))
        }
        if ($activeEntries.Count -eq 1) {
            $previousActiveGuid = [string]$activeEntries[0].Guid
        }

        # Cross-check with /getactivescheme when available. If Windows reports
        # no active plan, continue only because the successful /list inventory
        # independently confirms that there is no active '*' marker to preserve.
        $activeBefore = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeExitCode = $LASTEXITCODE
        $activeMatch = [regex]::Match(($activeBefore -join ' '),'(?i)[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
        if ($activeExitCode -eq 0) {
            if (-not $activeMatch.Success) {
                throw ("Could not identify the currently active power scheme: {0}" -f ($activeBefore -join ' '))
            }
            $reportedActiveGuid = $activeMatch.Value.ToLowerInvariant()
            if ($existingGuids -notcontains $reportedActiveGuid) {
                throw ("powercfg /getactivescheme reported {0}, but that GUID was not present in the successful /list inventory." -f $reportedActiveGuid)
            }
            if ($previousActiveGuid -and $previousActiveGuid -ne $reportedActiveGuid) {
                throw ("powercfg /getactivescheme reported {0}, but /list marked {1} as active." -f $reportedActiveGuid,$previousActiveGuid)
            }
            $previousActiveGuid = $reportedActiveGuid
        } elseif ($previousActiveGuid) {
            Write-Warning ("powercfg /getactivescheme failed (exit {0}); using the active marker from /list for rollback: {1}" -f $activeExitCode,($activeBefore -join ' '))
        } else {
            Write-Warning ("No active power scheme was reported; continuing without a rollback target. powercfg /getactivescheme exit {0}: {1}" -f $activeExitCode,($activeBefore -join ' '))
            Write-Host 'The imported VAIN plan will be activated; if setup fails after import, only the newly imported VAIN GUID will be removed.'
        }

        # Find one previous VAIN plan to replace. A saved GUID marker is the
        # strongest ownership signal; otherwise require exactly one VAIN name/GUID.
        $markerGuid = $null
            if (Test-Path -LiteralPath $powerPlanGuidMarker -PathType Leaf) {
                try {
                    $candidateMarker = ([IO.File]::ReadAllText($powerPlanGuidMarker)).Trim().ToLowerInvariant()
                    if ($candidateMarker -match '^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$' -and
                        $existingGuids -contains $candidateMarker) {
                        $markerGuid = $candidateMarker
                    }
                } catch {
                    Write-Warning ("Could not read the previous VAIN scheme marker: {0}" -f $_.Exception.Message)
                }
            }

            if ($markerGuid) {
                $existingVainGuid = $markerGuid
                Write-Host ("Previous VAIN scheme identified by marker: {0}" -f $existingVainGuid)
            } else {
                $vainCandidates = @($entries | Where-Object { $_.IsVain -or ($knownVainGuids -contains $_.Guid) })
                if ($vainCandidates.Count -eq 1) {
                    $existingVainGuid = [string]$vainCandidates[0].Guid
                    Write-Host ("Previous VAIN scheme identified: {0} ({1})" -f $existingVainGuid,$vainCandidates[0].Name)
                } elseif ($vainCandidates.Count -gt 1) {
                    $activeVainCandidates = @($vainCandidates | Where-Object { $_.Guid -eq $previousActiveGuid })
                    if ($activeVainCandidates.Count -eq 1) {
                        $existingVainGuid = [string]$activeVainCandidates[0].Guid
                        Write-Host ("Previous active VAIN scheme selected from multiple candidates: {0}" -f $existingVainGuid)
                    } else {
                        Write-Warning ("Multiple previous VAIN plans found; preserving them because their ownership is ambiguous: {0}" -f (($vainCandidates | ForEach-Object { $_.Guid }) -join ', '))
                    }
                }
            }
        } else {
            Write-Warning ("Could not list existing schemes before import (exit {0}); the new plan will still be imported, but no old scheme will be deleted: {1}" -f $listExitCode,($existingSchemes -join ' '))
        }

        # Use a new explicit GUID. This avoids locale-dependent parsing of the
        # import message and bypasses the unreliable local PowerSettings preflight.
        $powerGuid = [Guid]::NewGuid().ToString()
        $importAttempted = $true
        $importOutput = @(& $powerCfgPath /import $powerPlanImportFile $powerGuid 2>&1)
        $importExitCode = $LASTEXITCODE
        if ($importExitCode -ne 0) {
            throw ("powercfg /import failed (exit {0}): {1}" -f $importExitCode,($importOutput -join ' '))
        }
        $importSucceeded = $true

        $renameOutput = @(& $powerCfgPath /changename $powerGuid 'VAIN Playbook' 2>&1)
        if ($LASTEXITCODE -ne 0) {
            Write-Warning ("Imported VAIN plan but could not set its display name: {0}" -f ($renameOutput -join ' '))
        }

        $activateOutput = @(& $powerCfgPath /setactive $powerGuid 2>&1)
        $activateExitCode = $LASTEXITCODE
        if ($activateExitCode -ne 0) {
            throw ("powercfg /setactive failed for {0} (exit {1}): {2}" -f $powerGuid,$activateExitCode,($activateOutput -join ' '))
        }

        $activeAfter = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeAfterExitCode = $LASTEXITCODE
        if ($activeAfterExitCode -ne 0 -or -not (($activeAfter -join ' ') -match [regex]::Escape($powerGuid))) {
            throw ("Could not verify that VAIN scheme {0} is active: {1}" -f $powerGuid,($activeAfter -join ' '))
        }

        $markerTemporary = $powerPlanGuidMarker + '.tmp'
        [IO.File]::WriteAllText($markerTemporary,$powerGuid,[Text.Encoding]::ASCII)
        Move-Item -LiteralPath $markerTemporary -Destination $powerPlanGuidMarker -Force -ErrorAction Stop
        Write-Host ("VAIN Playbook imported and activated successfully. GUID={0}" -f $powerGuid)

        # Only remove the previous VAIN scheme, and only after the new scheme
        # is active and its marker is safely written. Keep Windows/OEM/custom plans.
        if ($existingVainGuid -and $existingVainGuid -ne $powerGuid) {
            $deleteOutput = @(& $powerCfgPath /delete $existingVainGuid 2>&1)
            $deleteExitCode = $LASTEXITCODE
            if ($deleteExitCode -ne 0) {
                Write-Warning ("New VAIN plan is active, but previous VAIN scheme {0} could not be deleted: {1}" -f $existingVainGuid,($deleteOutput -join ' '))
            } elseif ($planListAvailable) {
                $schemesAfterDelete = @(& $powerCfgPath /list 2>&1)
                if ($LASTEXITCODE -eq 0) {
                    $remainingEntries = @(Get-VainPowerSchemeEntries -Lines $schemesAfterDelete)
                    if (@($remainingEntries | Where-Object { $_.Guid -eq $existingVainGuid }).Count -eq 0) {
                        Write-Host ("Previous VAIN scheme {0} deleted." -f $existingVainGuid)
                    } else {
                        Write-Warning ("powercfg accepted the delete request, but previous VAIN scheme {0} is still listed." -f $existingVainGuid)
                    }
                } else {
                    Write-Warning ("Previous VAIN scheme delete was accepted, but its removal could not be verified: {0}" -f ($schemesAfterDelete -join ' '))
                }
            }
        } else {
            Write-Host 'No uniquely identified previous VAIN scheme required deletion.'
        }
        Write-Host 'Balanced, OEM and unrelated custom power schemes were preserved.'
    } catch {
        $script:Failed++
        $script:PowerPlanFailed = $true
        $powerPlanFailureText = $_.Exception.Message
        Write-Warning ("VAIN power-plan setup failed: " + $powerPlanFailureText)

        if ($importSucceeded -and $powerGuid) {
            # Native import completed. If a later activation or marker step failed,
            # restore the previous active scheme and remove this imported GUID.
            if ($previousActiveGuid) {
                $restoreOutput = @(& $powerCfgPath /setactive $previousActiveGuid 2>&1)
                if ($LASTEXITCODE -ne 0) {
                    Write-Warning ("Could not restore the previous active scheme {0}: {1}" -f $previousActiveGuid,($restoreOutput -join ' '))
                }
            }
            $deleteNewOutput = @(& $powerCfgPath /delete $powerGuid 2>&1)
            if ($LASTEXITCODE -ne 0) {
                Write-Warning ("Could not remove newly imported VAIN scheme {0}: {1}" -f $powerGuid,($deleteNewOutput -join ' '))
            }
        } elseif ($importAttempted -and $powerGuid) {
            # ERROR_KEY_DELETED is a stale registry-handle condition. Do not issue
            # further powercfg operations against the same marked-for-deletion key.
            # A failed import is not proof that the requested GUID was registered.
            $isKeyDeletedError = $powerPlanFailureText -match '(?i)(0x0*3fa|ERROR_KEY_DELETED|marked for deletion)'
            if ($isKeyDeletedError) {
                Write-Warning 'Windows returned ERROR_KEY_DELETED (Win32 1018 / 0x3FA). A registry key used by powercfg is marked for deletion while an existing handle remains open. The import did not succeed, so no /delete rollback was issued for the requested GUID. Restart Windows (Start > Power > Restart) to release outstanding registry handles, then run the finalizer again.'
            } else {
                # For other import errors, delete a partial scheme only if /list
                # proves that this invocation's fresh GUID actually exists.
                $partialSchemes = @(& $powerCfgPath /list 2>&1)
                $partialListExitCode = $LASTEXITCODE
                if ($partialListExitCode -eq 0) {
                    $partialEntries = @(Get-VainPowerSchemeEntries -Lines $partialSchemes)
                    $partialGuidExists = @($partialEntries | Where-Object { $_.Guid -eq $powerGuid }).Count -gt 0
                    if ($partialGuidExists) {
                        $deletePartialOutput = @(& $powerCfgPath /delete $powerGuid 2>&1)
                        if ($LASTEXITCODE -ne 0) {
                            Write-Warning ("A partially registered VAIN scheme {0} was found after failed import but could not be removed: {1}" -f $powerGuid,($deletePartialOutput -join ' '))
                        } else {
                            Write-Warning ("Removed partially registered VAIN scheme {0} after failed import." -f $powerGuid)
                        }
                    } else {
                        Write-Host 'The failed import did not register its requested scheme GUID; no rollback delete was necessary.'
                    }
                } else {
                    Write-Warning ("Could not inspect power schemes after failed import (exit {0}); no delete was attempted because the new GUID could not be verified: {1}" -f $partialListExitCode,($partialSchemes -join ' '))
                }
            }
        }
    }

    if ($powerPlanImportFile -and (Test-Path -LiteralPath $powerPlanImportFile -PathType Leaf)) {
        Remove-Item -LiteralPath $powerPlanImportFile -Force -ErrorAction SilentlyContinue
    }
} else {
    $script:Failed++
    $script:PowerPlanFailed = $true
    Write-Warning "vain.pow missing in $AssetDirectory"
}

# 01-setup: import the VAIN hosts file and flush DNS.
$hostsFile = Join-Path $AssetDirectory 'hosts'
if (Test-Path -LiteralPath $hostsFile) {
    try {
        Copy-Item -LiteralPath $hostsFile -Destination (Join-Path $env:SystemRoot 'System32\drivers\etc\hosts') -Force
        & ipconfig.exe /flushdns | Out-Null
    } catch { Write-Warning ("Hosts setup failed: " + $_.Exception.Message) }
}

# 01-setup: VAIN wallpaper and lock-screen image.
if (Test-Path -LiteralPath $WallpaperPath) {
    $wallpaperTarget = Join-Path $env:SystemRoot 'Web\Wallpaper\Vain\img0.jpg'
    try {
        New-Item -Path (Split-Path -Parent $wallpaperTarget) -ItemType Directory -Force | Out-Null
        Copy-Item -LiteralPath $WallpaperPath -Destination $wallpaperTarget -Force
        foreach ($userHive in (Get-ChildItem 'Registry::HKEY_USERS' -ErrorAction SilentlyContinue)) {
            try {
                [Microsoft.Win32.Registry]::SetValue($userHive.Name + '\Control Panel\Desktop','WallPaper',$wallpaperTarget,[Microsoft.Win32.RegistryValueKind]::String)
            } catch {}
        }
        Add-Type -TypeDefinition 'using System.Runtime.InteropServices; public class VainWallpaperNative { [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int SystemParametersInfo(int action,int param,string value,int flags); }'
        [void][VainWallpaperNative]::SystemParametersInfo(20,0,$wallpaperTarget,3)
        try {
            Add-Type -AssemblyName System.Runtime.WindowsRuntime
            [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
            [Windows.System.UserProfile.LockScreen,Windows.System.UserProfile,ContentType=WindowsRuntime] | Out-Null
            $methods = [System.WindowsRuntimeSystemExtensions].GetMethods()
            $storageMethod = $methods | Where-Object {
                $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
                $_.GetParameters().Count -eq 1 -and
                $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
            } | Select-Object -First 1
            $actionMethod = $methods | Where-Object {
                $_.Name -eq 'AsTask' -and -not $_.IsGenericMethod -and
                $_.GetParameters().Count -eq 1 -and
                $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'
            } | Select-Object -First 1
            if (-not $storageMethod -or -not $actionMethod) { throw 'Could not locate the single-argument WinRT AsTask overloads.' }

            $storageArguments = [object[]]::new(1)
            $storageArguments[0] = [Windows.Storage.StorageFile]::GetFileFromPathAsync($wallpaperTarget)
            $storageTask = $storageMethod.MakeGenericMethod([Windows.Storage.StorageFile]).Invoke($null, $storageArguments)
            $file = $storageTask.GetAwaiter().GetResult()

            $actionArguments = [object[]]::new(1)
            $actionArguments[0] = [Windows.System.UserProfile.LockScreen]::SetImageFileAsync($file)
            $actionTask = $actionMethod.Invoke($null, $actionArguments)
            [void]$actionTask.GetAwaiter().GetResult()
        } catch { Write-Warning ("Lock-screen API unavailable in this Windows session: " + $_.Exception.Message) }
    } catch { Write-Warning ("Wallpaper setup failed: " + $_.Exception.Message) }
}

# 01-setup: PowerShell telemetry opt-out and account picture.
[Environment]::SetEnvironmentVariable('POWERSHELL_TELEMETRY_OPTOUT','1',[EnvironmentVariableTarget]::User)
$pictureHelper = Join-Path $PSScriptRoot 'Apply-VainUserPicture.ps1'
$pictureImage = Join-Path $AssetDirectory 'user.png'
if ((Test-Path -LiteralPath $pictureHelper) -and (Test-Path -LiteralPath $pictureImage)) {
    try { & $pictureHelper -ImagePath $pictureImage }
    catch { Write-Warning ("VAIN user picture failed: " + $_.Exception.Message) }
}

# 01-setup: NGEN assemblies loaded by this PowerShell process.
try {
    $runtimePath = [Runtime.InteropServices.RuntimeEnvironment]::GetRuntimeDirectory()
    $ngenPath = Join-Path $runtimePath 'ngen.exe'
    if (Test-Path -LiteralPath $ngenPath) {
        foreach ($assembly in [AppDomain]::CurrentDomain.GetAssemblies()) {
            try { if ($assembly.Location) { & $ngenPath install $assembly.Location /nologo 2>&1 | Out-Null } } catch {}
        }
    }
} catch { Write-Warning ("NGEN pass failed: " + $_.Exception.Message) }

# 01-setup: remove the packaged Windows Notepad for the current user.
try {
    Get-AppxPackage -Name 'Microsoft.WindowsNotepad*' -ErrorAction SilentlyContinue |
        Remove-AppxPackage -ErrorAction SilentlyContinue
} catch {}

# 01-setup: disable notification service; 03-apps: disable Windows Search service.
foreach ($serviceName in @('WpnService','wsearch')) {
    try {
        Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue
        Set-Service -Name $serviceName -StartupType Disabled -ErrorAction Stop
    } catch { Write-Warning ("Could not fully disable service " + $serviceName + ": " + $_.Exception.Message) }
}
try { & dism.exe /Online /Disable-Feature /FeatureName:SearchEngine-Client-Package /NoRestart | Out-Null }
catch { Write-Warning 'DISM could not disable SearchEngine-Client-Package.' }

# 03-apps: clear Start menu pins. Browser-specific taskbar layouts are omitted.
try {
    $packageRoot = Join-Path $env:LOCALAPPDATA 'Packages'
    Get-ChildItem $packageRoot -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'Microsoft.Windows.StartMenuExperienceHost' } |
        ForEach-Object {
            Get-ChildItem (Join-Path $_.FullName 'LocalState') -Filter 'start*.bin' -ErrorAction SilentlyContinue |
                Remove-Item -Force -Confirm:$false -ErrorAction SilentlyContinue
        }
    $startTileCache = 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\CloudStore\Store\Cache\DefaultAccount'
    $startTileKeys = @(Get-ChildItem -LiteralPath $startTileCache -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'start\.tilegrid' })
    foreach ($tileKey in $startTileKeys) {
        Remove-Item -LiteralPath $tileKey.PSPath -Recurse -Force -Confirm:$false -ErrorAction SilentlyContinue
    }
    Remove-ItemProperty -Path 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Start' -Name Config -Force -Confirm:$false -ErrorAction SilentlyContinue
} catch { Write-Warning ("Start menu pin cleanup failed: " + $_.Exception.Message) }

# Windows-supported storage-size optimization; no driver packages are unblocked or modified.
try {
    $compactExe = Join-Path $env:SystemRoot 'System32\compact.exe'
    & $compactExe /CompactOS:always | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host 'CompactOS optimization completed.'
    } else {
        Write-Warning "CompactOS returned exit code $LASTEXITCODE."
    }
} catch {
    Write-Warning "CompactOS optimization was skipped: $($_.Exception.Message)"
}

# 01-setup: close Settings and Shell Experience hosts; Explorer restarts later.
foreach ($processName in @('SystemSettings','ShellExperienceHost')) {
    try { Get-Process -Name $processName -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue } catch {}
}
Write-Host ("[VAIN] Registry actions: {0} succeeded, {1} failed, {2} skipped by Windows build. Groups: setup=20, performance=0, apps=273. Legacy kernel/device performance overrides are handled by the reversible gaming profile." -f $script:Applied,$script:Failed,$script:Skipped)
Write-Host '[VAIN] Optional browser-specific taskbar layouts were not selected; no browser-specific taskbar changes were applied.'
if ($script:Failed -gt 0) { Write-Warning 'Some registry changes were rejected by Windows or protected registry keys; review warnings above.' }
if ($script:PowerPlanFailed) {
    Write-Error 'VAIN power-plan import failed. The finalizer must stop; rollback was attempted only for a confirmed imported or partially registered scheme.'
    exit 1
}

        $suffix = $text.Substring($match.Index + $match.Length).Trim()
        $schemeName = ($suffix -replace '^\(','') -replace '\)\s*\*?\s*$',''
        $schemeName = $schemeName.Trim()
        $normalizedName = [regex]::Replace($schemeName,'[^A-Za-z0-9\u039B]','').ToUpperInvariant()
        $isVain = $normalizedName -in @(
            'VAIN',
            'VAINV14',
            'VAINPLAYBOOK',
            ('V' + $lambdaCharacter + 'IN'),
            ('V' + $lambdaCharacter + 'INV14')
        )
        $entries += [pscustomobject]@{
            Guid = $guid
            Name = $schemeName
            IsVain = $isVain
        }
    }
    return $entries
}

$powerPlan = Join-Path $AssetDirectory 'vain.pow'
$expectedPowerPlanGitSha1 = '5956fa3ec20035ce3e1506f4ba93c86b8942ed7c'
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $powerCfgPath = Join-Path $env:SystemRoot 'Sysnative\powercfg.exe'
} else {
    $powerCfgPath = Join-Path $env:SystemRoot 'System32\powercfg.exe'
}
$powerPlanImportDirectory = Join-Path $env:ProgramData 'Vain\PowerPlanImports'
$powerPlanGuidMarker = Join-Path $powerPlanImportDirectory 'active-vain-guid.txt'
$powerPlanImportFile = $null
$powerGuid = $null
$previousActiveGuid = $null
$existingVainGuid = $null
$importAttempted = $false
$importSucceeded = $false
$planListAvailable = $false
$knownVainGuids = @(
    '01010110-0110-0001-0110-100101101110',
    'e38432d7-2317-4218-8bd1-c13df3d06007'
)

if (Test-Path -LiteralPath $powerPlan -PathType Leaf) {
    try {
        if (-not (Test-Path -LiteralPath $powerCfgPath -PathType Leaf)) {
            throw ("powercfg.exe was not found at {0}." -f $powerCfgPath)
        }

        # Verify the canonical Vain-Playbook export before passing it to Windows.
        $powerPlan = (Resolve-Path -LiteralPath $powerPlan -ErrorAction Stop).Path
        $powerPlanBytes = [IO.File]::ReadAllBytes($powerPlan)
        if ($powerPlanBytes.Length -lt 1024) {
            throw 'vain.pow is unexpectedly small or truncated.'
        }
        $sourceSha1 = Get-VainGitBlobSha1 -Bytes $powerPlanBytes
        if ($sourceSha1 -ne $expectedPowerPlanGitSha1) {
            throw ("vain.pow Git blob SHA-1 mismatch. Expected {0}; got {1}." -f $expectedPowerPlanGitSha1,$sourceSha1)
        }

        if (-not (Test-Path -LiteralPath $powerPlanImportDirectory -PathType Container)) {
            New-Item -Path $powerPlanImportDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        }
        $powerPlanImportFile = Join-Path $powerPlanImportDirectory ('vain-' + [Guid]::NewGuid().ToString('N') + '.pow')
        [IO.File]::WriteAllBytes($powerPlanImportFile,$powerPlanBytes)
        $stagedBytes = [IO.File]::ReadAllBytes($powerPlanImportFile)
        $stagedSha1 = Get-VainGitBlobSha1 -Bytes $stagedBytes
        if ($stagedSha1 -ne $expectedPowerPlanGitSha1) {
            throw ("Staged vain.pow Git blob SHA-1 mismatch. Expected {0}; got {1}." -f $expectedPowerPlanGitSha1,$stagedSha1)
        }

        Write-Host ("Verified canonical VAIN power plan: {0} bytes; Git blob SHA-1 {1}." -f $stagedBytes.Length,$stagedSha1)

        # Remember the active scheme so an unsuccessful import/activation can
        # put the machine back exactly where it started.
        $activeBefore = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeExitCode = $LASTEXITCODE
        if ($activeExitCode -ne 0) {
            throw ("powercfg /getactivescheme failed (exit {0}): {1}" -f $activeExitCode,($activeBefore -join ' '))
        }
        $activeMatch = [regex]::Match(($activeBefore -join ' '),'(?i)[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
        if (-not $activeMatch.Success) {
            throw ("Could not identify the currently active power scheme: {0}" -f ($activeBefore -join ' '))
        }
        $previousActiveGuid = $activeMatch.Value.ToLowerInvariant()

        # Find one previous VAIN plan to replace. A saved GUID marker is the
        # strongest ownership signal; otherwise require exactly one VAIN name/GUID.
        $existingSchemes = @(& $powerCfgPath /list 2>&1)
        $listExitCode = $LASTEXITCODE
        if ($listExitCode -eq 0) {
            $planListAvailable = $true
            $entries = @(Get-VainPowerSchemeEntries -Lines $existingSchemes)
            $existingGuids = @($entries | ForEach-Object { $_.Guid })

            $markerGuid = $null
            if (Test-Path -LiteralPath $powerPlanGuidMarker -PathType Leaf) {
                try {
                    $candidateMarker = ([IO.File]::ReadAllText($powerPlanGuidMarker)).Trim().ToLowerInvariant()
                    if ($candidateMarker -match '^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$' -and
                        $existingGuids -contains $candidateMarker) {
                        $markerGuid = $candidateMarker
                    }
                } catch {
                    Write-Warning ("Could not read the previous VAIN scheme marker: {0}" -f $_.Exception.Message)
                }
            }

            if ($markerGuid) {
                $existingVainGuid = $markerGuid
                Write-Host ("Previous VAIN scheme identified by marker: {0}" -f $existingVainGuid)
            } else {
                $vainCandidates = @($entries | Where-Object { $_.IsVain -or ($knownVainGuids -contains $_.Guid) })
                if ($vainCandidates.Count -eq 1) {
                    $existingVainGuid = [string]$vainCandidates[0].Guid
                    Write-Host ("Previous VAIN scheme identified: {0} ({1})" -f $existingVainGuid,$vainCandidates[0].Name)
                } elseif ($vainCandidates.Count -gt 1) {
                    $activeVainCandidates = @($vainCandidates | Where-Object { $_.Guid -eq $previousActiveGuid })
                    if ($activeVainCandidates.Count -eq 1) {
                        $existingVainGuid = [string]$activeVainCandidates[0].Guid
                        Write-Host ("Previous active VAIN scheme selected from multiple candidates: {0}" -f $existingVainGuid)
                    } else {
                        Write-Warning ("Multiple previous VAIN plans found; preserving them because their ownership is ambiguous: {0}" -f (($vainCandidates | ForEach-Object { $_.Guid }) -join ', '))
                    }
                }
            }
        } else {
            Write-Warning ("Could not list existing schemes before import (exit {0}); the new plan will still be imported, but no old scheme will be deleted: {1}" -f $listExitCode,($existingSchemes -join ' '))
        }

        # Use a new explicit GUID. This avoids locale-dependent parsing of the
        # import message and bypasses the unreliable local PowerSettings preflight.
        $powerGuid = [Guid]::NewGuid().ToString()
        $importAttempted = $true
        $importOutput = @(& $powerCfgPath /import $powerPlanImportFile $powerGuid 2>&1)
        $importExitCode = $LASTEXITCODE
        if ($importExitCode -ne 0) {
            throw ("powercfg /import failed (exit {0}): {1}" -f $importExitCode,($importOutput -join ' '))
        }
        $importSucceeded = $true

        $renameOutput = @(& $powerCfgPath /changename $powerGuid 'VAIN Playbook' 2>&1)
        if ($LASTEXITCODE -ne 0) {
            Write-Warning ("Imported VAIN plan but could not set its display name: {0}" -f ($renameOutput -join ' '))
        }

        $activateOutput = @(& $powerCfgPath /setactive $powerGuid 2>&1)
        $activateExitCode = $LASTEXITCODE
        if ($activateExitCode -ne 0) {
            throw ("powercfg /setactive failed for {0} (exit {1}): {2}" -f $powerGuid,$activateExitCode,($activateOutput -join ' '))
        }

        $activeAfter = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeAfterExitCode = $LASTEXITCODE
        if ($activeAfterExitCode -ne 0 -or -not (($activeAfter -join ' ') -match [regex]::Escape($powerGuid))) {
            throw ("Could not verify that VAIN scheme {0} is active: {1}" -f $powerGuid,($activeAfter -join ' '))
        }

        $markerTemporary = $powerPlanGuidMarker + '.tmp'
        [IO.File]::WriteAllText($markerTemporary,$powerGuid,[Text.Encoding]::ASCII)
        Move-Item -LiteralPath $markerTemporary -Destination $powerPlanGuidMarker -Force -ErrorAction Stop
        Write-Host ("VAIN Playbook imported and activated successfully. GUID={0}" -f $powerGuid)

        # Only remove the previous VAIN scheme, and only after the new scheme
        # is active and its marker is safely written. Keep Windows/OEM/custom plans.
        if ($existingVainGuid -and $existingVainGuid -ne $powerGuid) {
            $deleteOutput = @(& $powerCfgPath /delete $existingVainGuid 2>&1)
            $deleteExitCode = $LASTEXITCODE
            if ($deleteExitCode -ne 0) {
                Write-Warning ("New VAIN plan is active, but previous VAIN scheme {0} could not be deleted: {1}" -f $existingVainGuid,($deleteOutput -join ' '))
            } elseif ($planListAvailable) {
                $schemesAfterDelete = @(& $powerCfgPath /list 2>&1)
                if ($LASTEXITCODE -eq 0) {
                    $remainingEntries = @(Get-VainPowerSchemeEntries -Lines $schemesAfterDelete)
                    if (@($remainingEntries | Where-Object { $_.Guid -eq $existingVainGuid }).Count -eq 0) {
                        Write-Host ("Previous VAIN scheme {0} deleted." -f $existingVainGuid)
                    } else {
                        Write-Warning ("powercfg accepted the delete request, but previous VAIN scheme {0} is still listed." -f $existingVainGuid)
                    }
                } else {
                    Write-Warning ("Previous VAIN scheme delete was accepted, but its removal could not be verified: {0}" -f ($schemesAfterDelete -join ' '))
                }
            }
        } else {
            Write-Host 'No uniquely identified previous VAIN scheme required deletion.'
        }
        Write-Host 'Balanced, OEM and unrelated custom power schemes were preserved.'
    } catch {
        $script:Failed++
        $script:PowerPlanFailed = $true
        $powerPlanFailureText = $_.Exception.Message
        Write-Warning ("VAIN power-plan setup failed: " + $powerPlanFailureText)

        if ($importSucceeded -and $powerGuid) {
            # Native import completed. If a later activation or marker step failed,
            # restore the previous active scheme and remove this imported GUID.
            if ($previousActiveGuid) {
                $restoreOutput = @(& $powerCfgPath /setactive $previousActiveGuid 2>&1)
                if ($LASTEXITCODE -ne 0) {
                    Write-Warning ("Could not restore the previous active scheme {0}: {1}" -f $previousActiveGuid,($restoreOutput -join ' '))
                }
            }
            $deleteNewOutput = @(& $powerCfgPath /delete $powerGuid 2>&1)
            if ($LASTEXITCODE -ne 0) {
                Write-Warning ("Could not remove newly imported VAIN scheme {0}: {1}" -f $powerGuid,($deleteNewOutput -join ' '))
            }
        } elseif ($importAttempted -and $powerGuid) {
            # ERROR_KEY_DELETED is a stale registry-handle condition. Do not issue
            # further powercfg operations against the same marked-for-deletion key.
            # A failed import is not proof that the requested GUID was registered.
            $isKeyDeletedError = $powerPlanFailureText -match '(?i)(0x0*3fa|ERROR_KEY_DELETED|marked for deletion)'
            if ($isKeyDeletedError) {
                Write-Warning 'Windows returned ERROR_KEY_DELETED (Win32 1018 / 0x3FA). A registry key used by powercfg is marked for deletion while an existing handle remains open. The import did not succeed, so no /delete rollback was issued for the requested GUID. Restart Windows (Start > Power > Restart) to release outstanding registry handles, then run the finalizer again.'
            } else {
                # For other import errors, delete a partial scheme only if /list
                # proves that this invocation's fresh GUID actually exists.
                $partialSchemes = @(& $powerCfgPath /list 2>&1)
                $partialListExitCode = $LASTEXITCODE
                if ($partialListExitCode -eq 0) {
                    $partialEntries = @(Get-VainPowerSchemeEntries -Lines $partialSchemes)
                    $partialGuidExists = @($partialEntries | Where-Object { $_.Guid -eq $powerGuid }).Count -gt 0
                    if ($partialGuidExists) {
                        $deletePartialOutput = @(& $powerCfgPath /delete $powerGuid 2>&1)
                        if ($LASTEXITCODE -ne 0) {
                            Write-Warning ("A partially registered VAIN scheme {0} was found after failed import but could not be removed: {1}" -f $powerGuid,($deletePartialOutput -join ' '))
                        } else {
                            Write-Warning ("Removed partially registered VAIN scheme {0} after failed import." -f $powerGuid)
                        }
                    } else {
                        Write-Host 'The failed import did not register its requested scheme GUID; no rollback delete was necessary.'
                    }
                } else {
                    Write-Warning ("Could not inspect power schemes after failed import (exit {0}); no delete was attempted because the new GUID could not be verified: {1}" -f $partialListExitCode,($partialSchemes -join ' '))
                }
            }
        }
    }

    if ($powerPlanImportFile -and (Test-Path -LiteralPath $powerPlanImportFile -PathType Leaf)) {
        Remove-Item -LiteralPath $powerPlanImportFile -Force -ErrorAction SilentlyContinue
    }
} else {
    $script:Failed++
    $script:PowerPlanFailed = $true
    Write-Warning "vain.pow missing in $AssetDirectory"
}

# 01-setup: import the VAIN hosts file and flush DNS.
$hostsFile = Join-Path $AssetDirectory 'hosts'
if (Test-Path -LiteralPath $hostsFile) {
    try {
        Copy-Item -LiteralPath $hostsFile -Destination (Join-Path $env:SystemRoot 'System32\drivers\etc\hosts') -Force
        & ipconfig.exe /flushdns | Out-Null
    } catch { Write-Warning ("Hosts setup failed: " + $_.Exception.Message) }
}

# 01-setup: VAIN wallpaper and lock-screen image.
if (Test-Path -LiteralPath $WallpaperPath) {
    $wallpaperTarget = Join-Path $env:SystemRoot 'Web\Wallpaper\Vain\img0.jpg'
    try {
        New-Item -Path (Split-Path -Parent $wallpaperTarget) -ItemType Directory -Force | Out-Null
        Copy-Item -LiteralPath $WallpaperPath -Destination $wallpaperTarget -Force
        foreach ($userHive in (Get-ChildItem 'Registry::HKEY_USERS' -ErrorAction SilentlyContinue)) {
            try {
                [Microsoft.Win32.Registry]::SetValue($userHive.Name + '\Control Panel\Desktop','WallPaper',$wallpaperTarget,[Microsoft.Win32.RegistryValueKind]::String)
            } catch {}
        }
        Add-Type -TypeDefinition 'using System.Runtime.InteropServices; public class VainWallpaperNative { [DllImport("user32.dll", CharSet=CharSet.Auto)] public static extern int SystemParametersInfo(int action,int param,string value,int flags); }'
        [void][VainWallpaperNative]::SystemParametersInfo(20,0,$wallpaperTarget,3)
        try {
            Add-Type -AssemblyName System.Runtime.WindowsRuntime
            [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
            [Windows.System.UserProfile.LockScreen,Windows.System.UserProfile,ContentType=WindowsRuntime] | Out-Null
            $methods = [System.WindowsRuntimeSystemExtensions].GetMethods()
            $storageMethod = $methods | Where-Object {
                $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
                $_.GetParameters().Count -eq 1 -and
                $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
            } | Select-Object -First 1
            $actionMethod = $methods | Where-Object {
                $_.Name -eq 'AsTask' -and -not $_.IsGenericMethod -and
                $_.GetParameters().Count -eq 1 -and
                $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'
            } | Select-Object -First 1
            if (-not $storageMethod -or -not $actionMethod) { throw 'Could not locate the single-argument WinRT AsTask overloads.' }

            $storageArguments = [object[]]::new(1)
            $storageArguments[0] = [Windows.Storage.StorageFile]::GetFileFromPathAsync($wallpaperTarget)
            $storageTask = $storageMethod.MakeGenericMethod([Windows.Storage.StorageFile]).Invoke($null, $storageArguments)
            $file = $storageTask.GetAwaiter().GetResult()

            $actionArguments = [object[]]::new(1)
            $actionArguments[0] = [Windows.System.UserProfile.LockScreen]::SetImageFileAsync($file)
            $actionTask = $actionMethod.Invoke($null, $actionArguments)
            $actionTask.GetAwaiter().GetResult()
        } catch { Write-Warning ("Lock-screen API unavailable in this Windows session: " + $_.Exception.Message) }
    } catch { Write-Warning ("Wallpaper setup failed: " + $_.Exception.Message) }
}

# 01-setup: PowerShell telemetry opt-out and account picture.
[Environment]::SetEnvironmentVariable('POWERSHELL_TELEMETRY_OPTOUT','1',[EnvironmentVariableTarget]::User)
$pictureHelper = Join-Path $PSScriptRoot 'Apply-VainUserPicture.ps1'
$pictureImage = Join-Path $AssetDirectory 'user.png'
if ((Test-Path -LiteralPath $pictureHelper) -and (Test-Path -LiteralPath $pictureImage)) {
    try { & $pictureHelper -ImagePath $pictureImage }
    catch { Write-Warning ("VAIN user picture failed: " + $_.Exception.Message) }
}

# 01-setup: NGEN assemblies loaded by this PowerShell process.
try {
    $runtimePath = [Runtime.InteropServices.RuntimeEnvironment]::GetRuntimeDirectory()
    $ngenPath = Join-Path $runtimePath 'ngen.exe'
    if (Test-Path -LiteralPath $ngenPath) {
        foreach ($assembly in [AppDomain]::CurrentDomain.GetAssemblies()) {
            try { if ($assembly.Location) { & $ngenPath install $assembly.Location /nologo 2>&1 | Out-Null } } catch {}
        }
    }
} catch { Write-Warning ("NGEN pass failed: " + $_.Exception.Message) }

# 01-setup: remove the packaged Windows Notepad for the current user.
try {
    Get-AppxPackage -Name 'Microsoft.WindowsNotepad*' -ErrorAction SilentlyContinue |
        Remove-AppxPackage -ErrorAction SilentlyContinue
} catch {}

# 01-setup: disable notification service; 03-apps: disable Windows Search service.
foreach ($serviceName in @('WpnService','wsearch')) {
    try {
        Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue
        Set-Service -Name $serviceName -StartupType Disabled -ErrorAction Stop
    } catch { Write-Warning ("Could not fully disable service " + $serviceName + ": " + $_.Exception.Message) }
}
try { & dism.exe /Online /Disable-Feature /FeatureName:SearchEngine-Client-Package /NoRestart | Out-Null }
catch { Write-Warning 'DISM could not disable SearchEngine-Client-Package.' }

# 03-apps: clear Start menu pins. Browser-specific taskbar layouts are omitted.
try {
    $packageRoot = Join-Path $env:LOCALAPPDATA 'Packages'
    Get-ChildItem $packageRoot -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'Microsoft.Windows.StartMenuExperienceHost' } |
        ForEach-Object {
            Get-ChildItem (Join-Path $_.FullName 'LocalState') -Filter 'start*.bin' -ErrorAction SilentlyContinue |
                Remove-Item -Force -Confirm:$false -ErrorAction SilentlyContinue
        }
    $startTileCache = 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\CloudStore\Store\Cache\DefaultAccount'
    $startTileKeys = @(Get-ChildItem -LiteralPath $startTileCache -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'start\.tilegrid' })
    foreach ($tileKey in $startTileKeys) {
        Remove-Item -LiteralPath $tileKey.PSPath -Recurse -Force -Confirm:$false -ErrorAction SilentlyContinue
    }
    Remove-ItemProperty -Path 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Start' -Name Config -Force -Confirm:$false -ErrorAction SilentlyContinue
} catch { Write-Warning ("Start menu pin cleanup failed: " + $_.Exception.Message) }

# Windows-supported storage-size optimization; no driver packages are unblocked or modified.
try {
    $compactExe = Join-Path $env:SystemRoot 'System32\compact.exe'
    & $compactExe /CompactOS:always | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host 'CompactOS optimization completed.'
    } else {
        Write-Warning "CompactOS returned exit code $LASTEXITCODE."
    }
} catch {
    Write-Warning "CompactOS optimization was skipped: $($_.Exception.Message)"
}

# 01-setup: close Settings and Shell Experience hosts; Explorer restarts later.
foreach ($processName in @('SystemSettings','ShellExperienceHost')) {
    try { Get-Process -Name $processName -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue } catch {}
}
Write-Host ("[VAIN] Registry actions: {0} succeeded, {1} failed, {2} skipped by Windows build. Groups: setup=20, performance=0, apps=273. Legacy kernel/device performance overrides are handled by the reversible gaming profile." -f $script:Applied,$script:Failed,$script:Skipped)
Write-Host '[VAIN] Optional browser-specific taskbar layouts were not selected; no browser-specific taskbar changes were applied.'
if ($script:Failed -gt 0) { Write-Warning 'Some registry changes were rejected by Windows or protected registry keys; review warnings above.' }
if ($script:PowerPlanFailed) {
    Write-Error 'VAIN power-plan import failed. The finalizer must stop; rollback was attempted only for a confirmed imported or partially registered scheme.'
    exit 1
}
