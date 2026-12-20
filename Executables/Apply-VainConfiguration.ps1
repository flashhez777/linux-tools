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


# Copy selected power-plan registry nodes without requesting write access to the
# imported .pow hive. Some exports carry ACLs that deny Administrators write
# access; rebuilding into a fresh per-user temporary key avoids changing those
# source ACLs and keeps all edits isolated to the disposable output.

function Test-VainPowerSettingIndex {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][Microsoft.Win32.RegistryKey]$SettingDefinition,
        [Parameter(Mandatory=$true)][UInt64]$Index
    )

    $possibleValues = $null
    try {
        $possibleValues = $SettingDefinition.OpenSubKey('PossibleSettingValues',$false)
        if ($possibleValues) {
            $validValues = @()
            foreach ($possibleName in @($possibleValues.GetSubKeyNames())) {
                try {
                    if ($possibleName -match '^0x([0-9a-fA-F]+)
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][Microsoft.Win32.RegistryKey]$Source,
        [Parameter(Mandatory=$true)][Microsoft.Win32.RegistryKey]$Destination,
        [switch]$IncludeChildren,
        [Microsoft.Win32.RegistryKey]$SettingDefinition
    )

    $normalized = 0
    foreach ($valueName in $Source.GetValueNames()) {
        $kind = $Source.GetValueKind($valueName)
        $value = $Source.GetValue(
            $valueName,
            $null,
            [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
        )
        if ($valueName -eq 'ACSettingIndex' -or $valueName -eq 'DCSettingIndex') {
            if ($kind -eq [Microsoft.Win32.RegistryValueKind]::Binary) {
                if (($value -isnot [byte[]]) -or $value.Length -ne 4) {
                    $script:VainPowerPlanRemovedIndexes++
                    continue
                }
                $unsignedIndex = [BitConverter]::ToUInt32([byte[]]$value,0)
                $value = [BitConverter]::ToInt32([byte[]]$value,0)
                $kind = [Microsoft.Win32.RegistryValueKind]::DWord
                $normalized++
            } elseif ($kind -eq [Microsoft.Win32.RegistryValueKind]::DWord) {
                $unsignedIndex = [BitConverter]::ToUInt32([BitConverter]::GetBytes([int]$value),0)
            } else {
                $script:VainPowerPlanRemovedIndexes++
                continue
            }
            if ($SettingDefinition -and -not (Test-VainPowerSettingIndex -SettingDefinition $SettingDefinition -Index $unsignedIndex)) {
                $script:VainPowerPlanRemovedIndexes++
                continue
            }
        }
        try {
            $Destination.SetValue($valueName,$value,$kind)
        } catch {
            throw ("Could not write normalized value '{0}' under '{1}': {2}" -f $valueName,$Destination.Name,$_.Exception.Message)
        }
    }

    if ($IncludeChildren) {
        foreach ($childName in $Source.GetSubKeyNames()) {
            $sourceChild = $null
            $destinationChild = $null
            try {
                try {
                    $sourceChild = $Source.OpenSubKey($childName,$false)
                } catch {
                    throw ("Could not read source power-plan key '{0}\{1}': {2}" -f $Source.Name,$childName,$_.Exception.Message)
                }
                if (-not $sourceChild) {
                    throw ("Source power-plan key '{0}\{1}' disappeared while normalizing." -f $Source.Name,$childName)
                }
                try {
                    $destinationChild = $Destination.CreateSubKey($childName)
                } catch {
                    throw ("Could not create normalized power-plan key '{0}\{1}': {2}" -f $Destination.Name,$childName,$_.Exception.Message)
                }
                if (-not $destinationChild) {
                    throw ("Could not create normalized power-plan key '{0}\{1}'." -f $Destination.Name,$childName)
                }
                $normalized += [int](Copy-VainPowerPlanRegistryNode -Source $sourceChild -Destination $destinationChild -IncludeChildren -SettingDefinition $SettingDefinition)
            } finally {
                if ($destinationChild) { $destinationChild.Close() }
                if ($sourceChild) { $sourceChild.Close() }
            }
        }
    }
    return [int]$normalized
}

# Rebuild a normalized hive from read-only source data. The imported hive can
# have ACLs that reject OpenSubKey(...,$true), even in an elevated process.
# Therefore, never request write access to that hive: copy only locally defined
# power-setting GUIDs into a fresh HKCU key, then export it with reg.exe save.
function Invoke-VainPowerPlanCompatibilityNormalization {
    [CmdletBinding()]
    param([Parameter(Mandatory=$true)][string]$Path)

    $fullPath = [IO.Path]::GetFullPath($Path)
    if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
        throw ("Power-plan compatibility input is missing: {0}" -f $fullPath)
    }
    $inputBytes = [IO.File]::ReadAllBytes($fullPath)
    if ($inputBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($inputBytes,0,4) -ne 'regf') {
        throw 'Power-plan compatibility input is not a valid registry-hive file.'
    }

    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $regExe = Join-Path $env:SystemRoot 'Sysnative\reg.exe'
    } else {
        $regExe = Join-Path $env:SystemRoot 'System32\reg.exe'
    }
    if (-not (Test-Path -LiteralPath $regExe -PathType Leaf)) {
        throw ("reg.exe was not found at {0}." -f $regExe)
    }

    $workingDirectory = [IO.Path]::GetDirectoryName($fullPath)
    $uniqueId = [Guid]::NewGuid().ToString('N')
    $hiveWorkingFile = Join-Path $workingDirectory (
        [IO.Path]::GetFileNameWithoutExtension($fullPath) + '-' + $uniqueId + '.hiv'
    )
    $normalizedHiveFile = Join-Path $workingDirectory (
        [IO.Path]::GetFileNameWithoutExtension($fullPath) + '-normalized-' + $uniqueId + '.hiv'
    )
    [IO.File]::Copy($fullPath,$hiveWorkingFile,$false)

    $sourceHiveName = 'VAINPOWSRC_' + $uniqueId
    $sourceHivePath = 'HKLM\' + $sourceHiveName
    $destinationHiveSubKey = 'Software\VAINPOWDST_' + $uniqueId
    $destinationHivePath = 'HKCU\' + $destinationHiveSubKey
    $loaded = $false
    $baseKey = $null
    $destinationBaseKey = $null
    $definitionRoot = $null
    $sourceRoot = $null
    $destinationRoot = $null
    $destinationCreated = $false
    $removedSubgroups = 0
    $removedSettings = 0
    $retainedSubgroups = 0
    $retainedSettings = 0
    $normalizedIndexes = 0
    $script:VainPowerPlanRemovedIndexes = 0
    $preserveInheritedProcessorSettingGuids = @(
        '0cc5b647-c1df-4637-891a-dec35c318583',
        'ea062031-0e34-4ff1-9b6d-eb1059334028',
        '893dee8e-2bef-41e0-89c6-b55d0929964c',
        'be337238-0d82-4146-a960-4f3749d470c7',
        '36687f9e-e3a5-4dbf-b1dc-15eb381c6863',
        '8baa4a8a-14c6-4451-8e8b-14bdbd197537',
        'bc5038f7-23e0-4960-96da-33abaf5935ec'
    )

    try {
        $loadOutput = @(& $regExe load $sourceHivePath $hiveWorkingFile 2>&1)
        $loadExitCode = $LASTEXITCODE
        if ($loadExitCode -ne 0) {
            throw ("reg.exe load failed (exit {0}): {1}" -f $loadExitCode,($loadOutput -join ' '))
        }
        $loaded = $true

        try {
            $registryView = [Microsoft.Win32.RegistryView]::Default
            if ([Environment]::Is64BitOperatingSystem) {
                $registryView = [Microsoft.Win32.RegistryView]::Registry64
            }
            $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
                [Microsoft.Win32.RegistryHive]::LocalMachine,
                $registryView
            )
            try {
                $definitionRoot = $baseKey.OpenSubKey('SYSTEM\CurrentControlSet\Control\Power\PowerSettings',$false)
            } catch {
                throw ("Could not read Windows power-setting definitions at HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerSettings: {0}" -f $_.Exception.Message)
            }
            if (-not $definitionRoot) {
                throw 'Windows power-setting definitions could not be opened from HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerSettings.'
            }
            try {
                # Read-only source hive: do not ask for write access to VAIN's
                # imported key, whose exported ACL can deny that access.
                $sourceRoot = $baseKey.OpenSubKey($sourceHiveName,$false)
            } catch {
                throw ("Could not open imported VAIN power-plan hive HKLM\{0} read-only: {1}" -f $sourceHiveName,$_.Exception.Message)
            }
            if (-not $sourceRoot) {
                throw ("The imported VAIN power-plan hive HKLM\{0} could not be opened read-only." -f $sourceHiveName)
            }

            $destinationBaseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
                [Microsoft.Win32.RegistryHive]::CurrentUser,
                $registryView
            )
            try {
                # HKCU\Software gives this process a fresh ACL inherited from
                # its own profile, independent of the source hive's ACLs.
                $destinationRoot = $destinationBaseKey.CreateSubKey($destinationHiveSubKey)
            } catch {
                throw ("Could not create the temporary HKCU power-plan staging key '{0}': {1}" -f $destinationHiveSubKey,$_.Exception.Message)
            }
            if (-not $destinationRoot) {
                throw ("Could not create the temporary HKCU power-plan staging key '{0}'." -f $destinationHiveSubKey)
            }
            $destinationCreated = $true

            $normalizedIndexes += [int](Copy-VainPowerPlanRegistryNode -Source $sourceRoot -Destination $destinationRoot)
            $preservedDefaultSubgroups = 0
            foreach ($groupName in @($sourceRoot.GetSubKeyNames())) {
                $groupDefinition = $null
                $sourceGroup = $null
                $destinationGroup = $null
                try {
                    try {
                        if ($groupName.ToLowerInvariant() -notin @(
                '0d7dbae2-4294-402a-ba8e-26777e8488cd',
                '7516b95f-f776-4464-8c53-06167f40cc99'
            )) {
                $preservedDefaultSubgroups++
                continue
            }
            $groupDefinition = $definitionRoot.OpenSubKey($groupName,$false)
                    } catch {
                        throw ("Could not read Windows power-setting subgroup definition '{0}': {1}" -f $groupName,$_.Exception.Message)
                    }
                    $validGroup = $false
                    if ($groupDefinition) {
                        $validGroup = ($groupDefinition.GetValueNames() -contains 'FriendlyName') -and
                            ($null -ne $groupDefinition.GetValue('FriendlyName',$null))
                    }
                    if (-not $validGroup) {
                        $removedSubgroups++
                        continue
                    }

                    try {
                        $sourceGroup = $sourceRoot.OpenSubKey($groupName,$false)
                    } catch {
                        throw ("Could not read source power-plan subgroup '{0}': {1}" -f $groupName,$_.Exception.Message)
                    }
                    if (-not $sourceGroup) {
                        throw ("Source power-plan subgroup '{0}' disappeared while normalizing." -f $groupName)
                    }
                    $destinationGroup = $destinationRoot.CreateSubKey($groupName)
                    if (-not $destinationGroup) {
                        throw ("Could not create normalized power-plan subgroup '{0}'." -f $groupName)
                    }
                    $normalizedIndexes += [int](Copy-VainPowerPlanRegistryNode -Source $sourceGroup -Destination $destinationGroup)
                    $retainedSubgroups++

                    foreach ($settingName in @($sourceGroup.GetSubKeyNames())) {
                        if ($preserveInheritedProcessorSettingGuids -contains $settingName.ToLowerInvariant()) {
                            $removedSettings++
                            continue
                        }
                        $settingDefinition = $null
                        $sourceSetting = $null
                        $destinationSetting = $null
                        try {
                            try {
                                $settingDefinition = $groupDefinition.OpenSubKey($settingName,$false)
                            } catch {
                                throw ("Could not read Windows power-setting definition '{0}\{1}': {2}" -f $groupName,$settingName,$_.Exception.Message)
                            }
                            $validSetting = $false
                            if ($settingDefinition) {
                                $validSetting = ($settingDefinition.GetValueNames() -contains 'FriendlyName') -and
                                    ($null -ne $settingDefinition.GetValue('FriendlyName',$null))
                            }
                            if (-not $validSetting) {
                                $removedSettings++
                                continue
                            }

                            try {
                                $sourceSetting = $sourceGroup.OpenSubKey($settingName,$false)
                            } catch {
                                throw ("Could not read source power-plan setting '{0}\{1}': {2}" -f $groupName,$settingName,$_.Exception.Message)
                            }
                            if (-not $sourceSetting) {
                                throw ("Source power-plan setting '{0}\{1}' disappeared while normalizing." -f $groupName,$settingName)
                            }
                            $destinationSetting = $destinationGroup.CreateSubKey($settingName)
                            if (-not $destinationSetting) {
                                throw ("Could not create normalized power-plan setting '{0}\{1}'." -f $groupName,$settingName)
                            }
                            $normalizedIndexes += [int](Copy-VainPowerPlanRegistryNode -Source $sourceSetting -Destination $destinationSetting -IncludeChildren -SettingDefinition $settingDefinition)
                            $retainedSettings++
                        } finally {
                            if ($destinationSetting) { $destinationSetting.Close() }
                            if ($sourceSetting) { $sourceSetting.Close() }
                            if ($settingDefinition) { $settingDefinition.Close() }
                        }
                    }
                } finally {
                    if ($destinationGroup) { $destinationGroup.Close() }
                    if ($sourceGroup) { $sourceGroup.Close() }
                    if ($groupDefinition) { $groupDefinition.Close() }
                }
            }

            if ($retainedSubgroups -eq 0 -or $retainedSettings -eq 0) {
                throw 'Compatibility normalization removed all usable power-setting groups or settings; refusing to import an empty plan.'
            }
            $destinationRoot.Flush()
            $saveOutput = @(& $regExe save $destinationHivePath $normalizedHiveFile /y 2>&1)
            $saveExitCode = $LASTEXITCODE
            if ($saveExitCode -ne 0) {
                throw ("reg.exe save failed (exit {0}) for the normalized HKCU hive: {1}" -f $saveExitCode,($saveOutput -join ' '))
            }
            if (-not (Test-Path -LiteralPath $normalizedHiveFile -PathType Leaf)) {
                throw 'reg.exe save reported success but did not create the normalized power-plan hive.'
            }
        } finally {
            if ($destinationRoot) { try { $destinationRoot.Close() } catch {} }
            if ($sourceRoot) { try { $sourceRoot.Close() } catch {} }
            if ($definitionRoot) { try { $definitionRoot.Close() } catch {} }

            if ($destinationCreated -and $destinationBaseKey) {
                try {
                    $destinationBaseKey.DeleteSubKeyTree($destinationHiveSubKey,$false)
                } catch {
                    Write-Warning ("Could not remove temporary HKCU power-plan staging key '{0}': {1}" -f $destinationHiveSubKey,$_.Exception.Message)
                }
            }
            if ($destinationBaseKey) { try { $destinationBaseKey.Close() } catch {} }
            if ($baseKey) { try { $baseKey.Close() } catch {} }

            if ($loaded) {
                $unloadOutput = @(& $regExe unload $sourceHivePath 2>&1)
                $unloadExitCode = $LASTEXITCODE
                if ($unloadExitCode -ne 0) {
                    throw ("reg.exe unload failed (exit {0}); the temporary source hive may remain mounted at {1}: {2}" -f $unloadExitCode,$sourceHivePath,($unloadOutput -join ' '))
                }
                $loaded = $false
            }
        }

        $normalizedBytes = [IO.File]::ReadAllBytes($normalizedHiveFile)
        if ($normalizedBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($normalizedBytes,0,4) -ne 'regf') {
            throw 'The normalized power-plan hive failed its post-write validation.'
        }
        [IO.File]::Copy($normalizedHiveFile,$fullPath,$true)
    } finally {
        if (-not $loaded -and (Test-Path -LiteralPath $hiveWorkingFile -PathType Leaf)) {
            Remove-Item -LiteralPath $hiveWorkingFile -Force -ErrorAction SilentlyContinue
        }
        if (Test-Path -LiteralPath $normalizedHiveFile -PathType Leaf) {
            Remove-Item -LiteralPath $normalizedHiveFile -Force -ErrorAction SilentlyContinue
        }
    }

    $normalizedBytes = [IO.File]::ReadAllBytes($fullPath)
    if ($normalizedBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($normalizedBytes,0,4) -ne 'regf') {
        throw 'The normalized power-plan hive failed its final validation.'
    }

    return [pscustomobject]@{
        RemovedSubgroups = $removedSubgroups
        RemovedSettings = $removedSettings
        RetainedSubgroups = $retainedSubgroups
        RetainedSettings = $retainedSettings
        NormalizedIndexes = $normalizedIndexes
        RemovedIndexes = $script:VainPowerPlanRemovedIndexes
        Length = $normalizedBytes.Length
    }
}

Write-Host '[VAIN] Applying common VAIN Playbook registry actions...'
foreach ($action in $RegistryKeyActions) {
    try { Invoke-VainRegistryKeyAction $action }
    catch { $script:Failed++; Write-Warning ("Registry key action failed [{0}] {1}: {2}" -f $action.Group,$action.Path,$_.Exception.Message) }
}
foreach ($action in $RegistryActions) { Invoke-VainRegistryValueAction $action }

