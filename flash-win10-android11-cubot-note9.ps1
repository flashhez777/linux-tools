[CmdletBinding()]
param(
    [ValidateSet('Apply', 'Status', 'Restore', 'Launcher')]
    [string]$Mode = 'Apply',
    [string]$Serial = ''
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
$script:LauncherPackage = 'com.flashhez777.win10launcher'
$script:LauncherReleaseTag = 'win10-android-launcher-v1'
$script:LauncherApkName = 'FLASH-Windows10-AndroidLauncher.apk'
$script:LauncherReleaseBase = "https://github.com/flashhez777/linux-tools/releases/download/$($script:LauncherReleaseTag)"
$script:LauncherApkUrl = "$($script:LauncherReleaseBase)/$($script:LauncherApkName)"
$script:LauncherShaUrl = "$($script:LauncherApkUrl).sha256"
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
    if ($identity -notmatch '(?i)CUBOT' -or $identity -notmatch '(?i)NOTE[\s_-]*9') {
        throw "Expected CUBOT Note 9 identity. Detected: $identity. No settings were changed."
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

function Get-PackageHomeActivity {
    param([Parameter(Mandatory = $true)][string]$Package)
    $raw = Invoke-Adb -Arguments @(
        'shell', 'cmd', 'package', 'resolve-activity', '--brief',
        '-a', 'android.intent.action.MAIN',
        '-c', 'android.intent.category.HOME',
        '-p', $Package
    ) -AllowFailure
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

function Test-PackageInstalled {
    param([Parameter(Mandatory = $true)][string]$Package)
    $result = Invoke-Adb -Arguments @('shell', 'pm', 'path', $Package) -AllowFailure
    return $result -match '(?m)^package:'
}

function Install-Windows10Launcher {
    $apkPath = Join-Path $script:AppRoot $script:LauncherApkName
    $shaPath = "$apkPath.sha256"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Write-Info 'Downloading the signed FLASH Windows 10 Android launcher release...'
    Invoke-WebRequest -Uri $script:LauncherApkUrl -OutFile $apkPath -UseBasicParsing
    Invoke-WebRequest -Uri $script:LauncherShaUrl -OutFile $shaPath -UseBasicParsing

    $checksumText = Get-Content -LiteralPath $shaPath -Raw
    $hashMatch = [Regex]::Match($checksumText, '(?i)\b([0-9a-f]{64})\b')
    if (-not $hashMatch.Success) {
        throw 'The launcher release checksum sidecar is malformed.'
    }
    $expectedHash = $hashMatch.Groups[1].Value.ToLowerInvariant()
    $actualHash = (Get-FileHash -LiteralPath $apkPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $expectedHash) {
        Remove-Item -LiteralPath $apkPath -Force -ErrorAction SilentlyContinue
        throw "Launcher APK SHA-256 mismatch. Expected $expectedHash, received $actualHash. Installation refused."
    }
    Write-Ok "Launcher APK SHA-256 verified: $actualHash"

    $installOutput = Invoke-Adb -Arguments @('install', '-r', $apkPath)
    if ($installOutput -notmatch '(?i)success') {
        throw "ADB did not confirm APK installation: $installOutput"
    }
    if (-not (Test-PackageInstalled -Package $script:LauncherPackage)) {
        throw "Android Package Manager did not report $($script:LauncherPackage) installed."
    }
    Write-Ok 'Windows 10 launcher APK installed through authorized ADB.'

    # Android 11 requires READ_EXTERNAL_STORAGE to read the current wallpaper for rollback.
    Invoke-Adb -Arguments @('shell', 'pm', 'grant', $script:LauncherPackage, 'android.permission.READ_EXTERNAL_STORAGE') | Out-Null
    $wallpaperPermission = (Invoke-Adb -Arguments @('shell', 'pm', 'check-permission', 'android.permission.READ_EXTERNAL_STORAGE', $script:LauncherPackage)).Trim()
    if ($wallpaperPermission -ne 'granted') {
        throw "Android did not grant READ_EXTERNAL_STORAGE for wallpaper backup (reported: $wallpaperPermission)."
    }
    Write-Ok 'Android 11 wallpaper backup permission granted and verified.'

    $homeComponent = Get-PackageHomeActivity -Package $script:LauncherPackage
    if ([string]::IsNullOrWhiteSpace($homeComponent)) {
        throw 'Android could not resolve the FLASH launcher HOME activity component.'
    }
    $homeOutput = Invoke-Adb -Arguments @('shell', 'cmd', 'package', 'set-home-activity', $homeComponent)
    if ($homeOutput -notmatch '(?i)success') {
        throw "Android could not set the launcher as the default Home app: $homeOutput"
    }
    $resolvedHome = Get-CurrentHomeActivity
    if ($resolvedHome -notmatch [Regex]::Escape($script:LauncherPackage)) {
        throw "Default Home read-back did not resolve to the FLASH launcher: $resolvedHome"
    }
    Write-Ok "FLASH Windows 10 launcher is the default Home app: $resolvedHome"

    Invoke-Adb -Arguments @('shell', 'am', 'force-stop', $script:LauncherPackage) -AllowFailure | Out-Null
    Invoke-Adb -Arguments @(
        'shell', 'am', 'start',
        '-n', "$($script:LauncherPackage)/.MainActivity",
        '-a', 'android.intent.action.MAIN',
        '-c', 'android.intent.category.HOME'
    ) | Out-Null
    Start-Sleep -Seconds 3

    $launcherLog = Invoke-Adb -Arguments @('logcat', '-d', '-s', 'FLASHWin10Launcher:I', '*:S') -AllowFailure
    if ($launcherLog -match 'WALLPAPER_APPLIED_HOME_AND_LOCK') {
        Write-Ok 'Windows 10 wallpaper applied to Home and Lock screens.'
    }
    elseif ($launcherLog -match 'WALLPAPER_APPLY_FAILED|WALLPAPER_NOT_ALLOWED|WALLPAPER_SET_RETURNED_ZERO') {
        Write-Warn 'The launcher opened, but Android reported a wallpaper application error. Inspect: adb logcat -d -s FLASHWin10Launcher:I'
    }
    else {
        Write-Warn 'Launcher installation and Home selection succeeded; wallpaper status was not found in the current log buffer.'
    }
}

function Restore-Profile {
    if (-not (Test-Path -LiteralPath $script:BackupPath -PathType Leaf)) {
        throw "No first-run backup exists at $script:BackupPath. Refusing to guess previous settings."
    }
    $backup = Get-Content -LiteralPath $script:BackupPath -Raw | ConvertFrom-Json
    if ($backup.Serial -ne $script:Serial) {
        throw 'The backup belongs to a different ADB serial. Restore refused.'
    }

    if (Test-PackageInstalled -Package $script:LauncherPackage) {
        Invoke-Adb -Arguments @(
            'shell', 'am', 'start',
            '-n', "$($script:LauncherPackage)/.MainActivity",
            '-a', 'com.flashhez777.win10launcher.RESTORE_WALLPAPER'
        ) -AllowFailure | Out-Null
        Start-Sleep -Seconds 2
        $wallpaperLog = Invoke-Adb -Arguments @('logcat', '-d', '-s', 'FLASHWin10Launcher:I', '*:S') -AllowFailure
        if ($wallpaperLog -match 'ORIGINAL_WALLPAPER_RESTORED_HOME_AND_LOCK') {
            Write-Ok 'The saved original Home wallpaper was restored to Home and Lock screens.'
        }
        else {
            Write-Warn 'Original wallpaper restoration could not be verified. Keep the launcher installed until you inspect the phone.'
        }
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
            throw "Restore read-back mismatch for ${namespace}.${key}: expected '$expected', got '$readBack'. Backup retained."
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
    Write-Warn 'The app backs up the original system/Home wallpaper and restores it to both screens; an independently configured OEM Lock wallpaper is not separately readable through this unprivileged backup.'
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
            Install-Windows10Launcher
        }
        'Apply' {
            Apply-SystemProfile
            Install-Windows10Launcher
            Write-Host ''
            Write-Ok 'Windows 10 appearance profile stage completed.'
            Write-Info 'The launcher APK sets the Windows 10-style Home UI and Home/Lock wallpapers automatically. Android protected System UI remains CUBOT/AOSP.'
            Write-Info 'This does not replace Android protected status bar, notification shade, Settings, Recents or lock-screen framework components.'
            Write-Info 'No root, bootloader unlock, fastboot flash, firmware write or partition change is performed.'
            Write-Host "Restore backed-up settings: .\flash-win10-android11-cubot-note9.bat -Mode Restore"
        }
    }
}
catch {
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
