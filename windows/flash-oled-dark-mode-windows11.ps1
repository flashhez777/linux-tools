#requires -Version 5.1
<#
.SYNOPSIS
  FLASH Elliot Workstation OLED Pitch-Black profile for Windows 11.

.DESCRIPTION
  Applies a reversible, per-user dark interface, teal accent, reduced
  transparency, reduced window animation and a generated OLED wallpaper.
  The script never disables Defender, Windows Update, UAC, Secure Boot or
  other Windows security controls. It does not replace Explorer or Start.

.EXAMPLE
  .\flash-oled-dark-mode-windows11.ps1 -Action Apply

.EXAMPLE
  .\flash-oled-dark-mode-windows11.ps1 -Action Restore
#>
[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param(
    [ValidateSet('Apply', 'Status', 'Restore')]
    [string]$Action = 'Apply',

    [switch]$NoWallpaper
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$StateRoot = Join-Path $env:LOCALAPPDATA 'FLASH\Elliot-Workstation'
$StateFile = Join-Path $StateRoot 'original-state.json'
$WallpaperFile = Join-Path $StateRoot 'FLASH-Elliot-OLED.jpg'
$AccentBgr = [uint32]0xFFC0E500 # #00E5C0, encoded as Windows BGR DWORD.

$RegistryTargets = @(
    @{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'; Name = 'AppsUseLightTheme' },
    @{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'; Name = 'SystemUsesLightTheme' },
    @{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'; Name = 'EnableTransparency' },
    @{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'; Name = 'ColorPrevalence' },
    @{ Path = 'HKCU:\Software\Microsoft\Windows\DWM'; Name = 'AccentColor' },
    @{ Path = 'HKCU:\Software\Microsoft\Windows\DWM'; Name = 'ColorPrevalence' },
    @{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent'; Name = 'AccentColorMenu' },
    @{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent'; Name = 'StartColorMenu' },
    @{ Path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent'; Name = 'AccentPalette' },
    @{ Path = 'HKCU:\Control Panel\Desktop'; Name = 'Wallpaper' },
    @{ Path = 'HKCU:\Control Panel\Desktop'; Name = 'WallpaperStyle' },
    @{ Path = 'HKCU:\Control Panel\Desktop'; Name = 'TileWallpaper' },
    @{ Path = 'HKCU:\Control Panel\Desktop'; Name = 'AutoColorization' },
    @{ Path = 'HKCU:\Control Panel\Desktop\WindowMetrics'; Name = 'MinAnimate' }
)

function Write-FlashInfo {
    param([Parameter(Mandatory)][string]$Message)
    Write-Host "[FLASH][INFO] $Message" -ForegroundColor Cyan
}

function Write-FlashWarning {
    param([Parameter(Mandatory)][string]$Message)
    Write-Warning "[FLASH][WARN] $Message"
}

function Assert-Windows11 {
    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    $build = [int]$os.BuildNumber
    if ($build -lt 22000) {
        throw "Windows 11 or later is required. Detected build $build."
    }
}

function Get-RegistrySnapshot {
    $snapshots = [System.Collections.Generic.List[object]]::new()

    foreach ($target in $RegistryTargets) {
        $path = [string]$target.Path
        $name = [string]$target.Name
        $keyExists = Test-Path -LiteralPath $path
        $valueExists = $false
        $value = $null
        $kind = $null

        if ($keyExists) {
            $key = Get-Item -LiteralPath $path
            if ($key.GetValueNames() -contains $name) {
                $valueExists = $true
                $value = $key.GetValue(
                    $name,
                    $null,
                    [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
                )
                $kind = $key.GetValueKind($name).ToString()
            }
        }

        $snapshots.Add([pscustomobject]@{
            Path        = $path
            Name        = $name
            KeyExists   = [bool]$keyExists
            ValueExists = [bool]$valueExists
            Kind        = $kind
            Value       = $value
        })
    }

    return $snapshots.ToArray()
}

function Save-OriginalState {
    if (Test-Path -LiteralPath $StateFile) {
        Write-FlashInfo "The first-run Windows registry snapshot already exists; it will not be overwritten."
        return
    }

    New-Item -ItemType Directory -Path $StateRoot -Force | Out-Null
    $state = [pscustomobject]@{
        Version            = 1
        CapturedAt         = (Get-Date).ToString('o')
        Registry           = @(Get-RegistrySnapshot)
        GeneratedWallpaper = $WallpaperFile
    }
    $state | ConvertTo-Json -Depth 10 |
        Set-Content -LiteralPath $StateFile -Encoding UTF8
    Write-FlashInfo "Saved original per-user theme and wallpaper settings to $StateFile"
}

function Set-RegistryValue {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)]$Value,
        [Parameter(Mandatory)][Microsoft.Win32.RegistryValueKind]$Kind
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        New-Item -Path $Path -Force | Out-Null
    }
    New-ItemProperty -LiteralPath $Path -Name $Name -Value $Value -PropertyType $Kind -Force |
        Out-Null
}

function Restore-OriginalState {
    if (-not (Test-Path -LiteralPath $StateFile)) {
        Write-FlashWarning "No FLASH first-run state exists. Nothing was restored."
        return
    }

    $state = Get-Content -LiteralPath $StateFile -Raw | ConvertFrom-Json
    foreach ($entry in $state.Registry) {
        $path = [string]$entry.Path
        $name = [string]$entry.Name
        $keyExists = [bool]$entry.KeyExists
        $valueExists = [bool]$entry.ValueExists

        if ($keyExists -and $valueExists) {
            $kind = [Microsoft.Win32.RegistryValueKind]([string]$entry.Kind)
            $value = $entry.Value
            if ($kind -eq [Microsoft.Win32.RegistryValueKind]::Binary) {
                $value = [byte[]]@($entry.Value | ForEach-Object { [byte]$_ })
            }
            elseif ($kind -eq [Microsoft.Win32.RegistryValueKind]::MultiString) {
                $value = [string[]]@($entry.Value)
            }
            Set-RegistryValue -Path $path -Name $name -Value $value -Kind $kind
        }
        elseif ($keyExists -and -not $valueExists) {
            if (Test-Path -LiteralPath $path) {
                Remove-ItemProperty -LiteralPath $path -Name $name -ErrorAction SilentlyContinue
            }
        }
        elseif (-not $keyExists -and (Test-Path -LiteralPath $path)) {
            Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
        }
    }

    $originalWallpaper = $null
    $wallpaperEntry = $state.Registry |
        Where-Object { $_.Path -eq 'HKCU:\Control Panel\Desktop' -and $_.Name -eq 'Wallpaper' } |
        Select-Object -First 1
    if ($wallpaperEntry -and $wallpaperEntry.ValueExists) {
        $originalWallpaper = [string]$wallpaperEntry.Value
    }

    if (-not [string]::IsNullOrWhiteSpace($originalWallpaper) -and
        (Test-Path -LiteralPath $originalWallpaper)) {
        Set-DesktopWallpaper -Path $originalWallpaper
    }

    if (Test-Path -LiteralPath $WallpaperFile) {
        Remove-Item -LiteralPath $WallpaperFile -Force
    }
    Remove-Item -LiteralPath $StateFile -Force
    Write-FlashInfo "Original Windows 11 personalization values restored."
}

function New-OledWallpaper {
    New-Item -ItemType Directory -Path $StateRoot -Force | Out-Null
    Add-Type -AssemblyName System.Drawing

    $bitmap = [System.Drawing.Bitmap]::new(3840, 2160)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $gridPen = [System.Drawing.Pen]::new(
        [System.Drawing.Color]::FromArgb(7, 0, 229, 192), 1
    )
    $tealPen = [System.Drawing.Pen]::new(
        [System.Drawing.Color]::FromArgb(42, 0, 229, 192), 3
    )
    $bluePen = [System.Drawing.Pen]::new(
        [System.Drawing.Color]::FromArgb(30, 96, 165, 250), 2
    )
    $labelBrush = [System.Drawing.SolidBrush]::new(
        [System.Drawing.Color]::FromArgb(34, 242, 245, 250)
    )
    $mutedBrush = [System.Drawing.SolidBrush]::new(
        [System.Drawing.Color]::FromArgb(26, 0, 229, 192)
    )
    $titleFont = [System.Drawing.Font]::new('Consolas', 23, [System.Drawing.FontStyle]::Bold)
    $smallFont = [System.Drawing.Font]::new('Consolas', 13, [System.Drawing.FontStyle]::Regular)

    try {
        $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $graphics.Clear([System.Drawing.Color]::Black)

        for ($x = 0; $x -lt 3840; $x += 112) {
            $graphics.DrawLine($gridPen, $x, 0, $x, 2160)
        }
        for ($y = 0; $y -lt 2160; $y += 112) {
            $graphics.DrawLine($gridPen, 0, $y, 3840, $y)
        }

        $upperRight = [System.Drawing.Point[]]@(
            [System.Drawing.Point]::new(2580, 0),
            [System.Drawing.Point]::new(2860, 0),
            [System.Drawing.Point]::new(3030, 170),
            [System.Drawing.Point]::new(3310, 170),
            [System.Drawing.Point]::new(3460, 320),
            [System.Drawing.Point]::new(3840, 320)
        )
        $lowerLeft = [System.Drawing.Point[]]@(
            [System.Drawing.Point]::new(0, 1370),
            [System.Drawing.Point]::new(240, 1370),
            [System.Drawing.Point]::new(380, 1510),
            [System.Drawing.Point]::new(650, 1510),
            [System.Drawing.Point]::new(790, 1650),
            [System.Drawing.Point]::new(1100, 1650)
        )
        $graphics.DrawLines($tealPen, $upperRight)
        $graphics.DrawLines($bluePen, $lowerLeft)

        $graphics.DrawEllipse($tealPen, 300, 1500, 420, 420)
        $graphics.DrawEllipse($gridPen, 276, 1476, 468, 468)
        $graphics.DrawLine($gridPen, 510, 1460, 510, 1960)
        $graphics.DrawLine($gridPen, 260, 1710, 760, 1710)

        $graphics.DrawString('FLASH / ELLIOT WORKSTATION', $titleFont, $labelBrush, 160, 130)
        $graphics.DrawString('SYSTEM   DISPLAY   DEVICES   NETWORK   PERFORMANCE', $smallFont, $mutedBrush, 164, 180)
        $graphics.DrawString('OLED / PITCH BLACK / SESSION READY', $smallFont, $mutedBrush, 164, 2070)

        $bitmap.Save($WallpaperFile, [System.Drawing.Imaging.ImageFormat]::Jpeg)
    }
    finally {
        $gridPen.Dispose()
        $tealPen.Dispose()
        $bluePen.Dispose()
        $labelBrush.Dispose()
        $mutedBrush.Dispose()
        $titleFont.Dispose()
        $smallFont.Dispose()
        $graphics.Dispose()
        $bitmap.Dispose()
    }
    return $WallpaperFile
}

function Set-DesktopWallpaper {
    param([Parameter(Mandatory)][string]$Path)

    if (-not ('FlashElliot.User32' -as [type])) {
        Add-Type -Namespace FlashElliot -Name User32 -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode, SetLastError = true)]
public static extern bool SystemParametersInfo(uint action, uint param, string path, uint flags);
'@
    }

    $ok = [FlashElliot.User32]::SystemParametersInfo(20, 0, $Path, 3)
    if (-not $ok) {
        $code = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
        throw "Windows rejected the wallpaper update (Win32 error $code)."
    }
}

function Notify-ThemeChange {
    # WM_SETTINGCHANGE: ask the current shell to refresh the ImmersiveColorSet.
    if (-not ('FlashElliot.Broadcast' -as [type])) {
        Add-Type -Namespace FlashElliot -Name Broadcast -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Auto, SetLastError = true)]
public static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint message, IntPtr wParam, string lParam, uint flags, uint timeout, out IntPtr result);
'@
    }
    $ignored = [IntPtr]::Zero
    [void][FlashElliot.Broadcast]::SendMessageTimeout(
        [IntPtr]::new(-1), 0x001A, [IntPtr]::Zero, 'ImmersiveColorSet',
        0x0002, 3000, [ref]$ignored
    )
}

function Apply-WorkstationTheme {
    Assert-Windows11
    if (-not $PSCmdlet.ShouldProcess('Current-user Windows 11 appearance', 'Apply FLASH Elliot OLED profile')) {
        return
    }

    Save-OriginalState

    $personalize = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
    $dwm = 'HKCU:\Software\Microsoft\Windows\DWM'
    $accent = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent'
    $desktop = 'HKCU:\Control Panel\Desktop'
    $windowMetrics = 'HKCU:\Control Panel\Desktop\WindowMetrics'

    Set-RegistryValue $personalize 'AppsUseLightTheme' 0 ([Microsoft.Win32.RegistryValueKind]::DWord)
    Set-RegistryValue $personalize 'SystemUsesLightTheme' 0 ([Microsoft.Win32.RegistryValueKind]::DWord)
    Set-RegistryValue $personalize 'EnableTransparency' 0 ([Microsoft.Win32.RegistryValueKind]::DWord)
    Set-RegistryValue $personalize 'ColorPrevalence' 1 ([Microsoft.Win32.RegistryValueKind]::DWord)

    Set-RegistryValue $dwm 'AccentColor' $AccentBgr ([Microsoft.Win32.RegistryValueKind]::DWord)
    Set-RegistryValue $dwm 'ColorPrevalence' 1 ([Microsoft.Win32.RegistryValueKind]::DWord)
    Set-RegistryValue $accent 'AccentColorMenu' $AccentBgr ([Microsoft.Win32.RegistryValueKind]::DWord)
    Set-RegistryValue $accent 'StartColorMenu' $AccentBgr ([Microsoft.Win32.RegistryValueKind]::DWord)
    Set-RegistryValue $desktop 'AutoColorization' 0 ([Microsoft.Win32.RegistryValueKind]::DWord)
    Set-RegistryValue $windowMetrics 'MinAnimate' '0' ([Microsoft.Win32.RegistryValueKind]::String)

    if (-not $NoWallpaper) {
        $wallpaper = New-OledWallpaper
        Set-DesktopWallpaper -Path $wallpaper
    }

    Notify-ThemeChange
    Write-FlashInfo 'Windows 11 dark mode, electric-teal accent and solid OLED wallpaper applied.'
    Write-FlashInfo 'Explorer, Start, Windows Update, Defender and UAC remain stock and enabled.'
}

function Show-WorkstationStatus {
    Assert-Windows11
    $personalize = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
    $appsDark = (Get-ItemProperty -LiteralPath $personalize -Name AppsUseLightTheme -ErrorAction SilentlyContinue).AppsUseLightTheme
    $systemDark = (Get-ItemProperty -LiteralPath $personalize -Name SystemUsesLightTheme -ErrorAction SilentlyContinue).SystemUsesLightTheme
    $transparency = (Get-ItemProperty -LiteralPath $personalize -Name EnableTransparency -ErrorAction SilentlyContinue).EnableTransparency
    [pscustomobject]@{
        Profile             = 'FLASH Elliot Workstation / OLED Pitch Black'
        WindowsBuild        = (Get-CimInstance Win32_OperatingSystem).BuildNumber
        AppsDarkMode        = ($appsDark -eq 0)
        SystemDarkMode      = ($systemDark -eq 0)
        TransparencyEnabled = ($transparency -eq 1)
        WallpaperPresent    = (Test-Path -LiteralPath $WallpaperFile)
        BackupPresent       = (Test-Path -LiteralPath $StateFile)
        AccentColor         = '#00E5C0'
    } | Format-List
}

switch ($Action) {
    'Apply'   { Apply-WorkstationTheme }
    'Status'  { Show-WorkstationStatus }
    'Restore' {
        Assert-Windows11
        if ($PSCmdlet.ShouldProcess('Current-user Windows 11 appearance', 'Restore original FLASH snapshot')) {
            Restore-OriginalState
            Notify-ThemeChange
        }
    }
}
