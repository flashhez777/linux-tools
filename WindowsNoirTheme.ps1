[CmdletBinding()]
param(
    [switch]$Restore
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$script:DataRoot = Join-Path $env:LOCALAPPDATA 'FLASH\WindowsNoir'
$script:BackupFile = Join-Path $script:DataRoot 'active-backup.json'

# Windows' documented per-user non-client font API. This deliberately avoids
# machine-wide FontSubstitutes, protected font files, and shell binary patches.
$nativeSource = @'
using System;
using System.Runtime.InteropServices;

namespace FlashNoir
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct LOGFONTW
    {
        public int lfHeight;
        public int lfWidth;
        public int lfEscapement;
        public int lfOrientation;
        public int lfWeight;
        public byte lfItalic;
        public byte lfUnderline;
        public byte lfStrikeOut;
        public byte lfCharSet;
        public byte lfOutPrecision;
        public byte lfClipPrecision;
        public byte lfQuality;
        public byte lfPitchAndFamily;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)]
        public string lfFaceName;
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct NONCLIENTMETRICSW
    {
        public uint cbSize;
        public int iBorderWidth;
        public int iScrollWidth;
        public int iScrollHeight;
        public int iCaptionWidth;
        public int iCaptionHeight;
        public LOGFONTW lfCaptionFont;
        public int iSmCaptionWidth;
        public int iSmCaptionHeight;
        public LOGFONTW lfSmCaptionFont;
        public int iMenuWidth;
        public int iMenuHeight;
        public LOGFONTW lfMenuFont;
        public LOGFONTW lfStatusFont;
        public LOGFONTW lfMessageFont;
        public int iPaddedBorderWidth;
    }

    public static class Native
    {
        [DllImport("user32.dll", EntryPoint = "SystemParametersInfoW", SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        public static extern bool SystemParametersInfo(
            uint uiAction, uint uiParam, ref NONCLIENTMETRICSW pvParam, uint fWinIni);

        [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern IntPtr SendMessageTimeout(
            IntPtr hWnd, uint Msg, IntPtr wParam, string lParam,
            uint fuFlags, uint uTimeout, out IntPtr lpdwResult);
    }
}
'@

try {
    if (-not ('FlashNoir.Native' -as [type])) {
        Add-Type -TypeDefinition $nativeSource -ErrorAction Stop
    }
    Add-Type -AssemblyName System.Drawing -ErrorAction Stop
}
catch {
    Write-Error "Required Windows/.NET UI components could not be loaded: $($_.Exception.Message)"
    exit 2
}

function Get-InstalledFontNames {
    $collection = New-Object System.Drawing.Text.InstalledFontCollection
    try {
        return @($collection.Families | ForEach-Object { $_.Name })
    }
    finally {
        $collection.Dispose()
    }
}

function Get-NonClientMetrics {
    $size = [Runtime.InteropServices.Marshal]::SizeOf([type][FlashNoir.NONCLIENTMETRICSW])
    $metrics = New-Object FlashNoir.NONCLIENTMETRICSW
    $metrics.cbSize = [uint32]$size

    # SPI_GETNONCLIENTMETRICS = 0x0029
    $ok = [FlashNoir.Native]::SystemParametersInfo(0x0029, [uint32]$size, [ref]$metrics, 0)
    if (-not $ok) {
        $win32Error = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
        throw "SPI_GETNONCLIENTMETRICS failed with Win32 error $win32Error."
    }
    return $metrics
}

function ConvertTo-LogFontSnapshot {
    param([FlashNoir.LOGFONTW]$Font)

    return [ordered]@{
        lfHeight        = [int]$Font.lfHeight
        lfWidth         = [int]$Font.lfWidth
        lfEscapement    = [int]$Font.lfEscapement
        lfOrientation   = [int]$Font.lfOrientation
        lfWeight        = [int]$Font.lfWeight
        lfItalic        = [int]$Font.lfItalic
        lfUnderline     = [int]$Font.lfUnderline
        lfStrikeOut     = [int]$Font.lfStrikeOut
        lfCharSet       = [int]$Font.lfCharSet
        lfOutPrecision  = [int]$Font.lfOutPrecision
        lfClipPrecision = [int]$Font.lfClipPrecision
        lfQuality       = [int]$Font.lfQuality
        lfPitchAndFamily = [int]$Font.lfPitchAndFamily
        lfFaceName      = [string]$Font.lfFaceName
    }
}

function ConvertFrom-LogFontSnapshot {
    param([object]$Data)

    $font = New-Object FlashNoir.LOGFONTW
    $font.lfHeight = [int]$Data.lfHeight
    $font.lfWidth = [int]$Data.lfWidth
    $font.lfEscapement = [int]$Data.lfEscapement
    $font.lfOrientation = [int]$Data.lfOrientation
    $font.lfWeight = [int]$Data.lfWeight
    $font.lfItalic = [byte]$Data.lfItalic
    $font.lfUnderline = [byte]$Data.lfUnderline
    $font.lfStrikeOut = [byte]$Data.lfStrikeOut
    $font.lfCharSet = [byte]$Data.lfCharSet
    $font.lfOutPrecision = [byte]$Data.lfOutPrecision
    $font.lfClipPrecision = [byte]$Data.lfClipPrecision
    $font.lfQuality = [byte]$Data.lfQuality
    $font.lfPitchAndFamily = [byte]$Data.lfPitchAndFamily
    $font.lfFaceName = [string]$Data.lfFaceName
    return $font
}

function Get-NonClientFontSnapshot {
    $metrics = Get-NonClientMetrics
    return [ordered]@{
        Caption   = ConvertTo-LogFontSnapshot $metrics.lfCaptionFont
        SmallCaption = ConvertTo-LogFontSnapshot $metrics.lfSmCaptionFont
        Menu      = ConvertTo-LogFontSnapshot $metrics.lfMenuFont
        Status    = ConvertTo-LogFontSnapshot $metrics.lfStatusFont
        Message   = ConvertTo-LogFontSnapshot $metrics.lfMessageFont
    }
}

function Set-NonClientFonts {
    param(
        [string]$FaceName,
        [object]$Snapshot
    )

    $metrics = Get-NonClientMetrics
    if ($null -ne $Snapshot) {
        $metrics.lfCaptionFont = ConvertFrom-LogFontSnapshot $Snapshot.Caption
        $metrics.lfSmCaptionFont = ConvertFrom-LogFontSnapshot $Snapshot.SmallCaption
        $metrics.lfMenuFont = ConvertFrom-LogFontSnapshot $Snapshot.Menu
        $metrics.lfStatusFont = ConvertFrom-LogFontSnapshot $Snapshot.Status
        $metrics.lfMessageFont = ConvertFrom-LogFontSnapshot $Snapshot.Message
    }
    elseif (-not [string]::IsNullOrWhiteSpace($FaceName)) {
        $font = $metrics.lfCaptionFont
        $font.lfFaceName = $FaceName
        $metrics.lfCaptionFont = $font

        $font = $metrics.lfSmCaptionFont
        $font.lfFaceName = $FaceName
        $metrics.lfSmCaptionFont = $font

        $font = $metrics.lfMenuFont
        $font.lfFaceName = $FaceName
        $metrics.lfMenuFont = $font

        $font = $metrics.lfStatusFont
        $font.lfFaceName = $FaceName
        $metrics.lfStatusFont = $font

        $font = $metrics.lfMessageFont
        $font.lfFaceName = $FaceName
        $metrics.lfMessageFont = $font
    }
    else {
        return
    }

    $size = [Runtime.InteropServices.Marshal]::SizeOf([type][FlashNoir.NONCLIENTMETRICSW])
    # SPI_SETNONCLIENTMETRICS = 0x002A; update the user profile and broadcast.
    $ok = [FlashNoir.Native]::SystemParametersInfo(0x002A, [uint32]$size, [ref]$metrics, 0x0003)
    if (-not $ok) {
        $win32Error = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
        throw "SPI_SETNONCLIENTMETRICS failed with Win32 error $win32Error."
    }
}

function Get-RegistrySnapshot {
    param(
        [string]$Path,
        [string]$Name
    )

    $subPath = $Path -replace '^HKCU\\', ''
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($subPath, $false)
    if ($null -eq $key) {
        return [pscustomobject]@{
            Path = $Path; Name = $Name; KeyExisted = $false
            ValueExisted = $false; Kind = $null; Data = $null
        }
    }

    try {
        $keyExisted = $true
        $valueExisted = $key.GetValueNames() -contains $Name
        if (-not $valueExisted) {
            return [pscustomobject]@{
                Path = $Path; Name = $Name; KeyExisted = $keyExisted
                ValueExisted = $false; Kind = $null; Data = $null
            }
        }

        $kind = $key.GetValueKind($Name).ToString()
        $value = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        if ($kind -eq 'Binary') {
            $data = [Convert]::ToBase64String([byte[]]$value)
        }
        elseif ($kind -eq 'MultiString') {
            $data = @([string[]]$value)
        }
        else {
            $data = $value
        }

        return [pscustomobject]@{
            Path = $Path; Name = $Name; KeyExisted = $keyExisted
            ValueExisted = $true; Kind = $kind; Data = $data
        }
    }
    finally {
        $key.Close()
    }
}

function Set-RegistryValue {
    param(
        [string]$Path,
        [string]$Name,
        [string]$Kind,
        [object]$Value
    )

    $subPath = $Path -replace '^HKCU\\', ''
    $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($subPath)
    if ($null -eq $key) {
        throw "Could not open or create HKCU\$subPath."
    }

    try {
        $registryKind = [System.Enum]::Parse([Microsoft.Win32.RegistryValueKind], $Kind)
        switch ($Kind) {
            'DWord'      { $valueToWrite = [int]$Value }
            'QWord'      { $valueToWrite = [long]$Value }
            'Binary'     { $valueToWrite = [byte[]]$Value }
            'MultiString' { $valueToWrite = [string[]]$Value }
            default      { $valueToWrite = [string]$Value }
        }
        $key.SetValue($Name, $valueToWrite, $registryKind)
    }
    finally {
        $key.Close()
    }
}

function Remove-RegistryValue {
    param([string]$Path, [string]$Name)

    $subPath = $Path -replace '^HKCU\\', ''
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($subPath, $true)
    if ($null -eq $key) { return }
    try {
        $key.DeleteValue($Name, $false)
    }
    finally {
        $key.Close()
    }
}

function Get-ConsoleRegistryPaths {
    $paths = New-Object 'System.Collections.Generic.List[string]'
    $paths.Add('HKCU\Console')

    $root = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Console', $false)
    if ($null -ne $root) {
        try {
            foreach ($child in $root.GetSubKeyNames()) {
                if ($child -match '(?i)(cmd\.exe|powershell\.exe|pwsh\.exe|Command Prompt|Windows PowerShell|PowerShell)') {
                    $paths.Add("HKCU\Console\$child")
                }
            }
        }
        finally {
            $root.Close()
        }
    }
    return @($paths | Select-Object -Unique)
}

function Get-ConfigurationChanges {
    $changes = New-Object 'System.Collections.Generic.List[object]'

    # Explorer and supported Windows shell surfaces follow these current-user
    # dark-mode settings. Other personalization values are left untouched.
    $themePath = 'HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
    $dwmPath = 'HKCU\Software\Microsoft\Windows\DWM'
    $changes.Add([pscustomobject]@{ Path = $themePath; Name = 'AppsUseLightTheme'; Kind = 'DWord'; Value = 0 })
    $changes.Add([pscustomobject]@{ Path = $themePath; Name = 'SystemUsesLightTheme'; Kind = 'DWord'; Value = 0 })
    $changes.Add([pscustomobject]@{ Path = $themePath; Name = 'EnableTransparency'; Kind = 'DWord'; Value = 0 })
    $changes.Add([pscustomobject]@{ Path = $themePath; Name = 'ColorPrevalance'; Kind = 'DWord'; Value = 0 })
    $changes.Add([pscustomobject]@{ Path = $dwmPath; Name = 'ColorPrevalence'; Kind = 'DWord'; Value = 0 })

    $fontNames = Get-InstalledFontNames
    $consoleFace = 'Consolas'
    if ($fontNames -contains 'Cascadia Mono') { $consoleFace = 'Cascadia Mono' }

    foreach ($path in (Get-ConsoleRegistryPaths)) {
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'ScreenColors'; Kind = 'DWord'; Value = 0x0F })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'PopupColors'; Kind = 'DWord'; Value = 0xF0 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'FontFamily'; Kind = 'DWord'; Value = 0x36 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'FontSize'; Kind = 'DWord'; Value = 0x00100000 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'FontWeight'; Kind = 'DWord'; Value = 400 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'FaceName'; Kind = 'String'; Value = $consoleFace })

        for ($index = 0; $index -lt 16; $index++) {
            $paletteValue = [int]($index * 0x111111)
            $paletteName = 'ColorTable{0:D2}' -f $index
            $changes.Add([pscustomobject]@{ Path = $path; Name = $paletteName; Kind = 'DWord'; Value = $paletteValue })
        }
    }

    $shellFace = $null
    foreach ($candidate in @('Yu Gothic UI', 'Bahnschrift')) {
        if ($fontNames -contains $candidate) {
            $shellFace = $candidate
            break
        }
    }

    return [pscustomobject]@{
        RegistryChanges = @($changes)
        ShellFont = $shellFace
        ConsoleFont = $consoleFace
    }
}

