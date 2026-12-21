[CmdletBinding()]
param(
    [switch]$Restore,
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$script:DataRoot = Join-Path $env:LOCALAPPDATA 'FLASH\WindowsNoir'
$script:BackupFile = Join-Path $script:DataRoot 'active-backup.json'

# Native APIs are retained only to restore snapshots made by older FLASH Noir
# releases. The current dark-mode apply path does not alter system colors or fonts.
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

        [DllImport("user32.dll", SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        public static extern bool SetSysColors(
            int cElements, [In] int[] lpaElements, [In] int[] lpaRgbValues);

        [DllImport("user32.dll")]
        public static extern int GetSysColor(int nIndex);
    }
}
'@

try {
    if (-not ('FlashNoir.Native' -as [type])) {
        Add-Type -TypeDefinition $nativeSource -ErrorAction Stop
    }
}
catch {
    Write-Error "Required Windows/.NET UI components could not be loaded: $($_.Exception.Message)"
    exit 2
}

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Invoke-ElevatedRelaunch {
    param([switch]$Restore)

    $hostPath = (Get-Process -Id $PID).Path
    if ([string]::IsNullOrWhiteSpace($hostPath)) {
        throw 'Could not determine the current PowerShell executable for elevation.'
    }

    $quotedScriptPath = '"' + $PSCommandPath.Replace('"', '""') + '"'
    $arguments = '-NoLogo -NoProfile -ExecutionPolicy Bypass -File {0}' -f $quotedScriptPath
    if ($Restore) { $arguments += ' -Restore' }

    Write-Host '[INFO] Administrator access is required to restore legacy FLASH Noir values across HKU and HKLM. Requesting UAC elevation...' -ForegroundColor Cyan
    $child = Start-Process -FilePath $hostPath -ArgumentList $arguments -Verb RunAs -Wait -PassThru
    exit [int]$child.ExitCode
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

function Get-RegistryPathParts {
    param([Parameter(Mandatory = $true)][string]$Path)

    $separator = $Path.IndexOf('\')
    if ($separator -lt 1 -or $separator -eq ($Path.Length - 1)) {
        throw "Invalid registry path '$Path'. Expected a hive and subkey."
    }

    $hiveName = $Path.Substring(0, $separator).ToUpperInvariant()
    $subPath = $Path.Substring($separator + 1)
    switch ($hiveName) {
        'HKCU' { $root = [Microsoft.Win32.Registry]::CurrentUser }
        'HKU'  { $root = [Microsoft.Win32.Registry]::Users }
        'HKLM' { $root = [Microsoft.Win32.Registry]::LocalMachine }
        default { throw "Unsupported registry hive '$hiveName' in path '$Path'." }
    }

    return [pscustomobject]@{
        Hive = $hiveName
        Root = $root
        SubPath = $subPath
    }
}

function Get-RegistrySnapshot {
    param(
        [string]$Path,
        [string]$Name
    )

    $parts = Get-RegistryPathParts -Path $Path
    $key = $parts.Root.OpenSubKey($parts.SubPath, $false)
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

    $parts = Get-RegistryPathParts -Path $Path
    $key = $parts.Root.CreateSubKey($parts.SubPath)
    if ($null -eq $key) {
        throw "Could not open or create $($parts.Hive)\$($parts.SubPath)."
    }

    try {
        $registryKind = [System.Enum]::Parse([Microsoft.Win32.RegistryValueKind], $Kind)
        switch ($Kind) {
            'DWord'       { $valueToWrite = [int]$Value }
            'QWord'       { $valueToWrite = [long]$Value }
            'Binary'      { $valueToWrite = [byte[]]$Value }
            'MultiString' { $valueToWrite = [string[]]$Value }
            default       { $valueToWrite = [string]$Value }
        }
        $key.SetValue($Name, $valueToWrite, $registryKind)
    }
    finally {
        $key.Close()
    }
}

function Remove-RegistryValue {
    param([string]$Path, [string]$Name)

    $parts = Get-RegistryPathParts -Path $Path
    $key = $parts.Root.OpenSubKey($parts.SubPath, $true)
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
    # Return the List[string] through its typed array API; avoid pipeline wrapping in PS 5.1.
    return $paths.ToArray()
}

function Get-SystemColorIndexMap {
    return [ordered]@{
        ScrollBar = 0
        Background = 1
        ActiveTitle = 2
        InactiveTitle = 3
        Menu = 4
        Window = 5
        WindowFrame = 6
        MenuText = 7
        WindowText = 8
        TitleText = 9
        ActiveBorder = 10
        InactiveBorder = 11
        AppWorkspace = 12
        Hilight = 13
        HilightText = 14
        BtnFace = 15
        BtnShadow = 16
        GrayText = 17
        BtnText = 18
        InactiveTitleText = 19
        BtnHilight = 20
        '3DDkShadow' = 21
        '3DLight' = 22
        InfoText = 23
        InfoWindow = 24
        HotTrackingColor = 26
        GradientActiveTitle = 27
        GradientInactiveTitle = 28
        MenuHilight = 29
        MenuBar = 30
    }
}

function ConvertTo-ColorRef {
    param([string]$Value)

    $parts = @($Value.Trim() -split '\s+')
    if ($parts.Count -ne 3) {
        throw "Invalid RGB system color '$Value'; expected three space-separated byte values."
    }

    $red = [int]::Parse($parts[0], [Globalization.CultureInfo]::InvariantCulture)
    $green = [int]::Parse($parts[1], [Globalization.CultureInfo]::InvariantCulture)
    $blue = [int]::Parse($parts[2], [Globalization.CultureInfo]::InvariantCulture)
    foreach ($component in @($red, $green, $blue)) {
        if ($component -lt 0 -or $component -gt 255) {
            throw "RGB system color component '$component' is outside the 0-255 range."
        }
    }

    # COLORREF stores RGB as 0x00BBGGRR.
    return [int]($red -bor ($green -shl 8) -bor ($blue -shl 16))
}

function Get-SystemColorSnapshot {
    $snapshot = [ordered]@{}
    $indexMap = Get-SystemColorIndexMap
    foreach ($entry in $indexMap.GetEnumerator()) {
        $colorRef = [int][FlashNoir.Native]::GetSysColor([int]$entry.Value)
        $red = $colorRef -band 0xFF
        $green = ($colorRef -shr 8) -band 0xFF
        $blue = ($colorRef -shr 16) -band 0xFF
        $snapshot[$entry.Key] = "$red $green $blue"
    }
    return $snapshot
}

function Set-SystemColors {
    param([object]$Colors)

    if ($null -eq $Colors) { return }

    $indices = New-Object 'System.Collections.Generic.List[int]'
    $rgbValues = New-Object 'System.Collections.Generic.List[int]'
    $indexMap = Get-SystemColorIndexMap

    foreach ($entry in $indexMap.GetEnumerator()) {
        $value = $null
        if ($Colors -is [System.Collections.IDictionary]) {
            if ($Colors.Contains($entry.Key)) {
                $value = $Colors[$entry.Key]
            }
        }
        else {
            $property = $Colors.PSObject.Properties[$entry.Key]
            if ($null -ne $property) {
                $value = $property.Value
            }
        }

        if ($null -eq $value) { continue }
        $indices.Add([int]$entry.Value)
        $rgbValues.Add((ConvertTo-ColorRef -Value ([string]$value)))
    }

    if ($indices.Count -eq 0) { return }

    $ok = [FlashNoir.Native]::SetSysColors(
        [int]$indices.Count,
        [int[]]$indices.ToArray(),
        [int[]]$rgbValues.ToArray())
    if (-not $ok) {
        $win32Error = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
        throw "SetSysColors failed with Win32 error $win32Error."
    }
}

function Test-NativeExplorerDarkModeSupported {
    $build = [Environment]::OSVersion.Version.Build
    # Windows 10 version 1809 (build 17763) introduced the supported File Explorer dark theme.
    if ($build -lt 17763) {
        throw "Native File Explorer dark mode requires Windows 10 build 17763 or newer. Detected build $build. No settings were changed."
    }
}

function Get-ConfigurationChanges {
    Test-NativeExplorerDarkModeSupported
    $changes = New-Object 'System.Collections.Generic.List[object]'

    $themePath = 'HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
    $dwmPath = 'HKCU\Software\Microsoft\Windows\DWM'
    $accentPath = 'HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent'

    # Keep Windows' native Explorer renderer and original visual style.
    # This palette changes supported accent slots only: black surfaces, white glyphs.
    $accentPalette = [byte[]]@(
        0xFF, 0xFF, 0xFF, 0xFF,
        0xFF, 0xFF, 0xFF, 0xFF,
        0x00, 0x00, 0x00, 0xFF,
        0xFF, 0xFF, 0xFF, 0xFF,
        0x00, 0x00, 0x00, 0xFF,
        0x00, 0x00, 0x00, 0xFF,
        0x00, 0x00, 0x00, 0xFF,
        0x00, 0x00, 0x00, 0xFF
    )

    foreach ($entry in @(
        [pscustomobject]@{ Path = $accentPath; Name = 'AccentColorMenu'; Kind = 'DWord'; Value = -16777216 },
        [pscustomobject]@{ Path = $accentPath; Name = 'StartColorMenu'; Kind = 'DWord'; Value = -16777216 },
        [pscustomobject]@{ Path = $accentPath; Name = 'AccentPalette'; Kind = 'Binary'; Value = $accentPalette }
    )) {
        $changes.Add($entry)
    }

    # Per-user dark mode: use Windows' supported native Explorer and app theme.
    foreach ($entry in @(
        [pscustomobject]@{ Path = $themePath; Name = 'AppsUseLightTheme'; Kind = 'DWord'; Value = 0 },
        [pscustomobject]@{ Path = $themePath; Name = 'SystemUsesLightTheme'; Kind = 'DWord'; Value = 0 },
        [pscustomobject]@{ Path = $themePath; Name = 'ColorPrevalence'; Kind = 'DWord'; Value = 1 },
        [pscustomobject]@{ Path = $themePath; Name = 'EnabledBlurBehind'; Kind = 'DWord'; Value = 0 },
        [pscustomobject]@{ Path = $themePath; Name = 'EnableTransparency'; Kind = 'DWord'; Value = 0 },
        [pscustomobject]@{ Path = $dwmPath; Name = 'ColorPrevalence'; Kind = 'DWord'; Value = 1 },
        [pscustomobject]@{ Path = $dwmPath; Name = 'AccentColor'; Kind = 'DWord'; Value = -16777216 },
        [pscustomobject]@{ Path = $dwmPath; Name = 'AccentColorInactive'; Kind = 'DWord'; Value = -16777216 },
        [pscustomobject]@{ Path = $dwmPath; Name = 'ColorizationColor'; Kind = 'DWord'; Value = -16777216 },
        [pscustomobject]@{ Path = $dwmPath; Name = 'ColorizationAfterglow'; Kind = 'DWord'; Value = -16777216 }
    )) {
        $changes.Add($entry)
    }

    return [pscustomobject]@{
        RegistryChanges = $changes.ToArray()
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

    # Remove only empty keys created by the preset, using each entry's original hive.
    # Any unrelated values or subkeys created later are retained.
    $createdPaths = @($Entries | Where-Object { -not $_.KeyExisted } | Select-Object -ExpandProperty Path -Unique | Sort-Object Length -Descending)
    foreach ($createdPath in $createdPaths) {
        $parts = Get-RegistryPathParts -Path $createdPath
        $key = $parts.Root.OpenSubKey($parts.SubPath, $false)
        if ($null -eq $key) { continue }
        try {
            $isEmpty = ($key.ValueCount -eq 0 -and $key.SubKeyCount -eq 0)
        }
        finally {
            $key.Close()
        }
        if ($isEmpty) {
            $lastSeparator = $parts.SubPath.LastIndexOf('\')
            if ($lastSeparator -ge 0) {
                $parentPath = $parts.SubPath.Substring(0, $lastSeparator)
                $leafName = $parts.SubPath.Substring($lastSeparator + 1)
                $parent = $parts.Root.OpenSubKey($parentPath, $true)
                if ($null -ne $parent) {
                    try { $parent.DeleteSubKey($leafName, $false) }
                    finally { $parent.Close() }
                }
            }
            else {
                $parts.Root.DeleteSubKey($parts.SubPath, $false)
            }
        }
    }
}

function Send-ThemeChange {
    $result = [IntPtr]::Zero
    $broadcast = [IntPtr]0xffff

    # Broadcast the color-table and immersive-theme changes, then notify top-level
    # windows that their non-client/theme metrics may need to be repainted.
    [void][FlashNoir.Native]::SendMessageTimeout(
        $broadcast, 0x001A, [IntPtr]::Zero, 'Control Panel\Colors', 0x0002, 3000, [ref]$result)
    [void][FlashNoir.Native]::SendMessageTimeout(
        $broadcast, 0x001A, [IntPtr]::Zero, 'ImmersiveColorSet', 0x0002, 3000, [ref]$result)
    [void][FlashNoir.Native]::SendMessageTimeout(
        $broadcast, 0x031A, [IntPtr]::Zero, $null, 0x0002, 3000, [ref]$result)
}

function Restore-Backup {
    if (-not (Test-Path -LiteralPath $script:BackupFile)) {
        throw "No FLASH Noir backup was found at '$script:BackupFile'."
    }

    $backup = Get-Content -LiteralPath $script:BackupFile -Raw | ConvertFrom-Json
    Restore-RegistrySnapshot -Entries @($backup.RegistryValues)

    # Version 2 and later snapshots include the original live COLORREF values.
    # Older v1 snapshots remain compatible and did not change the live palette.
    if ($null -ne $backup.PSObject.Properties['SystemColors']) {
        Set-SystemColors -Colors $backup.SystemColors
    }

    if ($null -ne $backup.NonClientFonts) {
        Set-NonClientFonts -Snapshot $backup.NonClientFonts
    }

    Send-ThemeChange
    $archive = Join-Path $script:DataRoot ('restored-{0}.json' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Move-Item -LiteralPath $script:BackupFile -Destination $archive -Force
    Write-Host '[SUCCESS] Original FLASH Noir settings were restored.' -ForegroundColor Green
    Write-Host "[INFO] Restore snapshot retained at: $archive"
}

function Save-ThemeBackup {
    param(
        [object]$Configuration,
        [object]$FontSnapshot
    )

    $systemColorSnapshot = Get-SystemColorSnapshot
    if (-not (Test-Path -LiteralPath $script:BackupFile)) {
        New-Item -ItemType Directory -Path $script:DataRoot -Force | Out-Null
        $backup = [ordered]@{
            Version = 3
            CreatedUtc = [DateTime]::UtcNow.ToString('o')
            RegistryValues = @($Configuration.RegistryChanges | ForEach-Object {
                Get-RegistrySnapshot -Path $_.Path -Name $_.Name
            })
            NonClientFonts = $FontSnapshot
            SystemColors = $systemColorSnapshot
        }
        Write-Host "[OK] Original settings backed up to: $script:BackupFile"
    }
    else {
        # Upgrade an existing v1 restore point without replacing its original
        # values. Only newly managed values are appended to that same snapshot.
        $backup = Get-Content -LiteralPath $script:BackupFile -Raw | ConvertFrom-Json
        $knownValues = @{}
        foreach ($entry in @($backup.RegistryValues)) {
            $knownValues[('{0}|{1}' -f $entry.Path, $entry.Name)] = $true
        }

        $additionalSnapshots = New-Object 'System.Collections.Generic.List[object]'
        foreach ($change in $Configuration.RegistryChanges) {
            $key = '{0}|{1}' -f $change.Path, $change.Name
            if (-not $knownValues.ContainsKey($key)) {
                $additionalSnapshots.Add((Get-RegistrySnapshot -Path $change.Path -Name $change.Name))
                $knownValues[$key] = $true
            }
        }

        $backup.RegistryValues = @($backup.RegistryValues) + @($additionalSnapshots.ToArray())
        $systemColorsProperty = $backup.PSObject.Properties['SystemColors']
        if ($null -eq $systemColorsProperty) {
            $backup | Add-Member -MemberType NoteProperty -Name SystemColors -Value $systemColorSnapshot
        }
        elseif ($null -eq $backup.SystemColors) {
            $backup.SystemColors = $systemColorSnapshot
        }

        $nonClientFontsProperty = $backup.PSObject.Properties['NonClientFonts']
        if ($null -ne $FontSnapshot -and ($null -eq $nonClientFontsProperty -or $null -eq $backup.NonClientFonts)) {
            if ($null -eq $nonClientFontsProperty) {
                $backup | Add-Member -MemberType NoteProperty -Name NonClientFonts -Value $FontSnapshot
            }
            else {
                $backup.NonClientFonts = $FontSnapshot
            }
        }
        $backup.Version = 3
        Write-Host '[INFO] Existing FLASH Noir restore point was safely upgraded with newly managed settings.'
    }

    $temporaryBackup = "$script:BackupFile.tmp"
    $backup | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $temporaryBackup -Encoding UTF8
    Move-Item -LiteralPath $temporaryBackup -Destination $script:BackupFile -Force
}

function Restart-Explorer {
    $explorerPath = Join-Path $env:WINDIR 'explorer.exe'
    if (-not (Test-Path -LiteralPath $explorerPath -PathType Leaf)) {
        Write-Warning "Explorer executable was not found at '$explorerPath'; restart was skipped."
        return $false
    }

    try {
        # Stop every existing Explorer process so stale shell surfaces are unloaded.
        # Windows may automatically start a replacement shell; detect that below.
        $existingProcesses = @(Get-Process -Name 'explorer' -ErrorAction SilentlyContinue)
        $existingIds = @($existingProcesses | ForEach-Object { [int]$_.Id })
        foreach ($processId in $existingIds) {
            Stop-Process -Id $processId -Force -ErrorAction Stop
        }

        if ($existingIds.Count -gt 0) {
            $deadline = (Get-Date).AddSeconds(5)
            $stillRunning = $true
            do {
                $stillRunning = $false
                foreach ($processId in $existingIds) {
                    if (Get-Process -Id $processId -ErrorAction SilentlyContinue) {
                        $stillRunning = $true
                        break
                    }
                }
                if ($stillRunning) {
                    Start-Sleep -Milliseconds 100
                }
            } while ($stillRunning -and (Get-Date) -lt $deadline)

            if ($stillRunning) {
                throw 'The previous Explorer process did not exit within five seconds.'
            }
        }

        # Do not start a second shell if Windows already restarted Explorer itself.
        $activeProcesses = @(Get-Process -Name 'explorer' -ErrorAction SilentlyContinue)
        if ($activeProcesses.Count -eq 0) {
            Start-Process -FilePath $explorerPath -ErrorAction Stop | Out-Null
        }

        Write-Host '[SUCCESS] Windows Explorer was restarted to refresh the theme.' -ForegroundColor Green
        return $true
    }
    catch {
        Write-Warning "The theme settings were applied, but Explorer could not be restarted automatically: $($_.Exception.Message)"
        return $false
    }
}

function Apply-Theme {
    # Old FLASH Noir releases changed system COLORREFs, fonts, HKU\.DEFAULT and
    # HKLM logon policy. Restore that complete snapshot before taking a clean,
    # per-user baseline for the native Windows dark theme.
    $recoveredPrevious = $false
    if (Test-Path -LiteralPath $script:BackupFile) {
        Write-Host '[RECOVERY] Restoring the previous FLASH Noir snapshot before applying native dark mode...' -ForegroundColor Yellow
        Restore-Backup
        $recoveredPrevious = $true
    }

    $configuration = Get-ConfigurationChanges
    Save-ThemeBackup -Configuration $configuration -FontSnapshot $null

    try {
        foreach ($change in $configuration.RegistryChanges) {
            Set-RegistryValue -Path $change.Path -Name $change.Name -Kind $change.Kind -Value $change.Value
        }

        # Deliberately do not call SetSysColors or SPI_SETNONCLIENTMETRICS here.
        # Windows keeps its native color table, fonts, classic dialogs and controls.
        Send-ThemeChange
        Write-Host '[INFO] Restarting Explorer to refresh the native dark theme; open Explorer windows will close.' -ForegroundColor Cyan
        Restart-Explorer | Out-Null
        Write-Host '[SUCCESS] Native Windows dark mode was applied.' -ForegroundColor Green
        if ($recoveredPrevious) {
            Write-Host '[INFO] Previous FLASH Noir system colors, fonts, .DEFAULT and logon policies were restored before this apply.'
        }
        else {
            Write-Host '[INFO] No previous FLASH Noir restore snapshot was present; this was a clean first apply.'
        }
        Write-Host '[INFO] Scope: current Windows user; native Explorer/app dark mode with black accent surfaces and white glyphs.'
        Write-Host '[INFO] No machine-wide theme, classic system-color table, console palette, non-client fonts, logon policy or lock-screen setting was changed.'
        Write-Host '[INFO] Windows 10 File Explorer uses its built-in dark visual style; some surfaces intentionally use dark shades rather than pure #000000.'
        Write-Host '[INFO] Close and reopen File Explorer, or sign out and back in, to refresh all shell surfaces.'
        Write-Host '[INFO] Run WindowsNoirTheme.bat RESTORE to return to the saved pre-FLASH appearance.'
    }
    catch {
        Write-Warning "Apply failed; restoring the clean baseline. $($_.Exception.Message)"
        $backup = Get-Content -LiteralPath $script:BackupFile -Raw | ConvertFrom-Json
        Restore-RegistrySnapshot -Entries @($backup.RegistryValues)
        if ($null -ne $backup.PSObject.Properties['SystemColors']) {
            Set-SystemColors -Colors $backup.SystemColors
        }
        if ($null -ne $backup.NonClientFonts) {
            Set-NonClientFonts -Snapshot $backup.NonClientFonts
        }
        Send-ThemeChange
        throw
    }
}

try {
    if ($ValidateOnly) {
        $configuration = Get-ConfigurationChanges
        $changeCount = @($configuration.RegistryChanges).Count
        if ($changeCount -eq 0) {
            throw 'The FLASH Noir configuration builder returned no registry changes.'
        }

        # Resolve every target hive/subkey without writing to the registry.
        $seenHives = @{}
        foreach ($change in $configuration.RegistryChanges) {
            $parts = Get-RegistryPathParts -Path $change.Path
            if ($null -eq $parts.Root -or [string]::IsNullOrWhiteSpace($parts.SubPath)) {
                throw "Invalid registry target generated for '$($change.Path)'."
            }
            $seenHives[$parts.Hive] = $true
        }
        if (-not $seenHives.ContainsKey('HKCU')) {
            throw 'The FLASH Noir native dark-mode configuration must target HKCU.'
        }
        foreach ($forbiddenHive in @('HKU', 'HKLM')) {
            if ($seenHives.ContainsKey($forbiddenHive)) {
                throw "The new FLASH Noir native dark-mode preset must not write to $forbiddenHive."
            }
        }

        Write-Host "[PASS] FLASH Noir native dark-mode smoke test completed ($changeCount current-user registry changes; no machine or default-profile writes)." -ForegroundColor Green
        exit 0
    }

    if ($Restore -and -not (Test-Path -LiteralPath $script:BackupFile)) {
        throw "No FLASH Noir backup was found at '$script:BackupFile'."
    }

    $needsElevation = $Restore -or (Test-Path -LiteralPath $script:BackupFile)
    if ($needsElevation -and -not (Test-IsAdministrator)) {
        Invoke-ElevatedRelaunch -Restore:$Restore
    }

    if ($Restore) {
        Restore-Backup
        Write-Host '[INFO] Restarting Explorer to refresh the restored appearance; open Explorer windows will close.' -ForegroundColor Cyan
        Restart-Explorer | Out-Null
    }
    else {
        Write-Host 'FLASH NOIR - native Windows dark appearance' -ForegroundColor White
        Write-Host 'Scope: current Windows user; native dark-mode settings only.'
        Write-Host 'No drivers, services, system files, protected fonts, wallpaper, or Explorer binaries are modified.'
        Apply-Theme
    }
    exit 0
}
catch {
    $failure = $_
    Write-Host "[FATAL] $($failure.Exception.Message)" -ForegroundColor Red
    if ($null -ne $failure.InvocationInfo) {
        Write-Host ("[LOCATION] {0}:{1}" -f $failure.InvocationInfo.ScriptName, $failure.InvocationInfo.ScriptLineNumber) -ForegroundColor Yellow
        if (-not [string]::IsNullOrWhiteSpace($failure.InvocationInfo.Line)) {
            Write-Host ("[SOURCE] {0}" -f $failure.InvocationInfo.Line.Trim()) -ForegroundColor DarkGray
        }
    }
    if (-not [string]::IsNullOrWhiteSpace($failure.ScriptStackTrace)) {
        Write-Host "[STACK] $($failure.ScriptStackTrace)" -ForegroundColor DarkGray
    }
    exit 1
}