# 01-setup: import and fully validate the VAIN power scheme.
# Export an existing VAIN scheme before replacing it. Keep Balanced and every
# OEM/custom scheme; only the VAIN GUID is replaced by this importer.
function Get-VainPowerSchemeEntries {
    [CmdletBinding()]
    param([object[]]$Lines)

    $entries = @()
    $guidPattern = '[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}'
    foreach ($line in $Lines) {
        $text = [string]$line
        $match = [regex]::Match($text,$guidPattern)
        if (-not $match.Success) { continue }
        $guid = $match.Value.ToLowerInvariant()
        $suffix = $text.Substring($match.Index + $match.Length).Trim()
        $schemeName = $suffix -replace '^\(', '' -replace '\)\s*\*?\s*$', ''
        $schemeName = $schemeName.Trim()
        $normalizedName = [regex]::Replace($schemeName,'[^A-Za-z0-9\u039B]','').ToUpperInvariant()
        $lambdaCharacter = [string][char]0x039B
        $isVain = $normalizedName -in @('VAIN','VAINV14',('V' + $lambdaCharacter + 'IN'),('V' + $lambdaCharacter + 'INV14'))
        $entries += [pscustomobject]@{
            Guid = $guid
            Name = $schemeName
            IsVain = $isVain
            Line = $text
        }
    }
    return $entries
}

function Resolve-VainPowerSchemeCandidate {
    [CmdletBinding()]
    param(
        [object[]]$Candidates = @(),
        [string]$MarkerGuid,
        [string]$RequestedGuid,
        [string[]]$KnownGuids = @()
    )

    $candidateList = @($Candidates | Where-Object { $_ -and $_.Guid } | Sort-Object Guid -Unique)
    $markerMatches = @()
    $knownMatches = @()
    $legacyMatches = @()
    $canonicalMatches = @()

    if ($MarkerGuid) {
        $markerMatches = @($candidateList | Where-Object { [string]$_.Guid -eq $MarkerGuid })
    }
    if ($KnownGuids.Count -gt 0) {
        $knownMatches = @($candidateList | Where-Object { $KnownGuids -contains [string]$_.Guid })
    }
    if ($RequestedGuid) {
        $legacyMatches = @($candidateList | Where-Object { [string]$_.Guid -eq $RequestedGuid })
    }
    $canonicalMatches = @($candidateList | Where-Object { [string]$_.Name -ieq 'VAIN V14' })

    if ($markerMatches.Count -eq 1) {
        $selected = $markerMatches[0]
        $reason = 'persisted GUID marker'
    } elseif ($knownMatches.Count -eq 1) {
        $selected = $knownMatches[0]
        $reason = 'explicitly identified prior VAIN scheme GUID'
    } elseif ($legacyMatches.Count -eq 1) {
        $selected = $legacyMatches[0]
        $reason = 'reserved legacy VAIN GUID'
    } elseif ($canonicalMatches.Count -eq 1) {
        $selected = $canonicalMatches[0]
        $reason = 'unique VAIN V14 display name'
    } elseif ($candidateList.Count -eq 1) {
        $selected = $candidateList[0]
        $reason = 'only detected VAIN candidate'
    } else {
        $selected = $null
        $reason = if ($candidateList.Count -gt 1) { 'ambiguous VAIN candidates; preserve all' } else { 'no existing VAIN candidate' }
    }

    $unselected = @()
    foreach ($candidate in $candidateList) {
        if (-not $selected -or [string]$candidate.Guid -ne [string]$selected.Guid) {
            $unselected += [string]$candidate.Guid
        }
    }

    return [pscustomobject]@{
        Guid = if ($selected) { [string]$selected.Guid } else { $null }
        Reason = $reason
        Ambiguous = ($candidateList.Count -gt 1 -and -not $selected)
        CandidateGuids = @($candidateList | ForEach-Object { [string]$_.Guid })
        UnselectedGuids = @($unselected)
    }
}

function Get-VainPowerSchemeGuids {
    [CmdletBinding()]
    param([object[]]$Lines)

    $entries = @(Get-VainPowerSchemeEntries -Lines $Lines)
    return @($entries | ForEach-Object { $_.Guid } | Select-Object -Unique)
}

# Always omit the optional import GUID so Windows creates a unique scheme identity.
# Prefer the GUID printed by successful /import output because /list can lag;
# only fall back to a before/after /list comparison when that output omits it.
# Windows normally prints the assigned scheme GUID in its successful import output.
# Prefer that authoritative value: powercfg /list can briefly lag behind /import.
# Use the before/after list comparison only as a fallback for output that omits it.
function Invoke-VainPowerSchemeImport {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][string]$PowerCfgPath,
        [Parameter(Mandatory=$true)][string]$FilePath,
        [Parameter(Mandatory=$true)][string]$RequestedGuid,
        [string[]]$ExistingGuids = @()
    )

    $importOutput = @(& $PowerCfgPath /import $FilePath 2>&1)
    $importExitCode = $LASTEXITCODE
    if ($importExitCode -ne 0) {
        $fileExists = Test-Path -LiteralPath $FilePath -PathType Leaf
        $fileLength = if ($fileExists) { (Get-Item -LiteralPath $FilePath).Length } else { 0 }
        throw ("powercfg /import with OS-generated GUID failed (exit {0}). File='{1}'; exists={2}; bytes={3}. Legacy VAIN GUID='{4}'. Native output: {5}" -f $importExitCode,$FilePath,$fileExists,$fileLength,$RequestedGuid,($importOutput -join ' '))
    }

    $importText = $importOutput -join ' '
    $reportedGuidPattern = '(?i)\bGUID\s*:\s*\{?([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\}?'
    $reportedGuidMatch = [regex]::Match($importText,$reportedGuidPattern)
    $listOutput = @()
    $afterGuids = @()
    $createdGuids = @()
    $actualGuid = $null

    if ($reportedGuidMatch.Success) {
        # The GUID printed by successful /import identifies this invocation's import
        # even if an immediately-following /list snapshot has not refreshed yet.
        $actualGuid = $reportedGuidMatch.Groups[1].Value.ToLowerInvariant()
        if ($ExistingGuids -contains $actualGuid) {
            throw ("powercfg /import reported GUID {0}, but that GUID was already present before import. Refusing to treat an existing power scheme as newly imported. Existing GUIDs: {1}. Native output: {2}" -f $actualGuid,($ExistingGuids -join ','),$importText)
        }
        $createdGuids = @($actualGuid)
        Write-Host ("Using the new scheme GUID {0} reported directly by successful powercfg /import." -f $actualGuid)
    } else {
        # Some localized or older powercfg builds may not include a parseable
        # GUID in their success text. Fall back to the pre/post /list comparison.
        $listExitCode = 0
        for ($attempt = 0; $attempt -lt 6; $attempt++) {
            if ($attempt -gt 0) { Start-Sleep -Milliseconds 500 }
            $listOutput = @(& $PowerCfgPath /list 2>&1)
            $listExitCode = $LASTEXITCODE
            if ($listExitCode -ne 0) {
                throw ("Could not enumerate power schemes after import (exit {0}): {1}" -f $listExitCode,($listOutput -join ' '))
            }
            $afterGuids = @(Get-VainPowerSchemeGuids -Lines $listOutput)
            $createdGuids = @($afterGuids | Where-Object { $ExistingGuids -notcontains $_ })
            if ($createdGuids.Count -gt 0) { break }
        }

        if ($createdGuids.Count -ne 1) {
            $fileExists = Test-Path -LiteralPath $FilePath -PathType Leaf
            $fileLength = if ($fileExists) { (Get-Item -LiteralPath $FilePath).Length } else { 0 }
            throw ("powercfg /import returned exit code 0, emitted no parseable GUID, and the before/after scheme comparison found {0} new GUID(s). Existing GUIDs: {1}. Current GUIDs: {2}. File='{3}'; exists={4}; bytes={5}. Native output: {6}" -f $createdGuids.Count,($ExistingGuids -join ','),($afterGuids -join ','),$FilePath,$fileExists,$fileLength,$importText)
        }

        $actualGuid = [string]$createdGuids[0]
    }

    Write-Host ("Windows-generated scheme GUID {0} adopted for VAIN; legacy/requested GUID was {1}." -f $actualGuid,$RequestedGuid)

    return [pscustomobject]@{
        Guid = $actualGuid
        LegacyGuid = $RequestedGuid
        CreatedGuids = @($createdGuids)
        ImportOutput = @($importOutput)
        ListOutput = @($listOutput)
    }
}

$powerPlan = Join-Path $AssetDirectory 'vain.pow'
$powerGuid = '01010110-0110-0001-0110-100101101110'
$requestedPowerGuid = $powerGuid
$knownVainGuids = @('e38432d7-2317-4218-8bd1-c13df3d06007')
$expectedPowerPlanGitSha1 = '5956fa3ec20035ce3e1506f4ba93c86b8942ed7c'
# Always invoke the native 64-bit powercfg on a 64-bit OS, even when a
# 32-bit launcher started Windows PowerShell (System32 would be WOW64-redirected).
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $powerCfgPath = Join-Path $env:SystemRoot 'Sysnative\powercfg.exe'
} else {
    $powerCfgPath = Join-Path $env:SystemRoot 'System32\powercfg.exe'
}
$powerPlanImportDirectory = Join-Path $env:ProgramData 'Vain\PowerPlanImports'
$powerPlanBackupDirectory = Join-Path $env:ProgramData 'Vain\PowerPlanBackups'
$powerPlanGuidMarker = Join-Path $powerPlanImportDirectory 'active-vain-guid.txt'
$powerPlanBackup = Join-Path $powerPlanBackupDirectory ('vain-before-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.pow')
$hadExistingVainPlan = $false
$existingVainPlanRemoved = $false
$importAttempted = $false
$backupCreated = $false
$previousActiveGuid = $null
$rollbackActiveGuid = $null
$existingVainGuid = $null
$restoredVainGuid = $null
$schemeGuidsBeforeImport = @()
$createdPowerGuids = @()