function Restore-RegistrySnapshot {
    param([object[]]$Entries)

    foreach ($entry in $Entries) {
        if ($entry.ValueExisted) {
            $value = $entry.Data
            if ($entry.Kind -eq 'Binary') {
                $value = [Convert]::FromBase64String([string]$entry.Data)
            }
            elseif ($entry.Kind -eq 'MultiString') {
                $value = [string[]]@($entry.Data)
            }
            Set-RegistryValue -Path $entry.Path -Name $entry.Name -Kind $entry.Kind -Value $value
        }
        else {
            Remove-RegistryValue -Path $entry.Path -Name $entry.Name
        }
    }

    # Remove only keys that did not exist before this preset and are now empty.
    # Any unrelated values or subkeys created later are retained.
    $createdPaths = @($Entries | Where-Object { -not $_.KeyExisted } | Select-Object -ExpandProperty Path -Unique | Sort-Object Length -Descending)
    foreach ($createdPath in $createdPaths) {
        $subPath = $createdPath -replace '^HKCU\\', ''
        $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($subPath, $false)
        if ($null -eq $key) { continue }
        try {
            $isEmpty = ($key.ValueCount -eq 0 -and $key.SubKeyCount -eq 0)
        }
        finally {
            $key.Close()
        }
        if ($isEmpty) {
            $lastSeparator = $subPath.LastIndexOf('\')
            if ($lastSeparator -ge 0) {
                $parentPath = $subPath.Substring(0, $lastSeparator)
                $leafName = $subPath.Substring($lastSeparator + 1)
                $parent = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($parentPath, $true)
                if ($null -ne $parent) {
                    try { $parent.DeleteSubKey($leafName, $false) }
                    finally { $parent.Close() }
                }
            }
            else {
                [Microsoft.Win32.Registry]::CurrentUser.DeleteSubKey($subPath, $false)
            }
        }
    }
}

function Send-ThemeChange {
    $result = [IntPtr]::Zero
    # WM_SETTINGCHANGE / ImmersiveColorSet. This notifies Explorer; it does not
    # terminate or forcibly restart the user's shell process.
    [void][FlashNoir.Native]::SendMessageTimeout(
        [IntPtr]0xffff, 0x001A, [IntPtr]::Zero, 'ImmersiveColorSet', 0x0002, 3000, [ref]$result)
}

function Restore-Backup {
    if (-not (Test-Path -LiteralPath $script:BackupFile)) {
        throw "No FLASH Noir backup was found at '$script:BackupFile'."
    }

    $backup = Get-Content -LiteralPath $script:BackupFile -Raw | ConvertFrom-Json
    Restore-RegistrySnapshot -Entries @($backup.RegistryValues)

    if ($null -ne $backup.NonClientFonts) {
        Set-NonClientFonts -Snapshot $backup.NonClientFonts
    }

    Send-ThemeChange
    $archive = Join-Path $script:DataRoot ('restored-{0}.json' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Move-Item -LiteralPath $script:BackupFile -Destination $archive -Force
    Write-Host '[SUCCESS] Original FLASH Noir settings were restored.' -ForegroundColor Green
    Write-Host "[INFO] Restore snapshot retained at: $archive"
}

function Apply-Theme {
    $configuration = Get-ConfigurationChanges
    $registrySnapshot = @()
    foreach ($change in $configuration.RegistryChanges) {
        $registrySnapshot += Get-RegistrySnapshot -Path $change.Path -Name $change.Name
    }

    $fontSnapshot = $null
    try {
        $fontSnapshot = Get-NonClientFontSnapshot
    }
    catch {
        Write-Warning "Windows non-client font metrics are unavailable; the Windows non-client font will be left unchanged. $($_.Exception.Message)"
    }

    if (-not (Test-Path -LiteralPath $script:BackupFile)) {
        New-Item -ItemType Directory -Path $script:DataRoot -Force | Out-Null
        $backup = [ordered]@{
            Version = 1
            CreatedUtc = [DateTime]::UtcNow.ToString('o')
            RegistryValues = $registrySnapshot
            NonClientFonts = $fontSnapshot
        }
        $temporaryBackup = "$script:BackupFile.tmp"
        $backup | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $temporaryBackup -Encoding UTF8
        Move-Item -LiteralPath $temporaryBackup -Destination $script:BackupFile -Force
        Write-Host "[OK] Original settings backed up to: $script:BackupFile"
    }
    else {
        Write-Host '[INFO] An active backup already exists; it will be preserved as the original restore point.'
    }

    try {
        foreach ($change in $configuration.RegistryChanges) {
            Set-RegistryValue -Path $change.Path -Name $change.Name -Kind $change.Kind -Value $change.Value
        }

        if (-not [string]::IsNullOrWhiteSpace($configuration.ShellFont)) {
            Set-NonClientFonts -FaceName $configuration.ShellFont
            Write-Host "[OK] Windows non-client font: $($configuration.ShellFont)"
        }
        else {
            Write-Warning 'Neither Yu Gothic UI nor Bahnschrift is installed. Existing Windows UI fonts were preserved.'
        }

        Send-ThemeChange
        Write-Host '[SUCCESS] FLASH Noir black-and-white appearance was applied.' -ForegroundColor Green
        Write-Host "[INFO] Console font: $($configuration.ConsoleFont)"
        Write-Host '[INFO] Explorer and supported shell surfaces use Windows dark mode.'
        Write-Host '[INFO] Sign out and back in if any legacy UI surface does not refresh.'
        Write-Host '[INFO] Run this BAT with the argument RESTORE to undo the preset.'
    }
    catch {
        Write-Warning "Apply failed; restoring the captured settings. $($_.Exception.Message)"
        $backup = Get-Content -LiteralPath $script:BackupFile -Raw | ConvertFrom-Json
        Restore-RegistrySnapshot -Entries @($backup.RegistryValues)
        if ($null -ne $backup.NonClientFonts) {
            Set-NonClientFonts -Snapshot $backup.NonClientFonts
        }
        Send-ThemeChange
        throw
    }
}

try {
    if ($Restore) {
        Restore-Backup
    }
    else {
        Write-Host 'FLASH NOIR - Windows shell and console appearance' -ForegroundColor White
        Write-Host 'Scope: current Windows user only; no elevation required.'
        Write-Host 'No drivers, services, system files, protected fonts, or Explorer binaries are modified.'
        Apply-Theme
    }
    exit 0
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}
