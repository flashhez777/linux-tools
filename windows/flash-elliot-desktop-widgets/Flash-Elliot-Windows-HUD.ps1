# FLASH Elliot Windows HUD — Windows PowerShell 5.1 / WPF
# Read-only local telemetry. No admin rights, services, drivers, WMI or packet capture.
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion -lt [Version]'5.1') { throw 'Windows PowerShell 5.1 is required.' }
if ([Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') { throw 'Start the HUD through its installed shortcut (STA PowerShell).' }
if ([Environment]::OSVersion.Version.Major -ne 10) { throw 'This HUD supports Windows 10 and Windows 11 (NT 10.0).' }

$script:Mutex = [System.Threading.Mutex]::new($false, 'Local\FlashElliotWindowsHud')
$script:OwnsMutex = $false
try { $script:OwnsMutex = $script:Mutex.WaitOne(0, $false) }
catch [System.Threading.AbandonedMutexException] { $script:OwnsMutex = $true }
if (-not $script:OwnsMutex) { exit 0 }

Add-Type -AssemblyName PresentationFramework
Add-Type -AssemblyName PresentationCore
Add-Type -AssemblyName WindowsBase

$nativeSource = @'
using System;
using System.Runtime.InteropServices;
public static class FlashElliotNative
{
    [StructLayout(LayoutKind.Sequential)] private struct FILETIME { public uint Low; public uint High; }
    [StructLayout(LayoutKind.Sequential)] private struct MEMORYSTATUSEX {
        public uint Length, MemoryLoad;
        public ulong TotalPhys, AvailablePhys, TotalPageFile, AvailablePageFile;
        public ulong TotalVirtual, AvailableVirtual, AvailableExtendedVirtual;
    }
    [DllImport("kernel32.dll", SetLastError=true)]
    private static extern bool GetSystemTimes(out FILETIME idle, out FILETIME kernel, out FILETIME user);
    [DllImport("kernel32.dll", SetLastError=true)]
    private static extern bool GlobalMemoryStatusEx(ref MEMORYSTATUSEX status);
    [DllImport("kernel32.dll", EntryPoint="GetTickCount64")]
    private static extern ulong GetTickCount64Native();

    private static bool hasCpu;
    private static ulong oldIdle, oldKernel, oldUser;
    private static ulong ToUInt64(FILETIME v) { return ((ulong)v.High << 32) | v.Low; }

    // -1 means first sample or unavailable.
    public static double ReadCpuPercent() {
        FILETIME idle, kernel, user;
        if (!GetSystemTimes(out idle, out kernel, out user)) return -1.0;
        ulong i=ToUInt64(idle), k=ToUInt64(kernel), u=ToUInt64(user);
        if (!hasCpu || i<oldIdle || k<oldKernel || u<oldUser) {
            oldIdle=i; oldKernel=k; oldUser=u; hasCpu=true; return -1.0;
        }
        ulong total=(k-oldKernel)+(u-oldUser), idleDelta=i-oldIdle;
        oldIdle=i; oldKernel=k; oldUser=u;
        if (total==0 || idleDelta>total) return -1.0;
        return Math.Max(0.0, Math.Min(100.0, 100.0*(double)(total-idleDelta)/(double)total));
    }

    public static bool ReadMemory(out ulong total, out ulong available, out uint load) {
        MEMORYSTATUSEX s=new MEMORYSTATUSEX();
        s.Length=(uint)Marshal.SizeOf(typeof(MEMORYSTATUSEX));
        if (!GlobalMemoryStatusEx(ref s)) { total=0; available=0; load=0; return false; }
        total=s.TotalPhys; available=s.AvailablePhys; load=s.MemoryLoad;
        return total>0;
    }
    public static ulong UptimeMilliseconds() { return GetTickCount64Native(); }
}
'@
if (-not ('FlashElliotNative' -as [type])) { Add-Type -TypeDefinition $nativeSource -Language CSharp }

$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="FLASH Elliot System HUD" Width="410" Height="600"
        MinWidth="410" MaxWidth="410" MinHeight="600" MaxHeight="600"
        WindowStyle="None" ResizeMode="NoResize" ShowInTaskbar="True" Topmost="False"
        Background="#0B141D" Foreground="#E7EEF4" FontFamily="Segoe UI" FontSize="12"
        WindowStartupLocation="Manual">
  <Border Background="#101C28" BorderBrush="#2A3B4B" BorderThickness="1" CornerRadius="12" Margin="4">
    <Grid Margin="18">
      <Grid.RowDefinitions>
        <RowDefinition Height="58"/><RowDefinition Height="132"/><RowDefinition Height="116"/>
        <RowDefinition Height="*"/><RowDefinition Height="24"/>
      </Grid.RowDefinitions>
      <Grid x:Name="HeaderBar" Grid.Row="0" Margin="0,0,0,10">
        <Grid.ColumnDefinitions><ColumnDefinition Width="*"/><ColumnDefinition Width="Auto"/></Grid.ColumnDefinitions>
        <StackPanel VerticalAlignment="Center">
          <TextBlock Text="F L A S H  //  SYSTEM STATUS" FontFamily="Consolas" FontSize="14" FontWeight="Bold" Foreground="#35D6BD"/>
          <TextBlock Text="WINDOWS 10  •  LOCAL TELEMETRY" FontFamily="Consolas" FontSize="9" Foreground="#8095A8" Margin="0,4,0,0"/>
        </StackPanel>
        <StackPanel Grid.Column="1" Orientation="Horizontal" VerticalAlignment="Top">
          <Button x:Name="PinButton" Content="PIN" Width="42" Height="25" Margin="2,0" Background="#1B2B38" Foreground="#AFC2D1" BorderThickness="0" FontSize="9" FontWeight="Bold"/>
          <Button x:Name="PauseButton" Content="PAUSE" Width="51" Height="25" Margin="2,0" Background="#1B2B38" Foreground="#AFC2D1" BorderThickness="0" FontSize="9" FontWeight="Bold"/>
          <Button x:Name="MinButton" Content="—" Width="27" Height="25" Margin="2,0" Background="#1B2B38" Foreground="#AFC2D1" BorderThickness="0" FontSize="12"/>
          <Button x:Name="CloseButton" Content="×" Width="27" Height="25" Margin="2,0" Background="#36232A" Foreground="#F0A2A8" BorderThickness="0" FontSize="15"/>
        </StackPanel>
      </Grid>

      <Grid Grid.Row="1" Margin="0,0,0,10">
        <Grid.ColumnDefinitions><ColumnDefinition Width="*"/><ColumnDefinition Width="10"/><ColumnDefinition Width="*"/></Grid.ColumnDefinitions>
        <Border Grid.Column="0" Background="#142432" BorderBrush="#243A4A" BorderThickness="1" CornerRadius="8" Padding="13">
          <Grid>
            <Grid.RowDefinitions><RowDefinition Height="20"/><RowDefinition Height="*"/><RowDefinition Height="18"/><RowDefinition Height="8"/></Grid.RowDefinitions>
            <TextBlock Text="CPU LOAD" FontFamily="Consolas" FontSize="10" Foreground="#93A9BA" FontWeight="Bold"/>
            <TextBlock x:Name="CpuValue" Grid.Row="1" Text="—" VerticalAlignment="Center" FontSize="34" FontWeight="Light" Foreground="#E7EEF4"/>
            <TextBlock x:Name="CpuSub" Grid.Row="2" Text="TOTAL UTILIZATION" FontFamily="Consolas" FontSize="8" Foreground="#71899B"/>
            <ProgressBar x:Name="CpuBar" Grid.Row="3" Minimum="0" Maximum="100" Value="0" Height="5" Background="#263744" Foreground="#35D6BD" BorderThickness="0"/>
          </Grid>
        </Border>
        <Border Grid.Column="2" Background="#142432" BorderBrush="#243A4A" BorderThickness="1" CornerRadius="8" Padding="13">
          <Grid>
            <Grid.RowDefinitions><RowDefinition Height="20"/><RowDefinition Height="*"/><RowDefinition Height="18"/><RowDefinition Height="8"/></Grid.RowDefinitions>
            <TextBlock Text="MEMORY" FontFamily="Consolas" FontSize="10" Foreground="#93A9BA" FontWeight="Bold"/>
            <TextBlock x:Name="MemoryValue" Grid.Row="1" Text="—" VerticalAlignment="Center" FontSize="25" FontWeight="Light" Foreground="#E7EEF4"/>
            <TextBlock x:Name="MemorySub" Grid.Row="2" Text="PHYSICAL RAM" FontFamily="Consolas" FontSize="8" Foreground="#71899B"/>
            <ProgressBar x:Name="MemoryBar" Grid.Row="3" Minimum="0" Maximum="100" Value="0" Height="5" Background="#263744" Foreground="#5FA8E8" BorderThickness="0"/>
          </Grid>
        </Border>
      </Grid>

      <Border Grid.Row="2" Background="#142432" BorderBrush="#243A4A" BorderThickness="1" CornerRadius="8" Padding="13" Margin="0,0,0,10">
        <Grid>
          <Grid.RowDefinitions><RowDefinition Height="19"/><RowDefinition Height="*"/><RowDefinition Height="18"/></Grid.RowDefinitions>
          <Grid.ColumnDefinitions><ColumnDefinition Width="*"/><ColumnDefinition Width="*"/></Grid.ColumnDefinitions>
          <TextBlock Text="NETWORK THROUGHPUT" FontFamily="Consolas" FontSize="10" Foreground="#93A9BA" FontWeight="Bold"/>
          <TextBlock x:Name="AdapterName" Grid.Column="1" Text="DETECTING ADAPTER" TextAlignment="Right" FontFamily="Consolas" FontSize="8" Foreground="#71899B" VerticalAlignment="Center"/>
          <StackPanel Grid.Row="1" Margin="0,6,0,0">
            <TextBlock Text="↓  RECEIVE" FontFamily="Consolas" FontSize="9" Foreground="#6EAEDC"/>
            <TextBlock x:Name="RxValue" Text="Sampling…" FontSize="20" FontWeight="Light" Foreground="#E7EEF4" Margin="0,2,0,0"/>
          </StackPanel>
          <StackPanel Grid.Row="1" Grid.Column="1" Margin="0,6,0,0">
            <TextBlock Text="↑  TRANSMIT" FontFamily="Consolas" FontSize="9" Foreground="#35D6BD"/>
            <TextBlock x:Name="TxValue" Text="Sampling…" FontSize="20" FontWeight="Light" Foreground="#E7EEF4" Margin="0,2,0,0"/>
          </StackPanel>
          <TextBlock x:Name="NetworkHint" Grid.Row="2" Grid.ColumnSpan="2" Text="ETHERNET / WI-FI • SELECTED BY OBSERVED TRAFFIC" FontFamily="Consolas" FontSize="8" Foreground="#71899B" VerticalAlignment="Bottom"/>
        </Grid>
      </Border>

      <Border Grid.Row="3" Background="#142432" BorderBrush="#243A4A" BorderThickness="1" CornerRadius="8" Padding="13" Margin="0,0,0,10">
        <Grid>
          <Grid.RowDefinitions><RowDefinition Height="22"/><RowDefinition Height="25"/><RowDefinition Height="*"/></Grid.RowDefinitions>
          <Grid.ColumnDefinitions><ColumnDefinition Width="*"/><ColumnDefinition Width="Auto"/></Grid.ColumnDefinitions>
          <TextBlock Text="TOP RESOURCE PROCESSES" FontFamily="Consolas" FontSize="10" Foreground="#93A9BA" FontWeight="Bold"/>
          <TextBlock Grid.Column="1" Text="30 SEC SCAN" FontFamily="Consolas" FontSize="8" Foreground="#71899B" VerticalAlignment="Center"/>
          <Grid Grid.Row="1" Margin="0,5,0,5">
            <Grid.ColumnDefinitions><ColumnDefinition Width="*"/><ColumnDefinition Width="56"/><ColumnDefinition Width="69"/></Grid.ColumnDefinitions>
            <TextBlock Text="PROCESS" FontFamily="Consolas" FontSize="8" Foreground="#71899B"/>
            <TextBlock Grid.Column="1" Text="CPU" TextAlignment="Right" FontFamily="Consolas" FontSize="8" Foreground="#71899B"/>
            <TextBlock Grid.Column="2" Text="RAM" TextAlignment="Right" FontFamily="Consolas" FontSize="8" Foreground="#71899B"/>
          </Grid>
          <Grid Grid.Row="2">
            <ItemsControl x:Name="ProcessList">
              <ItemsControl.ItemTemplate>
                <DataTemplate>
                  <Grid Height="29">
                    <Grid.ColumnDefinitions><ColumnDefinition Width="*"/><ColumnDefinition Width="56"/><ColumnDefinition Width="69"/></Grid.ColumnDefinitions>
                    <TextBlock Text="{Binding Name}" VerticalAlignment="Center" FontSize="11" Foreground="#D9E3EA" TextTrimming="CharacterEllipsis"/>
                    <TextBlock Grid.Column="1" Text="{Binding CpuText}" TextAlignment="Right" VerticalAlignment="Center" FontFamily="Consolas" FontSize="10" Foreground="#AFC2D1"/>
                    <TextBlock Grid.Column="2" Text="{Binding MemoryText}" TextAlignment="Right" VerticalAlignment="Center" FontFamily="Consolas" FontSize="10" Foreground="#AFC2D1"/>
                  </Grid>
                </DataTemplate>
              </ItemsControl.ItemTemplate>
            </ItemsControl>
            <TextBlock x:Name="ProcessHint" Text="Waiting for local process sample…" Foreground="#71899B" FontSize="10" VerticalAlignment="Center" HorizontalAlignment="Center"/>
          </Grid>
        </Grid>
      </Border>

      <Grid Grid.Row="4">
        <TextBlock x:Name="StatusText" Text="STARTING LOCAL TELEMETRY…" FontFamily="Consolas" FontSize="8" Foreground="#71899B" VerticalAlignment="Center"/>
        <TextBlock x:Name="UptimeText" Grid.Column="1" Text="UPTIME —" FontFamily="Consolas" FontSize="8" Foreground="#71899B" HorizontalAlignment="Right" VerticalAlignment="Center"/>
      </Grid>
    </Grid>
  </Border>
</Window>
'@

$xamlReader = [System.Xml.XmlReader]::Create([System.IO.StringReader]::new($xaml))
$window = [Windows.Markup.XamlReader]::Load($xamlReader)
$CpuValue=$window.FindName('CpuValue'); $CpuSub=$window.FindName('CpuSub'); $CpuBar=$window.FindName('CpuBar')
$MemoryValue=$window.FindName('MemoryValue'); $MemorySub=$window.FindName('MemorySub'); $MemoryBar=$window.FindName('MemoryBar')
$AdapterName=$window.FindName('AdapterName'); $RxValue=$window.FindName('RxValue'); $TxValue=$window.FindName('TxValue')
$NetworkHint=$window.FindName('NetworkHint'); $ProcessList=$window.FindName('ProcessList'); $ProcessHint=$window.FindName('ProcessHint')
$StatusText=$window.FindName('StatusText'); $UptimeText=$window.FindName('UptimeText')
$PinButton=$window.FindName('PinButton'); $PauseButton=$window.FindName('PauseButton')
$MinButton=$window.FindName('MinButton'); $CloseButton=$window.FindName('CloseButton'); $HeaderBar=$window.FindName('HeaderBar')

$script:ProcessRows = New-Object 'System.Collections.ObjectModel.ObservableCollection[object]'
$ProcessList.ItemsSource = $script:ProcessRows
$script:PreviousProcessSamples = @{}
$script:LastProcessScanTimestamp = 0L
$script:TotalPhysicalMemory = [UInt64]0

$script:NetworkAdapters = @(
    [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
        Where-Object {
            $_.OperationalStatus -eq [System.Net.NetworkInformation.OperationalStatus]::Up -and
            ($_.NetworkInterfaceType -eq [System.Net.NetworkInformation.NetworkInterfaceType]::Ethernet -or
             $_.NetworkInterfaceType -eq [System.Net.NetworkInformation.NetworkInterfaceType]::Wireless80211)
        }
)
$script:LastAdapterCounters = @{}

function Format-ByteRate {
    param([double]$BytesPerSecond)
    if ($BytesPerSecond -ge 1MB) { return ('{0:N1} MB/s' -f ($BytesPerSecond / 1MB)) }
    if ($BytesPerSecond -ge 1KB) { return ('{0:N0} KB/s' -f ($BytesPerSecond / 1KB)) }
    return ('{0:N0} B/s' -f [Math]::Max(0, $BytesPerSecond))
}
function Format-MemorySize {
    param([UInt64]$Bytes)
    if ($Bytes -ge 1GB) { return ('{0:N1} GB' -f ($Bytes / 1GB)) }
    return ('{0:N0} MB' -f ($Bytes / 1MB))
}
function Get-SystemMemory {
    [UInt64]$total=0; [UInt64]$available=0; [UInt32]$load=0
    $ok=[FlashElliotNative]::ReadMemory([ref]$total,[ref]$available,[ref]$load)
    if (-not $ok -or $total -eq 0) { return $null }
    return [PSCustomObject]@{ Total=$total; Available=$available; Used=($total-$available); Load=[double]$load }
}
function Update-SystemMetrics {
    $cpu=[FlashElliotNative]::ReadCpuPercent()
    if ($cpu -ge 0) {
        $CpuValue.Text=('{0:N0}%' -f $cpu); $CpuBar.Value=[Math]::Max(0,[Math]::Min(100,$cpu))
        $CpuSub.Text='TOTAL LOGICAL CPU LOAD'
    } else { $CpuValue.Text='…'; $CpuSub.Text='SAMPLING BASELINE' }

    $memory=Get-SystemMemory
    if ($null -ne $memory) {
        $script:TotalPhysicalMemory=[UInt64]$memory.Total
        $MemoryValue.Text=('{0} / {1}' -f (Format-MemorySize $memory.Used),(Format-MemorySize $memory.Total))
        $MemorySub.Text=('{0:N0}% USED' -f $memory.Load)
        $MemoryBar.Value=[Math]::Max(0,[Math]::Min(100,$memory.Load))
    } else { $MemoryValue.Text='Unavailable'; $MemorySub.Text='PHYSICAL RAM'; $MemoryBar.Value=0 }

    $up=[FlashElliotNative]::UptimeMilliseconds()/1000
    $days=[Math]::Floor($up/86400); $hours=[Math]::Floor(($up%86400)/3600); $minutes=[Math]::Floor(($up%3600)/60)
    if ($days -gt 0) { $UptimeText.Text=('UP {0}d {1:00}h' -f $days,$hours) }
    else { $UptimeText.Text=('UP {0:00}h {1:00}m' -f $hours,$minutes) }
}
function Update-NetworkMetrics {
    $now=[DateTime]::UtcNow; $best=$null; $next=@{}
    foreach ($adapter in $script:NetworkAdapters) {
        try {
            $stats=$adapter.GetIPStatistics()
            $received=[double]$stats.BytesReceived; $sent=[double]$stats.BytesSent; $key=$adapter.Id
            $rx=0.0; $tx=0.0
            if ($script:LastAdapterCounters.ContainsKey($key)) {
                $prev=$script:LastAdapterCounters[$key]; $elapsed=($now-$prev.Time).TotalSeconds
                if ($elapsed -gt 0 -and $received -ge $prev.Received -and $sent -ge $prev.Sent) {
                    $rx=($received-$prev.Received)/$elapsed; $tx=($sent-$prev.Sent)/$elapsed
                }
            }
            $next[$key]=[PSCustomObject]@{Time=$now;Received=$received;Sent=$sent}
            $score=$rx+$tx
            if ($null -eq $best -or $score -gt $best.Score) {
                $best=[PSCustomObject]@{Name=$adapter.Name;Rx=$rx;Tx=$tx;Score=$score}
            }
        } catch { continue }
    }
    $script:LastAdapterCounters=$next
    if ($null -eq $best) {
        $AdapterName.Text='NO ACTIVE LINK'; $RxValue.Text='—'; $TxValue.Text='—'
        $NetworkHint.Text='NO ETHERNET / WI-FI COUNTER EXPOSED'; return
    }
    $name=[string]$best.Name
    if ($name.Length -gt 22) { $name=$name.Substring(0,19)+'…' }
    $AdapterName.Text=$name.ToUpperInvariant()
    $RxValue.Text=Format-ByteRate $best.Rx; $TxValue.Text=Format-ByteRate $best.Tx
    $NetworkHint.Text='MOST ACTIVE ETHERNET / WI-FI ADAPTER'
}
function Get-TopProcesses {
    $stamp=[Diagnostics.Stopwatch]::GetTimestamp(); $elapsed=0.0
    if ($script:LastProcessScanTimestamp -gt 0) {
        $elapsed=($stamp-$script:LastProcessScanTimestamp)/[Diagnostics.Stopwatch]::Frequency
    }
    $old=$script:PreviousProcessSamples; $next=@{}
    $rows=New-Object 'System.Collections.Generic.List[object]'
    $total=[double][Math]::Max(1,$script:TotalPhysicalMemory)
    $processors=[Math]::Max(1,[Environment]::ProcessorCount)
    foreach ($process in [Diagnostics.Process]::GetProcesses()) {
        try {
            $id=[int]$process.Id; $cpuMs=[double]$process.TotalProcessorTime.TotalMilliseconds
            $working=[UInt64]$process.WorkingSet64; $started=0L
            try { $started=[long]$process.StartTime.ToUniversalTime().Ticks } catch { $started=0L }
            $cpu=0.0; $hasCpu=$false
            if ($elapsed -gt 0 -and $old.ContainsKey($id)) {
                $prior=$old[$id]
                if ($prior.Started -eq $started -and $cpuMs -ge $prior.CpuMs) {
                    $cpu=100.0*(($cpuMs-$prior.CpuMs)/1000.0)/$elapsed/$processors
                    $cpu=[Math]::Max(0,[Math]::Min(100,$cpu)); $hasCpu=$true
                }
            }
            $next[$id]=[PSCustomObject]@{CpuMs=$cpuMs;Started=$started}
            $memPct=100.0*[double]$working/$total
            $mb=[double]$working/1MB
            $memText=if ($mb -ge 1024) { '{0:N1} GB' -f ($mb/1024) } else { '{0:N0} MB' -f $mb }
            $name=[string]$process.ProcessName
            if ($name.Length -gt 28) { $name=$name.Substring(0,25)+'…' }
            $rows.Add([PSCustomObject]@{
                Name=$name
                CpuText=if ($hasCpu) { '{0:N1}%' -f $cpu } else { '—' }
                MemoryText=$memText
                Score=$cpu+$memPct
            })
        } catch { continue }
        finally { $process.Dispose() }
    }
    $script:PreviousProcessSamples=$next; $script:LastProcessScanTimestamp=$stamp
    return @($rows | Sort-Object -Property Score -Descending | Select-Object -First 5)
}
function Update-ProcessRows {
    try {
        $rows=@(Get-TopProcesses); $script:ProcessRows.Clear()
        foreach ($row in $rows) { $script:ProcessRows.Add($row) }
        $ProcessHint.Visibility=if ($rows.Count -gt 0) {[System.Windows.Visibility]::Collapsed} else {[System.Windows.Visibility]::Visible}
    } catch {
        $ProcessHint.Text='PROCESS COUNTERS UNAVAILABLE'; $ProcessHint.Visibility=[System.Windows.Visibility]::Visible
    }
}
function Update-AllMetrics {
    Update-SystemMetrics
    Update-NetworkMetrics
    $now=[DateTime]::UtcNow
    if (($now-$script:LastProcessScanTime).TotalSeconds -ge 30) {
        $script:LastProcessScanTime=$now
        Update-ProcessRows
    }
    $StatusText.Text='LIVE  •  LOCAL COUNTERS ONLY  •  '+(Get-Date -Format 'HH:mm:ss')
}

$script:LastProcessScanTime=[DateTime]::MinValue
$timer=New-Object System.Windows.Threading.DispatcherTimer
$timer.Interval=[TimeSpan]::FromSeconds(5)
$timer.Add_Tick({ try { Update-AllMetrics } catch { $StatusText.Text='PARTIAL TELEMETRY  •  '+$_.Exception.GetType().Name } })
$PinButton.Add_Click({
    $window.Topmost=-not $window.Topmost
    $PinButton.Content=if ($window.Topmost) {'PINNED'} else {'PIN'}
    $PinButton.Foreground=if ($window.Topmost) {'#35D6BD'} else {'#AFC2D1'}
})
$PauseButton.Add_Click({
    if ($timer.IsEnabled) {
        $timer.Stop(); $PauseButton.Content='RESUME'; $StatusText.Text='PAUSED  •  SAMPLING STOPPED'
    } else {
        [void][FlashElliotNative]::ReadCpuPercent()
        $PauseButton.Content='PAUSE'; $timer.Start(); Update-AllMetrics
    }
})
$MinButton.Add_Click({$window.WindowState=[System.Windows.WindowState]::Minimized})
$CloseButton.Add_Click({$window.Close()})
$HeaderBar.Add_MouseLeftButtonDown({
    if ($_.ChangedButton -eq [System.Windows.Input.MouseButton]::Left) { try {$window.DragMove()} catch {} }
})
$window.Add_Closed({
    $timer.Stop()
    if ($script:OwnsMutex) { try {$script:Mutex.ReleaseMutex()} catch {} }
    $script:Mutex.Dispose()
})

$area=[System.Windows.SystemParameters]::WorkArea
$window.Left=[Math]::Max($area.Left,$area.Right-$window.Width-18)
$window.Top=$area.Top+18
Update-SystemMetrics
Update-NetworkMetrics
Update-ProcessRows
$script:LastProcessScanTime=[DateTime]::UtcNow
$timer.Start()
$app=New-Object System.Windows.Application
$app.ShutdownMode=[System.Windows.ShutdownMode]::OnMainWindowClose
[void]$app.Run($window)