if (Test-Path -LiteralPath $powerPlan) {
    try {
        if (-not (Test-Path -LiteralPath $powerCfgPath)) { throw "powercfg.exe was not found at $powerCfgPath." }

        $powerPlan = (Resolve-Path -LiteralPath $powerPlan -ErrorAction Stop).Path
        $powerPlanBytes = [IO.File]::ReadAllBytes($powerPlan)
        if ($powerPlanBytes.Length -lt 1024) { throw 'vain.pow is unexpectedly small or truncated.' }

        $gitHeader = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $powerPlanBytes.Length) + [char]0)
        $gitPayload = New-Object byte[] ($gitHeader.Length + $powerPlanBytes.Length)
        [Array]::Copy($gitHeader, 0, $gitPayload, 0, $gitHeader.Length)
        [Array]::Copy($powerPlanBytes, 0, $gitPayload, $gitHeader.Length, $powerPlanBytes.Length)
        $sha1Provider = [Security.Cryptography.SHA1]::Create()
        try {
            $sha1 = [BitConverter]::ToString($sha1Provider.ComputeHash($gitPayload)).Replace('-', '').ToLowerInvariant()
        } finally {
            $sha1Provider.Dispose()
        }
        if ($sha1 -ne $expectedPowerPlanGitSha1) {
            throw ("vain.pow integrity mismatch. Expected Git blob SHA-1 {0}; got {1}." -f $expectedPowerPlanGitSha1, $sha1)
        }

        if (-not (Test-Path -LiteralPath $powerPlanImportDirectory -PathType Container)) {
            New-Item -Path $powerPlanImportDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        }
        $powerPlanImportFile = Join-Path $powerPlanImportDirectory ('vain-' + [Guid]::NewGuid().ToString('N') + '.pow')
        [IO.File]::WriteAllBytes($powerPlanImportFile, $powerPlanBytes)
        $powerPlanImportFile = [IO.Path]::GetFullPath($powerPlanImportFile)
        if (-not (Test-Path -LiteralPath $powerPlanImportFile -PathType Leaf)) {
            throw ("The staged power-plan file does not exist: {0}" -f $powerPlanImportFile)
        }
        $stagedBytes = [IO.File]::ReadAllBytes($powerPlanImportFile)
        if ($stagedBytes.Length -ne $powerPlanBytes.Length) {
            throw ("The staged power-plan file length mismatch. Source={0}, staged={1}." -f $powerPlanBytes.Length, $stagedBytes.Length)
        }
        $stagedHeader = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $stagedBytes.Length) + [char]0)
        $stagedPayload = New-Object byte[] ($stagedHeader.Length + $stagedBytes.Length)
        [Array]::Copy($stagedHeader, 0, $stagedPayload, 0, $stagedHeader.Length)
        [Array]::Copy($stagedBytes, 0, $stagedPayload, $stagedHeader.Length, $stagedBytes.Length)
        $stagedShaProvider = [Security.Cryptography.SHA1]::Create()
        try {
            $stagedSha1 = [BitConverter]::ToString($stagedShaProvider.ComputeHash($stagedPayload)).Replace('-', '').ToLowerInvariant()
        } finally {
            $stagedShaProvider.Dispose()
        }
        if ($stagedSha1 -ne $expectedPowerPlanGitSha1) {
            throw ("The staged power-plan copy failed Git blob verification. Expected {0}; got {1}." -f $expectedPowerPlanGitSha1, $stagedSha1)
        }
        $powerPlanVerifiedFile = $powerPlanImportFile
        $powerPlanImportFile = Join-Path $powerPlanImportDirectory ('vain-' + [Guid]::NewGuid().ToString('N') + '-normalized.pow')
        [IO.File]::Copy($powerPlanVerifiedFile,$powerPlanImportFile,$false)
        $powerPlanImportFile = [IO.Path]::GetFullPath($powerPlanImportFile)
        $normalization = Invoke-VainPowerPlanCompatibilityNormalization -Path $powerPlanImportFile
        $importBytes = [IO.File]::ReadAllBytes($powerPlanImportFile)
        if ($importBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($importBytes,0,4) -ne 'regf') {
            throw 'The normalized VAIN power-plan file is missing, truncated or is not a registry hive.'
        }
        Write-Host ("Power-plan source: {0}" -f $powerPlan)
        Write-Host ("Verified source copy: {0} ({1} bytes, Git blob SHA-1 {2})" -f $powerPlanVerifiedFile, $stagedBytes.Length, $stagedSha1)
        Write-Host ("Normalized import copy: {0} ({1} bytes)" -f $powerPlanImportFile, $importBytes.Length)
        Write-Host ("Power-plan compatibility pass: removed {0} unsupported subgroup(s), removed {1} unsupported setting(s), removed {2} invalid AC/DC index(es), normalized {3} AC/DC index value(s)." -f $normalization.RemovedSubgroups,$normalization.RemovedSettings,$normalization.RemovedIndexes,$normalization.NormalizedIndexes)
            Write-Host ("preserved {0} Windows-managed CPU/device/interrupt subgroups" -f $preservedDefaultSubgroups)
        Write-Host ("Powercfg executable: {0}" -f $powerCfgPath)

        $existingSchemes = @(& $powerCfgPath /list 2>&1)
        $listExitCode = $LASTEXITCODE
        if ($listExitCode -ne 0) { throw ("powercfg /list failed (exit {0}): {1}" -f $listExitCode, ($existingSchemes -join ' ')) }
        $existingEntries = @(Get-VainPowerSchemeEntries -Lines $existingSchemes)
        $existingGuids = @(Get-VainPowerSchemeGuids -Lines $existingSchemes)
        $schemeGuidsBeforeImport = @($existingGuids)

        $markerGuid = $null
        if (Test-Path -LiteralPath $powerPlanGuidMarker -PathType Leaf) {
            try {
                $markerGuid = ([IO.File]::ReadAllText($powerPlanGuidMarker)).Trim().ToLowerInvariant()
                if ($markerGuid -notmatch '^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$') {
                    $markerGuid = $null
                }
            } catch {
                Write-Warning ("Could not read the previous VAIN power-plan GUID marker: {0}" -f $_.Exception.Message)
            }
        }

        $existingVainCandidates = @()
        $powerSchemesRegistryRoot = 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes'
        foreach ($entry in $existingEntries) {
            $isVainScheme = [bool]$entry.IsVain
            $isKnownVainGuid = ($entry.Guid -eq $requestedPowerGuid) -or ($knownVainGuids -contains $entry.Guid) -or ($markerGuid -and $entry.Guid -eq $markerGuid)
            $descriptionMatches = $false
            if (-not $isVainScheme -and -not $isKnownVainGuid) {
                $schemeMetadataPath = Join-Path $powerSchemesRegistryRoot $entry.Guid
                try {
                    $schemeMetadata = Get-ItemProperty -LiteralPath $schemeMetadataPath -ErrorAction Stop
                    $schemeDescription = [string]$schemeMetadata.Description
                    $descriptionMatches = $schemeDescription -match '(?i)(dsc\.gg/vainn|VAIN\s+LLC)'
                } catch {
                    # Some OEM schemes do not expose readable description metadata.
                }
            }
            if ($isKnownVainGuid -or $isVainScheme -or $descriptionMatches) {
                $alreadyAdded = @($existingVainCandidates | Where-Object { [string]$_.Guid -eq $entry.Guid }).Count -gt 0
                if (-not $alreadyAdded) {
                    $evidence = @()
                    if ($isKnownVainGuid) { $evidence += 'KnownGuid' }
                    if ($isVainScheme) { $evidence += 'DisplayName' }
                    if ($descriptionMatches) { $evidence += 'Description' }
                    $existingVainCandidates += [pscustomobject]@{
                        Guid = [string]$entry.Guid
                        Name = [string]$entry.Name
                        Evidence = @($evidence)
                    }
                }
            }
        }

        $candidateResolution = Resolve-VainPowerSchemeCandidate -Candidates $existingVainCandidates -MarkerGuid $markerGuid -RequestedGuid $requestedPowerGuid -KnownGuids $knownVainGuids
        $existingVainGuid = [string]$candidateResolution.Guid
        if ($existingVainGuid) {
            $hadExistingVainPlan = $true
            Write-Host ("Selected existing VAIN scheme {0} ({1}) for backup/replacement." -f $existingVainGuid,$candidateResolution.Reason)
            if ($candidateResolution.UnselectedGuids.Count -gt 0) {
                Write-Warning ("Additional VAIN-looking scheme(s) will be preserved rather than deleted without ownership proof. Unselected candidate GUIDs: {0}" -f ($candidateResolution.UnselectedGuids -join ', '))
            }
        } elseif ($candidateResolution.Ambiguous) {
            Write-Warning ("Preserving ambiguous existing VAIN power schemes because neither the saved GUID marker, legacy GUID nor a unique VAIN V14 name identifies one canonical copy. A fresh Windows-generated VAIN plan will be imported; the new GUID marker will identify it for subsequent runs. Unselected candidate GUIDs: {0}" -f ($candidateResolution.CandidateGuids -join ', '))
        }

        $activeBefore = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeExitCode = $LASTEXITCODE
        if ($activeExitCode -ne 0) { throw ("powercfg /getactivescheme failed: " + ($activeBefore -join ' ')) }
        foreach ($line in $activeBefore) {
            if ([string]$line -match '([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})') {
                $previousActiveGuid = $Matches[1].ToLowerInvariant()
                break
            }
        }
        if (-not $previousActiveGuid) { throw ("Could not identify the active power scheme: " + ($activeBefore -join ' ')) }
        $rollbackActiveGuid = $previousActiveGuid

        if ($hadExistingVainPlan) {
            if (-not (Test-Path -LiteralPath $powerPlanBackupDirectory)) {
                New-Item -Path $powerPlanBackupDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
            }

            $exportOutput = @(& $powerCfgPath /export $powerPlanBackup $existingVainGuid 2>&1)
            $exportExitCode = $LASTEXITCODE
            if ($exportExitCode -ne 0 -or -not (Test-Path -LiteralPath $powerPlanBackup) -or (Get-Item -LiteralPath $powerPlanBackup).Length -lt 1024) {
                throw ("Could not export the existing VAIN power plan {0} for rollback (exit {1}): {2}" -f $existingVainGuid,$exportExitCode,($exportOutput -join ' '))
            }
            $backupCreated = $true
            Write-Host ("Existing VAIN power plan backup: {0} (GUID {1})" -f $powerPlanBackup,$existingVainGuid)

            if ($previousActiveGuid -eq $existingVainGuid) {
                $balancedGuid = '381b4222-f694-41f0-9685-ff5bb260df2e'
                if ($existingGuids -contains $balancedGuid) {
                    $rollbackActiveGuid = $balancedGuid
                } else {
                    $rollbackActiveGuid = $existingGuids | Where-Object { $_ -ne $existingVainGuid } | Select-Object -First 1
                }
                if (-not $rollbackActiveGuid) {
                    throw 'The existing VAIN plan is active, but no other power scheme is available for a safe replacement.'
                }

                $switchOutput = @(& $powerCfgPath /setactive $rollbackActiveGuid 2>&1)
                $switchExitCode = $LASTEXITCODE
                if ($switchExitCode -ne 0) {
                    throw ("Could not switch temporarily to power scheme {0}: {1}" -f $rollbackActiveGuid, ($switchOutput -join ' '))
                }
            }

            $deleteOutput = @(& $powerCfgPath /delete $existingVainGuid 2>&1)
            $deleteExitCode = $LASTEXITCODE
            if ($deleteExitCode -ne 0) {
                throw ("Could not replace the previous VAIN plan {0} (exit {1}): {2}" -f $existingVainGuid,$deleteExitCode,($deleteOutput -join ' '))
            }
            $existingVainPlanRemoved = $true
        }

        $schemesBeforeImport = @(& $powerCfgPath /list 2>&1)
        $beforeImportExitCode = $LASTEXITCODE
        if ($beforeImportExitCode -ne 0) {
            throw ("Could not capture power schemes before VAIN import (exit {0}): {1}" -f $beforeImportExitCode,($schemesBeforeImport -join ' '))
        }
        $schemeGuidsBeforeImport = @(Get-VainPowerSchemeGuids -Lines $schemesBeforeImport)
        if ($existingVainGuid -and ($schemeGuidsBeforeImport -contains $existingVainGuid)) {
            throw ("The previous VAIN power scheme {0} is still present after the delete command; refusing to create a duplicate." -f $existingVainGuid)
        }

        $importAttempted = $true
        $importResult = Invoke-VainPowerSchemeImport -PowerCfgPath $powerCfgPath -FilePath $powerPlanImportFile -RequestedGuid $requestedPowerGuid -ExistingGuids $schemeGuidsBeforeImport
        $powerGuid = [string]$importResult.Guid
        $createdPowerGuids = @($importResult.CreatedGuids)

        # Give dynamically-assigned plans a stable ASCII display name so future
        # runs can identify the VAIN scheme even if the marker file is removed.
        $renameOutput = @(& $powerCfgPath /changename $powerGuid 'VAIN V14' 2>&1)
        $renameExitCode = $LASTEXITCODE
        if ($renameExitCode -ne 0) {
            Write-Warning ("Could not set the VAIN power-plan display name (GUID {0}): {1}" -f $powerGuid,($renameOutput -join ' '))
        }

        # Query the complete imported scheme before activating it. This confirms
        # that powercfg can enumerate its setting tree, not merely its GUID.
        $queryOutput = @(& $powerCfgPath /query $powerGuid 2>&1)
        $queryExitCode = $LASTEXITCODE
        $queryText = $queryOutput -join ' '
        $queryGuidCount = [regex]::Matches($queryText, '[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}').Count
        if ($queryExitCode -ne 0 -or $queryOutput.Count -eq 0 -or $queryGuidCount -lt 2) {
            throw ("The imported VAIN plan {0} could not be fully queried (exit {1}): {2}" -f $powerGuid,$queryExitCode,($queryOutput -join ' '))
        }

        $activateOutput = @(& $powerCfgPath /setactive $powerGuid 2>&1)
        $activateExitCode = $LASTEXITCODE
        if ($activateExitCode -ne 0) {
            throw ("Could not activate imported VAIN power plan {0} (exit {1}): {2}" -f $powerGuid,$activateExitCode,($activateOutput -join ' '))
        }
        $activeAfter = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeAfterExitCode = $LASTEXITCODE
        if ($activeAfterExitCode -ne 0 -or -not (($activeAfter -join ' ') -match [regex]::Escape($powerGuid))) {
            throw ("VAIN power plan activation could not be confirmed for GUID {0}: {1}" -f $powerGuid,($activeAfter -join ' '))
        }

        $markerTemporary = $powerPlanGuidMarker + '.tmp'
        [IO.File]::WriteAllText($markerTemporary,$powerGuid,[Text.Encoding]::ASCII)
        Move-Item -LiteralPath $markerTemporary -Destination $powerPlanGuidMarker -Force -ErrorAction Stop
        Write-Host ("VAIN power plan imported, queried and activated successfully. GUID={0}; {1} query lines verified." -f $powerGuid,$queryOutput.Count)
        Write-Host 'Existing Balanced, OEM and custom power schemes were preserved.'
    } catch {
        $powerPlanError = $_.Exception.Message
        $script:Failed++
        $script:PowerPlanFailed = $true
        Write-Warning ("VAIN power-plan setup failed: " + $powerPlanError)

        # Compare against the immediately-before-import list. Roll back only schemes
        # created by this invocation; never delete unrelated/Balanced/OEM plans.
        try {
            if ($existingVainPlanRemoved -or $importAttempted) {
                $currentSchemes = @(& $powerCfgPath /list 2>&1)
                $currentListExitCode = $LASTEXITCODE
                if ($currentListExitCode -ne 0) {
                    throw ("Could not enumerate schemes during rollback (exit {0}): {1}" -f $currentListExitCode,($currentSchemes -join ' '))
                }
                $currentGuids = @(Get-VainPowerSchemeGuids -Lines $currentSchemes)
                $unexpectedCreatedGuids = @($currentGuids | Where-Object { $schemeGuidsBeforeImport -notcontains $_ })
                $cleanupGuids = @($createdPowerGuids + $unexpectedCreatedGuids | Sort-Object -Unique)

                foreach ($createdGuid in $cleanupGuids) {
                    if ($currentGuids -contains $createdGuid) {
                        $activeNow = @(& $powerCfgPath /getactivescheme 2>&1)
                        $activeNowGuid = $null
                        foreach ($line in $activeNow) {
                            if ([string]$line -match '([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})') {
                                $activeNowGuid = $Matches[1].ToLowerInvariant()
                                break
                            }
                        }
                        if ($activeNowGuid -eq $createdGuid -and $rollbackActiveGuid -and ($currentGuids -contains $rollbackActiveGuid)) {
                            $switchBack = @(& $powerCfgPath /setactive $rollbackActiveGuid 2>&1)
                            if ($LASTEXITCODE -ne 0) {
                                Write-Warning ("Could not switch away from newly-created scheme {0}: {1}" -f $createdGuid,($switchBack -join ' '))
                            }
                        }
                        $deleteCreatedOutput = @(& $powerCfgPath /delete $createdGuid 2>&1)
                        if ($LASTEXITCODE -ne 0) {
                            Write-Warning ("Could not remove newly-created power scheme {0}: {1}" -f $createdGuid,($deleteCreatedOutput -join ' '))
                        }
                    }
                }

                if ($hadExistingVainPlan -and $backupCreated -and (Test-Path -LiteralPath $powerPlanBackup)) {
                    $restoreSchemesBefore = @(& $powerCfgPath /list 2>&1)
                    $restoreListExit = $LASTEXITCODE
                    if ($restoreListExit -ne 0) {
                        throw ("Could not enumerate schemes before restoring the saved VAIN plan: {0}" -f ($restoreSchemesBefore -join ' '))
                    }
                    $restoreGuidsBefore = @(Get-VainPowerSchemeGuids -Lines $restoreSchemesBefore)
                    $restoreResult = Invoke-VainPowerSchemeImport -PowerCfgPath $powerCfgPath -FilePath $powerPlanBackup -RequestedGuid $existingVainGuid -ExistingGuids $restoreGuidsBefore
                    $restoredVainGuid = [string]$restoreResult.Guid
                    $markerTemporary = $powerPlanGuidMarker + '.tmp'
                    [IO.File]::WriteAllText($markerTemporary,$restoredVainGuid,[Text.Encoding]::ASCII)
                    Move-Item -LiteralPath $markerTemporary -Destination $powerPlanGuidMarker -Force -ErrorAction Stop
                    Write-Warning ("Restored the previous VAIN power plan under GUID {0}." -f $restoredVainGuid)
                }
            }

            $restoreActiveGuid = $previousActiveGuid
            if ($restoredVainGuid -and $previousActiveGuid -eq $existingVainGuid) {
                $restoreActiveGuid = $restoredVainGuid
            }
            if ($restoreActiveGuid) {
                $restoreSchemes = @(& $powerCfgPath /list 2>&1)
                $restoreGuids = @(Get-VainPowerSchemeGuids -Lines $restoreSchemes)
                if ($restoreGuids -contains $restoreActiveGuid) {
                    $restoreActiveOutput = @(& $powerCfgPath /setactive $restoreActiveGuid 2>&1)
                    if ($LASTEXITCODE -ne 0) {
                        Write-Warning ("Could not restore active scheme {0}: {1}" -f $restoreActiveGuid,($restoreActiveOutput -join ' '))
                    }
                } else {
                    Write-Warning ("The previously active power scheme {0} is not present after rollback." -f $restoreActiveGuid)
                }
            }

            if (-not $hadExistingVainPlan -and $existingVainCandidates.Count -eq 0 -and (Test-Path -LiteralPath $powerPlanGuidMarker -PathType Leaf)) {
                Remove-Item -LiteralPath $powerPlanGuidMarker -Force -ErrorAction SilentlyContinue
            }
        } catch {
            Write-Warning ("Power-plan rollback also reported an error: " + $_.Exception.Message)
        }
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
    Write-Error 'VAIN power-plan import failed. The finalizer must stop; rollback of the previous VAIN plan was attempted where possible.'
    exit 1
}
) {
                        $validValues += [UInt64]::Parse($Matches[1],[Globalization.NumberStyles]::HexNumber)
                    } elseif ($possibleName -match '^\d+
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][Microsoft.Win32.RegistryKey]$Source,
        [Parameter(Mandatory=$true)][Microsoft.Win32.RegistryKey]$Destination,
        [switch]$IncludeChildren
    )

    $normalized = 0
    foreach ($valueName in $Source.GetValueNames()) {
        $kind = $Source.GetValueKind($valueName)
        $value = $Source.GetValue(
            $valueName,
            $null,
            [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
        )
        if (($valueName -eq 'ACSettingIndex' -or $valueName -eq 'DCSettingIndex') -and
            $kind -eq [Microsoft.Win32.RegistryValueKind]::Binary) {
            if (($value -isnot [byte[]]) -or $value.Length -ne 4) {
                throw ("{0}\{1} has a REG_BINARY index with an invalid length; expected exactly four bytes." -f $Source.Name,$valueName)
            }
            $value = [BitConverter]::ToInt32($value,0)
            $kind = [Microsoft.Win32.RegistryValueKind]::DWord
            $normalized++
        }
        try {
            $Destination.SetValue($valueName,$value,$kind)
        } catch {
            throw ("Could not write normalized value '{0}' under '{1}': {2}" -f $valueName,$Destination.Name,$_.Exception.Message)
        }
    }

    if ($IncludeChildren) {
        foreach ($childName in $Source.GetSubKeyNames()) {
            $sourceChild = $null
            $destinationChild = $null
            try {
                try {
                    $sourceChild = $Source.OpenSubKey($childName,$false)
                } catch {
                    throw ("Could not read source power-plan key '{0}\{1}': {2}" -f $Source.Name,$childName,$_.Exception.Message)
                }
                if (-not $sourceChild) {
                    throw ("Source power-plan key '{0}\{1}' disappeared while normalizing." -f $Source.Name,$childName)
                }
                try {
                    $destinationChild = $Destination.CreateSubKey($childName)
                } catch {
                    throw ("Could not create normalized power-plan key '{0}\{1}': {2}" -f $Destination.Name,$childName,$_.Exception.Message)
                }
                if (-not $destinationChild) {
                    throw ("Could not create normalized power-plan key '{0}\{1}'." -f $Destination.Name,$childName)
                }
                $normalized += [int](Copy-VainPowerPlanRegistryNode -Source $sourceChild -Destination $destinationChild -IncludeChildren)
            } finally {
                if ($destinationChild) { $destinationChild.Close() }
                if ($sourceChild) { $sourceChild.Close() }
            }
        }
    }
    return [int]$normalized
}

