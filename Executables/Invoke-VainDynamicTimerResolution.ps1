[CmdletBinding()]
param([switch]$Recalibrate,[switch]$CalibrateOnly)
$ErrorActionPreference='Stop'
$Root=Join-Path $env:ProgramData 'Vain\GamingProfile'
$LogPath=Join-Path $Root 'TimerResolution.log'
$CachePath=Join-Path $Root 'timer-calibration.json'
$Sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$StopName='Local\VainGamingTimerStop-'+$Sid
$created=$false
$StopEvent=[System.Threading.EventWaitHandle]::new($false,[System.Threading.EventResetMode]::ManualReset,$StopName,[ref]$created)
$GameNames=@(
    'aces.exe',
    'AimLab_tb.exe',
    'BF2042.exe',
    'bf6.exe',
    'cod.exe',
    'cs2.exe',
    'deadlock.exe',
    'DeltaForceClient-Win64-Shipping.exe',
    'Discovery.exe',
    'dota2.exe',
    'EscapeFromTarkov.exe',
    'FC26.exe',
    'FortniteClient-Win64-Shipping.exe',
    'FPSAimTrainer-Win64-Shipping.exe',
    'HaloInfinite.exe',
    'HuntGame.exe',
    'League of Legends.exe',
    'Marvel-Win64-Shipping.exe',
    'osu!.exe',
    'Overwatch.exe',
    'PioneerGame.exe',
    'Polaris-Win64-Shipping.exe',
    'r5apex.exe',
    'r5apex_dx12.exe',
    'RainbowSix.exe',
    'RobloxPlayerBeta.exe',
    'RocketLeague.exe',
    'RustClient.exe',
    'SC2_x64.exe',
    'StreetFighter6.exe',
    'tf_win64.exe',
    'TslGame.exe',
    'VALORANT-Win64-Shipping.exe',
    'WorldOfTanks.exe'
)
$Native=@'
using System;
using System.Runtime.InteropServices;
public static class VainTimerNative {
    [StructLayout(LayoutKind.Sequential)]
    public struct SYSTEM_POWER_STATUS {
        public Byte ACLineStatus;
        public Byte BatteryFlag;
        public Byte BatteryLifePercent;
        public Byte Reserved1;
        public UInt32 BatteryLifeTime;
        public UInt32 BatteryFullLifeTime;
    }
    [DllImport("ntdll.dll")]
    public static extern Int32 ZwQueryTimerResolution(out UInt32 Minimum, out UInt32 Maximum, out UInt32 Current);
    [DllImport("ntdll.dll")]
    public static extern Int32 ZwSetTimerResolution(UInt32 Desired, [MarshalAs(UnmanagedType.U1)] bool SetResolution, out UInt32 Current);
    [DllImport("user32.dll")]
    public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")]
    public static extern UInt32 GetWindowThreadProcessId(IntPtr Window, out UInt32 ProcessId);
    [DllImport("kernel32.dll", SetLastError=true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    public static extern bool GetSystemPowerStatus(out SYSTEM_POWER_STATUS Status);
}
'@
Add-Type -TypeDefinition $Native
$null=New-Item -Path $Root -ItemType Directory -Force
function Write-VainTimerLog([string]$Message) {
    Add-Content -LiteralPath $LogPath -Value ('{0:o} {1}' -f (Get-Date),$Message)
}
function Get-TimerIdentity([uint32]$Minimum,[uint32]$Maximum) {
    $build='Unknown';$ubr=0;$cpu='Unknown'
    try {$v=Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion';$build=[string]$v.CurrentBuildNumber;$ubr=[int]$v.UBR} catch {}
    try {$cpu=[string](Get-ItemProperty 'HKLM:\HARDWARE\DESCRIPTION\System\CentralProcessor\0').ProcessorNameString} catch {}
    [pscustomobject]@{Build=$build;UBR=$ubr;Cpu=$cpu;Minimum=$Minimum;Maximum=$Maximum}
}
function Test-TimerCache($Identity) {
    if($Recalibrate -or -not(Test-Path -LiteralPath $CachePath)){return $false}
    try {
        $cache=Get-Content -LiteralPath $CachePath -Raw | ConvertFrom-Json
        foreach($property in @('Build','UBR','Cpu','Minimum','Maximum')) {
            if([string]$cache.Identity.$property -ne [string]$Identity.$property){return $false}
        }
        if([uint32]$cache.RequestedHns -lt $Identity.Minimum -or [uint32]$cache.RequestedHns -gt $Identity.Maximum){return $false}
        return $true
    } catch {return $false}
}
function Get-CalibratedTimerRequest([uint32]$Minimum,[uint32]$Maximum,$Identity) {
    if(Test-TimerCache $Identity) {
        $cached=Get-Content -LiteralPath $CachePath -Raw | ConvertFrom-Json
        Write-VainTimerLog ("Using cached calibration: requested={0} hns, observed={1} hns, mean Sleep(1)={2:N4} ms, stdev={3:N4} ms." -f $cached.RequestedHns,$cached.EffectiveHns,$cached.MeanMs,$cached.StdevMs)
        return $cached
    }
    # The kernel minimum is not guaranteed to give the lowest Sleep(1) jitter.
    # Sweep the first 0.1 ms above it, in 1 microsecond steps, per build/CPU.
    [long]$end=[Math]::Min([long]$Maximum,[long]$Minimum+1000)
    [long]$step=10
    [int]$warmup=2
    [int]$sampleCount=10
    $results=@()
    for([long]$candidate=$Minimum;$candidate -le $end;$candidate+=$step) {
        if(-not $CalibrateOnly -and -not (Wait-VainAcPower)){return $null}
        [uint32]$effective=0
        $status=[VainTimerNative]::ZwSetTimerResolution([uint32]$candidate,$true,[ref]$effective)
        if($status -lt 0) {Write-VainTimerLog ("Calibration candidate {0} hns rejected: NTSTATUS=0x{1:X8}." -f $candidate,$status);continue}
        try {
            for($i=0;$i -lt $warmup;$i++){[Threading.Thread]::Sleep(1)}
            $samples=New-Object 'System.Collections.Generic.List[double]'
            for($i=0;$i -lt $sampleCount;$i++) {
                $watch=[Diagnostics.Stopwatch]::StartNew()
                [Threading.Thread]::Sleep(1)
                $watch.Stop()
                $samples.Add($watch.Elapsed.TotalMilliseconds)
            }
            $mean=($samples | Measure-Object -Average).Average
            $variance=0.0
            foreach($sample in $samples){$variance += [Math]::Pow(($sample-$mean),2)}
            $stdev=[Math]::Sqrt($variance/[Math]::Max(1,$samples.Count-1))
            $results += [pscustomobject]@{RequestedHns=[uint32]$candidate;EffectiveHns=[uint32]$effective;MeanMs=[double]$mean;StdevMs=[double]$stdev;Score=[double]($mean+($stdev*0.25))}
        } finally {
            [uint32]$released=0
            $releaseStatus=[VainTimerNative]::ZwSetTimerResolution([uint32]$candidate,$false,[ref]$released)
            if($releaseStatus -lt 0){Write-VainTimerLog ("Calibration release failed for {0} hns: 0x{1:X8}." -f $candidate,$releaseStatus)}
        }
    }
    if($results.Count -eq 0){throw 'No timer-resolution candidate could be measured successfully.'}
    $uniqueEffective=@($results | Select-Object -ExpandProperty EffectiveHns -Unique)
    if($uniqueEffective.Count -le 1) {
        $selected=$results | Sort-Object Score,RequestedHns | Select-Object -First 1
        $reason='Another process or platform quantization masked the sweep; using the kernel minimum.'
        [uint32]$request=$Minimum
        [uint32]$effective=$uniqueEffective[0]
        $mean=[double]$selected.MeanMs
        $stdev=[double]$selected.StdevMs
    } else {
        $bestScore=($results | Measure-Object -Property Score -Minimum).Minimum
        # Prefer the largest interval within 0.01 ms of the best measured score.
        $selected=$results | Where-Object {$_.Score -le ($bestScore+0.01)} | Sort-Object RequestedHns -Descending | Select-Object -First 1
        $reason='Measured per-build/per-CPU Sleep(1) calibration.'
        [uint32]$request=$selected.RequestedHns
        [uint32]$effective=$selected.EffectiveHns
        $mean=[double]$selected.MeanMs
        $stdev=[double]$selected.StdevMs
    }
    $cache=[pscustomobject]@{
        Schema=1;TestedAt=(Get-Date).ToString('o');Identity=$Identity
        RequestedHns=$request;EffectiveHns=$effective;MeanMs=$mean;StdevMs=$stdev
        SampleCount=$sampleCount;CandidateCount=$results.Count;Reason=$reason;Results=$results
    }
    $tmp=$CachePath+'.tmp'
    [IO.File]::WriteAllText($tmp,($cache | ConvertTo-Json -Depth 8),(New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $tmp -Destination $CachePath -Force
    $results | Sort-Object RequestedHns | Export-Csv -LiteralPath (Join-Path $Root 'timer-calibration.csv') -NoTypeInformation -Encoding UTF8
    Write-VainTimerLog ("Calibration complete: requested={0} hns, observed={1} hns, mean Sleep(1)={2:N4} ms, stdev={3:N4} ms. {4}" -f $request,$effective,$mean,$stdev,$reason)
    return $cache
}
[uint32]$minimum=0;[uint32]$maximum=0;[uint32]$current=0
$status=[VainTimerNative]::ZwQueryTimerResolution([ref]$minimum,[ref]$maximum,[ref]$current)
if($status -lt 0 -or $minimum -le 0 -or $maximum -lt $minimum){throw ('ZwQueryTimerResolution failed: NTSTATUS=0x{0:X8}, min={1}, max={2}.' -f $status,$minimum,$maximum)}
function Test-VainAcPower {
    $power=New-Object VainTimerNative+SYSTEM_POWER_STATUS
    return ([VainTimerNative]::GetSystemPowerStatus([ref]$power) -and $power.ACLineStatus -eq 1)
}
function Wait-VainAcPower {
    while(-not (Test-VainAcPower)) {
        if($StopEvent.WaitOne(1000)){return $false}
    }
    return $true
}
$identity=Get-TimerIdentity $minimum $maximum
$calibration=Get-CalibratedTimerRequest $minimum $maximum $identity
if($null -eq $calibration) {
    Write-VainTimerLog 'Watcher received stop during calibration; exiting without holding a timer request.'
    $StopEvent.Dispose()
    return
}
if($CalibrateOnly) {
    Write-Host ("Best measured timer request: {0} hns; effective {1} hns; mean={2:N4} ms; stdev={3:N4} ms." -f $calibration.RequestedHns,$calibration.EffectiveHns,$calibration.MeanMs,$calibration.StdevMs)
    exit 0
}
try {[Diagnostics.Process]::GetCurrentProcess().PriorityClass=[Diagnostics.ProcessPriorityClass]::BelowNormal} catch {}
[uint32]$requested=$calibration.RequestedHns
$active=$false
[uint32]$actual=$current
Write-VainTimerLog ("Watcher started. Kernel range={0}-{1} hns; calibrated game request={2} hns; baseline current={3} hns." -f $minimum,$maximum,$requested,$current)
try {
    while(-not $StopEvent.WaitOne(500)) {
        $power=New-Object VainTimerNative+SYSTEM_POWER_STATUS
        $isAc=([VainTimerNative]::GetSystemPowerStatus([ref]$power) -and $power.ACLineStatus -eq 1)
        $window=[VainTimerNative]::GetForegroundWindow()
        [uint32]$pid=0
        if($window -ne [IntPtr]::Zero){$null=[VainTimerNative]::GetWindowThreadProcessId($window,[ref]$pid)}
        $foregroundGame=$false
        if($pid -gt 0) {
            try {$process=Get-Process -Id $pid -ErrorAction Stop;$foregroundGame=($GameNames -contains ($process.ProcessName+'.exe'))} catch {}
        }
        $shouldRequest=($isAc -and $foregroundGame)
        if($shouldRequest -and -not $active) {
            $status=[VainTimerNative]::ZwSetTimerResolution($requested,$true,[ref]$actual)
            if($status -lt 0){throw ('ZwSetTimerResolution(set) failed: NTSTATUS=0x{0:X8}.' -f $status)}
            $active=$true
            Write-VainTimerLog ("Game foreground/AC active. Requested {0} hns; current effective resolution {1} hns." -f $requested,$actual)
        } elseif(-not $shouldRequest -and $active) {
            $status=[VainTimerNative]::ZwSetTimerResolution($requested,$false,[ref]$actual)
            if($status -lt 0){throw ('ZwSetTimerResolution(release) failed: NTSTATUS=0x{0:X8}.' -f $status)}
            $active=$false
            Write-VainTimerLog ("Game/AC condition ended. Timer request released; current effective resolution {0} hns." -f $actual)
        }
    }
} finally {
    if($active) {
        try {$status=[VainTimerNative]::ZwSetTimerResolution($requested,$false,[ref]$actual);Write-VainTimerLog ("Watcher exiting; timer request released. Status=0x{0:X8}, current effective resolution={1} hns." -f $status,$actual)}
        catch {Write-VainTimerLog ("Timer release exception: "+$_.Exception.Message)}
    }
    $StopEvent.Dispose()
}
