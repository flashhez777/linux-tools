[CmdletBinding()]
param(
    [ValidateSet('Apply', 'Status', 'Restore', 'Launcher')]
    [string]$Mode = 'Apply',
    [string]$Serial = '',
    [switch]$SkipLauncher,
    [switch]$SkipWallpaper
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

if ($env:OS -ne 'Windows_NT') {
    throw 'This installer must run from Windows 10/11 PowerShell. It does not run inside Termux.'
}
if ($PSVersionTable.PSVersion.Major -lt 5) {
    throw 'Windows PowerShell 5.1 or PowerShell 7 is required.'
}

$script:AppRoot = Join-Path $env:LOCALAPPDATA 'FLASH\Windows10Android'
$script:PlatformToolsRoot = Join-Path $script:AppRoot 'platform-tools'
$script:Adb = $null
$script:Serial = $Serial
$script:Device = $null
$script:BackupPath = $null
$script:SquareHomePackage = 'com.ss.squarehome2'
$script:SquareHomeStoreUri = 'market://details?id=com.ss.squarehome2'
$script:PlatformToolsUrl = 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip'

function Write-Info {
    param([string]$Message)
    Write-Host "[INFO] $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "[ OK ] $Message" -ForegroundColor Green
}

function Write-Warn {
    param([string]$Message)
    Write-Host "[WARN] $Message" -ForegroundColor Yellow
}

function Invoke-External {
    param(
        [Parameter(Mandatory = $true)][string]$File,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [switch]$AllowFailure
    )

    $output = @(& $File @Arguments 2>&1)
    $exitCode = $LASTEXITCODE
    $text = ($output | ForEach-Object { $_.ToString() }) -join [Environment]::NewLine
    if ($exitCode -ne 0 -and -not $AllowFailure) {
        throw ("{0} {1} failed with exit code {2}. {3}" -f $File, ($Arguments -join ' '), $exitCode, $text)
    }
    return $text
}

function Ensure-PlatformTools {
    New-Item -ItemType Directory -Force -Path $script:AppRoot | Out-Null
    $found = Get-Command adb.exe -ErrorAction SilentlyContinue
    if ($found) {
        $script:Adb = $found.Source
        Write-Info "Using existing ADB: $($script:Adb)"
        return
    }

    $adbPath = Join-Path $script:PlatformToolsRoot 'adb.exe'
    if (-not (Test-Path -LiteralPath $adbPath -PathType Leaf)) {
        $archive = Join-Path $script:AppRoot 'platform-tools-latest-windows.zip'
        $extractRoot = Join-Path $script:AppRoot ('extract-' + [Guid]::NewGuid().ToString('N'))
        $oldProtocol = [Net.ServicePointManager]::SecurityProtocol
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Write-Info 'Downloading official Google Android SDK Platform-Tools for Windows...'
            Invoke-WebRequest -Uri $script:PlatformToolsUrl -OutFile $archive -UseBasicParsing | Out-Null

            Add-Type -AssemblyName System.IO.Compression.FileSystem
            $zip = [IO.Compression.ZipFile]::OpenRead($archive)
            try {
                foreach ($entry in $zip.Entries) {
                    $entryName = $entry.FullName.Replace('\', '/')
                    if ($entryName.StartsWith('/') -or $entryName -match '^[A-Za-z]:' -or $entryName -match '(^|/)\.\.(?:/|$)') {
                        throw "Unsafe path in Platform-Tools archive: $entryName"
                    }
                }
            }
            finally {
                $zip.Dispose()
            }

            New-Item -ItemType Directory -Force -Path $extractRoot | Out-Null
            Expand-Archive -LiteralPath $archive -DestinationPath $extractRoot -Force
            $extractedTools = Join-Path $extractRoot 'platform-tools'
            $extractedAdb = Join-Path $extractedTools 'adb.exe'
            if (-not (Test-Path -LiteralPath $extractedAdb -PathType Leaf)) {
                throw 'The Google Platform-Tools archive did not contain platform-tools/adb.exe.'
            }
            if (Test-Path -LiteralPath $script:PlatformToolsRoot) {
                Remove-Item -LiteralPath $script:PlatformToolsRoot -Recurse -Force
            }
            Move-Item -LiteralPath $extractedTools -Destination $script:PlatformToolsRoot
        }
        finally {
            [Net.ServicePointManager]::SecurityProtocol = $oldProtocol
            if (Test-Path -LiteralPath $extractRoot) {
                Remove-Item -LiteralPath $extractRoot -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
    }

    $script:Adb = $adbPath
    $version = Invoke-External -File $script:Adb -Arguments @('version')
    if ($version -notmatch 'Android Debug Bridge') {
        throw 'Downloaded executable did not identify itself as Android Debug Bridge.'
    }
    Write-Ok "Google Platform-Tools ready: $script:Adb"
}

function Invoke-Adb {
    param(
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [switch]$AllowFailure
    )
    $allArguments = @()
    if (-not [string]::IsNullOrWhiteSpace($script:Serial)) {
        $allArguments += @('-s', $script:Serial)
    }
    $allArguments += $Arguments
    return Invoke-External -File $script:Adb -Arguments $allArguments -AllowFailure:$AllowFailure
}

function Connect-AdbDevice {
    Invoke-External -File $script:Adb -Arguments @('start-server') | Out-Null
    $listing = Invoke-External -File $script:Adb -Arguments @('devices', '-l')
    $rows = @([Regex]::Split($listing, '\r?\n') | Where-Object { $_ -match '^\S+\s+(device|unauthorized|offline)(\s|$)' })

    if (-not [string]::IsNullOrWhiteSpace($script:Serial)) {
        $selected = @($rows | Where-Object { ($_ -split '\s+')[0] -eq $script:Serial })
        if ($selected.Count -ne 1) {
            throw "Serial '$script:Serial' is not listed by ADB. Run 'adb devices -l' and check the cable/USB mode."
        }
    }
    else {
        $authorized = @($rows | Where-Object { $_ -match '^\S+\s+device(\s|$)' })
        if ($authorized.Count -gt 1) {
            throw 'More than one authorized Android device is connected. Re-run with -Serial <device-serial>.'
        }
        if ($authorized.Count -eq 0) {
            if ($rows -match 'unauthorized') {
                throw 'The phone is visible but unauthorized. Unlock it and accept the USB debugging RSA prompt, then run again.'
            }
            throw 'No authorized Android device found. Connect the phone with a data-capable USB cable and enable USB debugging.'
        }
        $selected = $authorized
    }

    $parts = $selected[0] -split '\s+'
    if ($parts[1] -ne 'device') {
        throw "ADB device state is '$($parts[1])', not 'device'. Unlock the phone and authorize this PC."
    }
    $script:Serial = $parts[0]
    $state = Invoke-Adb -Arguments @('get-state')
    if ($state.Trim() -ne 'device') {
        throw "ADB did not report an authorized device state: $state"
    }
    Write-Ok "ADB connected to $script:Serial"
}

function Get-DeviceProperty {
    param([Parameter(Mandatory = $true)][string]$Name)
    return (Invoke-Adb -Arguments @('shell', 'getprop', $Name)).Trim()
}

function Test-CubotNote9Android11 {
    $manufacturer = Get-DeviceProperty 'ro.product.manufacturer'
    $model = Get-DeviceProperty 'ro.product.model'
    $device = Get-DeviceProperty 'ro.product.device'
    $product = Get-DeviceProperty 'ro.build.product'
    $release = Get-DeviceProperty 'ro.build.version.release'
    $api = Get-DeviceProperty 'ro.build.version.sdk'
    $fingerprint = Get-DeviceProperty 'ro.build.fingerprint'

    $identity = "$manufacturer $model $device $product"
    if ($identity -notmatch '(?i)CUBOT' -and $identity -notmatch '(?i)NOTE[\s_-]*9') {
        throw "This profile is restricted to the CUBOT Note 9. Detected: $identity"
    }
    if ($identity -notmatch '(?i)NOTE[\s_-]*9') {
        throw "The connected CUBOT identity does not match Note 9. Detected: $identity"
    }
    if ($api -ne '30' -or $release -notmatch '^11(?:\.|$)') {
        throw "Expected Android 11 / API 30. Detected Android $release / API $api. No settings were changed."
    }

    $script:Device = [pscustomobject]@{
        Manufacturer = $manufacturer
        Model = $model
        Device = $device
        Product = $product
        Android = $release
        Api = $api
        Fingerprint = $fingerprint
    }
    $serialFolder = [Regex]::Replace($script:Serial, '[^A-Za-z0-9._-]', '_')
    $backupFolder = Join-Path (Join-Path $env:USERPROFILE 'Documents\FLASH\Android11-Windows10') $serialFolder
    New-Item -ItemType Directory -Force -Path $backupFolder | Out-Null
    $script:BackupPath = Join-Path $backupFolder 'first-run.json'

    Write-Host ''
    Write-Ok 'CUBOT Note 9 / Android 11 target verified.'
    Write-Host "Manufacturer : $manufacturer"
    Write-Host "Model        : $model"
    Write-Host "Device       : $device"
    Write-Host "Android      : $release (API $api)"
    Write-Host "Fingerprint  : $fingerprint"
    Write-Host "ADB serial   : $script:Serial"
}

function Get-Setting {
    param([string]$Namespace, [string]$Key)
    $value = Invoke-Adb -Arguments @('shell', 'settings', 'get', $Namespace, $Key)
    $value = $value.Trim()
    if ([string]::IsNullOrWhiteSpace($value)) { return 'null' }
    return $value
}

function Get-CurrentHomeActivity {
    $raw = Invoke-Adb -Arguments @('shell', 'cmd', 'package', 'resolve-activity', '--brief', '-a', 'android.intent.action.MAIN', '-c', 'android.intent.category.HOME') -AllowFailure
    $match = [Regex]::Match($raw, '(?m)^([A-Za-z0-9._]+/[A-Za-z0-9.$_]+)\s*$')
    if ($match.Success) { return $match.Groups[1].Value }
    return ''
}

function Save-FirstRunBackup {
    if (Test-Path -LiteralPath $script:BackupPath -PathType Leaf) {
        Write-Info "Preserving the original first-run backup: $script:BackupPath"
        return
    }

    $settings = [ordered]@{}
    foreach ($item in @(
        @{ Namespace = 'global'; Key = 'window_animation_scale' },
        @{ Namespace = 'global'; Key = 'transition_animation_scale' },
        @{ Namespace = 'global'; Key = 'animator_duration_scale' },
        @{ Namespace = 'system'; Key = 'show_touches' },
        @{ Namespace = 'system'; Key = 'pointer_location' },
        @{ Namespace = 'system'; Key = 'show_key_presses' },
        @{ Namespace = 'secure'; Key = 'ui_night_mode' }
    )) {
        $name = "$($item.Namespace).$($item.Key)"
        $settings[$name] = Get-Setting -Namespace $item.Namespace -Key $item.Key
    }

    $backup = [ordered]@{
        Schema = 1
        CreatedAt = (Get-Date).ToString('o')
        Serial = $script:Serial
        Device = $script:Device
        OriginalHomeActivity = (Get-CurrentHomeActivity)
        Settings = $settings
        WallpaperBackup = $false
    }
    $json = $backup | ConvertTo-Json -Depth 6
    $json | Set-Content -LiteralPath $script:BackupPath -Encoding UTF8
    Write-Ok "First-run settings backup saved before changes: $script:BackupPath"
}

function Set-SettingVerified {
    param([string]$Namespace, [string]$Key, [string]$Value)
    Invoke-Adb -Arguments @('shell', 'settings', 'put', $Namespace, $Key, $Value) | Out-Null
    $readBack = Get-Setting -Namespace $Namespace -Key $Key
    if ($readBack -ne $Value) {
        throw "Read-back mismatch for $Namespace.$Key. Expected '$Value', got '$readBack'."
    }
    Write-Ok "$Namespace.$Key = $Value (read-back verified)"
}

function Apply-SystemProfile {
    Save-FirstRunBackup
    Write-Info 'Applying the reversible Windows 10-inspired Android profile...'

    Set-SettingVerified -Namespace global -Key window_animation_scale -Value '0'
    Set-SettingVerified -Namespace global -Key transition_animation_scale -Value '0'
    Set-SettingVerified -Namespace global -Key animator_duration_scale -Value '0'
    Set-SettingVerified -Namespace system -Key show_touches -Value '0'
    Set-SettingVerified -Namespace system -Key pointer_location -Value '0'
    Set-SettingVerified -Namespace system -Key show_key_presses -Value '0'

    Invoke-Adb -Arguments @('shell', 'cmd', 'uimode', 'night', 'no') | Out-Null
    Write-Ok 'Requested Android light mode (Windows 10-style light system appearance).'
    Write-Warn 'Android OEM System UI resources are not globally skinned by these settings; status bar, Settings, Recents and lock-screen chrome retain CUBOT/AOSP styling.'
}

function Get-EffectiveDisplaySize {
    $raw = Invoke-Adb -Arguments @('shell', 'wm', 'size') -AllowFailure
    $matches = [Regex]::Matches($raw, '(\d{3,4})x(\d{3,4})')
    if ($matches.Count -gt 0) {
        $last = $matches[$matches.Count - 1]
        return @{ Width = [int]$last.Groups[1].Value; Height = [int]$last.Groups[2].Value }
    }
    Write-Warn 'Could not read the active display size; using the CUBOT Note 9 portrait baseline of 720x1440.'
    return @{ Width = 720; Height = 1440 }
}

function New-Windows10Wallpaper {
    param([int]$Width, [int]$Height)
    Add-Type -AssemblyName System.Drawing

    $file = Join-Path $script:AppRoot 'Windows10-CUBOT-Note9.png'
    $bitmap = [System.Drawing.Bitmap]::new($Width, $Height)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $backgroundBrush = $null
    $paneBrushes = @()
    try {
        $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $graphics.Clear([System.Drawing.Color]::FromArgb(5, 23, 53))
        $rect = [System.Drawing.Rectangle]::new(0, 0, $Width, $Height)
        $backgroundBrush = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
            $rect,
            [System.Drawing.Color]::FromArgb(3, 18, 45),
            [System.Drawing.Color]::FromArgb(12, 72, 132),
            [System.Drawing.Drawing2D.LinearGradientMode]::Vertical
        )
        $graphics.FillRectangle($backgroundBrush, $rect)

        $logoWidth = [Math]::Max(250, [int]($Width * 0.66))
        $logoHeight = [Math]::Max(220, [int]($Height * 0.29))
        $x = [single](($Width - $logoWidth) / 2.0)
        $y = [single](($Height - $logoHeight) / 2.0 - ($Height * 0.035))
        $gapX = [single]($logoWidth * 0.055)
        $gapY = [single]($logoHeight * 0.055)
        $halfW = [single](($logoWidth - $gapX) / 2.0)
        $halfH = [single](($logoHeight - $gapY) / 2.0)
        $skew = [single]($logoWidth * 0.065)

        $topLeftPoints = [System.Drawing.PointF[]]@(
            [System.Drawing.PointF]::new($x, [single]($y + $skew * 0.35)),
            [System.Drawing.PointF]::new([single]($x + $halfW), $y),
            [System.Drawing.PointF]::new([single]($x + $halfW), [single]($y + $halfH)),
            [System.Drawing.PointF]::new($x, [single]($y + $halfH + $skew * 0.16))
        )
        $topRightPoints = [System.Drawing.PointF[]]@(
            [System.Drawing.PointF]::new([single]($x + $halfW + $gapX), [single]($y - $skew * 0.12)),
            [System.Drawing.PointF]::new([single]($x + $logoWidth), [single]($y - $skew)),
            [System.Drawing.PointF]::new([single]($x + $logoWidth), [single]($y + $halfH)),
            [System.Drawing.PointF]::new([single]($x + $halfW + $gapX), [single]($y + $halfH))
        )
        $bottomLeftPoints = [System.Drawing.PointF[]]@(
            [System.Drawing.PointF]::new($x, [single]($y + $halfH + $gapY + $skew * 0.16)),
            [System.Drawing.PointF]::new([single]($x + $halfW), [single]($y + $halfH + $gapY)),
            [System.Drawing.PointF]::new([single]($x + $halfW), [single]($y + $logoHeight - $skew * 0.10)),
            [System.Drawing.PointF]::new($x, [single]($y + $logoHeight))
        )
        $bottomRightPoints = [System.Drawing.PointF[]]@(
            [System.Drawing.PointF]::new([single]($x + $halfW + $gapX), [single]($y + $halfH + $gapY)),
            [System.Drawing.PointF]::new([single]($x + $logoWidth), [single]($y + $halfH + $gapY)),
            [System.Drawing.PointF]::new([single]($x + $logoWidth), [single]($y + $logoHeight - $skew)),
            [System.Drawing.PointF]::new([single]($x + $halfW + $gapX), [single]($y + $logoHeight - $skew * 0.10))
        )
        $paneDefinitions = @(
            [pscustomobject]@{ Color = [System.Drawing.Color]::FromArgb(195, 91, 190, 255); Points = $topLeftPoints },
            [pscustomobject]@{ Color = [System.Drawing.Color]::FromArgb(230, 120, 209, 255); Points = $topRightPoints },
            [pscustomobject]@{ Color = [System.Drawing.Color]::FromArgb(160, 65, 155, 238); Points = $bottomLeftPoints },
            [pscustomobject]@{ Color = [System.Drawing.Color]::FromArgb(205, 86, 177, 250); Points = $bottomRightPoints }
        )
        foreach ($pane in $paneDefinitions) {
            $points = [System.Drawing.PointF[]]$pane.Points
            $brush = [System.Drawing.SolidBrush]::new($pane.Color)
            $paneBrushes += $brush
            $graphics.FillPolygon($brush, $points)
        }
        $bitmap.Save($file, [System.Drawing.Imaging.ImageFormat]::Png)
    }
    finally {
        foreach ($brush in $paneBrushes) { $brush.Dispose() }
        if ($backgroundBrush) { $backgroundBrush.Dispose() }
        $graphics.Dispose()
        $bitmap.Dispose()
    }
    return $file
}

function Apply-Wallpaper {
    $size = Get-EffectiveDisplaySize
    $width = [Math]::Min(1440, [Math]::Max(360, $size.Width))
    $height = [Math]::Min(3200, [Math]::Max(720, $size.Height))
    $localWallpaper = New-Windows10Wallpaper -Width $width -Height $height
    $remoteDirectory = '/sdcard/Pictures/FLASH-Windows10'
    $remoteWallpaper = "$remoteDirectory/Windows10-CUBOT-Note9.png"

    Invoke-Adb -Arguments @('shell', 'mkdir', '-p', $remoteDirectory) | Out-Null
    Invoke-Adb -Arguments @('push', $localWallpaper, $remoteWallpaper) | Out-Null
    Write-Ok "Wallpaper copied to $remoteWallpaper ($width x $height)."

    $intent = Invoke-Adb -Arguments @(
        'shell', 'am', 'start',
        '-a', 'android.intent.action.ATTACH_DATA',
        '-c', 'android.intent.category.DEFAULT',
        '-d', "file://$remoteWallpaper",
        '-t', 'image/png',
        '--es', 'mimeType', 'image/png'
    ) -AllowFailure

    if ($intent -match '(?i)error|exception|unable to resolve') {
        Write-Warn "Android did not expose a wallpaper handler automatically: $intent"
        Write-Host "Open the PNG from the phone's Pictures/FLASH-Windows10 folder and choose Set as wallpaper."
        return
    }
    Write-Ok 'Android wallpaper selection flow opened.'
    Write-Warn 'On the phone, confirm Set wallpaper and choose Home screen, Lock screen, or both. Android requires this final wallpaper confirmation.'
}

function Test-PackageInstalled {
    param([Parameter(Mandatory = $true)][string]$Package)
    $result = Invoke-Adb -Arguments @('shell', 'pm', 'path', $Package) -AllowFailure
    return $result -match '(?m)^package:'
}

function Get-PackageHomeActivity {
    param([Parameter(Mandatory = $true)][string]$Package)
    $raw = Invoke-Adb -Arguments @(
        'shell', 'cmd', 'package', 'resolve-activity', '--brief',
        '-a', 'android.intent.action.MAIN',
        '-c', 'android.intent.category.HOME',
        '-p', $Package
    ) -AllowFailure
    $match = [Regex]::Match($raw, '(?m)^([A-Za-z0-9._]+/[A-Za-z0-9.$_]+)\\s*

function Restore-Profile {
    if (-not (Test-Path -LiteralPath $script:BackupPath -PathType Leaf)) {
        throw "No first-run backup exists at $script:BackupPath. Refusing to guess previous settings."
    }
    $backup = Get-Content -LiteralPath $script:BackupPath -Raw | ConvertFrom-Json
    if ($backup.Serial -ne $script:Serial) {
        throw 'The backup belongs to a different ADB serial. Restore refused.'
    }

    foreach ($property in $backup.Settings.PSObject.Properties) {
        $parts = $property.Name -split '\.', 2
        if ($parts.Count -ne 2) { continue }
        $namespace = $parts[0]
        $key = $parts[1]
        $oldValue = [string]$property.Value
        if ($oldValue -eq 'null' -or [string]::IsNullOrWhiteSpace($oldValue)) {
            Invoke-Adb -Arguments @('shell', 'settings', 'delete', $namespace, $key) | Out-Null
        }
        else {
            Invoke-Adb -Arguments @('shell', 'settings', 'put', $namespace, $key, $oldValue) | Out-Null
        }
        $readBack = Get-Setting -Namespace $namespace -Key $key
        if ($oldValue -eq 'null') { $expected = 'null' } else { $expected = $oldValue }
        if ($readBack -ne $expected) {
            throw "Restore read-back mismatch for $namespace.$key: expected '$expected', got '$readBack'. Backup retained."
        }
    }

    $nightMode = [string]$backup.Settings.'secure.ui_night_mode'
    switch ($nightMode) {
        '1' { Invoke-Adb -Arguments @('shell', 'cmd', 'uimode', 'night', 'no') | Out-Null }
        '2' { Invoke-Adb -Arguments @('shell', 'cmd', 'uimode', 'night', 'yes') | Out-Null }
        default { Invoke-Adb -Arguments @('shell', 'cmd', 'uimode', 'night', 'auto') | Out-Null }
    }

    $oldHome = [string]$backup.OriginalHomeActivity
    if (-not [string]::IsNullOrWhiteSpace($oldHome) -and $oldHome -notmatch 'FallbackHome') {
        Invoke-Adb -Arguments @('shell', 'cmd', 'package', 'set-home-activity', $oldHome) -AllowFailure | Out-Null
    }
    Write-Ok 'Original backed-up animation/debug settings and Home activity have been restored.'
    Write-Warn 'The previous wallpaper is not backed up by this tool; reselect it from Android wallpaper settings if required.'
}

function Show-Status {
    Write-Host ''
    Write-Host 'FLASH // WINDOWS 10 ANDROID STATUS' -ForegroundColor Cyan
    Write-Host "Device       : $($script:Device.Model)"
    Write-Host "Android      : $($script:Device.Android) (API $($script:Device.Api))"
    Write-Host "Fingerprint  : $($script:Device.Fingerprint)"
    Write-Host "Serial       : $script:Serial"
    Write-Host "Backup       : $script:BackupPath"
    foreach ($item in @(
        @{ Namespace = 'global'; Key = 'window_animation_scale' },
        @{ Namespace = 'global'; Key = 'transition_animation_scale' },
        @{ Namespace = 'global'; Key = 'animator_duration_scale' },
        @{ Namespace = 'secure'; Key = 'ui_night_mode' }
    )) {
        $value = Get-Setting -Namespace $item.Namespace -Key $item.Key
        Write-Host ("{0}.{1} = {2}" -f $item.Namespace, $item.Key, $value)
    }
    Write-Host ("Home activity: {0}" -f (Get-CurrentHomeActivity))
}

try {
    Ensure-PlatformTools
    Connect-AdbDevice
    Test-CubotNote9Android11

    switch ($Mode) {
        'Status' {
            Show-Status
        }
        'Restore' {
            Restore-Profile
        }
        'Launcher' {
            Set-SquareHomeLauncher
        }
        'Apply' {
            Apply-SystemProfile
            if (-not $SkipWallpaper) {
                Apply-Wallpaper
            }
            if (-not $SkipLauncher) {
                Set-SquareHomeLauncher
            }
            Write-Host ''
            Write-Ok 'Windows 10 appearance profile stage completed.'
            Write-Info 'This changes the supported Android settings, wallpaper flow and Home launcher. It does not replace the Android 11 framework, notification shade, status bar, Settings app, lock-screen framework or Recents with Windows binaries.'
            Write-Info 'No root, bootloader unlock, fastboot flash, firmware write or partition change is performed.'
            Write-Host "Restore backed-up settings: .\flash-win10-android11-cubot-note9.bat -Mode Restore"
        }
    }
}
catch {
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
)
    if (-not $match.Success) {
        return ''
    }
    return $match.Groups[1].Value
}

function Set-SquareHomeLauncher {
    if (-not (Test-PackageInstalled -Package $script:SquareHomePackage)) {
        Write-Info 'Square Home is not installed. Opening its official Google Play listing on the phone.'
        $store = Invoke-Adb -Arguments @('shell', 'am', 'start', '-a', 'android.intent.action.VIEW', '-d', $script:SquareHomeStoreUri) -AllowFailure
        if ($store -match '(?i)error|exception|unable to resolve') {
            Write-Warn 'Play Store intent was not resolved. Open Google Play on the phone and search for Square Home by Total_Apps.'
            Write-Host 'Official listing: https://play.google.com/store/apps/details?id=com.ss.squarehome2'
            return
        }
        Read-Host 'Install Square Home on the phone, then press Enter here to continue' | Out-Null
    }

    if (-not (Test-PackageInstalled -Package $script:SquareHomePackage)) {
        Write-Warn 'Square Home installation was not detected. The existing launcher was left unchanged.'
        Write-Host 'After installing it, run: flash-win10-android11-cubot-note9.bat -Mode Launcher'
        return
    }

    $homeActivity = Get-PackageHomeActivity -Package $script:SquareHomePackage
    if ([string]::IsNullOrWhiteSpace($homeActivity)) {
        Write-Warn 'Square Home has no resolvable HOME activity. The existing launcher was left unchanged.'
        Invoke-Adb -Arguments @('shell', 'am', 'start', '-a', 'android.settings.HOME_SETTINGS') -AllowFailure | Out-Null
        return
    }

    Invoke-Adb -Arguments @('shell', 'cmd', 'package', 'set-home-activity', $homeActivity) | Out-Null
    $resolved = Get-CurrentHomeActivity
    if ($resolved -match [Regex]::Escape($script:SquareHomePackage)) {
        Write-Ok "Square Home is now the default Android Home app ($homeActivity)."
    }
    else {
        Write-Warn "Android did not confirm Square Home as Home (resolved: $resolved). Select it in Android Default apps > Home app."
        Invoke-Adb -Arguments @('shell', 'am', 'start', '-a', 'android.settings.HOME_SETTINGS') -AllowFailure | Out-Null
    }
    Write-Info 'Square Home provides the Windows 10 / Metro tile-style Start screen. Configure tiles, icon sizes, colors and widgets inside Square Home.'
}

function Restore-Profile {
    if (-not (Test-Path -LiteralPath $script:BackupPath -PathType Leaf)) {
        throw "No first-run backup exists at $script:BackupPath. Refusing to guess previous settings."
    }
    $backup = Get-Content -LiteralPath $script:BackupPath -Raw | ConvertFrom-Json
    if ($backup.Serial -ne $script:Serial) {
        throw 'The backup belongs to a different ADB serial. Restore refused.'
    }

    foreach ($property in $backup.Settings.PSObject.Properties) {
        $parts = $property.Name -split '\.', 2
        if ($parts.Count -ne 2) { continue }
        $namespace = $parts[0]
        $key = $parts[1]
        $oldValue = [string]$property.Value
        if ($oldValue -eq 'null' -or [string]::IsNullOrWhiteSpace($oldValue)) {
            Invoke-Adb -Arguments @('shell', 'settings', 'delete', $namespace, $key) | Out-Null
        }
        else {
            Invoke-Adb -Arguments @('shell', 'settings', 'put', $namespace, $key, $oldValue) | Out-Null
        }
        $readBack = Get-Setting -Namespace $namespace -Key $key
        if ($oldValue -eq 'null') { $expected = 'null' } else { $expected = $oldValue }
        if ($readBack -ne $expected) {
            throw "Restore read-back mismatch for $namespace.$key: expected '$expected', got '$readBack'. Backup retained."
        }
    }

    $nightMode = [string]$backup.Settings.'secure.ui_night_mode'
    switch ($nightMode) {
        '1' { Invoke-Adb -Arguments @('shell', 'cmd', 'uimode', 'night', 'no') | Out-Null }
        '2' { Invoke-Adb -Arguments @('shell', 'cmd', 'uimode', 'night', 'yes') | Out-Null }
        default { Invoke-Adb -Arguments @('shell', 'cmd', 'uimode', 'night', 'auto') | Out-Null }
    }

    $oldHome = [string]$backup.OriginalHomeActivity
    if (-not [string]::IsNullOrWhiteSpace($oldHome) -and $oldHome -notmatch 'FallbackHome') {
        Invoke-Adb -Arguments @('shell', 'cmd', 'package', 'set-home-activity', $oldHome) -AllowFailure | Out-Null
    }
    Write-Ok 'Original backed-up animation/debug settings and Home activity have been restored.'
    Write-Warn 'The previous wallpaper is not backed up by this tool; reselect it from Android wallpaper settings if required.'
}

function Show-Status {
    Write-Host ''
    Write-Host 'FLASH // WINDOWS 10 ANDROID STATUS' -ForegroundColor Cyan
    Write-Host "Device       : $($script:Device.Model)"
    Write-Host "Android      : $($script:Device.Android) (API $($script:Device.Api))"
    Write-Host "Fingerprint  : $($script:Device.Fingerprint)"
    Write-Host "Serial       : $script:Serial"
    Write-Host "Backup       : $script:BackupPath"
    foreach ($item in @(
        @{ Namespace = 'global'; Key = 'window_animation_scale' },
        @{ Namespace = 'global'; Key = 'transition_animation_scale' },
        @{ Namespace = 'global'; Key = 'animator_duration_scale' },
        @{ Namespace = 'secure'; Key = 'ui_night_mode' }
    )) {
        $value = Get-Setting -Namespace $item.Namespace -Key $item.Key
        Write-Host ("{0}.{1} = {2}" -f $item.Namespace, $item.Key, $value)
    }
    Write-Host ("Home activity: {0}" -f (Get-CurrentHomeActivity))
}

try {
    Ensure-PlatformTools
    Connect-AdbDevice
    Test-CubotNote9Android11

    switch ($Mode) {
        'Status' {
            Show-Status
        }
        'Restore' {
            Restore-Profile
        }
        'Launcher' {
            Set-SquareHomeLauncher
        }
        'Apply' {
            Apply-SystemProfile
            if (-not $SkipWallpaper) {
                Apply-Wallpaper
            }
            if (-not $SkipLauncher) {
                Set-SquareHomeLauncher
            }
            Write-Host ''
            Write-Ok 'Windows 10 appearance profile stage completed.'
            Write-Info 'This changes the supported Android settings, wallpaper flow and Home launcher. It does not replace the Android 11 framework, notification shade, status bar, Settings app, lock-screen framework or Recents with Windows binaries.'
            Write-Info 'No root, bootloader unlock, fastboot flash, firmware write or partition change is performed.'
            Write-Host "Restore backed-up settings: .\flash-win10-android11-cubot-note9.bat -Mode Restore"
        }
    }
}
catch {
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