# Rebuild a normalized hive from read-only source data. The imported hive can
# have ACLs that reject OpenSubKey(...,$true), even in an elevated process.
# Therefore, never request write access to that hive: copy only locally defined
# power-setting GUIDs into a fresh HKCU key, then export it with reg.exe save.
function Invoke-VainPowerPlanCompatibilityNormalization {
    [CmdletBinding()]
    param([Parameter(Mandatory=$true)][string]$Path)

    $fullPath = [IO.Path]::GetFullPath($Path)
    if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
        throw ("Power-plan compatibility input is missing: {0}" -f $fullPath)
    }
    $inputBytes = [IO.File]::ReadAllBytes($fullPath)
    if ($inputBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($inputBytes,0,4) -ne 'regf') {
        throw 'Power-plan compatibility input is not a valid registry-hive file.'
    }

    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $regExe = Join-Path $env:SystemRoot 'Sysnative\reg.exe'
    } else {
        $regExe = Join-Path $env:SystemRoot 'System32\reg.exe'
    }
    if (-not (Test-Path -LiteralPath $regExe -PathType Leaf)) {
        throw ("reg.exe was not found at {0}." -f $regExe)
    }

    $workingDirectory = [IO.Path]::GetDirectoryName($fullPath)
    $uniqueId = [Guid]::NewGuid().ToString('N')
    $hiveWorkingFile = Join-Path $workingDirectory (
        [IO.Path]::GetFileNameWithoutExtension($fullPath) + '-' + $uniqueId + '.hiv'
    )
    $normalizedHiveFile = Join-Path $workingDirectory (
        [IO.Path]::GetFileNameWithoutExtension($fullPath) + '-normalized-' + $uniqueId + '.hiv'
    )
    [IO.File]::Copy($fullPath,$hiveWorkingFile,$false)

    $sourceHiveName = 'VAINPOWSRC_' + $uniqueId
    $sourceHivePath = 'HKLM\' + $sourceHiveName
    $destinationHiveSubKey = 'Software\VAINPOWDST_' + $uniqueId
    $destinationHivePath = 'HKCU\' + $destinationHiveSubKey
    $loaded = $false
    $baseKey = $null
    $destinationBaseKey = $null
    $definitionRoot = $null
    $sourceRoot = $null
    $destinationRoot = $null
    $destinationCreated = $false
    $removedSubgroups = 0
    $removedSettings = 0
    $retainedSubgroups = 0
    $retainedSettings = 0
    $normalizedIndexes = 0

    try {
        $loadOutput = @(& $regExe load $sourceHivePath $hiveWorkingFile 2>&1)
        $loadExitCode = $LASTEXITCODE
        if ($loadExitCode -ne 0) {
            throw ("reg.exe load failed (exit {0}): {1}" -f $loadExitCode,($loadOutput -join ' '))
        }
        $loaded = $true

        try {
            $registryView = [Microsoft.Win32.RegistryView]::Default
            if ([Environment]::Is64BitOperatingSystem) {
                $registryView = [Microsoft.Win32.RegistryView]::Registry64
            }
            $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
                [Microsoft.Win32.RegistryHive]::LocalMachine,
                $registryView
            )
            try {
                $definitionRoot = $baseKey.OpenSubKey('SYSTEM\CurrentControlSet\Control\Power\PowerSettings',$false)
            } catch {
                throw ("Could not read Windows power-setting definitions at HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerSettings: {0}" -f $_.Exception.Message)
            }
            if (-not $definitionRoot) {
                throw 'Windows power-setting definitions could not be opened from HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerSettings.'
            }
            try {
                # Read-only source hive: do not ask for write access to VAIN's
                # imported key, whose exported ACL can deny that access.
                $sourceRoot = $baseKey.OpenSubKey($sourceHiveName,$false)
            } catch {
                throw ("Could not open imported VAIN power-plan hive HKLM\{0} read-only: {1}" -f $sourceHiveName,$_.Exception.Message)
            }
            if (-not $sourceRoot) {
                throw ("The imported VAIN power-plan hive HKLM\{0} could not be opened read-only." -f $sourceHiveName)
            }

            $destinationBaseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
                [Microsoft.Win32.RegistryHive]::CurrentUser,
                $registryView
            )
            try {
                # HKCU\Software gives this process a fresh ACL inherited from
                # its own profile, independent of the source hive's ACLs.
                $destinationRoot = $destinationBaseKey.CreateSubKey($destinationHiveSubKey)
            } catch {
                throw ("Could not create the temporary HKCU power-plan staging key '{0}': {1}" -f $destinationHiveSubKey,$_.Exception.Message)
            }
            if (-not $destinationRoot) {
                throw ("Could not create the temporary HKCU power-plan staging key '{0}'." -f $destinationHiveSubKey)
            }
            $destinationCreated = $true

            $normalizedIndexes += [int](Copy-VainPowerPlanRegistryNode -Source $sourceRoot -Destination $destinationRoot)
            $preservedDefaultSubgroups = 0
            foreach ($groupName in @($sourceRoot.GetSubKeyNames())) {
                $groupDefinition = $null
                $sourceGroup = $null
                $destinationGroup = $null
                try {
                    try {
                        if ($groupName.ToLowerInvariant() -notin @(
                '0d7dbae2-4294-402a-ba8e-26777e8488cd',
                '7516b95f-f776-4464-8c53-06167f40cc99'
            )) {
                $preservedDefaultSubgroups++
                continue
            }
            $groupDefinition = $definitionRoot.OpenSubKey($groupName,$false)
                    } catch {
                        throw ("Could not read Windows power-setting subgroup definition '{0}': {1}" -f $groupName,$_.Exception.Message)
                    }
                    $validGroup = $false
                    if ($groupDefinition) {
                        $validGroup = ($groupDefinition.GetValueNames() -contains 'FriendlyName') -and
                            ($null -ne $groupDefinition.GetValue('FriendlyName',$null))
                    }
                    if (-not $validGroup) {
                        $removedSubgroups++
                        continue
                    }

                    try {
                        $sourceGroup = $sourceRoot.OpenSubKey($groupName,$false)
                    } catch {
                        throw ("Could not read source power-plan subgroup '{0}': {1}" -f $groupName,$_.Exception.Message)
                    }
                    if (-not $sourceGroup) {
                        throw ("Source power-plan subgroup '{0}' disappeared while normalizing." -f $groupName)
                    }
                    $destinationGroup = $destinationRoot.CreateSubKey($groupName)
                    if (-not $destinationGroup) {
                        throw ("Could not create normalized power-plan subgroup '{0}'." -f $groupName)
                    }
                    $normalizedIndexes += [int](Copy-VainPowerPlanRegistryNode -Source $sourceGroup -Destination $destinationGroup)
                    $retainedSubgroups++

                    foreach ($settingName in @($sourceGroup.GetSubKeyNames())) {
                        $settingDefinition = $null
                        $sourceSetting = $null
                        $destinationSetting = $null
                        try {
                            try {
                                $settingDefinition = $groupDefinition.OpenSubKey($settingName,$false)
                            } catch {
                                throw ("Could not read Windows power-setting definition '{0}\{1}': {2}" -f $groupName,$settingName,$_.Exception.Message)
                            }
                            $validSetting = $false
                            if ($settingDefinition) {
                                $validSetting = ($settingDefinition.GetValueNames() -contains 'FriendlyName') -and
                                    ($null -ne $settingDefinition.GetValue('FriendlyName',$null))
                            }
                            if (-not $validSetting) {
                                $removedSettings++
                                continue
                            }

                            try {
                                $sourceSetting = $sourceGroup.OpenSubKey($settingName,$false)
                            } catch {
                                throw ("Could not read source power-plan setting '{0}\{1}': {2}" -f $groupName,$settingName,$_.Exception.Message)
                            }
                            if (-not $sourceSetting) {
                                throw ("Source power-plan setting '{0}\{1}' disappeared while normalizing." -f $groupName,$settingName)
                            }
                            $destinationSetting = $destinationGroup.CreateSubKey($settingName)
                            if (-not $destinationSetting) {
                                throw ("Could not create normalized power-plan setting '{0}\{1}'." -f $groupName,$settingName)
                            }
                            $normalizedIndexes += [int](Copy-VainPowerPlanRegistryNode -Source $sourceSetting -Destination $destinationSetting -IncludeChildren)
                            $retainedSettings++
                        } finally {
                            if ($destinationSetting) { $destinationSetting.Close() }
                            if ($sourceSetting) { $sourceSetting.Close() }
                            if ($settingDefinition) { $settingDefinition.Close() }
                        }
                    }
                } finally {
                    if ($destinationGroup) { $destinationGroup.Close() }
                    if ($sourceGroup) { $sourceGroup.Close() }
                    if ($groupDefinition) { $groupDefinition.Close() }
                }
            }

            if ($retainedSubgroups -eq 0 -or $retainedSettings -eq 0) {
                throw 'Compatibility normalization removed all usable power-setting groups or settings; refusing to import an empty plan.'
            }
            $destinationRoot.Flush()
            $saveOutput = @(& $regExe save $destinationHivePath $normalizedHiveFile /y 2>&1)
            $saveExitCode = $LASTEXITCODE
            if ($saveExitCode -ne 0) {
                throw ("reg.exe save failed (exit {0}) for the normalized HKCU hive: {1}" -f $saveExitCode,($saveOutput -join ' '))
            }
            if (-not (Test-Path -LiteralPath $normalizedHiveFile -PathType Leaf)) {
                throw 'reg.exe save reported success but did not create the normalized power-plan hive.'
            }
        } finally {
            if ($destinationRoot) { try { $destinationRoot.Close() } catch {} }
            if ($sourceRoot) { try { $sourceRoot.Close() } catch {} }
            if ($definitionRoot) { try { $definitionRoot.Close() } catch {} }

            if ($destinationCreated -and $destinationBaseKey) {
                try {
                    $destinationBaseKey.DeleteSubKeyTree($destinationHiveSubKey,$false)
                } catch {
                    Write-Warning ("Could not remove temporary HKCU power-plan staging key '{0}': {1}" -f $destinationHiveSubKey,$_.Exception.Message)
                }
            }
            if ($destinationBaseKey) { try { $destinationBaseKey.Close() } catch {} }
            if ($baseKey) { try { $baseKey.Close() } catch {} }

            if ($loaded) {
                $unloadOutput = @(& $regExe unload $sourceHivePath 2>&1)
                $unloadExitCode = $LASTEXITCODE
                if ($unloadExitCode -ne 0) {
                    throw ("reg.exe unload failed (exit {0}); the temporary source hive may remain mounted at {1}: {2}" -f $unloadExitCode,$sourceHivePath,($unloadOutput -join ' '))
                }
                $loaded = $false
            }
        }

        $normalizedBytes = [IO.File]::ReadAllBytes($normalizedHiveFile)
        if ($normalizedBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($normalizedBytes,0,4) -ne 'regf') {
            throw 'The normalized power-plan hive failed its post-write validation.'
        }
        [IO.File]::Copy($normalizedHiveFile,$fullPath,$true)
    } finally {
        if (-not $loaded -and (Test-Path -LiteralPath $hiveWorkingFile -PathType Leaf)) {
            Remove-Item -LiteralPath $hiveWorkingFile -Force -ErrorAction SilentlyContinue
        }
        if (Test-Path -LiteralPath $normalizedHiveFile -PathType Leaf) {
            Remove-Item -LiteralPath $normalizedHiveFile -Force -ErrorAction SilentlyContinue
        }
    }

    $normalizedBytes = [IO.File]::ReadAllBytes($fullPath)
    if ($normalizedBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($normalizedBytes,0,4) -ne 'regf') {
        throw 'The normalized power-plan hive failed its final validation.'
    }

    return [pscustomobject]@{
        RemovedSubgroups = $removedSubgroups
        RemovedSettings = $removedSettings
        RetainedSubgroups = $retainedSubgroups
        RetainedSettings = $retainedSettings
        NormalizedIndexes = $normalizedIndexes
        Length = $normalizedBytes.Length
    }
}

Write-Host '[VAIN] Applying common VAIN Playbook registry actions...'
foreach ($action in $RegistryKeyActions) {
    try { Invoke-VainRegistryKeyAction $action }
    catch { $script:Failed++; Write-Warning ("Registry key action failed [{0}] {1}: {2}" -f $action.Group,$action.Path,$_.Exception.Message) }
}
foreach ($action in $RegistryActions) { Invoke-VainRegistryValueAction $action }

# 01-setup: import and fully validate the VAIN power scheme.
# Export an existing VAIN scheme before replacing it. Keep Balanced and every
# OEM/custom scheme; only the VAIN GUID is replaced by this importer.
function Get-VainPowerSchemeEntries {
    [CmdletBinding()]
    param([object[]]$Lines)

    $entries = @()
    $guidPattern = '[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}'
    foreach ($line in $Lines) {
        $text = [string]$line
        $match = [regex]::Match($text,$guidPattern)
        if (-not $match.Success) { continue }
        $guid = $match.Value.ToLowerInvariant()
        $suffix = $text.Substring($match.Index + $match.Length).Trim()
        $schemeName = $suffix -replace '^\(', '' -replace '\)\s*\*?\s*$', ''
        $schemeName = $schemeName.Trim()
        $normalizedName = [regex]::Replace($schemeName,'[^A-Za-z0-9\u039B]','').ToUpperInvariant()
        $lambdaCharacter = [string][char]0x039B
        $isVain = $normalizedName -in @('VAIN','VAINV14',('V' + $lambdaCharacter + 'IN'),('V' + $lambdaCharacter + 'INV14'))
        $entries += [pscustomobject]@{
            Guid = $guid
            Name = $schemeName
            IsVain = $isVain
            Line = $text
        }
    }
    return $entries
}

function Resolve-VainPowerSchemeCandidate {
    [CmdletBinding()]
    param(
        [object[]]$Candidates = @(),
        [string]$MarkerGuid,
        [string]$RequestedGuid,
        [string[]]$KnownGuids = @()
    )

    $candidateList = @($Candidates | Where-Object { $_ -and $_.Guid } | Sort-Object Guid -Unique)
    $markerMatches = @()
    $knownMatches = @()
    $legacyMatches = @()
    $canonicalMatches = @()

    if ($MarkerGuid) {
        $markerMatches = @($candidateList | Where-Object { [string]$_.Guid -eq $MarkerGuid })
    }
    if ($KnownGuids.Count -gt 0) {
        $knownMatches = @($candidateList | Where-Object { $KnownGuids -contains [string]$_.Guid })
    }
    if ($RequestedGuid) {
        $legacyMatches = @($candidateList | Where-Object { [string]$_.Guid -eq $RequestedGuid })
    }
    $canonicalMatches = @($candidateList | Where-Object { [string]$_.Name -ieq 'VAIN V14' })

    if ($markerMatches.Count -eq 1) {
        $selected = $markerMatches[0]
        $reason = 'persisted GUID marker'
    } elseif ($knownMatches.Count -eq 1) {
        $selected = $knownMatches[0]
        $reason = 'explicitly identified prior VAIN scheme GUID'
    } elseif ($legacyMatches.Count -eq 1) {
        $selected = $legacyMatches[0]
        $reason = 'reserved legacy VAIN GUID'
    } elseif ($canonicalMatches.Count -eq 1) {
        $selected = $canonicalMatches[0]
        $reason = 'unique VAIN V14 display name'
    } elseif ($candidateList.Count -eq 1) {
        $selected = $candidateList[0]
        $reason = 'only detected VAIN candidate'
    } else {
        $selected = $null
        $reason = if ($candidateList.Count -gt 1) { 'ambiguous VAIN candidates; preserve all' } else { 'no existing VAIN candidate' }
    }

    $unselected = @()
    foreach ($candidate in $candidateList) {
        if (-not $selected -or [string]$candidate.Guid -ne [string]$selected.Guid) {
            $unselected += [string]$candidate.Guid
        }
    }

    return [pscustomobject]@{
        Guid = if ($selected) { [string]$selected.Guid } else { $null }
        Reason = $reason
        Ambiguous = ($candidateList.Count -gt 1 -and -not $selected)
        CandidateGuids = @($candidateList | ForEach-Object { [string]$_.Guid })
        UnselectedGuids = @($unselected)
    }
}

function Get-VainPowerSchemeGuids {
    [CmdletBinding()]
    param([object[]]$Lines)

    $entries = @(Get-VainPowerSchemeEntries -Lines $Lines)
    return @($entries | ForEach-Object { $_.Guid } | Select-Object -Unique)
}

# Always omit the optional import GUID so Windows creates a unique scheme identity.
# Prefer the GUID printed by successful /import output because /list can lag;
# only fall back to a before/after /list comparison when that output omits it.
# Windows normally prints the assigned scheme GUID in its successful import output.
# Prefer that authoritative value: powercfg /list can briefly lag behind /import.
# Use the before/after list comparison only as a fallback for output that omits it.
function Invoke-VainPowerSchemeImport {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][string]$PowerCfgPath,
        [Parameter(Mandatory=$true)][string]$FilePath,
        [Parameter(Mandatory=$true)][string]$RequestedGuid,
        [string[]]$ExistingGuids = @()
    )

    $importOutput = @(& $PowerCfgPath /import $FilePath 2>&1)
    $importExitCode = $LASTEXITCODE
    if ($importExitCode -ne 0) {
        $fileExists = Test-Path -LiteralPath $FilePath -PathType Leaf
        $fileLength = if ($fileExists) { (Get-Item -LiteralPath $FilePath).Length } else { 0 }
        throw ("powercfg /import with OS-generated GUID failed (exit {0}). File='{1}'; exists={2}; bytes={3}. Legacy VAIN GUID='{4}'. Native output: {5}" -f $importExitCode,$FilePath,$fileExists,$fileLength,$RequestedGuid,($importOutput -join ' '))
    }

    $importText = $importOutput -join ' '
    $reportedGuidPattern = '(?i)\bGUID\s*:\s*\{?([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\}?'
    $reportedGuidMatch = [regex]::Match($importText,$reportedGuidPattern)
    $listOutput = @()
    $afterGuids = @()
    $createdGuids = @()
    $actualGuid = $null

    if ($reportedGuidMatch.Success) {
        # The GUID printed by successful /import identifies this invocation's import
        # even if an immediately-following /list snapshot has not refreshed yet.
        $actualGuid = $reportedGuidMatch.Groups[1].Value.ToLowerInvariant()
        if ($ExistingGuids -contains $actualGuid) {
            throw ("powercfg /import reported GUID {0}, but that GUID was already present before import. Refusing to treat an existing power scheme as newly imported. Existing GUIDs: {1}. Native output: {2}" -f $actualGuid,($ExistingGuids -join ','),$importText)
        }
        $createdGuids = @($actualGuid)
        Write-Host ("Using the new scheme GUID {0} reported directly by successful powercfg /import." -f $actualGuid)
    } else {
        # Some localized or older powercfg builds may not include a parseable
        # GUID in their success text. Fall back to the pre/post /list comparison.
        $listExitCode = 0
        for ($attempt = 0; $attempt -lt 6; $attempt++) {
            if ($attempt -gt 0) { Start-Sleep -Milliseconds 500 }
            $listOutput = @(& $PowerCfgPath /list 2>&1)
            $listExitCode = $LASTEXITCODE
            if ($listExitCode -ne 0) {
                throw ("Could not enumerate power schemes after import (exit {0}): {1}" -f $listExitCode,($listOutput -join ' '))
            }
            $afterGuids = @(Get-VainPowerSchemeGuids -Lines $listOutput)
            $createdGuids = @($afterGuids | Where-Object { $ExistingGuids -notcontains $_ })
            if ($createdGuids.Count -gt 0) { break }
        }

        if ($createdGuids.Count -ne 1) {
            $fileExists = Test-Path -LiteralPath $FilePath -PathType Leaf
            $fileLength = if ($fileExists) { (Get-Item -LiteralPath $FilePath).Length } else { 0 }
            throw ("powercfg /import returned exit code 0, emitted no parseable GUID, and the before/after scheme comparison found {0} new GUID(s). Existing GUIDs: {1}. Current GUIDs: {2}. File='{3}'; exists={4}; bytes={5}. Native output: {6}" -f $createdGuids.Count,($ExistingGuids -join ','),($afterGuids -join ','),$FilePath,$fileExists,$fileLength,$importText)
        }

        $actualGuid = [string]$createdGuids[0]
    }

    Write-Host ("Windows-generated scheme GUID {0} adopted for VAIN; legacy/requested GUID was {1}." -f $actualGuid,$RequestedGuid)

    return [pscustomobject]@{
        Guid = $actualGuid
        LegacyGuid = $RequestedGuid
        CreatedGuids = @($createdGuids)
        ImportOutput = @($importOutput)
        ListOutput = @($listOutput)
    }
}

