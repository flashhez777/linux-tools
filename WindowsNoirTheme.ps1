[CmdletBinding()]
param(
    [switch]$Restore,
    [switch]$ValidateOnly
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
    Add-Type -AssemblyName System.Drawing -ErrorAction Stop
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

    Write-Host '[INFO] FLASH Noir needs administrator access for the system logon and .DEFAULT profile. Requesting UAC elevation...' -ForegroundColor Cyan
    $child = Start-Process -FilePath $hostPath -ArgumentList $arguments -Verb RunAs -Wait -PassThru
    exit [int]$child.ExitCode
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

function Get-ConfigurationChanges {
    $changes = New-Object 'System.Collections.Generic.List[object]'

    $themePath = 'HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
    $dwmPath = 'HKCU\Software\Microsoft\Windows\DWM'
    $defaultDwmPath = 'HKU\.DEFAULT\Software\Microsoft\Windows\DWM'

    # FLASH Noir removes every AveYo gray accent and uses a strict black/white
    # palette: black for every shell surface, white for readable accent glyphs.
    $accentPalette = [byte[]]@(
        0xB0, 0xB2, 0xB4, 0xFF,
        0xCC, 0xCE, 0xD0, 0xFF,
        0x00, 0x00, 0x00, 0xFF,
        0x90, 0x92, 0x94, 0xFF,
        0x00, 0x00, 0x00, 0xFF,
        0x00, 0x00, 0x00, 0xFF,
        0x00, 0x00, 0x00, 0xFF,
        0x00, 0x00, 0x00, 0xFF
    )
    $accentPaths = @(
        'HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent',
        'HKU\.DEFAULT\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent'
    )
    foreach ($path in $accentPaths) {
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'AccentColorMenu'; Kind = 'DWord'; Value = -16777216 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'StartColorMenu'; Kind = 'DWord'; Value = -16777216 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'AccentPalette'; Kind = 'Binary'; Value = $accentPalette })
    }

    # Windows 10/11 app and system dark mode, shown accent color, and opaque shell.
    $personalizePaths = @(
        $themePath,
        'HKU\.DEFAULT\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
    )
    foreach ($path in $personalizePaths) {
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'AppsUseLightTheme'; Kind = 'DWord'; Value = 0 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'SystemUsesLightTheme'; Kind = 'DWord'; Value = 0 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'ColorPrevalence'; Kind = 'DWord'; Value = 1 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'EnabledBlurBehind'; Kind = 'DWord'; Value = 0 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'EnableTransparency'; Kind = 'DWord'; Value = 0 })
    }

    # Use absolute OLED black for active and inactive DWM title bars in both
    # the signed-in user and the system (.DEFAULT) profile.
    $accentColor = -16777216         # FF000000
    $inactiveAccentColor = -16777216 # FF000000
    foreach ($path in @($dwmPath, $defaultDwmPath)) {
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'ColorPrevalence'; Kind = 'DWord'; Value = 1 })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'AccentColor'; Kind = 'DWord'; Value = $accentColor })
        $changes.Add([pscustomobject]@{ Path = $path; Name = 'AccentColorInactive'; Kind = 'DWord'; Value = $inactiveAccentColor })
    }
    $changes.Add([pscustomobject]@{ Path = $dwmPath; Name = 'ColorizationColor'; Kind = 'DWord'; Value = $accentColor })
    $changes.Add([pscustomobject]@{ Path = $dwmPath; Name = 'ColorizationAfterglow'; Kind = 'DWord'; Value = $accentColor })

    # Strict black/white classic colors. The gray values in the source preset
    # (Hilight, HotTrackingColor and MenuHilight) are deliberately removed.
    $systemColors = [ordered]@{
        ScrollBar = '0 0 0'
        Background = '0 0 0'
        ActiveTitle = '0 0 0'
        InactiveTitle = '0 0 0'
        Menu = '0 0 0'
        Window = '0 0 0'
        WindowFrame = '0 0 0'
        MenuText = '255 255 255'
        WindowText = '255 255 255'
        TitleText = '255 255 255'
        ActiveBorder = '0 0 0'
        InactiveBorder = '0 0 0'
        AppWorkspace = '0 0 0'
        Hilight = '84 86 88'
        HilightText = '255 255 255'
        BtnFace = '0 0 0'
        BtnShadow = '0 0 0'
        GrayText = '255 255 255'
        BtnText = '255 255 255'
        InactiveTitleText = '255 255 255'
        BtnHilight = '0 0 0'
        '3DDkShadow' = '0 0 0'
        '3DLight' = '0 0 0'
        InfoText = '255 255 255'
        InfoWindow = '0 0 0'
        HotTrackingColor = '144 146 148'
        GradientActiveTitle = '0 0 0'
        GradientInactiveTitle = '0 0 0'
        MenuHilight = '204 206 208'
        MenuBar = '0 0 0'
    }

    foreach ($path in @('HKCU\Control Panel\Colors', 'HKU\.DEFAULT\Control Panel\Colors')) {
        foreach ($entry in $systemColors.GetEnumerator()) {
            $changes.Add([pscustomobject]@{
                Path = $path
                Name = $entry.Key
                Kind = 'String'
                Value = [string]$entry.Value
            })
        }
    }

    # Apply AveYo's black Winlogon/Ctrl+Alt+Del surfaces while preserving the
    # normal lock-screen flow; only its backing colors are changed.
    $winlogonPath = 'HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
    $systemPolicyPath = 'HKLM\SOFTWARE\Policies\Microsoft\Windows\System'
    $personalizationPolicyPath = 'HKLM\SOFTWARE\Policies\Microsoft\Windows\Personalization'
    $changes.Add([pscustomobject]@{ Path = $winlogonPath; Name = 'Background'; Kind = 'String'; Value = '0 0 0' })
    $changes.Add([pscustomobject]@{ Path = $systemPolicyPath; Name = 'DisableAcrylicBackgroundOnLogon'; Kind = 'DWord'; Value = 1 })
    $changes.Add([pscustomobject]@{ Path = $systemPolicyPath; Name = 'DisableLogonBackgroundImage'; Kind = 'DWord'; Value = 1 })
    $changes.Add([pscustomobject]@{ Path = $personalizationPolicyPath; Name = 'PersonalColors_Background'; Kind = 'String'; Value = '#000000' })
    $changes.Add([pscustomobject]@{ Path = $personalizationPolicyPath; Name = 'PersonalColors_Accent'; Kind = 'String'; Value = '#000000' })
    # Match the uploaded AveYo preset: disable the Windows lock-screen surface.
    $changes.Add([pscustomobject]@{ Path = $personalizationPolicyPath; Name = 'NoLockScreen'; Kind = 'DWord'; Value = 1 })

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
            # Console palette remains strict black/white; shell accent grays are separate.
            $paletteValue = if ($index -eq 0) { 0x000000 } else { 0xFFFFFF }
            $paletteName = 'ColorTable{0:D2}' -f $index
            $changes.Add([pscustomobject]@{ Path = $path; Name = $paletteName; Kind = 'DWord'; Value = $paletteValue })
        }
    }

    $shellFace = $null
    foreach ($candidate in @('Segoe UI Variable Text', 'Segoe UI Variable', 'Segoe UI')) {
        if ($fontNames -contains $candidate) {
            $shellFace = $candidate
            break
        }
    }

    return [pscustomobject]@{
        # Avoid @($changes): Windows PowerShell 5.1 can throw 'Argument types do not match'
        # when an array subexpression wraps a New-Object List[object].
        RegistryChanges = $changes.ToArray()
        SystemColors = $systemColors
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

function Apply-Theme {
    $configuration = Get-ConfigurationChanges
    $fontSnapshot = $null
    try {
        $fontSnapshot = Get-NonClientFontSnapshot
    }
    catch {
        Write-Warning "Windows non-client font metrics are unavailable; the current UI font will be left unchanged. $($_.Exception.Message)"
    }

    Save-ThemeBackup -Configuration $configuration -FontSnapshot $fontSnapshot

    try {
        foreach ($change in $configuration.RegistryChanges) {
            Set-RegistryValue -Path $change.Path -Name $change.Name -Kind $change.Kind -Value $change.Value
        }

        Set-SystemColors -Colors $configuration.SystemColors

        if (-not [string]::IsNullOrWhiteSpace($configuration.ShellFont)) {
            Set-NonClientFonts -FaceName $configuration.ShellFont
            Write-Host "[OK] Windows non-client font: $($configuration.ShellFont)"
        }
        else {
            Write-Warning 'No supported Segoe UI family font was detected. Existing Windows UI fonts were preserved.'
        }

        Send-ThemeChange
        Write-Host '[SUCCESS] FLASH Noir full-window OLED appearance was applied.' -ForegroundColor Green
        Write-Host '[INFO] Scope: current Windows user; dark apps/system shell, graphite title bars, classic windows, menus, buttons and dialogs.'
        Write-Host '[INFO] Legacy system colors are updated live; console windows use a 16-step grayscale palette.'
        Write-Host '[INFO] Some applications draw their own UI and may require their in-app dark-mode setting.'
        Write-Host '[INFO] Sign out and back in to refresh the shell and sign-in surfaces.'
        Write-Host '[INFO] AveYo NoLockScreen policy is enabled; Windows may honor it differently by edition/build.'
        Write-Host '[INFO] Run this BAT with the argument RESTORE to undo the preset.'
    }
    catch {
        Write-Warning "Apply failed; restoring the captured settings. $($_.Exception.Message)"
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
        foreach ($requiredHive in @('HKCU', 'HKU', 'HKLM')) {
            if (-not $seenHives.ContainsKey($requiredHive)) {
                throw "The FLASH Noir configuration does not include required hive $requiredHive."
            }
        }

        Write-Host "[PASS] FLASH Noir configuration runtime smoke test completed ($changeCount registry changes across HKCU, HKU and HKLM)." -ForegroundColor Green
        exit 0
    }

    if (-not (Test-IsAdministrator)) {
        Invoke-ElevatedRelaunch -Restore:$Restore
    }

    if ($Restore) {
        Restore-Backup
    }
    else {
        Write-Host 'FLASH NOIR - full-window OLED appearance' -ForegroundColor White
        Write-Host 'Scope: current user plus system shell/logon settings; UAC elevation is requested automatically.'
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
