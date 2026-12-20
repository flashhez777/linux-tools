[CmdletBinding()]
param([switch]$Restore)
$ErrorActionPreference='Stop'
$Root=Join-Path $env:ProgramData 'Vain\GamingProfile'
$Assets=Join-Path $env:ProgramData 'Vain\Assets'
$StatePath=Join-Path $Root 'state.json'
$TaskPath='\VAIN\'
$TimerTask='VAIN Dynamic Timer Resolution'
$MemTask='VAIN MemDrain Manual (Combine Memory)'
$TimerAsset='Invoke-VainDynamicTimerResolution.ps1'
$MemAsset='Invoke-VainMemDrain.ps1'
# Theme selectors from the pinned Playbook 12-finalize.yml are intentional: VainTools Theme\\Palette=0 and VainGovernor Settings\\Theme=0. Keep the upstream numeric selectors; do not guess an undocumented enum value.
$RegistryChangesJson=@'
[{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\ApplicationFrameHost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\audiodg.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\ctfmon.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Discord.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dllhost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe\\Threads\\0","Name":"MatchDescription","Kind":"String","Data":"DWM Kernel Sensor Thread"},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe\\Threads\\0","Name":"Priority","Kind":"DWord","Data":15},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe\\Threads\\1","Name":"MatchDescription","Kind":"String","Data":"DWM Master Input Thread"},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dwm.exe\\Threads\\1","Name":"Priority","Kind":"DWord","Data":15},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EABackgroundService.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EACefSubProcess.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EADesktop.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EALocalHostSvc.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\explorer.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\fontdrvhost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\GameInputRedistService.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\GameInputSvc.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\gamingservices.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\gamingservicesnet.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\lsass.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\msedgewebview2.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\MSIAfterburner.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\NVDisplay.Container.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\NVIDIA Overlay.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\PerfWatson2.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\rundll32.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RuntimeBroker.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\SearchHost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\sihost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\ShellExperienceHost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\ShellHost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\StartMenu.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steam.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steamservice.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steamwebhelper.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\svchost.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\taskhostw.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Vain Tools.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Vain Governor.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\winlogon.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\winws.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\WMIADAP.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\WmiPrvSE.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\aces.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\AimLab_tb.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\BF2042.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\bf6.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\cod.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\cs2.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\deadlock.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\DeltaForceClient-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Discovery.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\dota2.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EscapeFromTarkov.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\FC26.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\FortniteClient-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\FPSAimTrainer-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\HaloInfinite.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\HuntGame.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\League of Legends.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Marvel-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\osu!.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Overwatch.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\PioneerGame.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Polaris-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\r5apex.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\r5apex_dx12.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RainbowSix.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RobloxPlayerBeta.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RocketLeague.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RustClient.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\SC2_x64.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\StreetFighter6.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\tf_win64.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\TslGame.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\VALORANT-Win64-Shipping.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\WorldOfTanks.exe","Name":"ThreadDirector","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Battle.net.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Battle.net.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EpicGamesLauncher.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EpicGamesLauncher.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EpicWebHelper.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EpicWebHelper.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClient.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClient.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClientUx.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClientUx.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClientUxRender.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\LeagueClientUxRender.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Riot Client.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\Riot Client.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RiotClientServices.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\RiotClientServices.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\UbisoftConnect.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\UbisoftConnect.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\upc.exe","Name":"BoostEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\upc.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EABackgroundService.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EACefSubProcess.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EADesktop.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\EALocalHostSvc.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steam.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steamservice.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainGovernor\\Profiles\\1\\Rules\\steamwebhelper.exe","Name":"ThreadDirector","Kind":"DWord","Data":3},{"Path":"HKCU\\Software\\VainTools\\Misc","Name":"DwmMmcss","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Misc","Name":"LowLatencyAudio","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Taskbar","Name":"Enabled","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Taskbar","Name":"HideSeparator","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Taskbar","Name":"Color","Kind":"DWord","Data":2147483648},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"Enabled","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"SaveToFile","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"SketchMode","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"HotkeyVk","Kind":"DWord","Data":83},{"Path":"HKCU\\Software\\VainTools\\Screenshots","Name":"HotkeyMods","Kind":"DWord","Data":12},{"Path":"HKCU\\Software\\VainTools\\Start","Name":"Enabled","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Start","Name":"PowerOpen","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainTools\\Theme","Name":"Palette","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainTools\\Windows","Name":"Enabled","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainGovernor","Name":"SelectedProfile","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\VainToolbox","Name":"Theme","Kind":"DWord","Data":2},{"Path":"HKCU\\Software\\VainGovernor\\Settings","Name":"Theme","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\VainGovernor\\Settings","Name":"GuiRefreshMs","Kind":"DWord","Data":400},{"Path":"HKCU\\Software\\VainGovernor\\Settings","Name":"TrayRefreshMs","Kind":"DWord","Data":3000},{"Path":"HKCU\\Control Panel\\Keyboard","Name":"PrintScreenKeyForSnippingEnabled","Kind":"DWord","Data":0},{"Path":"HKCU\\SOFTWARE\\Policies\\Microsoft\\Windows\\DWM","Name":"DisallowAnimations","Kind":"DWord","Data":1},{"Path":"HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\DWM","Name":"DisallowAnimations","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer","Name":"TurnOffSPIAnimations","Kind":"DWord","Data":1},{"Path":"HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\System","Name":"EnableFirstLogonAnimation","Kind":"DWord","Data":0},{"Path":"HKCU\\Control Panel\\Desktop\\WindowMetrics","Name":"MinAnimate","Kind":"String","Data":"0"},{"Path":"HKCU\\Control Panel\\Desktop","Name":"UserPreferencesMask","Kind":"Binary","Data":"kBIHgBAAAAA="},{"Path":"HKCU\\Software\\Microsoft\\Windows\\DWM","Name":"EnableAeroPeek","Kind":"DWord","Data":0},{"Path":"HKCU\\Control Panel\\Desktop","Name":"WindowArrangementActive","Kind":"String","Data":"1"},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"SnapAssist","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"EnableSnapAssistFlyout","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"EnableSnapBar","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"EnableTaskGroups","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"DITest","Kind":"DWord","Data":0},{"Path":"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced","Name":"DisallowShaking","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\Policies\\Microsoft\\Windows\\Explorer","Name":"NoWindowMinimizingShortcuts","Kind":"DWord","Data":1},{"Path":"HKCU\\Software\\Microsoft\\GameBar","Name":"AutoGameModeEnabled","Kind":"DWord","Data":1},{"Path":"HKLM\\Software\\Policies\\Microsoft\\Windows\\GameDVR","Name":"AllowAutoGameMode","Kind":"DWord","Data":1}]
'@
$script:Warnings=0
$script:RegistryProviderFallbacks=0
$script:CriticalRegistryFailures=0
$script:TaskRegistrationFailed=$false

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
function Get-RegProviderPath([string]$Path) {
    $p=Split-Reg $Path
    if($p.Hive -eq [Microsoft.Win32.RegistryHive]::CurrentUser){
        $root='Registry::HKEY_CURRENT_USER'
    }else{
        $root='Registry::HKEY_LOCAL_MACHINE'
    }
    return ($root + '\' + $p.SubKey)
}
function Ensure-RegKey([string]$Path) {
    $providerPath=Get-RegProviderPath $Path
    if(-not(Test-Path -LiteralPath $providerPath)){
        $null=New-Item -Path $providerPath -Force -ErrorAction Stop
    }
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
    # Ensure nested rule keys exist, then use a writable hive-relative handle.
    # Some Windows/RegistryKey combinations reject SetValue with
    # ERROR_INVALID_PARAMETER (0x57) for per-process Vain Governor rule paths.
    # Fall back to the Registry provider using the same type and payload.
    Ensure-RegKey $Path
    $base=[Microsoft.Win32.RegistryKey]::OpenBaseKey($p.Hive,[Microsoft.Win32.RegistryView]::Default)
    try{
        $key=$base.OpenSubKey($p.SubKey,$true)
        if(-not $key){throw "Registry key could not be opened writable after creation: $Path"}
        try{
            switch($Kind){
                'DWord'{$raw=[Convert]::ToUInt32([long]$Data);$value=[BitConverter]::ToInt32([BitConverter]::GetBytes($raw),0);$type=[Microsoft.Win32.RegistryValueKind]::DWord;$providerType='DWord'}
                'QWord'{$value=[long]$Data;$type=[Microsoft.Win32.RegistryValueKind]::QWord;$providerType='QWord'}
                'String'{$value=[string]$Data;$type=[Microsoft.Win32.RegistryValueKind]::String;$providerType='String'}
                'ExpandString'{$value=[string]$Data;$type=[Microsoft.Win32.RegistryValueKind]::ExpandString;$providerType='ExpandString'}
                'Binary'{$value=[Convert]::FromBase64String([string]$Data);$type=[Microsoft.Win32.RegistryValueKind]::Binary;$providerType='Binary'}
                'MultiString'{$value=[string[]]@($Data);$type=[Microsoft.Win32.RegistryValueKind]::MultiString;$providerType='MultiString'}
                default{throw "Unsupported registry kind $Kind"}
            }
            try{
                $key.SetValue($Name,$value,$type)
            }catch{
                $directError=$_.Exception.Message
                try{
                    $providerPath=Get-RegProviderPath $Path
                    $null=New-ItemProperty -LiteralPath $providerPath -Name $Name -Value $value -PropertyType $providerType -Force -ErrorAction Stop
                    $script:RegistryProviderFallbacks++
                    Write-Warning "RegistryKey.SetValue failed for $Path\$Name; Registry provider fallback succeeded. Direct error: $directError"
                }catch{
                    throw ("RegistryKey.SetValue failed ({0}); Registry provider fallback also failed ({1})." -f $directError,$_.Exception.Message)
                }
            }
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
function Save-State($State) {
    $null=New-Item -Path $Root -ItemType Directory -Force
    $temp=$StatePath+'.tmp'
    [IO.File]::WriteAllText($temp,($State|ConvertTo-Json -Depth 20),(New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $temp -Destination $StatePath -Force
}
function Set-StateProperty($State,[string]$Name,$Value) {
    $property=$State.PSObject.Properties[$Name]
    if($null -eq $property){
        $State | Add-Member -MemberType NoteProperty -Name $Name -Value $Value
    }else{
        $State.$Name=$Value
    }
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
    $folderPath=$TaskPath.TrimEnd('\')
    try{
        $null=$service.GetFolder($folderPath)
        return
    }catch{
        $root=$service.GetFolder('\')
        try{
            $null=$root.CreateFolder('VAIN',$null)
        }catch{
            # The folder may have been created between GetFolder and
            # CreateFolder, or a previous run may already own it. Re-check
            # the exact path before treating ERROR_ALREADY_EXISTS as fatal.
            try{$null=$service.GetFolder($folderPath)}catch{
                throw ("Could not create or open Task Scheduler folder {0}: {1}" -f $folderPath,$_.Exception.Message)
            }
        }
    }
    $null=$service.GetFolder($folderPath)
}
function Register-VainTasks {
    Ensure-TaskFolder
    # Stop and replace only the two VAIN-owned tasks. The original task XML
    # snapshots were captured before this function runs and remain available
    # to -Restore.
    Stop-VainTasks
    $user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
    $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -Hidden -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $powershell=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $timerPath=Join-Path $Assets $TimerAsset
    $memPath=Join-Path $Assets $MemAsset
    foreach($file in @($timerPath,$memPath)){if(-not(Test-Path -LiteralPath $file -PathType Leaf)){throw "Task script missing: $file"}}
    $timerAction=New-ScheduledTaskAction -Execute $powershell -Argument ('-NoLogo -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$timerPath+'"')
    $timerTrigger=New-ScheduledTaskTrigger -AtLogOn -User $user
    Register-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -Action $timerAction -Trigger $timerTrigger -Settings $settings -Principal $principal -Force -ErrorAction Stop | Out-Null
    $timerRegistered=Get-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -ErrorAction Stop
    if($timerRegistered.Principal.RunLevel -ne 'Highest'){throw "Timer task $TaskPath$TimerTask was registered without RunLevel Highest."}
    if($timerRegistered.Actions.Count -lt 1 -or $timerRegistered.Actions[0].Arguments -notmatch [regex]::Escape($timerPath)){throw "Timer task $TaskPath$TimerTask did not retain the expected script action."}

    $memAction=New-ScheduledTaskAction -Execute $powershell -Argument ('-NoLogo -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$memPath+'"')
    # Deliberately no trigger: memory combine is a user-invoked, one-shot task.
    Register-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -Action $memAction -Settings $settings -Principal $principal -Force -ErrorAction Stop | Out-Null
    $memRegistered=Get-ScheduledTask -TaskName $MemTask -TaskPath $TaskPath -ErrorAction Stop
    if($memRegistered.Principal.RunLevel -ne 'Highest'){throw "MemDrain task $TaskPath$MemTask was registered without RunLevel Highest."}
    if($memRegistered.Actions.Count -lt 1 -or $memRegistered.Actions[0].Arguments -notmatch [regex]::Escape($memPath)){throw "MemDrain task $TaskPath$MemTask did not retain the expected script action."}

    Start-ScheduledTask -TaskName $TimerTask -TaskPath $TaskPath -ErrorAction Stop
    Write-Host "Verified hidden VAIN timer task for ${user}: highest privileges, logon trigger, calibrated foreground-game timer request."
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
    Set-StateProperty -State $state -Name 'RestoredAt' -Value (Get-Date).ToString('o')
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
        AppliedAt=$null
        Warnings=0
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
    }catch{
        $failures++
        if($entry.Path -like 'HKCU\Software\VainGovernor\Profiles\1\Rules*'){$script:CriticalRegistryFailures++}
        $exceptionType=$_.Exception.GetType().FullName
        $exceptionHResult=('0x{0:X8}' -f ([long]$_.Exception.HResult -band 0xFFFFFFFFL))
        Write-Warning "Registry profile value failed/read-back mismatch $($entry.Path)\$($entry.Name) [Type=$exceptionType; HRESULT=$exceptionHResult]: $($_.Exception.Message)"
    }
}
$build=0
try{$build=[int](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').CurrentBuildNumber}catch{}
if($build -ge 20348){
    try{Set-Reg 'HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\kernel' 'GlobalTimerResolutionRequests' 'DWord' 1}
    catch{$failures++;Write-Warning "GlobalTimerResolutionRequests could not be set: $($_.Exception.Message)"}
}
# Ensure the application root exists; per-process rules live under Profiles\1\Rules.
Ensure-RegKey 'HKCU\Software\VainGovernor\ThreadDirector'
try{Register-VainTasks}catch{$script:Warnings++;$script:TaskRegistrationFailed=$true;Write-Warning "VAIN scheduled task registration/verification failed: $($_.Exception.Message)"}

Set-StateProperty -State $state -Name 'AppliedAt' -Value (Get-Date).ToString('o')
Set-StateProperty -State $state -Name 'Warnings' -Value ($failures+$script:Warnings)
Save-State $state
Write-Host 'VAIN Governor and Vain Tools settings imported from the pinned VAIN Playbook profile.'
Write-Host 'Thread Director game/background rules are applied; Vain Tools screenshot key is VK_SNAPSHOT (PrtSc/SysRq, key code 44).'
Write-Host 'UI animation and Snap flyout settings are reversible and included in the registry snapshot.'
Write-Host 'Highest-privilege hidden timer task: logon trigger, per-machine Sleep(1) calibration, request only for a foreground VAIN game on AC.'
Write-Host 'Highest-privilege hidden MemDrain task: manual-only CombineMemory operation; no periodic working-set or standby-list purge.'
Write-Host 'Processor power policy, boost mode, EPP, core parking, BCD clock policy, Hyper-V/VBS, Credential Guard, Windows Search, NIC settings and IRQ affinity are preserved.'
Write-Host "Rollback state: $StatePath"
if($script:RegistryProviderFallbacks -gt 0){Write-Host "Registry provider fallback successfully applied $script:RegistryProviderFallbacks value(s)."}
if($failures -gt 0){Write-Warning "$failures registry profile values failed; review the warnings."}
if($script:CriticalRegistryFailures -gt 0){
    Write-Error "$script:CriticalRegistryFailures Vain Governor per-process rule values failed; Thread Director profile is incomplete."
    exit 1
}
if($script:TaskRegistrationFailed){
    Write-Error 'The highest-privilege VAIN timer task could not be registered and verified.'
    exit 1
}