$powerPlan = Join-Path $AssetDirectory 'vain.pow'
$powerGuid = '01010110-0110-0001-0110-100101101110'
$requestedPowerGuid = $powerGuid
$knownVainGuids = @('e38432d7-2317-4218-8bd1-c13df3d06007')
$expectedPowerPlanGitSha1 = '5956fa3ec20035ce3e1506f4ba93c86b8942ed7c'
# Always invoke the native 64-bit powercfg on a 64-bit OS, even when a
# 32-bit launcher started Windows PowerShell (System32 would be WOW64-redirected).
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $powerCfgPath = Join-Path $env:SystemRoot 'Sysnative\powercfg.exe'
} else {
    $powerCfgPath = Join-Path $env:SystemRoot 'System32\powercfg.exe'
}
$powerPlanImportDirectory = Join-Path $env:ProgramData 'Vain\PowerPlanImports'
$powerPlanBackupDirectory = Join-Path $env:ProgramData 'Vain\PowerPlanBackups'
$powerPlanGuidMarker = Join-Path $powerPlanImportDirectory 'active-vain-guid.txt'
$powerPlanBackup = Join-Path $powerPlanBackupDirectory ('vain-before-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.pow')
$hadExistingVainPlan = $false
$existingVainPlanRemoved = $false
$importAttempted = $false
$backupCreated = $false
$previousActiveGuid = $null
$rollbackActiveGuid = $null
$existingVainGuid = $null
$restoredVainGuid = $null
$schemeGuidsBeforeImport = @()
$createdPowerGuids = @()

if (Test-Path -LiteralPath $powerPlan) {
    try {
        if (-not (Test-Path -LiteralPath $powerCfgPath)) { throw "powercfg.exe was not found at $powerCfgPath." }

        $powerPlan = (Resolve-Path -LiteralPath $powerPlan -ErrorAction Stop).Path
        $powerPlanBytes = [IO.File]::ReadAllBytes($powerPlan)
        if ($powerPlanBytes.Length -lt 1024) { throw 'vain.pow is unexpectedly small or truncated.' }

        $gitHeader = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $powerPlanBytes.Length) + [char]0)
        $gitPayload = New-Object byte[] ($gitHeader.Length + $powerPlanBytes.Length)
        [Array]::Copy($gitHeader, 0, $gitPayload, 0, $gitHeader.Length)
        [Array]::Copy($powerPlanBytes, 0, $gitPayload, $gitHeader.Length, $powerPlanBytes.Length)
        $sha1Provider = [Security.Cryptography.SHA1]::Create()
        try {
            $sha1 = [BitConverter]::ToString($sha1Provider.ComputeHash($gitPayload)).Replace('-', '').ToLowerInvariant()
        } finally {
            $sha1Provider.Dispose()
        }
        if ($sha1 -ne $expectedPowerPlanGitSha1) {
            throw ("vain.pow integrity mismatch. Expected Git blob SHA-1 {0}; got {1}." -f $expectedPowerPlanGitSha1, $sha1)
        }

        if (-not (Test-Path -LiteralPath $powerPlanImportDirectory -PathType Container)) {
            New-Item -Path $powerPlanImportDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        }
        $powerPlanImportFile = Join-Path $powerPlanImportDirectory ('vain-' + [Guid]::NewGuid().ToString('N') + '.pow')
        [IO.File]::WriteAllBytes($powerPlanImportFile, $powerPlanBytes)
        $powerPlanImportFile = [IO.Path]::GetFullPath($powerPlanImportFile)
        if (-not (Test-Path -LiteralPath $powerPlanImportFile -PathType Leaf)) {
            throw ("The staged power-plan file does not exist: {0}" -f $powerPlanImportFile)
        }
        $stagedBytes = [IO.File]::ReadAllBytes($powerPlanImportFile)
        if ($stagedBytes.Length -ne $powerPlanBytes.Length) {
            throw ("The staged power-plan file length mismatch. Source={0}, staged={1}." -f $powerPlanBytes.Length, $stagedBytes.Length)
        }
        $stagedHeader = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $stagedBytes.Length) + [char]0)
        $stagedPayload = New-Object byte[] ($stagedHeader.Length + $stagedBytes.Length)
        [Array]::Copy($stagedHeader, 0, $stagedPayload, 0, $stagedHeader.Length)
        [Array]::Copy($stagedBytes, 0, $stagedPayload, $stagedHeader.Length, $stagedBytes.Length)
        $stagedShaProvider = [Security.Cryptography.SHA1]::Create()
        try {
            $stagedSha1 = [BitConverter]::ToString($stagedShaProvider.ComputeHash($stagedPayload)).Replace('-', '').ToLowerInvariant()
        } finally {
            $stagedShaProvider.Dispose()
        }
        if ($stagedSha1 -ne $expectedPowerPlanGitSha1) {
            throw ("The staged power-plan copy failed Git blob verification. Expected {0}; got {1}." -f $expectedPowerPlanGitSha1, $stagedSha1)
        }
        $powerPlanVerifiedFile = $powerPlanImportFile
        $powerPlanImportFile = Join-Path $powerPlanImportDirectory ('vain-' + [Guid]::NewGuid().ToString('N') + '-normalized.pow')
        [IO.File]::Copy($powerPlanVerifiedFile,$powerPlanImportFile,$false)
        $powerPlanImportFile = [IO.Path]::GetFullPath($powerPlanImportFile)
        $normalization = Invoke-VainPowerPlanCompatibilityNormalization -Path $powerPlanImportFile
        $importBytes = [IO.File]::ReadAllBytes($powerPlanImportFile)
        if ($importBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($importBytes,0,4) -ne 'regf') {
            throw 'The normalized VAIN power-plan file is missing, truncated or is not a registry hive.'
        }
        Write-Host ("Power-plan source: {0}" -f $powerPlan)
        Write-Host ("Verified source copy: {0} ({1} bytes, Git blob SHA-1 {2})" -f $powerPlanVerifiedFile, $stagedBytes.Length, $stagedSha1)
        Write-Host ("Normalized import copy: {0} ({1} bytes)" -f $powerPlanImportFile, $importBytes.Length)
        Write-Host ("Power-plan compatibility pass: removed {0} unsupported subgroup(s), removed {1} unsupported setting(s), normalized {2} AC/DC index value(s)." -f $normalization.RemovedSubgroups,$normalization.RemovedSettings,$normalization.NormalizedIndexes)
            Write-Host ("preserved {0} Windows-managed CPU/device/interrupt subgroups" -f $preservedDefaultSubgroups)
        Write-Host ("Powercfg executable: {0}" -f $powerCfgPath)

        $existingSchemes = @(& $powerCfgPath /list 2>&1)
        $listExitCode = $LASTEXITCODE
        if ($listExitCode -ne 0) { throw ("powercfg /list failed (exit {0}): {1}" -f $listExitCode, ($existingSchemes -join ' ')) }
        $existingEntries = @(Get-VainPowerSchemeEntries -Lines $existingSchemes)
        $existingGuids = @(Get-VainPowerSchemeGuids -Lines $existingSchemes)
        $schemeGuidsBeforeImport = @($existingGuids)

        $markerGuid = $null
        if (Test-Path -LiteralPath $powerPlanGuidMarker -PathType Leaf) {
            try {
                $markerGuid = ([IO.File]::ReadAllText($powerPlanGuidMarker)).Trim().ToLowerInvariant()
                if ($markerGuid -notmatch '^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$') {
                    $markerGuid = $null
                }
            } catch {
                Write-Warning ("Could not read the previous VAIN power-plan GUID marker: {0}" -f $_.Exception.Message)
            }
        }

        $existingVainCandidates = @()
        $powerSchemesRegistryRoot = 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes'
        foreach ($entry in $existingEntries) {
            $isVainScheme = [bool]$entry.IsVain
            $isKnownVainGuid = ($entry.Guid -eq $requestedPowerGuid) -or ($knownVainGuids -contains $entry.Guid) -or ($markerGuid -and $entry.Guid -eq $markerGuid)
            $descriptionMatches = $false
            if (-not $isVainScheme -and -not $isKnownVainGuid) {
                $schemeMetadataPath = Join-Path $powerSchemesRegistryRoot $entry.Guid
                try {
                    $schemeMetadata = Get-ItemProperty -LiteralPath $schemeMetadataPath -ErrorAction Stop
                    $schemeDescription = [string]$schemeMetadata.Description
                    $descriptionMatches = $schemeDescription -match '(?i)(dsc\.gg/vainn|VAIN\s+LLC)'
                } catch {
                    # Some OEM schemes do not expose readable description metadata.
                }
            }
            if ($isKnownVainGuid -or $isVainScheme -or $descriptionMatches) {
                $alreadyAdded = @($existingVainCandidates | Where-Object { [string]$_.Guid -eq $entry.Guid }).Count -gt 0
                if (-not $alreadyAdded) {
                    $evidence = @()
                    if ($isKnownVainGuid) { $evidence += 'KnownGuid' }
                    if ($isVainScheme) { $evidence += 'DisplayName' }
                    if ($descriptionMatches) { $evidence += 'Description' }
                    $existingVainCandidates += [pscustomobject]@{
                        Guid = [string]$entry.Guid
                        Name = [string]$entry.Name
                        Evidence = @($evidence)
                    }
                }
            }
        }

        $candidateResolution = Resolve-VainPowerSchemeCandidate -Candidates $existingVainCandidates -MarkerGuid $markerGuid -RequestedGuid $requestedPowerGuid -KnownGuids $knownVainGuids
        $existingVainGuid = [string]$candidateResolution.Guid
        if ($existingVainGuid) {
            $hadExistingVainPlan = $true
            Write-Host ("Selected existing VAIN scheme {0} ({1}) for backup/replacement." -f $existingVainGuid,$candidateResolution.Reason)
            if ($candidateResolution.UnselectedGuids.Count -gt 0) {
                Write-Warning ("Additional VAIN-looking scheme(s) will be preserved rather than deleted without ownership proof. Unselected candidate GUIDs: {0}" -f ($candidateResolution.UnselectedGuids -join ', '))
            }
        } elseif ($candidateResolution.Ambiguous) {
            Write-Warning ("Preserving ambiguous existing VAIN power schemes because neither the saved GUID marker, legacy GUID nor a unique VAIN V14 name identifies one canonical copy. A fresh Windows-generated VAIN plan will be imported; the new GUID marker will identify it for subsequent runs. Unselected candidate GUIDs: {0}" -f ($candidateResolution.CandidateGuids -join ', '))
        }

        $activeBefore = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeExitCode = $LASTEXITCODE
        if ($activeExitCode -ne 0) { throw ("powercfg /getactivescheme failed: " + ($activeBefore -join ' ')) }
        foreach ($line in $activeBefore) {
            if ([string]$line -match '([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})') {
                $previousActiveGuid = $Matches[1].ToLowerInvariant()
                break
            }
        }
        if (-not $previousActiveGuid) { throw ("Could not identify the active power scheme: " + ($activeBefore -join ' ')) }
        $rollbackActiveGuid = $previousActiveGuid

        if ($hadExistingVainPlan) {
            if (-not (Test-Path -LiteralPath $powerPlanBackupDirectory)) {
                New-Item -Path $powerPlanBackupDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
            }

            $exportOutput = @(& $powerCfgPath /export $powerPlanBackup $existingVainGuid 2>&1)
            $exportExitCode = $LASTEXITCODE
            if ($exportExitCode -ne 0 -or -not (Test-Path -LiteralPath $powerPlanBackup) -or (Get-Item -LiteralPath $powerPlanBackup).Length -lt 1024) {
                throw ("Could not export the existing VAIN power plan {0} for rollback (exit {1}): {2}" -f $existingVainGuid,$exportExitCode,($exportOutput -join ' '))
            }
            $backupCreated = $true
            Write-Host ("Existing VAIN power plan backup: {0} (GUID {1})" -f $powerPlanBackup,$existingVainGuid)

            if ($previousActiveGuid -eq $existingVainGuid) {
                $balancedGuid = '381b4222-f694-41f0-9685-ff5bb260df2e'
                if ($existingGuids -contains $balancedGuid) {
                    $rollbackActiveGuid = $balancedGuid
                } else {
                    $rollbackActiveGuid = $existingGuids | Where-Object { $_ -ne $existingVainGuid } | Select-Object -First 1
                }
                if (-not $rollbackActiveGuid) {
                    throw 'The existing VAIN plan is active, but no other power scheme is available for a safe replacement.'
                }

                $switchOutput = @(& $powerCfgPath /setactive $rollbackActiveGuid 2>&1)
                $switchExitCode = $LASTEXITCODE
                if ($switchExitCode -ne 0) {
                    throw ("Could not switch temporarily to power scheme {0}: {1}" -f $rollbackActiveGuid, ($switchOutput -join ' '))
                }
            }

            $deleteOutput = @(& $powerCfgPath /delete $existingVainGuid 2>&1)
            $deleteExitCode = $LASTEXITCODE
            if ($deleteExitCode -ne 0) {
                throw ("Could not replace the previous VAIN plan {0} (exit {1}): {2}" -f $existingVainGuid,$deleteExitCode,($deleteOutput -join ' '))
            }
            $existingVainPlanRemoved = $true
        }

        $schemesBeforeImport = @(& $powerCfgPath /list 2>&1)
        $beforeImportExitCode = $LASTEXITCODE
        if ($beforeImportExitCode -ne 0) {
            throw ("Could not capture power schemes before VAIN import (exit {0}): {1}" -f $beforeImportExitCode,($schemesBeforeImport -join ' '))
        }
        $schemeGuidsBeforeImport = @(Get-VainPowerSchemeGuids -Lines $schemesBeforeImport)
        if ($existingVainGuid -and ($schemeGuidsBeforeImport -contains $existingVainGuid)) {
            throw ("The previous VAIN power scheme {0} is still present after the delete command; refusing to create a duplicate." -f $existingVainGuid)
        }

        $importAttempted = $true
        $importResult = Invoke-VainPowerSchemeImport -PowerCfgPath $powerCfgPath -FilePath $powerPlanImportFile -RequestedGuid $requestedPowerGuid -ExistingGuids $schemeGuidsBeforeImport
        $powerGuid = [string]$importResult.Guid
        $createdPowerGuids = @($importResult.CreatedGuids)

        # Give dynamically-assigned plans a stable ASCII display name so future
        # runs can identify the VAIN scheme even if the marker file is removed.
        $renameOutput = @(& $powerCfgPath /changename $powerGuid 'VAIN V14' 2>&1)
        $renameExitCode = $LASTEXITCODE
        if ($renameExitCode -ne 0) {
            Write-Warning ("Could not set the VAIN power-plan display name (GUID {0}): {1}" -f $powerGuid,($renameOutput -join ' '))
        }

        # Query the complete imported scheme before activating it. This confirms
        # that powercfg can enumerate its setting tree, not merely its GUID.
        $queryOutput = @(& $powerCfgPath /query $powerGuid 2>&1)
        $queryExitCode = $LASTEXITCODE
        $queryText = $queryOutput -join ' '
        $queryGuidCount = [regex]::Matches($queryText, '[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}').Count
        if ($queryExitCode -ne 0 -or $queryOutput.Count -eq 0 -or $queryGuidCount -lt 2) {
            throw ("The imported VAIN plan {0} could not be fully queried (exit {1}): {2}" -f $powerGuid,$queryExitCode,($queryOutput -join ' '))
        }

        $activateOutput = @(& $powerCfgPath /setactive $powerGuid 2>&1)
        $activateExitCode = $LASTEXITCODE
        if ($activateExitCode -ne 0) {
            throw ("Could not activate imported VAIN power plan {0} (exit {1}): {2}" -f $powerGuid,$activateExitCode,($activateOutput -join ' '))
        }
        $activeAfter = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeAfterExitCode = $LASTEXITCODE
        if ($activeAfterExitCode -ne 0 -or -not (($activeAfter -join ' ') -match [regex]::Escape($powerGuid))) {
            throw ("VAIN power plan activation could not be confirmed for GUID {0}: {1}" -f $powerGuid,($activeAfter -join ' '))
        }

        $markerTemporary = $powerPlanGuidMarker + '.tmp'
        [IO.File]::WriteAllText($markerTemporary,$powerGuid,[Text.Encoding]::ASCII)
        Move-Item -LiteralPath $markerTemporary -Destination $powerPlanGuidMarker -Force -ErrorAction Stop
        Write-Host ("VAIN power plan imported, queried and activated successfully. GUID={0}; {1} query lines verified." -f $powerGuid,$queryOutput.Count)
        Write-Host 'Existing Balanced, OEM and custom power schemes were preserved.'
    } catch {
        $powerPlanError = $_.Exception.Message
        $script:Failed++
        $script:PowerPlanFailed = $true
        Write-Warning ("VAIN power-plan setup failed: " + $powerPlanError)

        # Compare against the immediately-before-import list. Roll back only schemes
        # created by this invocation; never delete unrelated/Balanced/OEM plans.
        try {
            if ($existingVainPlanRemoved -or $importAttempted) {
                $currentSchemes = @(& $powerCfgPath /list 2>&1)
                $currentListExitCode = $LASTEXITCODE
                if ($currentListExitCode -ne 0) {
                    throw ("Could not enumerate schemes during rollback (exit {0}): {1}" -f $currentListExitCode,($currentSchemes -join ' '))
                }
                $currentGuids = @(Get-VainPowerSchemeGuids -Lines $currentSchemes)
                $unexpectedCreatedGuids = @($currentGuids | Where-Object { $schemeGuidsBeforeImport -notcontains $_ })
                $cleanupGuids = @($createdPowerGuids + $unexpectedCreatedGuids | Sort-Object -Unique)

                foreach ($createdGuid in $cleanupGuids) {
                    if ($currentGuids -contains $createdGuid) {
                        $activeNow = @(& $powerCfgPath /getactivescheme 2>&1)
                        $activeNowGuid = $null
                        foreach ($line in $activeNow) {
                            if ([string]$line -match '([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})') {
                                $activeNowGuid = $Matches[1].ToLowerInvariant()
                                break
                            }
                        }
                        if ($activeNowGuid -eq $createdGuid -and $rollbackActiveGuid -and ($currentGuids -contains $rollbackActiveGuid)) {
                            $switchBack = @(& $powerCfgPath /setactive $rollbackActiveGuid 2>&1)
                            if ($LASTEXITCODE -ne 0) {
                                Write-Warning ("Could not switch away from newly-created scheme {0}: {1}" -f $createdGuid,($switchBack -join ' '))
                            }
                        }
                        $deleteCreatedOutput = @(& $powerCfgPath /delete $createdGuid 2>&1)
                        if ($LASTEXITCODE -ne 0) {
                            Write-Warning ("Could not remove newly-created power scheme {0}: {1}" -f $createdGuid,($deleteCreatedOutput -join ' '))
                        }
                    }
                }

                if ($hadExistingVainPlan -and $backupCreated -and (Test-Path -LiteralPath $powerPlanBackup)) {
                    $restoreSchemesBefore = @(& $powerCfgPath /list 2>&1)
                    $restoreListExit = $LASTEXITCODE
                    if ($restoreListExit -ne 0) {
                        throw ("Could not enumerate schemes before restoring the saved VAIN plan: {0}" -f ($restoreSchemesBefore -join ' '))
                    }
                    $restoreGuidsBefore = @(Get-VainPowerSchemeGuids -Lines $restoreSchemesBefore)
                    $restoreResult = Invoke-VainPowerSchemeImport -PowerCfgPath $powerCfgPath -FilePath $powerPlanBackup -RequestedGuid $existingVainGuid -ExistingGuids $restoreGuidsBefore
                    $restoredVainGuid = [string]$restoreResult.Guid
                    $markerTemporary = $powerPlanGuidMarker + '.tmp'
                    [IO.File]::WriteAllText($markerTemporary,$restoredVainGuid,[Text.Encoding]::ASCII)
                    Move-Item -LiteralPath $markerTemporary -Destination $powerPlanGuidMarker -Force -ErrorAction Stop
                    Write-Warning ("Restored the previous VAIN power plan under GUID {0}." -f $restoredVainGuid)
                }
            }

            $restoreActiveGuid = $previousActiveGuid
            if ($restoredVainGuid -and $previousActiveGuid -eq $existingVainGuid) {
                $restoreActiveGuid = $restoredVainGuid
            }
            if ($restoreActiveGuid) {
                $restoreSchemes = @(& $powerCfgPath /list 2>&1)
                $restoreGuids = @(Get-VainPowerSchemeGuids -Lines $restoreSchemes)
                if ($restoreGuids -contains $restoreActiveGuid) {
                    $restoreActiveOutput = @(& $powerCfgPath /setactive $restoreActiveGuid 2>&1)
                    if ($LASTEXITCODE -ne 0) {
                        Write-Warning ("Could not restore active scheme {0}: {1}" -f $restoreActiveGuid,($restoreActiveOutput -join ' '))
                    }
                } else {
                    Write-Warning ("The previously active power scheme {0} is not present after rollback." -f $restoreActiveGuid)
                }
            }

            if (-not $hadExistingVainPlan -and $existingVainCandidates.Count -eq 0 -and (Test-Path -LiteralPath $powerPlanGuidMarker -PathType Leaf)) {
                Remove-Item -LiteralPath $powerPlanGuidMarker -Force -ErrorAction SilentlyContinue
            }
        } catch {
            Write-Warning ("Power-plan rollback also reported an error: " + $_.Exception.Message)
        }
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
    Write-Error 'VAIN power-plan import failed. The finalizer must stop; rollback of the previous VAIN plan was attempted where possible.'
    exit 1
}
) {
                        $validValues += [UInt64]::Parse($possibleName,[Globalization.NumberStyles]::Integer)
                    }
                } catch {}
            }
            if ($validValues.Count -gt 0) {
                return ($validValues -contains $Index)
            }
        }
    } catch {
        return $false
    } finally {
        if ($possibleValues) { $possibleValues.Close() }
    }

    try {
        $minimumRaw = $SettingDefinition.GetValue('ValueMin',$null)
        $maximumRaw = $SettingDefinition.GetValue('ValueMax',$null)
        $incrementRaw = $SettingDefinition.GetValue('ValueIncrement',$null)
        $hasRange = ($null -ne $minimumRaw) -or ($null -ne $maximumRaw)
        if (-not $hasRange) { return $true }

        $minimum = if ($null -ne $minimumRaw) { [UInt64]$minimumRaw } else { [UInt64]0 }
        $maximum = if ($null -ne $maximumRaw) { [UInt64]$maximumRaw } else { [UInt64]::MaxValue }
        if ($Index -lt $minimum -or $Index -gt $maximum) { return $false }

        if ($null -ne $incrementRaw) {
            $increment = [UInt64]$incrementRaw
            if ($increment -gt 0 -and (($Index - $minimum) % $increment) -ne 0) { return $false }
        }
        return $true
    } catch {
        return $false
    }
}

