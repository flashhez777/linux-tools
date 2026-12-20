[CmdletBinding()]
param([switch]$Restore,[switch]$DisableHyperV,[switch]$DisableWindowsSearch,[switch]$ForceGamingCpuPolicy)
$ErrorActionPreference='Stop'
$Root=Join-Path $env:ProgramData 'Vain\GamingProfile'
$Assets=Join-Path $env:ProgramData 'Vain\Assets'
$StatePath=Join-Path $Root 'state.json'
$TaskPath='\VAIN\'
$TimerTask='VAIN Dynamic Timer Resolution'
$MemTask='VAIN MemDrain Manual (Combine Memory)'
$TimerAsset='Invoke-VainDynamicTimerResolution.ps1'
$MemAsset='Invoke-VainMemDrain.ps1'
$RegistryChangesJson=@'
[{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\ApplicationFrameHost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\audiodg.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\ctfmon.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Discord.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dllhost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe\\Threads\\0","Name":"MatchDescription","Kind":"String","Data":"DWM Kernel Sensor Thread"},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe\\Threads\\0","Name":"Priority","Kind":"DWord","Data":15},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe\\Threads\\1","Name":"MatchDescription","Kind":"String","Data":"DWM Master Input Thread"},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe\\Threads\\1","Name":"Priority","Kind":"DWord","Data":15},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EABackgroundService.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EACefSubProcess.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EADesktop.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EALocalHostSvc.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\explorer.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\fontdrvhost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\GameInputRedistService.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\GameInputSvc.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\gamingservices.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\gamingservicesnet.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\lsass.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\msedgewebview2.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\MSIAfterburner.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\NVDisplay.Container.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\NVIDIA Overlay.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\PerfWatson2.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\rundll32.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RuntimeBroker.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\SearchHost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\sihost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\ShellExperienceHost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\ShellHost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\StartMenu.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steam.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steamservice.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steamwebhelper.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\svchost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\taskhostw.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Vain Tools.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Vain Governor.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\winlogon.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\winws.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\WMIADAP.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\WmiPrvSE.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\aces.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\AimLab_tb.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\BF2042.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\bf6.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\cod.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\cs2.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\deadlock.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\DeltaForceClient-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Discovery.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dota2.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EscapeFromTarkov.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\FC26.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\FortniteClient-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\FPSAimTrainer-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\HaloInfinite.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\HuntGame.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\League of Legends.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Marvel-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\osu!.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Overwatch.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\PioneerGame.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Polaris-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\r5apex.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\r5apex_dx12.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RainbowSix.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RobloxPlayerBeta.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RocketLeague.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RustClient.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\SC2_x64.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\StreetFighter6.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\tf_win64.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\TslGame.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\VALORANT-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\WorldOfTanks.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Battle.net.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Battle.net.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EpicGamesLauncher.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EpicGamesLauncher.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EpicWebHelper.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EpicWebHelper.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClient.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClient.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClientUx.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClientUx.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClientUxRender.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClientUxRender.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Riot Client.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Riot Client.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RiotClientServices.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RiotClientServices.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\UbisoftConnect.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\UbisoftConnect.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\upc.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\upc.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EABackgroundService.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EACefSubProcess.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EADesktop.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EALocalHostSvc.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steam.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steamservice.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steamwebhelper.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainTools\\Misc","Name":"DwmMmcss","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Misc","Name":"LowLatencyAudio","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Taskbar","Name":"Enabled","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Taskbar","Name":"HideSeparator","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Taskbar","Name":"Color","Kind":"DWord","Data":2147483648},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"Enabled","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"SaveToFile","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"SketchMode","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"HotkeyVk","Kind":"DWord","Data":44},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"HotkeyMods","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainTools\\Start","Name":"Enabled","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Start","Name":"PowerOpen","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Theme","Name":"Palette","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainTools\\Windows","Name":"Enabled","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Settings","Name":"Theme","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Settings","Name":"GuiRefreshMs","Kind":"DWord","Data":400},{"Path":"HKCU\\Software\\VainGovernor\\Settings","Name":"TrayRefreshMs","Kind":"DWord","Data":3000},{"Path":"HKCU\\Control Panel\\Keyboard","Name":"PrintScreenKeyForSnippingEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\SOFTWARE\\Policies\\Microsoft\\Windows\\DWM","Name":"DisallowAnimations","Kind":"DWord","Data":1},{"Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\DWM","Name":"DisallowAnimations","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer","Name":"TurnOffSPIAnimations","Kind":"DWord","Data":1},{"Path":"HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\System","Name":"EnableFirstLogonAnimation","Kind":"DWord","Data":0},{"Path":"HKCU\\Control Panel\\Desktop\\WindowMetrics","Name":"MinAnimate","Kind":"String","Data":"0"},{"Path":"HKCU\\Control Panel\\Desktop","Name":"UserPreferencesMask","Kind":"Binary","Data":"kBIHgBAAAAA="},{"Path":"HKCU\\Software\\Microsoft\\Windows\\DWM","Name":"EnableAeroPeek","Kind":"DWord","Data":0},{"Path":"HKCU\\Control Panel\\Desktop","Name":"WindowArrangementActive","Kind":"String","Data":"0"},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"SnapAssist","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"EnableSnapAssistFlyout","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"EnableSnapBar","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"EnableTaskGroups","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"DITest","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"DisallowShaking","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\Microsoft\\GameBar","Name":"AutoGameModeEnabled","Kind":"DWord","Data":1},{"Path":"HKLM\\Software\\Policies\\Microsoft\\Windows\\GameDVR","Name":"AllowAutoGameMode","Kind":"DWord","Data":1},{"Path":"HKLM\\SYSTEM\\CurrentControlSet\\Control\\GraphicsDrivers","Name":"HwSchMode","Kind":"DWord","Data":1}]
'@
$script:Warnings=0