function Copy-VainPowerPlanRegistryNode {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][Microsoft.Win32.RegistryKey]$Source,
        [Parameter(Mandatory=$true)][Microsoft.Win32.RegistryKey]$Destination,
        [switch]$IncludeChildren
    )

    $normalized = 0
    foreach ($valueName in $Source.GetValueNames()) {
        $kind = $Source.GetValueKind($valueName)
        $value = $Source.GetValue(
            $valueName,
            $null,
            [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
        )
        if (($valueName -eq 'ACSettingIndex' -or $valueName -eq 'DCSettingIndex') -and
            $kind -eq [Microsoft.Win32.RegistryValueKind]::Binary) {
            if (($value -isnot [byte[]]) -or $value.Length -ne 4) {
                throw ("{0}\{1} has a REG_BINARY index with an invalid length; expected exactly four bytes." -f $Source.Name,$valueName)
            }
            $value = [BitConverter]::ToInt32($value,0)
            $kind = [Microsoft.Win32.RegistryValueKind]::DWord
            $normalized++
        }
        try {
            $Destination.SetValue($valueName,$value,$kind)
        } catch {
            throw ("Could not write normalized value '{0}' under '{1}': {2}" -f $valueName,$Destination.Name,$_.Exception.Message)
        }
    }

    if ($IncludeChildren) {
        foreach ($childName in $Source.GetSubKeyNames()) {
            $sourceChild = $null
            $destinationChild = $null
            try {
                try {
                    $sourceChild = $Source.OpenSubKey($childName,$false)
                } catch {
                    throw ("Could not read source power-plan key '{0}\{1}': {2}" -f $Source.Name,$childName,$_.Exception.Message)
                }
                if (-not $sourceChild) {
                    throw ("Source power-plan key '{0}\{1}' disappeared while normalizing." -f $Source.Name,$childName)
                }
                try {
                    $destinationChild = $Destination.CreateSubKey($childName)
                } catch {
                    throw ("Could not create normalized power-plan key '{0}\{1}': {2}" -f $Destination.Name,$childName,$_.Exception.Message)
                }
                if (-not $destinationChild) {
                    throw ("Could not create normalized power-plan key '{0}\{1}'." -f $Destination.Name,$childName)
                }
                $normalized += [int](Copy-VainPowerPlanRegistryNode -Source $sourceChild -Destination $destinationChild -IncludeChildren)
            } finally {
                if ($destinationChild) { $destinationChild.Close() }
                if ($sourceChild) { $sourceChild.Close() }
            }
        }
    }
    return [int]$normalized
}

# Rebuild a normalized hive from read-only source data. The imported hive can
# have ACLs that reject OpenSubKey(...,$true), even in an elevated process.
# Therefore, never request write access to that hive: copy only locally defined
# power-setting GUIDs into a fresh HKCU key, then export it with reg.exe save.
function Invoke-VainPowerPlanCompatibilityNormalization {
    [CmdletBinding()]
    param([Parameter(Mandatory=$true)][string]$Path)

    $fullPath = [IO.Path]::GetFullPath($Path)
    if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
        throw ("Power-plan compatibility input is missing: {0}" -f $fullPath)
    }
    $inputBytes = [IO.File]::ReadAllBytes($fullPath)
    if ($inputBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($inputBytes,0,4) -ne 'regf') {
        throw 'Power-plan compatibility input is not a valid registry-hive file.'
    }

    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $regExe = Join-Path $env:SystemRoot 'Sysnative\reg.exe'
    } else {
        $regExe = Join-Path $env:SystemRoot 'System32\reg.exe'
    }
    if (-not (Test-Path -LiteralPath $regExe -PathType Leaf)) {
        throw ("reg.exe was not found at {0}." -f $regExe)
    }

    $workingDirectory = [IO.Path]::GetDirectoryName($fullPath)
    $uniqueId = [Guid]::NewGuid().ToString('N')
    $hiveWorkingFile = Join-Path $workingDirectory (
        [IO.Path]::GetFileNameWithoutExtension($fullPath) + '-' + $uniqueId + '.hiv'
    )
    $normalizedHiveFile = Join-Path $workingDirectory (
        [IO.Path]::GetFileNameWithoutExtension($fullPath) + '-normalized-' + $uniqueId + '.hiv'
    )
    [IO.File]::Copy($fullPath,$hiveWorkingFile,$false)

    $sourceHiveName = 'VAINPOWSRC_' + $uniqueId
    $sourceHivePath = 'HKLM\' + $sourceHiveName
    $destinationHiveSubKey = 'Software\VAINPOWDST_' + $uniqueId
    $destinationHivePath = 'HKCU\' + $destinationHiveSubKey
    $loaded = $false
    $baseKey = $null
    $destinationBaseKey = $null
    $definitionRoot = $null
    $sourceRoot = $null
    $destinationRoot = $null
    $destinationCreated = $false
    $removedSubgroups = 0
    $removedSettings = 0
    $retainedSubgroups = 0
    $retainedSettings = 0
    $normalizedIndexes = 0

    try {
        $loadOutput = @(& $regExe load $sourceHivePath $hiveWorkingFile 2>&1)
        $loadExitCode = $LASTEXITCODE
        if ($loadExitCode -ne 0) {
            throw ("reg.exe load failed (exit {0}): {1}" -f $loadExitCode,($loadOutput -join ' '))
        }
        $loaded = $true

        try {
            $registryView = [Microsoft.Win32.RegistryView]::Default
            if ([Environment]::Is64BitOperatingSystem) {
                $registryView = [Microsoft.Win32.RegistryView]::Registry64
            }
            $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
                [Microsoft.Win32.RegistryHive]::LocalMachine,
                $registryView
            )
            try {
                $definitionRoot = $baseKey.OpenSubKey('SYSTEM\CurrentControlSet\Control\Power\PowerSettings',$false)
            } catch {
                throw ("Could not read Windows power-setting definitions at HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerSettings: {0}" -f $_.Exception.Message)
            }
            if (-not $definitionRoot) {
                throw 'Windows power-setting definitions could not be opened from HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerSettings.'
            }
            try {
                # Read-only source hive: do not ask for write access to VAIN's
                # imported key, whose exported ACL can deny that access.
                $sourceRoot = $baseKey.OpenSubKey($sourceHiveName,$false)
            } catch {
                throw ("Could not open imported VAIN power-plan hive HKLM\{0} read-only: {1}" -f $sourceHiveName,$_.Exception.Message)
            }
            if (-not $sourceRoot) {
                throw ("The imported VAIN power-plan hive HKLM\{0} could not be opened read-only." -f $sourceHiveName)
            }

            $destinationBaseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(
                [Microsoft.Win32.RegistryHive]::CurrentUser,
                $registryView
            )
            try {
                # HKCU\Software gives this process a fresh ACL inherited from
                # its own profile, independent of the source hive's ACLs.
                $destinationRoot = $destinationBaseKey.CreateSubKey($destinationHiveSubKey)
            } catch {
                throw ("Could not create the temporary HKCU power-plan staging key '{0}': {1}" -f $destinationHiveSubKey,$_.Exception.Message)
            }
            if (-not $destinationRoot) {
                throw ("Could not create the temporary HKCU power-plan staging key '{0}'." -f $destinationHiveSubKey)
            }
            $destinationCreated = $true

            $normalizedIndexes += [int](Copy-VainPowerPlanRegistryNode -Source $sourceRoot -Destination $destinationRoot)
            $preservedDefaultSubgroups = 0
            foreach ($groupName in @($sourceRoot.GetSubKeyNames())) {
                $groupDefinition = $null
                $sourceGroup = $null
                $destinationGroup = $null
                try {
                    try {
                        if ($groupName.ToLowerInvariant() -notin @(
                '0d7dbae2-4294-402a-ba8e-26777e8488cd',
                '7516b95f-f776-4464-8c53-06167f40cc99'
            )) {
                $preservedDefaultSubgroups++
                continue
            }
            $groupDefinition = $definitionRoot.OpenSubKey($groupName,$false)
                    } catch {
                        throw ("Could not read Windows power-setting subgroup definition '{0}': {1}" -f $groupName,$_.Exception.Message)
                    }
                    $validGroup = $false
                    if ($groupDefinition) {
                        $validGroup = ($groupDefinition.GetValueNames() -contains 'FriendlyName') -and
                            ($null -ne $groupDefinition.GetValue('FriendlyName',$null))
                    }
                    if (-not $validGroup) {
                        $removedSubgroups++
                        continue
                    }

                    try {
                        $sourceGroup = $sourceRoot.OpenSubKey($groupName,$false)
                    } catch {
                        throw ("Could not read source power-plan subgroup '{0}': {1}" -f $groupName,$_.Exception.Message)
                    }
                    if (-not $sourceGroup) {
                        throw ("Source power-plan subgroup '{0}' disappeared while normalizing." -f $groupName)
                    }
                    $destinationGroup = $destinationRoot.CreateSubKey($groupName)
                    if (-not $destinationGroup) {
                        throw ("Could not create normalized power-plan subgroup '{0}'." -f $groupName)
                    }
                    $normalizedIndexes += [int](Copy-VainPowerPlanRegistryNode -Source $sourceGroup -Destination $destinationGroup)
                    $retainedSubgroups++

                    foreach ($settingName in @($sourceGroup.GetSubKeyNames())) {
                        $settingDefinition = $null
                        $sourceSetting = $null
                        $destinationSetting = $null
                        try {
                            try {
                                $settingDefinition = $groupDefinition.OpenSubKey($settingName,$false)
                            } catch {
                                throw ("Could not read Windows power-setting definition '{0}\{1}': {2}" -f $groupName,$settingName,$_.Exception.Message)
                            }
                            $validSetting = $false
                            if ($settingDefinition) {
                                $validSetting = ($settingDefinition.GetValueNames() -contains 'FriendlyName') -and
                                    ($null -ne $settingDefinition.GetValue('FriendlyName',$null))
                            }
                            if (-not $validSetting) {
                                $removedSettings++
                                continue
                            }

                            try {
                                $sourceSetting = $sourceGroup.OpenSubKey($settingName,$false)
                            } catch {
                                throw ("Could not read source power-plan setting '{0}\{1}': {2}" -f $groupName,$settingName,$_.Exception.Message)
                            }
                            if (-not $sourceSetting) {
                                throw ("Source power-plan setting '{0}\{1}' disappeared while normalizing." -f $groupName,$settingName)
                            }
                            $destinationSetting = $destinationGroup.CreateSubKey($settingName)
                            if (-not $destinationSetting) {
                                throw ("Could not create normalized power-plan setting '{0}\{1}'." -f $groupName,$settingName)
                            }
                            $normalizedIndexes += [int](Copy-VainPowerPlanRegistryNode -Source $sourceSetting -Destination $destinationSetting -IncludeChildren)
                            $retainedSettings++
                        } finally {
                            if ($destinationSetting) { $destinationSetting.Close() }
                            if ($sourceSetting) { $sourceSetting.Close() }
                            if ($settingDefinition) { $settingDefinition.Close() }
                        }
                    }
                } finally {
                    if ($destinationGroup) { $destinationGroup.Close() }
                    if ($sourceGroup) { $sourceGroup.Close() }
                    if ($groupDefinition) { $groupDefinition.Close() }
                }
            }

            if ($retainedSubgroups -eq 0 -or $retainedSettings -eq 0) {
                throw 'Compatibility normalization removed all usable power-setting groups or settings; refusing to import an empty plan.'
            }
            $destinationRoot.Flush()
            $saveOutput = @(& $regExe save $destinationHivePath $normalizedHiveFile /y 2>&1)
            $saveExitCode = $LASTEXITCODE
            if ($saveExitCode -ne 0) {
                throw ("reg.exe save failed (exit {0}) for the normalized HKCU hive: {1}" -f $saveExitCode,($saveOutput -join ' '))
            }
            if (-not (Test-Path -LiteralPath $normalizedHiveFile -PathType Leaf)) {
                throw 'reg.exe save reported success but did not create the normalized power-plan hive.'
            }
        } finally {
            if ($destinationRoot) { try { $destinationRoot.Close() } catch {} }
            if ($sourceRoot) { try { $sourceRoot.Close() } catch {} }
            if ($definitionRoot) { try { $definitionRoot.Close() } catch {} }

            if ($destinationCreated -and $destinationBaseKey) {
                try {
                    $destinationBaseKey.DeleteSubKeyTree($destinationHiveSubKey,$false)
                } catch {
                    Write-Warning ("Could not remove temporary HKCU power-plan staging key '{0}': {1}" -f $destinationHiveSubKey,$_.Exception.Message)
                }
            }
            if ($destinationBaseKey) { try { $destinationBaseKey.Close() } catch {} }
            if ($baseKey) { try { $baseKey.Close() } catch {} }

            if ($loaded) {
                $unloadOutput = @(& $regExe unload $sourceHivePath 2>&1)
                $unloadExitCode = $LASTEXITCODE
                if ($unloadExitCode -ne 0) {
                    throw ("reg.exe unload failed (exit {0}); the temporary source hive may remain mounted at {1}: {2}" -f $unloadExitCode,$sourceHivePath,($unloadOutput -join ' '))
                }
                $loaded = $false
            }
        }

        $normalizedBytes = [IO.File]::ReadAllBytes($normalizedHiveFile)
        if ($normalizedBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($normalizedBytes,0,4) -ne 'regf') {
            throw 'The normalized power-plan hive failed its post-write validation.'
        }
        [IO.File]::Copy($normalizedHiveFile,$fullPath,$true)
    } finally {
        if (-not $loaded -and (Test-Path -LiteralPath $hiveWorkingFile -PathType Leaf)) {
            Remove-Item -LiteralPath $hiveWorkingFile -Force -ErrorAction SilentlyContinue
        }
        if (Test-Path -LiteralPath $normalizedHiveFile -PathType Leaf) {
            Remove-Item -LiteralPath $normalizedHiveFile -Force -ErrorAction SilentlyContinue
        }
    }

    $normalizedBytes = [IO.File]::ReadAllBytes($fullPath)
    if ($normalizedBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($normalizedBytes,0,4) -ne 'regf') {
        throw 'The normalized power-plan hive failed its final validation.'
    }

    return [pscustomobject]@{
        RemovedSubgroups = $removedSubgroups
        RemovedSettings = $removedSettings
        RetainedSubgroups = $retainedSubgroups
        RetainedSettings = $retainedSettings
        NormalizedIndexes = $normalizedIndexes
        Length = $normalizedBytes.Length
    }
}

Write-Host '[VAIN] Applying common VAIN Playbook registry actions...'
foreach ($action in $RegistryKeyActions) {
    try { Invoke-VainRegistryKeyAction $action }
    catch { $script:Failed++; Write-Warning ("Registry key action failed [{0}] {1}: {2}" -f $action.Group,$action.Path,$_.Exception.Message) }
}
foreach ($action in $RegistryActions) { Invoke-VainRegistryValueAction $action }

# 01-setup: import and fully validate the VAIN power scheme.
# Export an existing VAIN scheme before replacing it. Keep Balanced and every
# OEM/custom scheme; only the VAIN GUID is replaced by this importer.
function Get-VainPowerSchemeEntries {
    [CmdletBinding()]
    param([object[]]$Lines)

    $entries = @()
    $guidPattern = '[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}'
    foreach ($line in $Lines) {
        $text = [string]$line
        $match = [regex]::Match($text,$guidPattern)
        if (-not $match.Success) { continue }
        $guid = $match.Value.ToLowerInvariant()
        $suffix = $text.Substring($match.Index + $match.Length).Trim()
        $schemeName = $suffix -replace '^\(', '' -replace '\)\s*\*?\s*$', ''
        $schemeName = $schemeName.Trim()
        $normalizedName = [regex]::Replace($schemeName,'[^A-Za-z0-9\u039B]','').ToUpperInvariant()
        $lambdaCharacter = [string][char]0x039B
        $isVain = $normalizedName -in @('VAIN','VAINV14',('V' + $lambdaCharacter + 'IN'),('V' + $lambdaCharacter + 'INV14'))
        $entries += [pscustomobject]@{
            Guid = $guid
            Name = $schemeName
            IsVain = $isVain
            Line = $text
        }
    }
    return $entries
}

function Resolve-VainPowerSchemeCandidate {
    [CmdletBinding()]
    param(
        [object[]]$Candidates = @(),
        [string]$MarkerGuid,
        [string]$RequestedGuid,
        [string[]]$KnownGuids = @()
    )

    $candidateList = @($Candidates | Where-Object { $_ -and $_.Guid } | Sort-Object Guid -Unique)
    $markerMatches = @()
    $knownMatches = @()
    $legacyMatches = @()
    $canonicalMatches = @()

    if ($MarkerGuid) {
        $markerMatches = @($candidateList | Where-Object { [string]$_.Guid -eq $MarkerGuid })
    }
    if ($KnownGuids.Count -gt 0) {
        $knownMatches = @($candidateList | Where-Object { $KnownGuids -contains [string]$_.Guid })
    }
    if ($RequestedGuid) {
        $legacyMatches = @($candidateList | Where-Object { [string]$_.Guid -eq $RequestedGuid })
    }
    $canonicalMatches = @($candidateList | Where-Object { [string]$_.Name -ieq 'VAIN V14' })

    if ($markerMatches.Count -eq 1) {
        $selected = $markerMatches[0]
        $reason = 'persisted GUID marker'
    } elseif ($knownMatches.Count -eq 1) {
        $selected = $knownMatches[0]
        $reason = 'explicitly identified prior VAIN scheme GUID'
    } elseif ($legacyMatches.Count -eq 1) {
        $selected = $legacyMatches[0]
        $reason = 'reserved legacy VAIN GUID'
    } elseif ($canonicalMatches.Count -eq 1) {
        $selected = $canonicalMatches[0]
        $reason = 'unique VAIN V14 display name'
    } elseif ($candidateList.Count -eq 1) {
        $selected = $candidateList[0]
        $reason = 'only detected VAIN candidate'
    } else {
        $selected = $null
        $reason = if ($candidateList.Count -gt 1) { 'ambiguous VAIN candidates; preserve all' } else { 'no existing VAIN candidate' }
    }

    $unselected = @()
    foreach ($candidate in $candidateList) {
        if (-not $selected -or [string]$candidate.Guid -ne [string]$selected.Guid) {
            $unselected += [string]$candidate.Guid
        }
    }

    return [pscustomobject]@{
        Guid = if ($selected) { [string]$selected.Guid } else { $null }
        Reason = $reason
        Ambiguous = ($candidateList.Count -gt 1 -and -not $selected)
        CandidateGuids = @($candidateList | ForEach-Object { [string]$_.Guid })
        UnselectedGuids = @($unselected)
    }
}

function Get-VainPowerSchemeGuids {
    [CmdletBinding()]
    param([object[]]$Lines)

    $entries = @(Get-VainPowerSchemeEntries -Lines $Lines)
    return @($entries | ForEach-Object { $_.Guid } | Select-Object -Unique)
}

# Always omit the optional import GUID so Windows creates a unique scheme identity.
# Prefer the GUID printed by successful /import output because /list can lag;
# only fall back to a before/after /list comparison when that output omits it.
# Windows normally prints the assigned scheme GUID in its successful import output.
# Prefer that authoritative value: powercfg /list can briefly lag behind /import.
# Use the before/after list comparison only as a fallback for output that omits it.
function Invoke-VainPowerSchemeImport {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][string]$PowerCfgPath,
        [Parameter(Mandatory=$true)][string]$FilePath,
        [Parameter(Mandatory=$true)][string]$RequestedGuid,
        [string[]]$ExistingGuids = @()
    )

    $importOutput = @(& $PowerCfgPath /import $FilePath 2>&1)
    $importExitCode = $LASTEXITCODE
    if ($importExitCode -ne 0) {
        $fileExists = Test-Path -LiteralPath $FilePath -PathType Leaf
        $fileLength = if ($fileExists) { (Get-Item -LiteralPath $FilePath).Length } else { 0 }
        throw ("powercfg /import with OS-generated GUID failed (exit {0}). File='{1}'; exists={2}; bytes={3}. Legacy VAIN GUID='{4}'. Native output: {5}" -f $importExitCode,$FilePath,$fileExists,$fileLength,$RequestedGuid,($importOutput -join ' '))
    }

    $importText = $importOutput -join ' '
    $reportedGuidPattern = '(?i)\bGUID\s*:\s*\{?([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\}?'
    $reportedGuidMatch = [regex]::Match($importText,$reportedGuidPattern)
    $listOutput = @()
    $afterGuids = @()
    $createdGuids = @()
    $actualGuid = $null

    if ($reportedGuidMatch.Success) {
        # The GUID printed by successful /import identifies this invocation's import
        # even if an immediately-following /list snapshot has not refreshed yet.
        $actualGuid = $reportedGuidMatch.Groups[1].Value.ToLowerInvariant()
        if ($ExistingGuids -contains $actualGuid) {
            throw ("powercfg /import reported GUID {0}, but that GUID was already present before import. Refusing to treat an existing power scheme as newly imported. Existing GUIDs: {1}. Native output: {2}" -f $actualGuid,($ExistingGuids -join ','),$importText)
        }
        $createdGuids = @($actualGuid)
        Write-Host ("Using the new scheme GUID {0} reported directly by successful powercfg /import." -f $actualGuid)
    } else {
        # Some localized or older powercfg builds may not include a parseable
        # GUID in their success text. Fall back to the pre/post /list comparison.
        $listExitCode = 0
        for ($attempt = 0; $attempt -lt 6; $attempt++) {
            if ($attempt -gt 0) { Start-Sleep -Milliseconds 500 }
            $listOutput = @(& $PowerCfgPath /list 2>&1)
            $listExitCode = $LASTEXITCODE
            if ($listExitCode -ne 0) {
                throw ("Could not enumerate power schemes after import (exit {0}): {1}" -f $listExitCode,($listOutput -join ' '))
            }
            $afterGuids = @(Get-VainPowerSchemeGuids -Lines $listOutput)
            $createdGuids = @($afterGuids | Where-Object { $ExistingGuids -notcontains $_ })
            if ($createdGuids.Count -gt 0) { break }
        }

        if ($createdGuids.Count -ne 1) {
            $fileExists = Test-Path -LiteralPath $FilePath -PathType Leaf
            $fileLength = if ($fileExists) { (Get-Item -LiteralPath $FilePath).Length } else { 0 }
            throw ("powercfg /import returned exit code 0, emitted no parseable GUID, and the before/after scheme comparison found {0} new GUID(s). Existing GUIDs: {1}. Current GUIDs: {2}. File='{3}'; exists={4}; bytes={5}. Native output: {6}" -f $createdGuids.Count,($ExistingGuids -join ','),($afterGuids -join ','),$FilePath,$fileExists,$fileLength,$importText)
        }

        $actualGuid = [string]$createdGuids[0]
    }

    Write-Host ("Windows-generated scheme GUID {0} adopted for VAIN; legacy/requested GUID was {1}." -f $actualGuid,$RequestedGuid)

    return [pscustomobject]@{
        Guid = $actualGuid
        LegacyGuid = $RequestedGuid
        CreatedGuids = @($createdGuids)
        ImportOutput = @($importOutput)
        ListOutput = @($listOutput)
    }
}

$powerPlan = Join-Path $AssetDirectory 'vain.pow'
$powerGuid = '01010110-0110-0001-0110-100101101110'
$requestedPowerGuid = $powerGuid
$knownVainGuids = @('e38432d7-2317-4218-8bd1-c13df3d06007')
$expectedPowerPlanGitSha1 = '5956fa3ec20035ce3e1506f4ba93c86b8942ed7c'
# Always invoke the native 64-bit powercfg on a 64-bit OS, even when a
# 32-bit launcher started Windows PowerShell (System32 would be WOW64-redirected).
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $powerCfgPath = Join-Path $env:SystemRoot 'Sysnative\powercfg.exe'
} else {
    $powerCfgPath = Join-Path $env:SystemRoot 'System32\powercfg.exe'
}
$powerPlanImportDirectory = Join-Path $env:ProgramData 'Vain\PowerPlanImports'
$powerPlanBackupDirectory = Join-Path $env:ProgramData 'Vain\PowerPlanBackups'
$powerPlanGuidMarker = Join-Path $powerPlanImportDirectory 'active-vain-guid.txt'
$powerPlanBackup = Join-Path $powerPlanBackupDirectory ('vain-before-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.pow')
$hadExistingVainPlan = $false
$existingVainPlanRemoved = $false
$importAttempted = $false
$backupCreated = $false
$previousActiveGuid = $null
$rollbackActiveGuid = $null
$existingVainGuid = $null
$restoredVainGuid = $null
$schemeGuidsBeforeImport = @()
$createdPowerGuids = @()