function Split-Reg([string]$Path) {
    $parts=$Path -split '\\',2
    if($parts.Count -ne 2){throw "Invalid registry path: $Path"}
    switch($parts[0].ToUpperInvariant()){
        'HKCU'{$hive=[Microsoft.Win32.RegistryHive]::CurrentUser}
        'HKLM'{$hive=[Microsoft.Win32.RegistryHive]::LocalMachine}
        default{throw "Unsupported registry hive $($parts[0])"}
    }
    [pscustomobject]@{Hive=$hive;SubKey=$parts[1]}
}
function Get-RegSnapshot([string]$Path,[string]$Name) {
    $p=Split-Reg $Path
    $base=[Microsoft.Win32.RegistryKey]::OpenBaseKey($p.Hive,[Microsoft.Win32.RegistryView]::Default)
    try{
        $key=$base.OpenSubKey($p.SubKey,$false)
        if(-not $key){return [pscustomobject]@{Path=$Path;Name=$Name;Exists=$false;Kind=$null;Data=$null}}
        try{
            if($key.GetValueNames() -notcontains $Name){return [pscustomobject]@{Path=$Path;Name=$Name;Exists=$false;Kind=$null;Data=$null}}
            $kind=$key.GetValueKind($Name).ToString()
            $value=$key.GetValue($Name,$null,[Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            if($kind -eq 'Binary'){$value=[Convert]::ToBase64String([byte[]]$value)}
            elseif($kind -eq 'MultiString'){$value=@($value)}
            [pscustomobject]@{Path=$Path;Name=$Name;Exists=$true;Kind=$kind;Data=$value}
        }finally{$key.Dispose()}
    }finally{$base.Dispose()}
}
function Set-Reg([string]$Path,[string]$Name,[string]$Kind,$Data) {
    $p=Split-Reg $Path
    $base=[Microsoft.Win32.RegistryKey]::OpenBaseKey($p.Hive,[Microsoft.Win32.RegistryView]::Default)
    try{
        $key=$base.CreateSubKey($p.SubKey)
        if(-not $key){throw "Cannot create registry key $Path"}
        try{
            switch($Kind){
                'DWord'{$raw=[Convert]::ToUInt32([long]$Data);$value=[BitConverter]::ToInt32([BitConverter]::GetBytes($raw),0);$type=[Microsoft.Win32.RegistryValueKind]::DWord}
                'QWord'{$value=[long]$Data;$type=[Microsoft.Win32.RegistryValueKind]::QWord}
                'String'{$value=[string]$Data;$type=[Microsoft.Win32.RegistryValueKind]::String}
                'ExpandString'{$value=[string]$Data;$type=[Microsoft.Win32.RegistryValueKind]::ExpandString}
                'Binary'{$value=[Convert]::FromBase64String([string]$Data);$type=[Microsoft.Win32.RegistryValueKind]::Binary}
                'MultiString'{$value=[string[]]@($Data);$type=[Microsoft.Win32.RegistryValueKind]::MultiString}
                default{throw "Unsupported registry kind $Kind"}
            }
            $key.SetValue($Name,$value,$type)
        }finally{$key.Dispose()}
    }finally{$base.Dispose()}
}
function Remove-RegValue([string]$Path,[string]$Name) {
    $p=Split-Reg $Path
    $base=[Microsoft.Win32.RegistryKey]::OpenBaseKey($p.Hive,[Microsoft.Win32.RegistryView]::Default)
    try{
        $key=$base.OpenSubKey($p.SubKey,$true)
        if($key){try{$key.DeleteValue($Name,$false)}finally{$key.Dispose()}}
    }finally{$base.Dispose()}
}
function Restore-RegSnapshot($Snapshot) {
    if($Snapshot.Exists){Set-Reg $Snapshot.Path $Snapshot.Name $Snapshot.Kind $Snapshot.Data}
    else{Remove-RegValue $Snapshot.Path $Snapshot.Name}
}

function Get-VainPowerCfgPath {
    if([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess){
        return (Join-Path $env:SystemRoot 'Sysnative\powercfg.exe')
    }
    return (Join-Path $env:SystemRoot 'System32\powercfg.exe')
}
function Get-VainActiveSchemeGuid {
    $powerCfg=Get-VainPowerCfgPath
    $output=@(& $powerCfg /getactivescheme 2>&1)
    if($LASTEXITCODE -ne 0){return $null}
    $match=[regex]::Match(($output -join [Environment]::NewLine),'(?i)\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b')
    if($match.Success){return $match.Groups[1].Value.ToLowerInvariant()}
    return $null
}
function Get-VainGamingPowerSnapshot {
    $marker=Join-Path $env:ProgramData 'Vain\PowerPlanImports\active-vain-guid.txt'
    if(-not(Test-Path -LiteralPath $marker -PathType Leaf)){
        return [pscustomobject]@{SchemeGuid=$null;ActiveSchemeGuid=(Get-VainActiveSchemeGuid);Settings=@();SkipReason='No verified VAIN power-plan GUID marker exists.'}
    }
    $guid=([IO.File]::ReadAllText($marker)).Trim().ToLowerInvariant()
    if($guid -notmatch '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}
    $null=New-Item -Path $Root -ItemType Directory -Force
    $temp=$StatePath+'.tmp'
    [IO.File]::WriteAllText($temp,($State|ConvertTo-Json -Depth 20),(New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $temp -Destination $StatePath -Force
}
function Get-TaskSnapshot([string]$Name) {
    try{
        $null=Get-ScheduledTask -TaskName $Name -TaskPath $TaskPath -ErrorAction Stop
        [pscustomobject]@{Name=$Name;Exists=$true;Xml=(Export-ScheduledTask -TaskName $Name -TaskPath $TaskPath)}
    }catch{[pscustomobject]@{Name=$Name;Exists=$false;Xml=$null}}
}
function Ensure-TaskFolder {
    $service=New-Object -ComObject 'Schedule.Service'
    $service.Connect()
    $root=$service.GetFolder('\')
    try{$null=$service.GetFolder($TaskPath)}catch{$null=$root.CreateFolder('VAIN',$null)}
}
function Register-VainTasks {
    Ensure-TaskFolder
    $user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
    $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -Hidden -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $powershell=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $timerPath=Join-Path $Assets $TimerAsset
    $memPath=Join-Path $Assets $MemAsset
    foreach($file in @($timerPath,$memPath)){if(-not(Test-Path -LiteralPath $file -PathType Leaf)){throw "Task script missing: $file"}}
    $timerAction=New-ScheduledTaskAction -Execute $powershell -Argument ('-NoLogo -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$timerPath+'"')
    $timerTrigger=New-ScheduledTaskTrigger -AtLogOn -User $user
    Register-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -Action $timerAction -Trigger $timerTrigger -Settings $settings -Principal $principal -Force | Out-Null
    $memAction=New-ScheduledTaskAction -Execute $powershell -Argument ('-NoLogo -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$memPath+'"')
    # Deliberately no trigger: memory combine is a user-invoked, one-shot task.
    Register-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -Action $memAction -Settings $settings -Principal $principal -Force | Out-Null
    try{Start-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -ErrorAction Stop}
    catch{Write-Warning "Timer watcher will start at next logon: $($_.Exception.Message)"}
}
function Stop-VainTasks {
    $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $eventName='Local\VainGamingTimerStop-'+$sid
    try{$event=[System.Threading.EventWaitHandle]::OpenExisting($eventName);$event.Set();$event.Dispose()}catch{}
    try{Stop-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -ErrorAction SilentlyContinue}catch{}
    try{Stop-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -ErrorAction SilentlyContinue}catch{}
    Start-Sleep -Milliseconds 500
    try{Unregister-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -Confirm:$false -ErrorAction SilentlyContinue}catch{}
    try{Unregister-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -Confirm:$false -ErrorAction SilentlyContinue}catch{}
}
function Restore-VainTasks($Snapshots) {
    foreach($item in @($Snapshots)){
        if($item.Exists -and $item.Xml){
            try{Register-ScheduledTask -TaskName $item.Name -TaskPath $TaskPath -Xml $item.Xml -Force | Out-Null}
            catch{Write-Warning "Could not restore pre-existing scheduled task $($item.Name): $($_.Exception.Message)"}
        }
    }
}

$registryChanges=@($RegistryChangesJson | ConvertFrom-Json)
if($Restore){
    if(-not(Test-Path -LiteralPath $StatePath -PathType Leaf)){throw "No rollback state exists at $StatePath"}
    $state=Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json
    Stop-VainTasks
    foreach($entry in @($state.RegistrySnapshots)){
        try{Restore-RegSnapshot $entry}catch{Write-Warning "Registry rollback failed for $($entry.Path)\$($entry.Name): $($_.Exception.Message)"}
    }
    if($state.PowerSnapshot){try{Restore-VainGamingCpuPolicy $state.PowerSnapshot}catch{Write-Warning "Processor power rollback failed: $($_.Exception.Message)"}}
    if($state.WindowsSearchSnapshot){try{Restore-VainWindowsSearch $state.WindowsSearchSnapshot}catch{Write-Warning "Windows Search rollback failed: $($_.Exception.Message)"}}
    if($state.HypervisorSnapshot){try{Restore-VainHypervisor $state.HypervisorSnapshot}catch{Write-Warning "Hypervisor rollback failed: $($_.Exception.Message)"}}
    Restore-VainTasks @($state.TaskSnapshots)
    $state.RestoredAt=(Get-Date).ToString('o')
    Save-State $state
    Write-Host "VAIN gaming rules, registry values and scheduled tasks restored from $StatePath"
    Write-Host 'Processor power policy, core parking, BCD timer settings, Hyper-V/VBS, kernel drivers, NIC affinity and security settings were not changed by this helper.'
    exit 0
}

$null=New-Item -Path $Root -ItemType Directory -Force
$null=New-Item -Path $Assets -ItemType Directory -Force
foreach($name in @($TimerAsset,$MemAsset)){
    $source=Join-Path $PSScriptRoot $name
    $destination=Join-Path $Assets $name
    if((Test-Path -LiteralPath $source -PathType Leaf) -and [IO.Path]::GetFullPath($source) -ne [IO.Path]::GetFullPath($destination)){
        Copy-Item -LiteralPath $source -Destination $destination -Force
    }
}
$self=$MyInvocation.MyCommand.Path
$persistent=Join-Path $Assets 'Apply-VainGamingProfile.ps1'
if($self -and (Test-Path -LiteralPath $self -PathType Leaf) -and [IO.Path]::GetFullPath($self) -ne [IO.Path]::GetFullPath($persistent)){
    Copy-Item -LiteralPath $self -Destination $persistent -Force
}


$reuse=$false
if(Test-Path -LiteralPath $StatePath -PathType Leaf){
    $prior=Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json
    if(-not $prior.RestoredAt){$reuse=$true}
}
$effectiveRegistryChanges=@($registryChanges)
if($DisableHyperV){
    $effectiveRegistryChanges += @(
        [pscustomobject]@{Path='HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard';Name='EnableVirtualizationBasedSecurity';Kind='DWord';Data=0},
        [pscustomobject]@{Path='HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard';Name='RequirePlatformSecurityFeatures';Kind='DWord';Data=0},
        [pscustomobject]@{Path='HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity';Name='Enabled';Kind='DWord';Data=0},
        [pscustomobject]@{Path='HKLM\SYSTEM\CurrentControlSet\Control\Lsa';Name='LsaCfgFlags';Kind='DWord';Data=0},
        [pscustomobject]@{Path='HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard';Name='EnableVirtualizationBasedSecurity';Kind='DWord';Data=0},
        [pscustomobject]@{Path='HKLM\SOFTWARE\Policies\Microsoft\Windows\DeviceGuard';Name='LsaCfgFlags';Kind='DWord';Data=0}
    )
}
$build=0
try{$build=[int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuildNumber}catch{}
if($build -ge 20348){
    $effectiveRegistryChanges += [pscustomobject]@{Path='HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\kernel';Name='GlobalTimerResolutionRequests';Kind='DWord';Data=1}
}
if($reuse){
    $state=$prior
    Write-Host "Reusing original VAIN gaming-profile snapshot at $StatePath"
    foreach($property in @('PowerSnapshot','HypervisorSnapshot','WindowsSearchSnapshot')){
        if($state.PSObject.Properties.Name -notcontains $property){
            Add-Member -InputObject $state -NotePropertyName $property -NotePropertyValue $null -Force
        }
    }
    if($state.PSObject.Properties.Name -notcontains 'RegistrySnapshots'){
        Add-Member -InputObject $state -NotePropertyName RegistrySnapshots -NotePropertyValue @() -Force
    }
}else{
    $snapshots=@()
    foreach($entry in $effectiveRegistryChanges){
        $snapshots += Get-RegSnapshot $entry.Path $entry.Name
    }
    $tasks=@((Get-TaskSnapshot $TimerTask),(Get-TaskSnapshot $MemTask))
    $state=[pscustomobject]@{
        Version=4
        CreatedAt=(Get-Date).ToString('o')
        RestoredAt=$null
        RegistrySnapshots=$snapshots
        TaskSnapshots=$tasks
        PowerSnapshot=$null
        HypervisorSnapshot=$null
        WindowsSearchSnapshot=$null
        Notes=@(
            'CPU policy overrides are AC-only on the verified active VAIN plan; processor minimum state and CPMinCores/CPMaxCores are preserved.',
            'PERFBOOSTMODE index 2 is Aggressive for non-autonomous CPPC/PEP and behaves like Enabled for autonomous CPPC/PEP.',
            'Hyper-V/VBS and Windows Search can be disabled only with their explicit profile switches; their prior state is saved for rollback.',
            'No private kernel symbols, kernel function bytes, or static interrupt-affinity masks are written.',
            'HAGS is disabled through HwSchMode=1; a restart is required and the display driver may override the preference.',
            'Timer precision is calibrated from Sleep(1) measurements; the request is held only for a foreground VAIN game while on AC.'
        )
    }
}
$captured=@{}
foreach($entry in @($state.RegistrySnapshots)){
    $captured[($entry.Path+'\'+$entry.Name).ToLowerInvariant()]=$true
}
foreach($entry in $effectiveRegistryChanges){
    $key=($entry.Path+'\'+$entry.Name).ToLowerInvariant()
    if(-not $captured.ContainsKey($key)){
        $state.RegistrySnapshots += Get-RegSnapshot $entry.Path $entry.Name
        $captured[$key]=$true
    }
}
if($DisableHyperV -and -not $state.HypervisorSnapshot){
    $state.HypervisorSnapshot=Get-VainHypervisorSnapshot
}
if($DisableWindowsSearch -and -not $state.WindowsSearchSnapshot){
    $state.WindowsSearchSnapshot=Get-VainWindowsSearchSnapshot
}
if($ForceGamingCpuPolicy -and -not $state.PowerSnapshot){
    $state.PowerSnapshot=Get-VainGamingPowerSnapshot
}
Save-State $state

$failures=0
foreach($entry in $effectiveRegistryChanges){
    try{
        Set-Reg $entry.Path $entry.Name $entry.Kind $entry.Data
        $actual=Get-RegSnapshot $entry.Path $entry.Name
        if(-not $actual.Exists){throw 'Registry value is absent after the write.'}
        if($actual.Kind -ne $entry.Kind){throw "Registry kind read-back mismatch: got $($actual.Kind), expected $($entry.Kind)."}
        $matches=switch($entry.Kind){
            'DWord' {([BitConverter]::ToUInt32([BitConverter]::GetBytes([int]$actual.Data),0) -eq [Convert]::ToUInt32([long]$entry.Data))}
            'QWord' {([long]$actual.Data -eq [long]$entry.Data)}
            'Binary' {([string]$actual.Data -eq [string]$entry.Data)}
            'String' {([string]$actual.Data -ceq [string]$entry.Data)}
            'ExpandString' {([string]$actual.Data -ceq [string]$entry.Data)}
            default {([string]$actual.Data -ceq [string]$entry.Data)}
        }
        if(-not $matches){throw 'Registry value read-back did not match the requested data.'}
    }catch{$failures++;Write-Warning "Registry profile value failed/read-back mismatch $($entry.Path)\$($entry.Name): $($_.Exception.Message)"}
}
if($ForceGamingCpuPolicy){
    try{Invoke-VainGamingCpuPolicy $state.PowerSnapshot}
    catch{
        $script:Warnings++
        Write-Warning "VAIN AC gaming CPU policy could not be applied: $($_.Exception.Message)"
        try{Restore-VainGamingCpuPolicy $state.PowerSnapshot}catch{}
    }
}
if($DisableHyperV){
    try{Disable-VainHypervisor $state.HypervisorSnapshot}
    catch{$script:Warnings++;Write-Warning "Hyper-V/VBS disable step was incomplete: $($_.Exception.Message)"}
}
if($DisableWindowsSearch){
    try{Disable-VainWindowsSearch $state.WindowsSearchSnapshot}
    catch{$script:Warnings++;Write-Warning "Windows Search disable step was incomplete: $($_.Exception.Message)"}
}
# Ensure the application root exists; per-process rules live under Profiles\1\Rules.
$threadDirector=[Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Software\VainGovernor\ThreadDirector')
if($threadDirector){$threadDirector.Dispose()}
try{Register-VainTasks}catch{$script:Warnings++;Write-Warning "VAIN scheduled task creation failed: $($_.Exception.Message)"}

$state.AppliedAt=(Get-Date).ToString('o')
$state.Warnings=$failures+$script:Warnings
Save-State $state
Write-Host 'VAIN Governor and Vain Tools settings imported from the pinned VAIN Playbook profile.'
Write-Host 'Thread Director game/background rules are applied; Vain Tools screenshot key is VK_SNAPSHOT (PrtSc/SysRq, key code 44).'
Write-Host 'UI animation and Snap flyout settings are reversible and included in the registry snapshot.'
Write-Host 'Highest-privilege hidden timer task: logon trigger, per-machine Sleep(1) calibration, request only for a foreground VAIN game on AC.'
Write-Host 'Highest-privilege hidden MemDrain task: manual-only CombineMemory operation; no periodic working-set or standby-list purge.'
Write-Host 'AC VAIN gaming CPU policy applies only to the marked active plan; minimum processor state and CPMinCores/CPMaxCores are preserved.'
Write-Host 'Hyper-V/VBS and Windows Search can be disabled through the explicit switches with state-backed restoration; HAGS and window-snap preferences are reversible.'
Write-Host "Rollback state: $StatePath"
if($failures -gt 0){Write-Warning "$failures registry profile values failed; review the warnings."}
){
        return [pscustomobject]@{SchemeGuid=$null;ActiveSchemeGuid=(Get-VainActiveSchemeGuid);Settings=@();SkipReason='The VAIN power-plan marker is not a valid GUID.'}
    }
    $active=Get-VainActiveSchemeGuid
    if($active -ne $guid){
        return [pscustomobject]@{SchemeGuid=$null;ActiveSchemeGuid=$active;Settings=@();SkipReason='The active scheme is not the marked VAIN plan; no other power plan will be modified.'}
    }
    $sub='54533251-82be-4824-96c1-47b60b740d00'
    $definitions=@(
        [pscustomobject]@{Name='PERFAUTONOMOUS';Guid='8baa4a8a-14c6-4451-8e8b-14bdbd197537';Target=$false;Value=$null},
        [pscustomobject]@{Name='PERFBOOSTMODE';Guid='be337238-0d82-4146-a960-4f3749d470c7';Target=$true;Value=2},
        [pscustomobject]@{Name='PERFEPP';Guid='36687f9e-e3a5-4dbf-b1dc-15eb381c6863';Target=$true;Value=0},
        [pscustomobject]@{Name='PROCTHROTTLEMAX';Guid='bc5038f7-23e0-4960-96da-33abaf5935ec';Target=$true;Value=100}
    )
    $settings=@()
    foreach($definition in $definitions){
        $path='HKLM\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes\'+$guid+'\'+$sub+'\'+$definition.Guid
        $settings += [pscustomobject]@{
            Name=$definition.Name
            Guid=$definition.Guid
            Target=$definition.Target
            Value=$definition.Value
            Path=$path
            Ac=(Get-RegSnapshot $path 'ACSettingIndex')
            Dc=(Get-RegSnapshot $path 'DCSettingIndex')
        }
    }
    [pscustomobject]@{SchemeGuid=$guid;ActiveSchemeGuid=$active;Settings=$settings;SkipReason=$null}
}
function Invoke-VainGamingCpuPolicy($Snapshot) {
    if(-not $Snapshot -or -not $Snapshot.SchemeGuid){
        if($Snapshot -and $Snapshot.SkipReason){Write-Host ('Skipping VAIN CPU override: '+$Snapshot.SkipReason)}
        return
    }
    $auto=@($Snapshot.Settings | Where-Object {$_.Name -eq 'PERFAUTONOMOUS'} | Select-Object -First 1)
    $autonomousEnabled=($auto.Count -eq 1 -and $auto[0].Ac.Exists -and [int]$auto[0].Ac.Data -eq 1)
    $targets=@{PERFBOOSTMODE=2;PROCTHROTTLEMAX=100}
    if($autonomousEnabled){$targets['PERFEPP']=0}
    $powerCfg=Get-VainPowerCfgPath
    $sub='54533251-82be-4824-96c1-47b60b740d00'
    $changed=@()
    foreach($entry in @($Snapshot.Settings)){
        if(-not $targets.ContainsKey($entry.Name) -or -not $entry.Ac.Exists){continue}
        $value=[int]$targets[$entry.Name]
        & $powerCfg /setacvalueindex $Snapshot.SchemeGuid $sub $entry.Guid $value 2>&1 | Out-Null
        if($LASTEXITCODE -ne 0){throw "powercfg failed setting AC $($entry.Name) to $value (exit $LASTEXITCODE)."}
        $changed += [pscustomobject]@{Name=$entry.Name;Value=$value;Path=$entry.Path}
    }
    if($changed.Count -gt 0){
        & $powerCfg /setactive $Snapshot.SchemeGuid 2>&1 | Out-Null
        if($LASTEXITCODE -ne 0){throw "powercfg could not re-apply the active VAIN power plan (exit $LASTEXITCODE)."}
        foreach($entry in $changed){
            $actual=Get-RegSnapshot $entry.Path 'ACSettingIndex'
            if(-not $actual.Exists -or [int]$actual.Data -ne $entry.Value){
                throw "VAIN CPU power setting read-back mismatch for $($entry.Name)."
            }
        }
        Write-Host ('Applied AC gaming CPU policy to the active VAIN plan: '+(($changed | ForEach-Object {$_.Name+'='+$_.Value}) -join ', '))
    }else{
        Write-Host 'The active VAIN scheme exposes no supported AC processor controls for the requested gaming override.'
    }
}
function Restore-VainGamingCpuPolicy($Snapshot) {
    if(-not $Snapshot -or -not $Snapshot.SchemeGuid){return}
    foreach($entry in @($Snapshot.Settings)){
        try{
            Restore-RegSnapshot $entry.Ac
            Restore-RegSnapshot $entry.Dc
        }catch{Write-Warning "Processor power rollback failed for $($entry.Name): $($_.Exception.Message)"}
    }
    if((Get-VainActiveSchemeGuid) -eq $Snapshot.SchemeGuid){
        $powerCfg=Get-VainPowerCfgPath
        & $powerCfg /setactive $Snapshot.SchemeGuid 2>&1 | Out-Null
        if($LASTEXITCODE -ne 0){Write-Warning 'Could not re-apply the restored VAIN processor policy.'}
    }
}
function Get-VainBcdSnapshot {
    $bcdedit=Join-Path $env:SystemRoot 'System32\bcdedit.exe'
    $output=@(& $bcdedit /enum '{current}' 2>&1)
    if($LASTEXITCODE -ne 0){throw 'bcdedit could not read the current Windows boot entry.'}
    $text=$output -join [Environment]::NewLine
    $result=@()
    foreach($name in @('hypervisorlaunchtype','vsmlaunchtype')){
        $match=[regex]::Match($text,'(?im)^\s*'+[regex]::Escape($name)+'\s+(\S+)\s*
    $null=New-Item -Path $Root -ItemType Directory -Force
    $temp=$StatePath+'.tmp'
    [IO.File]::WriteAllText($temp,($State|ConvertTo-Json -Depth 20),(New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $temp -Destination $StatePath -Force
}
function Get-TaskSnapshot([string]$Name) {
    try{
        $null=Get-ScheduledTask -TaskName $Name -TaskPath $TaskPath -ErrorAction Stop
        [pscustomobject]@{Name=$Name;Exists=$true;Xml=(Export-ScheduledTask -TaskName $Name -TaskPath $TaskPath)}
    }catch{[pscustomobject]@{Name=$Name;Exists=$false;Xml=$null}}
}
function Ensure-TaskFolder {
    $service=New-Object -ComObject 'Schedule.Service'
    $service.Connect()
    $root=$service.GetFolder('\')
    try{$null=$service.GetFolder($TaskPath)}catch{$null=$root.CreateFolder('VAIN',$null)}
}
function Register-VainTasks {
    Ensure-TaskFolder
    $user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
    $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -Hidden -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $powershell=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $timerPath=Join-Path $Assets $TimerAsset
    $memPath=Join-Path $Assets $MemAsset
    foreach($file in @($timerPath,$memPath)){if(-not(Test-Path -LiteralPath $file -PathType Leaf)){throw "Task script missing: $file"}}
    $timerAction=New-ScheduledTaskAction -Execute $powershell -Argument ('-NoLogo -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$timerPath+'"')
    $timerTrigger=New-ScheduledTaskTrigger -AtLogOn -User $user
    Register-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -Action $timerAction -Trigger $timerTrigger -Settings $settings -Principal $principal -Force | Out-Null
    $memAction=New-ScheduledTaskAction -Execute $powershell -Argument ('-NoLogo -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$memPath+'"')
    # Deliberately no trigger: memory combine is a user-invoked, one-shot task.
    Register-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -Action $memAction -Settings $settings -Principal $principal -Force | Out-Null
    try{Start-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -ErrorAction Stop}
    catch{Write-Warning "Timer watcher will start at next logon: $($_.Exception.Message)"}
}
function Stop-VainTasks {
    $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $eventName='Local\VainGamingTimerStop-'+$sid
    try{$event=[System.Threading.EventWaitHandle]::OpenExisting($eventName);$event.Set();$event.Dispose()}catch{}
    try{Stop-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -ErrorAction SilentlyContinue}catch{}
    try{Stop-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -ErrorAction SilentlyContinue}catch{}
    Start-Sleep -Milliseconds 500
    try{Unregister-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -Confirm:$false -ErrorAction SilentlyContinue}catch{}
    try{Unregister-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -Confirm:$false -ErrorAction SilentlyContinue}catch{}
}
function Restore-VainTasks($Snapshots) {
    foreach($item in @($Snapshots)){
        if($item.Exists -and $item.Xml){
            try{Register-ScheduledTask -TaskName $item.Name -TaskPath $TaskPath -Xml $item.Xml -Force | Out-Null}
            catch{Write-Warning "Could not restore pre-existing scheduled task $($item.Name): $($_.Exception.Message)"}
        }
    }
}

$registryChanges=@($RegistryChangesJson | ConvertFrom-Json)
if($Restore){
    if(-not(Test-Path -LiteralPath $StatePath -PathType Leaf)){throw "No rollback state exists at $StatePath"}
    $state=Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json
    Stop-VainTasks
    foreach($entry in @($state.RegistrySnapshots)){
        try{Restore-RegSnapshot $entry}catch{Write-Warning "Registry rollback failed for $($entry.Path)\$($entry.Name): $($_.Exception.Message)"}
    }
    Restore-VainTasks @($state.TaskSnapshots)
    $state.RestoredAt=(Get-Date).ToString('o')
    Save-State $state
    Write-Host "VAIN gaming rules, registry values and scheduled tasks restored from $StatePath"
    Write-Host 'Processor power policy, core parking, BCD timer settings, Hyper-V/VBS, kernel drivers, NIC affinity and security settings were not changed by this helper.'
    exit 0
}

$null=New-Item -Path $Root -ItemType Directory -Force
$null=New-Item -Path $Assets -ItemType Directory -Force
foreach($name in @($TimerAsset,$MemAsset)){
    $source=Join-Path $PSScriptRoot $name
    $destination=Join-Path $Assets $name
    if((Test-Path -LiteralPath $source -PathType Leaf) -and [IO.Path]::GetFullPath($source) -ne [IO.Path]::GetFullPath($destination)){
        Copy-Item -LiteralPath $source -Destination $destination -Force
    }
}
$self=$MyInvocation.MyCommand.Path
$persistent=Join-Path $Assets 'Apply-VainGamingProfile.ps1'
if($self -and (Test-Path -LiteralPath $self -PathType Leaf) -and [IO.Path]::GetFullPath($self) -ne [IO.Path]::GetFullPath($persistent)){
    Copy-Item -LiteralPath $self -Destination $persistent -Force
}

$reuse=$false
if(Test-Path -LiteralPath $StatePath -PathType Leaf){
    $prior=Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json
    if(-not $prior.RestoredAt){$reuse=$true}
}
if($reuse){
    $state=$prior
    Write-Host "Reusing original VAIN gaming-profile snapshot at $StatePath"
}else{
    $build=0
    try{$build=[int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuildNumber}catch{}
    $changes=@($registryChanges)
    if($build -ge 20348){
        $changes += [pscustomobject]@{Path='HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\kernel';Name='GlobalTimerResolutionRequests';Kind='DWord';Data=1}
    }
    $work=@()
    foreach($entry in $changes){$work += [pscustomobject]@{Path=$entry.Path;Name=$entry.Name}}
    $seen=@{}
    $snapshots=@()
    foreach($entry in $work){
        $key=($entry.Path+'\'+$entry.Name).ToLowerInvariant()
        if(-not $seen.ContainsKey($key)){$seen[$key]=$true;$snapshots += Get-RegSnapshot $entry.Path $entry.Name}
    }
    $tasks=@((Get-TaskSnapshot $TimerTask),(Get-TaskSnapshot $MemTask))
    $state=[pscustomobject]@{
        Version=3
        CreatedAt=(Get-Date).ToString('o')
        RestoredAt=$null
        RegistrySnapshots=$snapshots
        TaskSnapshots=$tasks
        Notes=@(
            'No processor power, boost, EPP, or core-parking values are changed.',
            'No BCD timer settings, HPET/TSC policy, Hyper-V/VBS, Credential Guard, or security mitigations are changed.',
            'No private kernel symbols, kernel function bytes, or static interrupt-affinity masks are written.',
            'GlobalTimerResolutionRequests is enabled on supported modern Windows builds and its prior value is captured.',
            'Timer precision is calibrated from Sleep(1) measurements; the request is held only for a foreground VAIN game while on AC.'
        )
    }
    Save-State $state
}

$failures=0
foreach($entry in $registryChanges){
    try{
        Set-Reg $entry.Path $entry.Name $entry.Kind $entry.Data
        $actual=Get-RegSnapshot $entry.Path $entry.Name
        if(-not $actual.Exists){throw 'Registry value is absent after the write.'}
        if($actual.Kind -ne $entry.Kind){throw "Registry kind read-back mismatch: got $($actual.Kind), expected $($entry.Kind)."}
        $matches=switch($entry.Kind){
            'DWord' {([BitConverter]::ToUInt32([BitConverter]::GetBytes([int]$actual.Data),0) -eq [Convert]::ToUInt32([long]$entry.Data))}
            'QWord' {([long]$actual.Data -eq [long]$entry.Data)}
            'Binary' {([string]$actual.Data -eq [string]$entry.Data)}
            'String' {([string]$actual.Data -ceq [string]$entry.Data)}
            'ExpandString' {([string]$actual.Data -ceq [string]$entry.Data)}
            default {([string]$actual.Data -ceq [string]$entry.Data)}
        }
        if(-not $matches){throw 'Registry value read-back did not match the requested data.'}
    }catch{$failures++;Write-Warning "Registry profile value failed/read-back mismatch $($entry.Path)\$($entry.Name): $($_.Exception.Message)"}
}
$build=0
try{$build=[int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuildNumber}catch{}
if($build -ge 20348){
    try{Set-Reg 'HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\kernel' 'GlobalTimerResolutionRequests' 'DWord' 1}
    catch{$failures++;Write-Warning "GlobalTimerResolutionRequests could not be set: $($_.Exception.Message)"}
}
# Ensure the application root exists; per-process rules live under Profiles\1\Rules.
$threadDirector=[Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Software\VainGovernor\ThreadDirector')
if($threadDirector){$threadDirector.Dispose()}
try{Register-VainTasks}catch{$script:Warnings++;Write-Warning "VAIN scheduled task creation failed: $($_.Exception.Message)"}

$state.AppliedAt=(Get-Date).ToString('o')
$state.Warnings=$failures+$script:Warnings
Save-State $state
Write-Host 'VAIN Governor and Vain Tools settings imported from the pinned VAIN Playbook profile.'
Write-Host 'Thread Director game/background rules are applied; Vain Tools screenshot key is VK_SNAPSHOT (PrtSc/SysRq, key code 44).'
Write-Host 'UI animation and Snap flyout settings are reversible and included in the registry snapshot.'
Write-Host 'Highest-privilege hidden timer task: logon trigger, per-machine Sleep(1) calibration, request only for a foreground VAIN game on AC.'
Write-Host 'Highest-privilege hidden MemDrain task: manual-only CombineMemory operation; no periodic working-set or standby-list purge.'
Write-Host 'Processor power policy, boost mode, EPP, core parking, BCD clock policy, Hyper-V/VBS, Credential Guard, Windows Search, NIC settings and IRQ affinity are preserved.'
Write-Host "Rollback state: $StatePath"
if($failures -gt 0){Write-Warning "$failures registry profile values failed; review the warnings."}
)
        $result += [pscustomobject]@{Name=$name;Exists=$match.Success;Value=$(if($match.Success){$match.Groups[1].Value}else{$null})}
    }
    return $result
}
function Set-VainBcdValue([string]$Name,[string]$Value) {
    $bcdedit=Join-Path $env:SystemRoot 'System32\bcdedit.exe'
    & $bcdedit /set '{current}' $Name $Value 2>&1 | Out-Null
    if($LASTEXITCODE -ne 0){throw "bcdedit failed setting $Name to $Value (exit $LASTEXITCODE)."}
}
function Restore-VainBcdValue($Snapshot) {
    if(-not $Snapshot){return}
    $bcdedit=Join-Path $env:SystemRoot 'System32\bcdedit.exe'
    if($Snapshot.Exists){
        & $bcdedit /set '{current}' $Snapshot.Name ([string]$Snapshot.Value) 2>&1 | Out-Null
    }else{
        & $bcdedit /deletevalue '{current}' $Snapshot.Name 2>&1 | Out-Null
    }
    if($LASTEXITCODE -ne 0){Write-Warning "Could not restore BCD value $($Snapshot.Name); review bcdedit output."}
}
function Get-VainHypervisorSnapshot {
    Import-Module Dism -ErrorAction SilentlyContinue
    $names=@('Microsoft-Hyper-V-All','VirtualMachinePlatform','HypervisorPlatform','Containers-DisposableClientVM')
    $features=@()
    foreach($name in $names){
        try{
            $feature=Get-WindowsOptionalFeature -Online -FeatureName $name -ErrorAction Stop
            $features += [pscustomobject]@{Name=$name;Exists=$true;State=[string]$feature.State}
        }catch{
            $features += [pscustomobject]@{Name=$name;Exists=$false;State=$null}
        }
    }
    [pscustomobject]@{
        Features=$features
        Bcd=@(Get-VainBcdSnapshot)
    }
}
function Disable-VainHypervisor($Snapshot) {
    Import-Module Dism -ErrorAction SilentlyContinue
    foreach($feature in @($Snapshot.Features)){
        if(-not $feature.Exists -or [string]$feature.State -like 'Disabled*'){continue}
        try{
            Disable-WindowsOptionalFeature -Online -FeatureName $feature.Name -NoRestart -ErrorAction Stop | Out-Null
        }catch{
            $script:Warnings++
            Write-Warning "Could not disable optional feature $($feature.Name): $($_.Exception.Message)"
        }
    }
    Set-VainBcdValue 'hypervisorlaunchtype' 'off'
    try{Set-VainBcdValue 'vsmlaunchtype' 'off'}catch{Write-Warning "Could not set vsmlaunchtype off: $($_.Exception.Message)"}
    $verify=@(Get-VainBcdSnapshot)
    foreach($name in @('hypervisorlaunchtype','vsmlaunchtype')){
        $item=@($verify | Where-Object {$_.Name -eq $name} | Select-Object -First 1)
        if($name -eq 'vsmlaunchtype' -and ($item.Count -ne 1 -or -not $item[0].Exists)){continue}
        if($item.Count -ne 1 -or -not $item[0].Exists -or [string]$item[0].Value -ne 'Off'){
            throw "BCD verification failed: $name is not Off."
        }
    }
    Write-Warning 'Hyper-V, the Windows hypervisor and VBS launch have been disabled. This also disables Memory Integrity and Credential Guard enforcement; a restart is required.'
}
function Restore-VainHypervisor($Snapshot) {
    if(-not $Snapshot){return}
    Import-Module Dism -ErrorAction SilentlyContinue
    foreach($feature in @($Snapshot.Features)){
        if(-not $feature.Exists){continue}
        try{
            if([string]$feature.State -eq 'Enabled' -or [string]$feature.State -eq 'EnablePending'){
                Enable-WindowsOptionalFeature -Online -FeatureName $feature.Name -All -NoRestart -ErrorAction Stop | Out-Null
            }elseif([string]$feature.State -like 'Disabled*'){
                Disable-WindowsOptionalFeature -Online -FeatureName $feature.Name -NoRestart -ErrorAction Stop | Out-Null
            }
        }catch{Write-Warning "Could not restore optional feature $($feature.Name): $($_.Exception.Message)"}
    }
    foreach($item in @($Snapshot.Bcd)){Restore-VainBcdValue $item}
}
function Get-VainWindowsSearchSnapshot {
    $service=$null
    try{$service=Get-CimInstance -ClassName Win32_Service -Filter "Name='WSearch'" -ErrorAction Stop}catch{}
    if(-not $service){return [pscustomobject]@{Name='WSearch';Exists=$false;WasRunning=$false;Start=$null;DelayedAutoStart=$null}}
    $path='HKLM\SYSTEM\CurrentControlSet\Services\WSearch'
    [pscustomobject]@{
        Name='WSearch'
        Exists=$true
        WasRunning=([string]$service.State -eq 'Running')
        Start=(Get-RegSnapshot $path 'Start')
        DelayedAutoStart=(Get-RegSnapshot $path 'DelayedAutoStart')
    }
}
function Disable-VainWindowsSearch($Snapshot) {
    if(-not $Snapshot -or -not $Snapshot.Exists){
        Write-Host 'Windows Search service is not installed; no service change was needed.'
        return
    }
    Stop-Service -Name $Snapshot.Name -Force -ErrorAction SilentlyContinue
    $path='HKLM\SYSTEM\CurrentControlSet\Services\WSearch'
    Set-Reg $path 'Start' 'DWord' 4
    Set-Reg $path 'DelayedAutoStart' 'DWord' 0
    $actual=Get-RegSnapshot $path 'Start'
    if(-not $actual.Exists -or [int]$actual.Data -ne 4){throw 'Windows Search startup type did not verify as Disabled.'}
    $service=Get-CimInstance -ClassName Win32_Service -Filter "Name='WSearch'" -ErrorAction SilentlyContinue
    if($service -and [string]$service.State -eq 'Running'){throw 'Windows Search remains running after the stop request.'}
    Write-Warning 'Windows Search indexing is disabled. Start Menu, Settings, Outlook and other indexed searches may lose indexed results.'
}
function Restore-VainWindowsSearch($Snapshot) {
    if(-not $Snapshot -or -not $Snapshot.Exists){return}
    $path='HKLM\SYSTEM\CurrentControlSet\Services\WSearch'
    Restore-RegSnapshot $Snapshot.Start
    Restore-RegSnapshot $Snapshot.DelayedAutoStart
    if($Snapshot.WasRunning){
        Start-Service -Name $Snapshot.Name -ErrorAction Stop
    }else{
        Stop-Service -Name $Snapshot.Name -Force -ErrorAction SilentlyContinue
    }
}

function Save-State($State) {
    $null=New-Item -Path $Root -ItemType Directory -Force
    $temp=$StatePath+'.tmp'
    [IO.File]::WriteAllText($temp,($State|ConvertTo-Json -Depth 20),(New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $temp -Destination $StatePath -Force
}
function Get-TaskSnapshot([string]$Name) {
    try{
        $null=Get-ScheduledTask -TaskName $Name -TaskPath $TaskPath -ErrorAction Stop
        [pscustomobject]@{Name=$Name;Exists=$true;Xml=(Export-ScheduledTask -TaskName $Name -TaskPath $TaskPath)}
    }catch{[pscustomobject]@{Name=$Name;Exists=$false;Xml=$null}}
}
function Ensure-TaskFolder {
    $service=New-Object -ComObject 'Schedule.Service'
    $service.Connect()
    $root=$service.GetFolder('\')
    try{$null=$service.GetFolder($TaskPath)}catch{$null=$root.CreateFolder('VAIN',$null)}
}
function Register-VainTasks {
    Ensure-TaskFolder
    $user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
    $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -Hidden -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $powershell=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $timerPath=Join-Path $Assets $TimerAsset
    $memPath=Join-Path $Assets $MemAsset
    foreach($file in @($timerPath,$memPath)){if(-not(Test-Path -LiteralPath $file -PathType Leaf)){throw "Task script missing: $file"}}
    $timerAction=New-ScheduledTaskAction -Execute $powershell -Argument ('-NoLogo -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$timerPath+'"')
    $timerTrigger=New-ScheduledTaskTrigger -AtLogOn -User $user
    Register-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -Action $timerAction -Trigger $timerTrigger -Settings $settings -Principal $principal -Force | Out-Null
    $memAction=New-ScheduledTaskAction -Execute $powershell -Argument ('-NoLogo -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$memPath+'"')
    # Deliberately no trigger: memory combine is a user-invoked, one-shot task.
    Register-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -Action $memAction -Settings $settings -Principal $principal -Force | Out-Null
    try{Start-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -ErrorAction Stop}
    catch{Write-Warning "Timer watcher will start at next logon: $($_.Exception.Message)"}
}
function Stop-VainTasks {
    $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $eventName='Local\VainGamingTimerStop-'+$sid
    try{$event=[System.Threading.EventWaitHandle]::OpenExisting($eventName);$event.Set();$event.Dispose()}catch{}
    try{Stop-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -ErrorAction SilentlyContinue}catch{}
    try{Stop-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -ErrorAction SilentlyContinue}catch{}
    Start-Sleep -Milliseconds 500
    try{Unregister-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -Confirm:$false -ErrorAction SilentlyContinue}catch{}
    try{Unregister-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -Confirm:$false -ErrorAction SilentlyContinue}catch{}
}
function Restore-VainTasks($Snapshots) {
    foreach($item in @($Snapshots)){
        if($item.Exists -and $item.Xml){
            try{Register-ScheduledTask -TaskName $item.Name -TaskPath $TaskPath -Xml $item.Xml -Force | Out-Null}
            catch{Write-Warning "Could not restore pre-existing scheduled task $($item.Name): $($_.Exception.Message)"}
        }
    }
}

$registryChanges=@($RegistryChangesJson | ConvertFrom-Json)
if($Restore){
    if(-not(Test-Path -LiteralPath $StatePath -PathType Leaf)){throw "No rollback state exists at $StatePath"}
    $state=Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json
    Stop-VainTasks
    foreach($entry in @($state.RegistrySnapshots)){
        try{Restore-RegSnapshot $entry}catch{Write-Warning "Registry rollback failed for $($entry.Path)\$($entry.Name): $($_.Exception.Message)"}
    }
    Restore-VainTasks @($state.TaskSnapshots)
    $state.RestoredAt=(Get-Date).ToString('o')
    Save-State $state
    Write-Host "VAIN gaming rules, registry values and scheduled tasks restored from $StatePath"
    Write-Host 'Processor power policy, core parking, BCD timer settings, Hyper-V/VBS, kernel drivers, NIC affinity and security settings were not changed by this helper.'
    exit 0
}

$null=New-Item -Path $Root -ItemType Directory -Force
$null=New-Item -Path $Assets -ItemType Directory -Force
foreach($name in @($TimerAsset,$MemAsset)){
    $source=Join-Path $PSScriptRoot $name
    $destination=Join-Path $Assets $name
    if((Test-Path -LiteralPath $source -PathType Leaf) -and [IO.Path]::GetFullPath($source) -ne [IO.Path]::GetFullPath($destination)){
        Copy-Item -LiteralPath $source -Destination $destination -Force
    }
}
$self=$MyInvocation.MyCommand.Path
$persistent=Join-Path $Assets 'Apply-VainGamingProfile.ps1'
if($self -and (Test-Path -LiteralPath $self -PathType Leaf) -and [IO.Path]::GetFullPath($self) -ne [IO.Path]::GetFullPath($persistent)){
    Copy-Item -LiteralPath $self -Destination $persistent -Force
}

$reuse=$false
if(Test-Path -LiteralPath $StatePath -PathType Leaf){
    $prior=Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json
    if(-not $prior.RestoredAt){$reuse=$true}
}
if($reuse){
    $state=$prior
    Write-Host "Reusing original VAIN gaming-profile snapshot at $StatePath"
}else{
    $build=0
    try{$build=[int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuildNumber}catch{}
    $changes=@($registryChanges)
    if($build -ge 20348){
        $changes += [pscustomobject]@{Path='HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\kernel';Name='GlobalTimerResolutionRequests';Kind='DWord';Data=1}
    }
    $work=@()
    foreach($entry in $changes){$work += [pscustomobject]@{Path=$entry.Path;Name=$entry.Name}}
    $seen=@{}
    $snapshots=@()
    foreach($entry in $work){
        $key=($entry.Path+'\'+$entry.Name).ToLowerInvariant()
        if(-not $seen.ContainsKey($key)){$seen[$key]=$true;$snapshots += Get-RegSnapshot $entry.Path $entry.Name}
    }
    $tasks=@((Get-TaskSnapshot $TimerTask),(Get-TaskSnapshot $MemTask))
    $state=[pscustomobject]@{
        Version=3
        CreatedAt=(Get-Date).ToString('o')
        RestoredAt=$null
        RegistrySnapshots=$snapshots
        TaskSnapshots=$tasks
        Notes=@(
            'No processor power, boost, EPP, or core-parking values are changed.',
            'No BCD timer settings, HPET/TSC policy, Hyper-V/VBS, Credential Guard, or security mitigations are changed.',
            'No private kernel symbols, kernel function bytes, or static interrupt-affinity masks are written.',
            'GlobalTimerResolutionRequests is enabled on supported modern Windows builds and its prior value is captured.',
            'Timer precision is calibrated from Sleep(1) measurements; the request is held only for a foreground VAIN game while on AC.'
        )
    }
    Save-State $state
}

$failures=0
foreach($entry in $registryChanges){
    try{
        Set-Reg $entry.Path $entry.Name $entry.Kind $entry.Data
        $actual=Get-RegSnapshot $entry.Path $entry.Name
        if(-not $actual.Exists){throw 'Registry value is absent after the write.'}
        if($actual.Kind -ne $entry.Kind){throw "Registry kind read-back mismatch: got $($actual.Kind), expected $($entry.Kind)."}
        $matches=switch($entry.Kind){
            'DWord' {([BitConverter]::ToUInt32([BitConverter]::GetBytes([int]$actual.Data),0) -eq [Convert]::ToUInt32([long]$entry.Data))}
            'QWord' {([long]$actual.Data -eq [long]$entry.Data)}
            'Binary' {([string]$actual.Data -eq [string]$entry.Data)}
            'String' {([string]$actual.Data -ceq [string]$entry.Data)}
            'ExpandString' {([string]$actual.Data -ceq [string]$entry.Data)}
            default {([string]$actual.Data -ceq [string]$entry.Data)}
        }
        if(-not $matches){throw 'Registry value read-back did not match the requested data.'}
    }catch{$failures++;Write-Warning "Registry profile value failed/read-back mismatch $($entry.Path)\$($entry.Name): $($_.Exception.Message)"}
}
$build=0
try{$build=[int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuildNumber}catch{}
if($build -ge 20348){
    try{Set-Reg 'HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\kernel' 'GlobalTimerResolutionRequests' 'DWord' 1}
    catch{$failures++;Write-Warning "GlobalTimerResolutionRequests could not be set: $($_.Exception.Message)"}
}
# Ensure the application root exists; per-process rules live under Profiles\1\Rules.
$threadDirector=[Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Software\VainGovernor\ThreadDirector')
if($threadDirector){$threadDirector.Dispose()}
try{Register-VainTasks}catch{$script:Warnings++;Write-Warning "VAIN scheduled task creation failed: $($_.Exception.Message)"}

$state.AppliedAt=(Get-Date).ToString('o')
$state.Warnings=$failures+$script:Warnings
Save-State $state
Write-Host 'VAIN Governor and Vain Tools settings imported from the pinned VAIN Playbook profile.'
Write-Host 'Thread Director game/background rules are applied; Vain Tools screenshot key is VK_SNAPSHOT (PrtSc/SysRq, key code 44).'
Write-Host 'UI animation and Snap flyout settings are reversible and included in the registry snapshot.'
Write-Host 'Highest-privilege hidden timer task: logon trigger, per-machine Sleep(1) calibration, request only for a foreground VAIN game on AC.'
Write-Host 'Highest-privilege hidden MemDrain task: manual-only CombineMemory operation; no periodic working-set or standby-list purge.'
Write-Host 'Processor power policy, boost mode, EPP, core parking, BCD clock policy, Hyper-V/VBS, Credential Guard, Windows Search, NIC settings and IRQ affinity are preserved.'
Write-Host "Rollback state: $StatePath"
if($failures -gt 0){Write-Warning "$failures registry profile values failed; review the warnings."}