if (Test-Path -LiteralPath $powerPlan) {
    try {
        if (-not (Test-Path -LiteralPath $powerCfgPath)) { throw "powercfg.exe was not found at $powerCfgPath." }

        $powerPlan = (Resolve-Path -LiteralPath $powerPlan -ErrorAction Stop).Path
        $powerPlanBytes = [IO.File]::ReadAllBytes($powerPlan)
        if ($powerPlanBytes.Length -lt 1024) { throw 'vain.pow is unexpectedly small or truncated.' }

        $gitHeader = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $powerPlanBytes.Length) + [char]0)
        $gitPayload = New-Object byte[] ($gitHeader.Length + $powerPlanBytes.Length)
        [Array]::Copy($gitHeader, 0, $gitPayload, 0, $gitHeader.Length)
        [Array]::Copy($powerPlanBytes, 0, $gitPayload, $gitHeader.Length, $powerPlanBytes.Length)
        $sha1Provider = [Security.Cryptography.SHA1]::Create()
        try {
            $sha1 = [BitConverter]::ToString($sha1Provider.ComputeHash($gitPayload)).Replace('-', '').ToLowerInvariant()
        } finally {
            $sha1Provider.Dispose()
        }
        if ($sha1 -ne $expectedPowerPlanGitSha1) {
            throw ("vain.pow integrity mismatch. Expected Git blob SHA-1 {0}; got {1}." -f $expectedPowerPlanGitSha1, $sha1)
        }

        if (-not (Test-Path -LiteralPath $powerPlanImportDirectory -PathType Container)) {
            New-Item -Path $powerPlanImportDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        }
        $powerPlanImportFile = Join-Path $powerPlanImportDirectory ('vain-' + [Guid]::NewGuid().ToString('N') + '.pow')
        [IO.File]::WriteAllBytes($powerPlanImportFile, $powerPlanBytes)
        $powerPlanImportFile = [IO.Path]::GetFullPath($powerPlanImportFile)
        if (-not (Test-Path -LiteralPath $powerPlanImportFile -PathType Leaf)) {
            throw ("The staged power-plan file does not exist: {0}" -f $powerPlanImportFile)
        }
        $stagedBytes = [IO.File]::ReadAllBytes($powerPlanImportFile)
        if ($stagedBytes.Length -ne $powerPlanBytes.Length) {
            throw ("The staged power-plan file length mismatch. Source={0}, staged={1}." -f $powerPlanBytes.Length, $stagedBytes.Length)
        }
        $stagedHeader = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $stagedBytes.Length) + [char]0)
        $stagedPayload = New-Object byte[] ($stagedHeader.Length + $stagedBytes.Length)
        [Array]::Copy($stagedHeader, 0, $stagedPayload, 0, $stagedHeader.Length)
        [Array]::Copy($stagedBytes, 0, $stagedPayload, $stagedHeader.Length, $stagedBytes.Length)
        $stagedShaProvider = [Security.Cryptography.SHA1]::Create()
        try {
            $stagedSha1 = [BitConverter]::ToString($stagedShaProvider.ComputeHash($stagedPayload)).Replace('-', '').ToLowerInvariant()
        } finally {
            $stagedShaProvider.Dispose()
        }
        if ($stagedSha1 -ne $expectedPowerPlanGitSha1) {
            throw ("The staged power-plan copy failed Git blob verification. Expected {0}; got {1}." -f $expectedPowerPlanGitSha1, $stagedSha1)
        }
        $powerPlanVerifiedFile = $powerPlanImportFile
        $powerPlanImportFile = Join-Path $powerPlanImportDirectory ('vain-' + [Guid]::NewGuid().ToString('N') + '-normalized.pow')
        [IO.File]::Copy($powerPlanVerifiedFile,$powerPlanImportFile,$false)
        $powerPlanImportFile = [IO.Path]::GetFullPath($powerPlanImportFile)
        $normalization = Invoke-VainPowerPlanCompatibilityNormalization -Path $powerPlanImportFile
        $importBytes = [IO.File]::ReadAllBytes($powerPlanImportFile)
        if ($importBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($importBytes,0,4) -ne 'regf') {
            throw 'The normalized VAIN power-plan file is missing, truncated or is not a registry hive.'
        }
        Write-Host ("Power-plan source: {0}" -f $powerPlan)
        Write-Host ("Verified source copy: {0} ({1} bytes, Git blob SHA-1 {2})" -f $powerPlanVerifiedFile, $stagedBytes.Length, $stagedSha1)
        Write-Host ("Normalized import copy: {0} ({1} bytes)" -f $powerPlanImportFile, $importBytes.Length)
        Write-Host ("Power-plan compatibility pass: removed {0} unsupported subgroup(s), removed {1} unsupported setting(s), normalized {2} AC/DC index value(s)." -f $normalization.RemovedSubgroups,$normalization.RemovedSettings,$normalization.NormalizedIndexes)
            Write-Host ("preserved {0} Windows-managed CPU/device/interrupt subgroups" -f $preservedDefaultSubgroups)
        Write-Host ("Powercfg executable: {0}" -f $powerCfgPath)

        $existingSchemes = @(& $powerCfgPath /list 2>&1)
        $listExitCode = $LASTEXITCODE
        if ($listExitCode -ne 0) { throw ("powercfg /list failed (exit {0}): {1}" -f $listExitCode, ($existingSchemes -join ' ')) }
        $existingEntries = @(Get-VainPowerSchemeEntries -Lines $existingSchemes)
        $existingGuids = @(Get-VainPowerSchemeGuids -Lines $existingSchemes)
        $schemeGuidsBeforeImport = @($existingGuids)

        $markerGuid = $null
        if (Test-Path -LiteralPath $powerPlanGuidMarker -PathType Leaf) {
            try {
                $markerGuid = ([IO.File]::ReadAllText($powerPlanGuidMarker)).Trim().ToLowerInvariant()
                if ($markerGuid -notmatch '^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$') {
                    $markerGuid = $null
                }
            } catch {
                Write-Warning ("Could not read the previous VAIN power-plan GUID marker: {0}" -f $_.Exception.Message)
            }
        }

        $existingVainCandidates = @()
        $powerSchemesRegistryRoot = 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes'
        foreach ($entry in $existingEntries) {
            $isVainScheme = [bool]$entry.IsVain
            $isKnownVainGuid = ($entry.Guid -eq $requestedPowerGuid) -or ($knownVainGuids -contains $entry.Guid) -or ($markerGuid -and $entry.Guid -eq $markerGuid)
            $descriptionMatches = $false
            if (-not $isVainScheme -and -not $isKnownVainGuid) {
                $schemeMetadataPath = Join-Path $powerSchemesRegistryRoot $entry.Guid
                try {
                    $schemeMetadata = Get-ItemProperty -LiteralPath $schemeMetadataPath -ErrorAction Stop
                    $schemeDescription = [string]$schemeMetadata.Description
                    $descriptionMatches = $schemeDescription -match '(?i)(dsc\.gg/vainn|VAIN\s+LLC)'
                } catch {
                    # Some OEM schemes do not expose readable description metadata.
                }
            }
            if ($isKnownVainGuid -or $isVainScheme -or $descriptionMatches) {
                $alreadyAdded = @($existingVainCandidates | Where-Object { [string]$_.Guid -eq $entry.Guid }).Count -gt 0
                if (-not $alreadyAdded) {
                    $evidence = @()
                    if ($isKnownVainGuid) { $evidence += 'KnownGuid' }
                    if ($isVainScheme) { $evidence += 'DisplayName' }
                    if ($descriptionMatches) { $evidence += 'Description' }
                    $existingVainCandidates += [pscustomobject]@{
                        Guid = [string]$entry.Guid
                        Name = [string]$entry.Name
                        Evidence = @($evidence)
                    }
                }
            }
        }

        $candidateResolution = Resolve-VainPowerSchemeCandidate -Candidates $existingVainCandidates -MarkerGuid $markerGuid -RequestedGuid $requestedPowerGuid -KnownGuids $knownVainGuids
        $existingVainGuid = [string]$candidateResolution.Guid
        if ($existingVainGuid) {
            $hadExistingVainPlan = $true
            Write-Host ("Selected existing VAIN scheme {0} ({1}) for backup/replacement." -f $existingVainGuid,$candidateResolution.Reason)
            if ($candidateResolution.UnselectedGuids.Count -gt 0) {
                Write-Warning ("Additional VAIN-looking scheme(s) will be preserved rather than deleted without ownership proof. Unselected candidate GUIDs: {0}" -f ($candidateResolution.UnselectedGuids -join ', '))
            }
        } elseif ($candidateResolution.Ambiguous) {
            Write-Warning ("Preserving ambiguous existing VAIN power schemes because neither the saved GUID marker, legacy GUID nor a unique VAIN V14 name identifies one canonical copy. A fresh Windows-generated VAIN plan will be imported; the new GUID marker will identify it for subsequent runs. Unselected candidate GUIDs: {0}" -f ($candidateResolution.CandidateGuids -join ', '))
        }

        $activeBefore = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeExitCode = $LASTEXITCODE
        if ($activeExitCode -ne 0) { throw ("powercfg /getactivescheme failed: " + ($activeBefore -join ' ')) }
        foreach ($line in $activeBefore) {
            if ([string]$line -match '([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})') {
                $previousActiveGuid = $Matches[1].ToLowerInvariant()
                break
            }
        }
        if (-not $previousActiveGuid) { throw ("Could not identify the active power scheme: " + ($activeBefore -join ' ')) }
        $rollbackActiveGuid = $previousActiveGuid

        if ($hadExistingVainPlan) {
            if (-not (Test-Path -LiteralPath $powerPlanBackupDirectory)) {
                New-Item -Path $powerPlanBackupDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
            }

            $exportOutput = @(& $powerCfgPath /export $powerPlanBackup $existingVainGuid 2>&1)
            $exportExitCode = $LASTEXITCODE
            if ($exportExitCode -ne 0 -or -not (Test-Path -LiteralPath $powerPlanBackup) -or (Get-Item -LiteralPath $powerPlanBackup).Length -lt 1024) {
                throw ("Could not export the existing VAIN power plan {0} for rollback (exit {1}): {2}" -f $existingVainGuid,$exportExitCode,($exportOutput -join ' '))
            }
            $backupCreated = $true
            Write-Host ("Existing VAIN power plan backup: {0} (GUID {1})" -f $powerPlanBackup,$existingVainGuid)

            if ($previousActiveGuid -eq $existingVainGuid) {
                $balancedGuid = '381b4222-f694-41f0-9685-ff5bb260df2e'
                if ($existingGuids -contains $balancedGuid) {
                    $rollbackActiveGuid = $balancedGuid
                } else {
                    $rollbackActiveGuid = $existingGuids | Where-Object { $_ -ne $existingVainGuid } | Select-Object -First 1
                }
                if (-not $rollbackActiveGuid) {
                    throw 'The existing VAIN plan is active, but no other power scheme is available for a safe replacement.'
                }

                $switchOutput = @(& $powerCfgPath /setactive $rollbackActiveGuid 2>&1)
                $switchExitCode = $LASTEXITCODE
                if ($switchExitCode -ne 0) {
                    throw ("Could not switch temporarily to power scheme {0}: {1}" -f $rollbackActiveGuid, ($switchOutput -join ' '))
                }
            }

            $deleteOutput = @(& $powerCfgPath /delete $existingVainGuid 2>&1)
            $deleteExitCode = $LASTEXITCODE
            if ($deleteExitCode -ne 0) {
                throw ("Could not replace the previous VAIN plan {0} (exit {1}): {2}" -f $existingVainGuid,$deleteExitCode,($deleteOutput -join ' '))
            }
            $existingVainPlanRemoved = $true
        }

        $schemesBeforeImport = @(& $powerCfgPath /list 2>&1)
        $beforeImportExitCode = $LASTEXITCODE
        if ($beforeImportExitCode -ne 0) {
            throw ("Could not capture power schemes before VAIN import (exit {0}): {1}" -f $beforeImportExitCode,($schemesBeforeImport -join ' '))
        }
        $schemeGuidsBeforeImport = @(Get-VainPowerSchemeGuids -Lines $schemesBeforeImport)
        if ($existingVainGuid -and ($schemeGuidsBeforeImport -contains $existingVainGuid)) {
            throw ("The previous VAIN power scheme {0} is still present after the delete command; refusing to create a duplicate." -f $existingVainGuid)
        }

        $importAttempted = $true
        $importResult = Invoke-VainPowerSchemeImport -PowerCfgPath $powerCfgPath -FilePath $powerPlanImportFile -RequestedGuid $requestedPowerGuid -ExistingGuids $schemeGuidsBeforeImport
        $powerGuid = [string]$importResult.Guid
        $createdPowerGuids = @($importResult.CreatedGuids)

        # Give dynamically-assigned plans a stable ASCII display name so future
        # runs can identify the VAIN scheme even if the marker file is removed.
        $renameOutput = @(& $powerCfgPath /changename $powerGuid 'VAIN V14' 2>&1)
        $renameExitCode = $LASTEXITCODE
        if ($renameExitCode -ne 0) {
            Write-Warning ("Could not set the VAIN power-plan display name (GUID {0}): {1}" -f $powerGuid,($renameOutput -join ' '))
        }

        # Query the complete imported scheme before activating it. This confirms
        # that powercfg can enumerate its setting tree, not merely its GUID.
        $queryOutput = @(& $powerCfgPath /query $powerGuid 2>&1)
        $queryExitCode = $LASTEXITCODE
        $queryText = $queryOutput -join ' '
        $queryGuidCount = [regex]::Matches($queryText, '[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}').Count
        if ($queryExitCode -ne 0 -or $queryOutput.Count -eq 0 -or $queryGuidCount -lt 2) {
            throw ("The imported VAIN plan {0} could not be fully queried (exit {1}): {2}" -f $powerGuid,$queryExitCode,($queryOutput -join ' '))
        }

        $activateOutput = @(& $powerCfgPath /setactive $powerGuid 2>&1)
        $activateExitCode = $LASTEXITCODE
        if ($activateExitCode -ne 0) {
            throw ("Could not activate imported VAIN power plan {0} (exit {1}): {2}" -f $powerGuid,$activateExitCode,($activateOutput -join ' '))
        }
        $activeAfter = @(& $powerCfgPath /getactivescheme 2>&1)
        $activeAfterExitCode = $LASTEXITCODE
        if ($activeAfterExitCode -ne 0 -or -not (($activeAfter -join ' ') -match [regex]::Escape($powerGuid))) {
            throw ("VAIN power plan activation could not be confirmed for GUID {0}: {1}" -f $powerGuid,($activeAfter -join ' '))
        }

        $markerTemporary = $powerPlanGuidMarker + '.tmp'
        [IO.File]::WriteAllText($markerTemporary,$powerGuid,[Text.Encoding]::ASCII)
        Move-Item -LiteralPath $markerTemporary -Destination $powerPlanGuidMarker -Force -ErrorAction Stop
        Write-Host ("VAIN power plan imported, queried and activated successfully. GUID={0}; {1} query lines verified." -f $powerGuid,$queryOutput.Count)
        Write-Host 'Existing Balanced, OEM and custom power schemes were preserved.'
    } catch {
        $powerPlanError = $_.Exception.Message
        $script:Failed++
        $script:PowerPlanFailed = $true
        Write-Warning ("VAIN power-plan setup failed: " + $powerPlanError)

        # Compare against the immediately-before-import list. Roll back only schemes
        # created by this invocation; never delete unrelated/Balanced/OEM plans.
        try {
            if ($existingVainPlanRemoved -or $importAttempted) {
                $currentSchemes = @(& $powerCfgPath /list 2>&1)
                $currentListExitCode = $LASTEXITCODE
                if ($currentListExitCode -ne 0) {
                    throw ("Could not enumerate schemes during rollback (exit {0}): {1}" -f $currentListExitCode,($currentSchemes -join ' '))
                }
                $currentGuids = @(Get-VainPowerSchemeGuids -Lines $currentSchemes)
                $unexpectedCreatedGuids = @($currentGuids | Where-Object { $schemeGuidsBeforeImport -notcontains $_ })
                $cleanupGuids = @($createdPowerGuids + $unexpectedCreatedGuids | Sort-Object -Unique)

                foreach ($createdGuid in $cleanupGuids) {
                    if ($currentGuids -contains $createdGuid) {
                        $activeNow = @(& $powerCfgPath /getactivescheme 2>&1)
                        $activeNowGuid = $null
                        foreach ($line in $activeNow) {
                            if ([string]$line -match '([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})') {
                                $activeNowGuid = $Matches[1].ToLowerInvariant()
                                break
                            }
                        }
                        if ($activeNowGuid -eq $createdGuid -and $rollbackActiveGuid -and ($currentGuids -contains $rollbackActiveGuid)) {
                            $switchBack = @(& $powerCfgPath /setactive $rollbackActiveGuid 2>&1)
                            if ($LASTEXITCODE -ne 0) {
                                Write-Warning ("Could not switch away from newly-created scheme {0}: {1}" -f $createdGuid,($switchBack -join ' '))
                            }
                        }
                        $deleteCreatedOutput = @(& $powerCfgPath /delete $createdGuid 2>&1)
                        if ($LASTEXITCODE -ne 0) {
                            Write-Warning ("Could not remove newly-created power scheme {0}: {1}" -f $createdGuid,($deleteCreatedOutput -join ' '))
                        }
                    }
                }

                if ($hadExistingVainPlan -and $backupCreated -and (Test-Path -LiteralPath $powerPlanBackup)) {
                    $restoreSchemesBefore = @(& $powerCfgPath /list 2>&1)
                    $restoreListExit = $LASTEXITCODE
                    if ($restoreListExit -ne 0) {
                        throw ("Could not enumerate schemes before restoring the saved VAIN plan: {0}" -f ($restoreSchemesBefore -join ' '))
                    }
                    $restoreGuidsBefore = @(Get-VainPowerSchemeGuids -Lines $restoreSchemesBefore)
                    $restoreResult = Invoke-VainPowerSchemeImport -PowerCfgPath $powerCfgPath -FilePath $powerPlanBackup -RequestedGuid $existingVainGuid -ExistingGuids $restoreGuidsBefore
                    $restoredVainGuid = [string]$restoreResult.Guid
                    $markerTemporary = $powerPlanGuidMarker + '.tmp'
                    [IO.File]::WriteAllText($markerTemporary,$restoredVainGuid,[Text.Encoding]::ASCII)
                    Move-Item -LiteralPath $markerTemporary -Destination $powerPlanGuidMarker -Force -ErrorAction Stop
                    Write-Warning ("Restored the previous VAIN power plan under GUID {0}." -f $restoredVainGuid)
                }
            }

            $restoreActiveGuid = $previousActiveGuid
            if ($restoredVainGuid -and $previousActiveGuid -eq $existingVainGuid) {
                $restoreActiveGuid = $restoredVainGuid
            }
            if ($restoreActiveGuid) {
                $restoreSchemes = @(& $powerCfgPath /list 2>&1)
                $restoreGuids = @(Get-VainPowerSchemeGuids -Lines $restoreSchemes)
                if ($restoreGuids -contains $restoreActiveGuid) {
                    $restoreActiveOutput = @(& $powerCfgPath /setactive $restoreActiveGuid 2>&1)
                    if ($LASTEXITCODE -ne 0) {
                        Write-Warning ("Could not restore active scheme {0}: {1}" -f $restoreActiveGuid,($restoreActiveOutput -join ' '))
                    }
                } else {
                    Write-Warning ("The previously active power scheme {0} is not present after rollback." -f $restoreActiveGuid)
                }
            }

            if (-not $hadExistingVainPlan -and $existingVainCandidates.Count -eq 0 -and (Test-Path -LiteralPath $powerPlanGuidMarker -PathType Leaf)) {
                Remove-Item -LiteralPath $powerPlanGuidMarker -Force -ErrorAction SilentlyContinue
            }
        } catch {
            Write-Warning ("Power-plan rollback also reported an error: " + $_.Exception.Message)
        }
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
    Write-Error 'VAIN power-plan import failed. The finalizer must stop; rollback of the previous VAIN plan was attempted where possible.'
    exit 1
}
