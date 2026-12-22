#requires -Version 5.1
<#
.SYNOPSIS
  Restores Windows Photo Viewer registration and installs supported legacy media components.
.DESCRIPTION
  Enables DirectPlay and Windows Media Player Legacy where exposed by the Windows image,
  installs the Media Feature Pack on Windows N editions when available, registers the inbox
  Windows Photo Viewer, and optionally installs Microsoft's June 2010 DirectX side-by-side runtime.

  Windows 10/11 require user interaction to set per-user default applications. This script
  does not write protected UserChoice registry data or manufacture association hashes.
#>
[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param([switch]$SkipLegacyDirectX, [switch]$SkipDefaultAppsSettings)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$script:CommandRuntime = $PSCmdlet
$script:RestartRequired = $false
$script:Failures = New-Object 'System.Collections.Generic.List[string]'
$script:Warnings = New-Object 'System.Collections.Generic.List[string]'
$script:TranscriptStarted = $false

function Add-Failure {
    param([Parameter(Mandatory = $true)][string]$Message)
    [void]$script:Failures.Add($Message)
    Write-Host ("[FLASH ERROR] {0}" -f $Message) -ForegroundColor Red
}
function Add-WarningMessage {
    param([Parameter(Mandatory = $true)][string]$Message)
    [void]$script:Warnings.Add($Message)
    Write-Host ("[FLASH WARNING] {0}" -f $Message) -ForegroundColor Yellow
}
function Write-Section {
    param([Parameter(Mandatory = $true)][string]$Message)
    Write-Host ""
    Write-Host ("[FLASH] {0}" -f $Message) -ForegroundColor Cyan
}
function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Start-ElevatedRelaunch {
    if ($WhatIfPreference) {
        Write-Host '[FLASH] -WhatIf is active. No elevation or changes were performed.' -ForegroundColor Yellow
        exit 0
    }
    $powerShellExe = Join-Path $PSHOME 'powershell.exe'
    if ($PSVersionTable.PSEdition -eq 'Core') { $powerShellExe = Join-Path $PSHOME 'pwsh.exe' }
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $sysnativePowerShell = Join-Path $env:WINDIR 'Sysnative\WindowsPowerShell\v1.0\powershell.exe'
        if (Test-Path -LiteralPath $sysnativePowerShell) { $powerShellExe = $sysnativePowerShell }
    }
    $childArguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath))
    if ($SkipLegacyDirectX) { $childArguments += '-SkipLegacyDirectX' }
    if ($SkipDefaultAppsSettings) { $childArguments += '-SkipDefaultAppsSettings' }
    Write-Host '[FLASH] Requesting administrator permission...' -ForegroundColor Cyan
    $child = Start-Process -FilePath $powerShellExe -ArgumentList $childArguments -Verb RunAs -Wait -PassThru
    exit $child.ExitCode
}
function Set-RegistryValue {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Name,
        [Parameter(Mandatory = $true)][AllowNull()][object]$Value,
        [Parameter(Mandatory = $true)][Microsoft.Win32.RegistryValueKind]$Kind,
        [Parameter(Mandatory = $true)][string]$Action
    )
    if (-not $script:CommandRuntime.ShouldProcess(("{0}\{1}" -f $Path, $Name), $Action)) { return }

    if ($Path.StartsWith('HKLM:\', [StringComparison]::OrdinalIgnoreCase)) {
        $hive = [Microsoft.Win32.RegistryHive]::LocalMachine
        $subKey = $Path.Substring(6)
    }
    elseif ($Path.StartsWith('HKCU:\', [StringComparison]::OrdinalIgnoreCase)) {
        $hive = [Microsoft.Win32.RegistryHive]::CurrentUser
        $subKey = $Path.Substring(6)
    }
    else {
        throw ("Unsupported registry path for safe 64-bit write: {0}" -f $Path)
    }

    $view = if ([Environment]::Is64BitOperatingSystem) {
        [Microsoft.Win32.RegistryView]::Registry64
    }
    else {
        [Microsoft.Win32.RegistryView]::Registry32
    }
    $baseKey = $null
    $key = $null
    try {
        $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey($hive, $view)
        $key = $baseKey.CreateSubKey($subKey, $true)
        if ($null -eq $key) {
            throw ("Windows did not grant write access to registry key: {0}" -f $Path)
        }
        $key.SetValue($Name, $Value, $Kind)
        $key.Flush()
        $readBack = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        if ($null -eq $readBack -or [string]$readBack -ne [string]$Value) {
            throw ("Registry read-back verification failed for {0}\{1}." -f $Path, $Name)
        }
    }
    catch [System.Security.SecurityException] {
        throw ("Access denied writing {0}\{1}. Run this script from an elevated administrator session. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Run this script from an elevated administrator session. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    finally {
        if ($key) { $key.Dispose() }
        if ($baseKey) { $baseKey.Dispose() }
    }
}
function Set-RegistryString {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Value
    )
    Set-RegistryValue -Path $Path -Name $Name -Value $Value -Kind ([Microsoft.Win32.RegistryValueKind]::String) -Action 'Set machine registry string'
}
function Set-RegistryDword {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][int]$Value
    )
    Set-RegistryValue -Path $Path -Name $Name -Value $Value -Kind ([Microsoft.Win32.RegistryValueKind]::DWord) -Action 'Set machine registry DWORD'
}
function Set-RegistryDefaultString {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Value
    )
    Set-RegistryValue -Path $Path -Name '' -Value $Value -Kind ([Microsoft.Win32.RegistryValueKind]::String) -Action 'Set machine registry default value'
}

function Enable-OptionalWindowsFeature {
    param([Parameter(Mandatory = $true)][string]$FeatureName)
    try { $feature = Get-WindowsOptionalFeature -Online -FeatureName $FeatureName -ErrorAction Stop }
    catch {
        Add-WarningMessage ("Windows optional feature '{0}' is not exposed by this image: {1}" -f $FeatureName, $_.Exception.Message)
        return $false
    }
    if ($feature.State -eq 'Enabled' -or $feature.State -eq 'EnablePending') {
        Write-Host ("[FLASH] {0} is already enabled." -f $FeatureName) -ForegroundColor Green
        if ($feature.State -eq 'EnablePending') { $script:RestartRequired = $true }
        return $true
    }
    if (-not $script:CommandRuntime.ShouldProcess($FeatureName, 'Enable Windows optional feature')) { return $false }
    try {
        $result = Enable-WindowsOptionalFeature -Online -FeatureName $FeatureName -All -NoRestart -ErrorAction Stop
        if ($result -and $result.PSObject.Properties['RestartNeeded'] -and $result.RestartNeeded) { $script:RestartRequired = $true }
        $verified = Get-WindowsOptionalFeature -Online -FeatureName $FeatureName -ErrorAction Stop
        if ($verified.State -eq 'Enabled' -or $verified.State -eq 'EnablePending') {
            if ($verified.State -eq 'EnablePending') { $script:RestartRequired = $true }
            Write-Host ("[FLASH] Enabled and verified: {0}" -f $FeatureName) -ForegroundColor Green
            return $true
        }
        Add-Failure ("Windows did not report feature '{0}' as enabled (state: {1})." -f $FeatureName, $verified.State)
        return $false
    }
    catch {
        Add-Failure ("Could not enable Windows feature '{0}': {1}" -f $FeatureName, $_.Exception.Message)
        return $false
    }
}
function Install-WindowsCapabilitiesByPattern {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyCollection()][object[]]$Capabilities,
        [Parameter(Mandatory = $true)][string]$NamePattern,
        [Parameter(Mandatory = $true)][string]$FriendlyName
    )
    $matches = @($Capabilities | Where-Object { $_.Name -like $NamePattern })
    if ($matches.Count -eq 0) { return $false }
    $allReady = $true
    foreach ($capability in $matches) {
        if ($capability.State -eq 'Installed') {
            Write-Host ("[FLASH] {0} capability is already installed: {1}" -f $FriendlyName, $capability.Name) -ForegroundColor Green
            continue
        }
        if ($capability.State -eq 'InstallPending') {
            Write-Host ("[FLASH] {0} capability is pending a restart: {1}" -f $FriendlyName, $capability.Name) -ForegroundColor Yellow
            $script:RestartRequired = $true
            continue
        }
        if ($capability.State -notin @('NotPresent', 'Staged')) {
            Add-WarningMessage ("Skipping {0}; current capability state is '{1}'." -f $capability.Name, $capability.State)
            $allReady = $false
            continue
        }
        if (-not $script:CommandRuntime.ShouldProcess($capability.Name, ("Install {0} from Windows servicing" -f $FriendlyName))) {
            $allReady = $false
            continue
        }
        try {
            [void](Invoke-DismCapabilityInstall -CapabilityName $capability.Name)
            $confirmed = Get-WindowsCapability -Online -Name $capability.Name -ErrorAction Stop
            if ($confirmed.State -eq 'Installed') {
                Write-Host ("[FLASH] Installed and verified: {0}" -f $capability.Name) -ForegroundColor Green
            }
            elseif ($confirmed.State -eq 'InstallPending') {
                Write-Host ("[FLASH] Installation is pending a restart: {0}" -f $capability.Name) -ForegroundColor Yellow
                $script:RestartRequired = $true
            }
            else {
                Add-Failure ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Call inbox DISM directly instead of Add-WindowsCapability. This avoids
    # PowerShell DISM-provider/module-loading failures while using the same
    # Windows servicing capability API and the exact capability name reported
    # by Get-WindowsCapability.
    $dismExecutable = Join-Path $env:WINDIR 'System32\dism.exe'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $sysnativeDism = Join-Path $env:WINDIR 'Sysnative\dism.exe'
        if (Test-Path -LiteralPath $sysnativeDism) { $dismExecutable = $sysnativeDism }
    }
    if (-not (Test-Path -LiteralPath $dismExecutable)) {
        throw ("The inbox DISM executable was not found: {0}" -f $dismExecutable)
    }

    $tempPrefix = Join-Path $env:TEMP ("FLASH-DISM-Capability-{0}-{1}" -f $PID, [Guid]::NewGuid().ToString('N'))
    $stdoutPath = $tempPrefix + '.stdout.log'
    $stderrPath = $tempPrefix + '.stderr.log'
    try {
        $arguments = @(
            '/Online',
            '/Add-Capability',
            ('/CapabilityName:{0}' -f $CapabilityName),
            '/NoRestart',
            '/English'
        )
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Start-Process -FilePath $dismExecutable -ArgumentList $arguments -Wait -PassThru -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -ErrorAction Stop

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) {
            $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue)
        }
        if (Test-Path -LiteralPath $stderrPath) {
            $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue)
        }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) {
                Write-Host ("[DISM] {0}" -f $line)
            }
        }

        if ($process.ExitCode -eq 3010 -or $process.ExitCode -eq 1641) {
            $script:RestartRequired = $true
            Write-Host ("[FLASH] DISM completed with restart required (exit code {0})." -f $process.ExitCode) -ForegroundColor Yellow
        }
        elseif ($process.ExitCode -ne 0) {
            $details = ($outputLines | Select-Object -Last 12) -join ' | '
            if ([string]::IsNullOrWhiteSpace($details)) { $details = 'DISM did not return additional diagnostic text.' }
            throw ("DISM /Add-Capability failed with exit code {0}: {1}" -f $process.ExitCode, $details)
        }
        else {
            Write-Host ("[FLASH] DISM completed successfully for {0}." -f $CapabilityName) -ForegroundColor Green
        }
        return $process.ExitCode
    }
    finally {
        Remove-Item -LiteralPath $stdoutPath, $stderrPath -Force -ErrorAction SilentlyContinue
    }
}

function Get-ImageAssociationMap {
    return [ordered]@{
        '.bmp'  = 'PhotoViewer.FileAssoc.Bitmap'
        '.dib'  = 'PhotoViewer.FileAssoc.Bitmap'
        '.gif'  = 'PhotoViewer.FileAssoc.Tiff'
        '.ico'  = 'PhotoViewer.FileAssoc.Bitmap'
        '.jfif' = 'PhotoViewer.FileAssoc.JFIF'
        '.jpe'  = 'PhotoViewer.FileAssoc.Jpeg'
        '.jpeg' = 'PhotoViewer.FileAssoc.Jpeg'
        '.jpg'  = 'PhotoViewer.FileAssoc.Jpeg'
        '.jxr'  = 'PhotoViewer.FileAssoc.Wdp'
        '.png'  = 'PhotoViewer.FileAssoc.Png'
        '.tif'  = 'PhotoViewer.FileAssoc.Tiff'
        '.tiff' = 'PhotoViewer.FileAssoc.Tiff'
        '.wdp'  = 'PhotoViewer.FileAssoc.Wdp'
    }
}
function Get-VideoAssociationMap {
    # These are the video and media-playlist extensions documented for
    # Windows Media Player 12. Actual playback still depends on installed codecs.
    $extensions = @(
        '.asf', '.asx', '.avi', '.dvr-ms', '.m1v', '.m2ts', '.m4v',
        '.mov', '.mp4', '.mp4v', '.mpg', '.mpeg', '.mpe', '.wm',
        '.wmv', '.wmx', '.wmd', '.wax', '.wvx', '.wpl',
        '.3g2', '.3gp', '.3gp2', '.3gpp', '.ivf'
    )
    $associations = [ordered]@{}
    foreach ($extension in $extensions) {
        $suffix = $extension.TrimStart('.').ToUpperInvariant()
        $associations[$extension] = ('FLASH.WindowsMediaPlayer.{0}' -f $suffix)
    }
    return $associations
}
function Register-WindowsPhotoViewer {
    Write-Section 'Registering Windows Photo Viewer'
    $candidateDlls = @()
    if ($env:ProgramFiles) { $candidateDlls += (Join-Path $env:ProgramFiles 'Windows Photo Viewer\PhotoViewer.dll') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidateDlls += (Join-Path $programFilesX86 'Windows Photo Viewer\PhotoViewer.dll') }
    $photoViewerDll = $candidateDlls | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $photoViewerDll) {
        Add-WarningMessage 'PhotoViewer.dll was not found. This Windows image may have removed Windows Photo Viewer; no unofficial DLL will be downloaded.'
        return $false
    }

    $imageAssociations = Get-ImageAssociationMap
    $capabilitiesPath = 'HKLM:\SOFTWARE\Microsoft\Windows Photo Viewer\Capabilities'
    $associationsPath = Join-Path $capabilitiesPath 'FileAssociations'
    $registeredApplicationsPath = 'HKLM:\SOFTWARE\RegisteredApplications'
    $classesRoot = 'HKLM:\SOFTWARE\Classes'
    $rundll32 = Join-Path $env:WINDIR 'System32\rundll32.exe'
    $openCommand = '"{0}" "{1}", ImageView_Fullscreen "%1"' -f $rundll32, $photoViewerDll
    try {
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationName' -Value 'Windows Photo Viewer'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'View and print pictures using Windows Photo Viewer.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",-1' -f $photoViewerDll)

        foreach ($extension in $imageAssociations.Keys) {
            $progId = [string]$imageAssociations[$extension]
            Set-RegistryString -Path $associationsPath -Name $extension -Value $progId

            $progIdPath = Join-Path $classesRoot $progId
            $iconPath = Join-Path $progIdPath 'DefaultIcon'
            $commandPath = Join-Path $progIdPath 'shell\open\command'
            $dropTargetPath = Join-Path $progIdPath 'shell\open\DropTarget'
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path $iconPath -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path $commandPath -Value $openCommand
            Set-RegistryString -Path $dropTargetPath -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        $applicationCommandPath = Join-Path $applicationOpenPath 'command'
        $applicationDropTargetPath = Join-Path $applicationOpenPath 'DropTarget'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path $applicationCommandPath -Value $openCommand
        Set-RegistryString -Path $applicationDropTargetPath -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy file handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; the Media Player capability may need a restart before file handlers can be registered.'
        }
        else {
            Add-Failure 'Windows Media Player Legacy was not found after capability installation. No video associations were written.'
        }
        return $false
    }

    $videoAssociations = Get-VideoAssociationMap
    $capabilitiesPath = 'HKLM:\SOFTWARE\FLASH\WindowsMediaPlayerLegacy\Capabilities'
    $associationsPath = Join-Path $capabilitiesPath 'FileAssociations'
    $registeredApplicationsPath = 'HKLM:\SOFTWARE\RegisteredApplications'
    $classesRoot = 'HKLM:\SOFTWARE\Classes'
    $openCommand = '"{0}" "%L"' -f $playerExe
    try {
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationName' -Value 'Windows Media Player Legacy'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play video and media files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy (FLASH)' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

        $applicationPath = Join-Path $classesRoot 'Applications\wmplayer.exe'
        Set-RegistryString -Path $applicationPath -Name 'FriendlyAppName' -Value 'Windows Media Player Legacy'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $videoAssociations.Keys) {
            $progId = [string]$videoAssociations[$extension]
            Set-RegistryString -Path $associationsPath -Name $extension -Value $progId
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''

            $progIdPath = Join-Path $classesRoot $progId
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Media Player Legacy video'
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Media Player Legacy video'
            Set-RegistryString -Path $progIdPath -Name 'Application' -Value 'wmplayer.exe'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",0' -f $playerExe)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
        }
        Write-Host ("[FLASH] Registered Windows Media Player Legacy for {0} video/playlist extensions." -f $videoAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Invoke-DismDefaultAssociationsImport {
    param([Parameter(Mandatory = $true)][string]$XmlPath)
    $dismExecutable = Join-Path $env:WINDIR 'System32\dism.exe'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $sysnativeDism = Join-Path $env:WINDIR 'Sysnative\dism.exe'
        if (Test-Path -LiteralPath $sysnativeDism) { $dismExecutable = $sysnativeDism }
    }
    if (-not (Test-Path -LiteralPath $dismExecutable)) {
        throw ("The inbox DISM executable was not found: {0}" -f $dismExecutable)
    }

    $stdoutPath = Join-Path $env:TEMP ("FLASH-DISM-Associations-{0}.stdout.log" -f $PID)
    $stderrPath = Join-Path $env:TEMP ("FLASH-DISM-Associations-{0}.stderr.log" -f $PID)
    try {
        $arguments = @('/Online', ('/Import-DefaultAppAssociations:"{0}"' -f $XmlPath), '/English')
        $process = Start-Process -FilePath $dismExecutable -ArgumentList $arguments -Wait -PassThru -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -ErrorAction Stop
        $lines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $lines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $lines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $lines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
        }
        if ($process.ExitCode -ne 0) {
            $details = ($lines | Select-Object -Last 10) -join ' | '
            throw ("DISM /Import-DefaultAppAssociations failed with exit code {0}: {1}" -f $process.ExitCode, $details)
        }
        return $true
    }
    finally {
        Remove-Item -LiteralPath $stdoutPath, $stderrPath -Force -ErrorAction SilentlyContinue
    }
}
function Set-SystemWideDefaultAssociations {
    param(
        [Parameter(Mandatory = $true)][System.Collections.IDictionary]$ImageAssociations,
        [Parameter(Mandatory = $true)][System.Collections.IDictionary]$VideoAssociations,
        [Parameter(Mandatory = $true)][string]$EditionId
    )
    Write-Section 'Applying system-wide default application associations'
    $allAssociations = [ordered]@{}
    foreach ($extension in $ImageAssociations.Keys) {
        $allAssociations[$extension] = [ordered]@{
            ProgId = [string]$ImageAssociations[$extension]
            ApplicationName = 'Windows Photo Viewer'
        }
    }
    foreach ($extension in $VideoAssociations.Keys) {
        $allAssociations[$extension] = [ordered]@{
            ProgId = [string]$VideoAssociations[$extension]
            ApplicationName = 'Windows Media Player Legacy'
        }
    }

    $directory = Join-Path $env:ProgramData 'FLASH\WindowsLegacyMedia'
    $xmlPath = Join-Path $directory 'DefaultAssociations.xml'
    if (-not $script:CommandRuntime.ShouldProcess($xmlPath, 'Write machine-wide default-app association policy XML')) {
        return $false
    }
    New-Item -Path $directory -ItemType Directory -Force -ErrorAction Stop | Out-Null

    $document = New-Object System.Xml.XmlDocument
    $declaration = $document.CreateXmlDeclaration('1.0', 'UTF-8', $null)
    [void]$document.AppendChild($declaration)
    $root = $document.CreateElement('DefaultAssociations')
    [void]$document.AppendChild($root)
    foreach ($extension in $allAssociations.Keys) {
        $association = $document.CreateElement('Association')
        $association.SetAttribute('Identifier', [string]$extension)
        $association.SetAttribute('ProgId', [string]$allAssociations[$extension].ProgId)
        $association.SetAttribute('ApplicationName', [string]$allAssociations[$extension].ApplicationName)
        [void]$root.AppendChild($association)
    }
    $document.Save($xmlPath)

    if ($script:CommandRuntime.ShouldProcess($xmlPath, 'Import default associations into the online Windows image')) {
        try {
            [void](Invoke-DismDefaultAssociationsImport -XmlPath $xmlPath)
            Write-Host '[FLASH] Imported default associations for new user profiles (first sign-in).' -ForegroundColor Green
        }
        catch {
            Add-WarningMessage ("DISM default-association import did not complete: {0}" -f $_.Exception.Message)
        }
    }

    # Microsoft documents this device policy on Pro, Enterprise, Education and IoT Enterprise.
    # Windows applies the configured association file at user sign-in.
    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default apps will be applied at sign-in for users on this PC.' -ForegroundColor Green
            Write-Host '[FLASH] Sign out and sign back in to apply the policy to the current session.' -ForegroundColor Yellow
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not expose Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; select defaults manually for existing accounts in Settings." -f $EditionId)
    return $false
}

function Install-LegacyDirectXRuntime {
    Write-Section 'Installing Microsoft DirectX legacy side-by-side libraries'
    $downloadUrl = 'https://download.microsoft.com/download/8/4/a/84a35bf1-dafe-4ae8-82af-ad2ae20b6b14/directx_Jun2010_redist.exe'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install Microsoft DirectX End-User Runtimes (June 2010)')) { return $false }
    $workDirectory = Join-Path $env:TEMP ('FLASH-DirectX-June2010-{0}' -f $PID)
    $extractDirectory = Join-Path $workDirectory 'Extracted'
    $installerPath = Join-Path $workDirectory 'directx_Jun2010_redist.exe'
    try {
        New-Item -Path $extractDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft 95.6 MB DirectX redistributable...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 5 -ErrorAction Stop
        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 80MB -or $download.Length -gt 120MB) { throw ("Unexpected DirectX package size: {0} bytes." -f $download.Length) }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }
        $extractArguments = '/Q /T:"{0}"' -f $extractDirectory
        $extractProcess = Start-Process -FilePath $installerPath -ArgumentList $extractArguments -Wait -PassThru
        if ($extractProcess.ExitCode -ne 0) { throw ("DirectX extraction exited with code {0}." -f $extractProcess.ExitCode) }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Start-Process -FilePath $dxSetup.FullName -ArgumentList '/silent' -Wait -PassThru
        if ($installProcess.ExitCode -eq 3010) { $script:RestartRequired = $true }
        elseif ($installProcess.ExitCode -ne 0) { throw ("DirectX setup exited with code {0}." -f $installProcess.ExitCode) }
        Write-Host '[FLASH] Microsoft DirectX legacy side-by-side runtime installation completed.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("DirectX legacy runtime installation failed: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

# Use inbox Windows PowerShell for Windows DISM servicing.
if ($PSVersionTable.PSEdition -eq 'Core') {
    $windowsPowerShell = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $windowsPowerShell = Join-Path $env:WINDIR 'Sysnative\WindowsPowerShell\v1.0\powershell.exe'
    }
    if (Test-Path -LiteralPath $windowsPowerShell) {
        $hostArguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath))
        if ($SkipLegacyDirectX) { $hostArguments += '-SkipLegacyDirectX' }
        if ($SkipDefaultAppsSettings) { $hostArguments += '-SkipDefaultAppsSettings' }
        if ($WhatIfPreference) { $hostArguments += '-WhatIf' }
        $hostProcess = Start-Process -FilePath $windowsPowerShell -ArgumentList $hostArguments -Wait -PassThru
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
$logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
try {
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch { Add-WarningMessage ("Could not start transcript logging: {0}" -f $_.Exception.Message) }

try {
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ' FLASH WINDOWS LEGACY MEDIA + DIRECTX SETUP' -ForegroundColor Cyan
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ("[FLASH] Log: {0}" -f $logPath) -ForegroundColor DarkGray
    try { Import-Module Dism -ErrorAction Stop }
    catch {
        Add-Failure ("The Windows DISM PowerShell module could not be loaded: {0}" -f $_.Exception.Message)
        throw
    }

    $windowsVersion = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction Stop
    $editionId = [string]$windowsVersion.EditionID
    Write-Host ("[FLASH] Detected edition: {0}; build: {1}" -f $editionId, $windowsVersion.CurrentBuild) -ForegroundColor DarkGray

    Write-Section 'Enabling DirectPlay'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    Write-Section 'Restoring Windows Media Player Legacy'
    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities; will try optional-feature path: {0}" -f $_.Exception.Message) }

    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    }

    $wmpCapabilities = @($capabilities | Where-Object { $_.Name -like 'Media.WindowsMediaPlayer*' })
    $wmpReady = $false
    if ($wmpCapabilities.Count -gt 0) {
        $wmpReady = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.WindowsMediaPlayer*' -FriendlyName 'Windows Media Player Legacy'
    }
    if (-not $wmpReady) {
        Write-Section 'Trying the Windows Media Player optional-feature fallback'
        $wmpReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be installed from this Windows image.'
    }

    $photoViewerReady = Register-WindowsPhotoViewer
    if (-not $photoViewerReady) {
        Add-Failure 'Windows Photo Viewer is missing or could not be registered. Image defaults will not be assigned to an unavailable viewer.'
    }
    $mediaPlayerReady = $false
    if ($wmpReady) { $mediaPlayerReady = Register-WindowsMediaPlayerLegacy }

    if (-not $SkipLegacyDirectX) { [void](Install-LegacyDirectXRuntime) }
    else { Write-Host '[FLASH] Legacy DirectX redistributable installation skipped by request.' -ForegroundColor Yellow }

    $imageAssociations = if ($photoViewerReady) { Get-ImageAssociationMap } else { [ordered]@{} }
    $videoAssociations = if ($mediaPlayerReady) { Get-VideoAssociationMap } else { [ordered]@{} }
    if ($imageAssociations.Count -gt 0 -or $videoAssociations.Count -gt 0) {
        [void](Set-SystemWideDefaultAssociations -ImageAssociations $imageAssociations -VideoAssociations $videoAssociations -EditionId $editionId)
    }

    Write-Section 'Default application policy'
    if ($editionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)') {
        Write-Host '[FLASH] System-wide defaults are configured by Windows policy and will be applied at the next user sign-in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                Start-Process 'ms-settings:defaultapps'
            }
        }
    }
    if ($script:RestartRequired) {
        Write-Host '[FLASH] Restart Windows before relying on newly installed media components. Then sign out and back in to apply default associations.' -ForegroundColor Yellow
    }

    Write-Section 'Result'
    if ($script:RestartRequired) {
        Write-Host '[FLASH] A Windows restart is required to complete one or more installations.' -ForegroundColor Yellow
    }
    else { Write-Host '[FLASH] No servicing restart was reported.' -ForegroundColor Green }
    Write-Host ("[FLASH] Log saved to: {0}" -f $logPath) -ForegroundColor DarkGray
    if ($script:Warnings.Count -gt 0) { Write-Host ("[FLASH] Warnings: {0}" -f $script:Warnings.Count) -ForegroundColor Yellow }
    if ($script:Failures.Count -gt 0) {
        Write-Host ("[FLASH] Failed operations: {0}" -f $script:Failures.Count) -ForegroundColor Red
        foreach ($failure in $script:Failures) { Write-Host ("  - {0}" -f $failure) -ForegroundColor Red }
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure $_.Exception.Message
    Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
) {
        $hive = [Microsoft.Win32.RegistryHive]::LocalMachine
        $subKey = $Matches[1] -replace '/', '\'
    }
    elseif ($Path -match '^HKCU:\\\\(.+)function Enable-OptionalWindowsFeature {
    param([Parameter(Mandatory = $true)][string]$FeatureName)
    try { $feature = Get-WindowsOptionalFeature -Online -FeatureName $FeatureName -ErrorAction Stop }
    catch {
        Add-WarningMessage ("Windows optional feature '{0}' is not exposed by this image: {1}" -f $FeatureName, $_.Exception.Message)
        return $false
    }
    if ($feature.State -eq 'Enabled' -or $feature.State -eq 'EnablePending') {
        Write-Host ("[FLASH] {0} is already enabled." -f $FeatureName) -ForegroundColor Green
        if ($feature.State -eq 'EnablePending') { $script:RestartRequired = $true }
        return $true
    }
    if (-not $script:CommandRuntime.ShouldProcess($FeatureName, 'Enable Windows optional feature')) { return $false }
    try {
        $result = Enable-WindowsOptionalFeature -Online -FeatureName $FeatureName -All -NoRestart -ErrorAction Stop
        if ($result -and $result.PSObject.Properties['RestartNeeded'] -and $result.RestartNeeded) { $script:RestartRequired = $true }
        $verified = Get-WindowsOptionalFeature -Online -FeatureName $FeatureName -ErrorAction Stop
        if ($verified.State -eq 'Enabled' -or $verified.State -eq 'EnablePending') {
            if ($verified.State -eq 'EnablePending') { $script:RestartRequired = $true }
            Write-Host ("[FLASH] Enabled and verified: {0}" -f $FeatureName) -ForegroundColor Green
            return $true
        }
        Add-Failure ("Windows did not report feature '{0}' as enabled (state: {1})." -f $FeatureName, $verified.State)
        return $false
    }
    catch {
        Add-Failure ("Could not enable Windows feature '{0}': {1}" -f $FeatureName, $_.Exception.Message)
        return $false
    }
}
function Install-WindowsCapabilitiesByPattern {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyCollection()][object[]]$Capabilities,
        [Parameter(Mandatory = $true)][string]$NamePattern,
        [Parameter(Mandatory = $true)][string]$FriendlyName
    )
    $matches = @($Capabilities | Where-Object { $_.Name -like $NamePattern })
    if ($matches.Count -eq 0) { return $false }
    $allReady = $true
    foreach ($capability in $matches) {
        if ($capability.State -eq 'Installed') {
            Write-Host ("[FLASH] {0} capability is already installed: {1}" -f $FriendlyName, $capability.Name) -ForegroundColor Green
            continue
        }
        if ($capability.State -eq 'InstallPending') {
            Write-Host ("[FLASH] {0} capability is pending a restart: {1}" -f $FriendlyName, $capability.Name) -ForegroundColor Yellow
            $script:RestartRequired = $true
            continue
        }
        if ($capability.State -notin @('NotPresent', 'Staged')) {
            Add-WarningMessage ("Skipping {0}; current capability state is '{1}'." -f $capability.Name, $capability.State)
            $allReady = $false
            continue
        }
        if (-not $script:CommandRuntime.ShouldProcess($capability.Name, ("Install {0} from Windows servicing" -f $FriendlyName))) {
            $allReady = $false
            continue
        }
        try {
            [void](Invoke-DismCapabilityInstall -CapabilityName $capability.Name)
            $confirmed = Get-WindowsCapability -Online -Name $capability.Name -ErrorAction Stop
            if ($confirmed.State -eq 'Installed') {
                Write-Host ("[FLASH] Installed and verified: {0}" -f $capability.Name) -ForegroundColor Green
            }
            elseif ($confirmed.State -eq 'InstallPending') {
                Write-Host ("[FLASH] Installation is pending a restart: {0}" -f $capability.Name) -ForegroundColor Yellow
                $script:RestartRequired = $true
            }
            else {
                Add-Failure ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-Failure ("Could not install {0} capability '{1}': {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Call inbox DISM directly instead of Add-WindowsCapability. This avoids
    # PowerShell DISM-provider/module-loading failures while using the same
    # Windows servicing capability API and the exact capability name reported
    # by Get-WindowsCapability.
    $dismExecutable = Join-Path $env:WINDIR 'System32\dism.exe'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $sysnativeDism = Join-Path $env:WINDIR 'Sysnative\dism.exe'
        if (Test-Path -LiteralPath $sysnativeDism) { $dismExecutable = $sysnativeDism }
    }
    if (-not (Test-Path -LiteralPath $dismExecutable)) {
        throw ("The inbox DISM executable was not found: {0}" -f $dismExecutable)
    }

    $tempPrefix = Join-Path $env:TEMP ("FLASH-DISM-Capability-{0}-{1}" -f $PID, [Guid]::NewGuid().ToString('N'))
    $stdoutPath = $tempPrefix + '.stdout.log'
    $stderrPath = $tempPrefix + '.stderr.log'
    try {
        $arguments = @(
            '/Online',
            '/Add-Capability',
            ('/CapabilityName:{0}' -f $CapabilityName),
            '/NoRestart',
            '/English'
        )
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Start-Process -FilePath $dismExecutable -ArgumentList $arguments -Wait -PassThru -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -ErrorAction Stop

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) {
            $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue)
        }
        if (Test-Path -LiteralPath $stderrPath) {
            $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue)
        }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) {
                Write-Host ("[DISM] {0}" -f $line)
            }
        }

        if ($process.ExitCode -eq 3010 -or $process.ExitCode -eq 1641) {
            $script:RestartRequired = $true
            Write-Host ("[FLASH] DISM completed with restart required (exit code {0})." -f $process.ExitCode) -ForegroundColor Yellow
        }
        elseif ($process.ExitCode -ne 0) {
            $details = ($outputLines | Select-Object -Last 12) -join ' | '
            if ([string]::IsNullOrWhiteSpace($details)) { $details = 'DISM did not return additional diagnostic text.' }
            throw ("DISM /Add-Capability failed with exit code {0}: {1}" -f $process.ExitCode, $details)
        }
        else {
            Write-Host ("[FLASH] DISM completed successfully for {0}." -f $CapabilityName) -ForegroundColor Green
        }
        return $process.ExitCode
    }
    finally {
        Remove-Item -LiteralPath $stdoutPath, $stderrPath -Force -ErrorAction SilentlyContinue
    }
}

function Register-WindowsPhotoViewer {
    Write-Section 'Registering Windows Photo Viewer'
    $candidateDlls = @()
    if ($env:ProgramFiles) { $candidateDlls += (Join-Path $env:ProgramFiles 'Windows Photo Viewer\PhotoViewer.dll') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidateDlls += (Join-Path $programFilesX86 'Windows Photo Viewer\PhotoViewer.dll') }
    $photoViewerDll = $candidateDlls | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $photoViewerDll) {
        Add-WarningMessage 'PhotoViewer.dll was not found. This Windows image may have removed Windows Photo Viewer; no unofficial DLL will be downloaded.'
        return $false
    }

    # Register the image formats exposed by Windows' built-in WIC codecs.
    # This includes bitmap, GIF, ICO, JPEG, JPEG XR/HD Photo, PNG, TIFF and DDS.
    $extensions = @(
        '.bmp', '.dib', '.gif', '.ico', '.jfif', '.jpe', '.jpeg',
        '.jpg', '.jxr', '.png', '.tif', '.tiff', '.wdp', '.dds'
    )
    $capabilitiesPath = 'HKLM:\SOFTWARE\Microsoft\Windows Photo Viewer\Capabilities'
    $associationsPath = Join-Path $capabilitiesPath 'FileAssociations'
    $registeredApplicationsPath = 'HKLM:\SOFTWARE\RegisteredApplications'
    $classesRoot = 'HKLM:\SOFTWARE\Classes'
    $progIdPath = Join-Path $classesRoot 'PhotoViewer.FileAssoc.Tiff'
    $iconPath = Join-Path $progIdPath 'DefaultIcon'
    $openPath = Join-Path $progIdPath 'shell\open'
    $commandPath = Join-Path $openPath 'command'
    $dropTargetPath = Join-Path $openPath 'DropTarget'
    $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
    $applicationOpenPath = Join-Path $applicationPath 'shell\open'
    $applicationCommandPath = Join-Path $applicationOpenPath 'command'
    $applicationDropTargetPath = Join-Path $applicationOpenPath 'DropTarget'
    $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
    $rundll32 = Join-Path $env:WINDIR 'System32\rundll32.exe'
    $openCommand = '"{0}" "{1}", ImageView_Fullscreen "%1"' -f $rundll32, $photoViewerDll
    try {
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationName' -Value 'Windows Photo Viewer'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'View and print pictures using Windows Photo Viewer.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",-1' -f $photoViewerDll)
        foreach ($extension in $extensions) {
            Set-RegistryString -Path $associationsPath -Name $extension -Value 'PhotoViewer.FileAssoc.Tiff'
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
        Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
        Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
        Set-RegistryDefaultString -Path $iconPath -Value ('"{0}",-1' -f $photoViewerDll)
        Set-RegistryDefaultString -Path $commandPath -Value $openCommand
        Set-RegistryString -Path $dropTargetPath -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path $applicationCommandPath -Value $openCommand
        Set-RegistryString -Path $applicationDropTargetPath -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        Write-Host ("[FLASH] Registered Windows Photo Viewer ({0}) for {1} image extensions." -f $photoViewerDll, $extensions.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Install-LegacyDirectXRuntime {
    Write-Section 'Installing Microsoft DirectX legacy side-by-side libraries'
    $downloadUrl = 'https://download.microsoft.com/download/8/4/a/84a35bf1-dafe-4ae8-82af-ad2ae20b6b14/directx_Jun2010_redist.exe'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install Microsoft DirectX End-User Runtimes (June 2010)')) { return $false }
    $workDirectory = Join-Path $env:TEMP ('FLASH-DirectX-June2010-{0}' -f $PID)
    $extractDirectory = Join-Path $workDirectory 'Extracted'
    $installerPath = Join-Path $workDirectory 'directx_Jun2010_redist.exe'
    try {
        New-Item -Path $extractDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft 95.6 MB DirectX redistributable...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 5 -ErrorAction Stop
        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 80MB -or $download.Length -gt 120MB) { throw ("Unexpected DirectX package size: {0} bytes." -f $download.Length) }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }
        $extractArguments = '/Q /T:"{0}"' -f $extractDirectory
        $extractProcess = Start-Process -FilePath $installerPath -ArgumentList $extractArguments -Wait -PassThru
        if ($extractProcess.ExitCode -ne 0) { throw ("DirectX extraction exited with code {0}." -f $extractProcess.ExitCode) }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Start-Process -FilePath $dxSetup.FullName -ArgumentList '/silent' -Wait -PassThru
        if ($installProcess.ExitCode -eq 3010) { $script:RestartRequired = $true }
        elseif ($installProcess.ExitCode -ne 0) { throw ("DirectX setup exited with code {0}." -f $installProcess.ExitCode) }
        Write-Host '[FLASH] Microsoft DirectX legacy side-by-side runtime installation completed.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("DirectX legacy runtime installation failed: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

# Use inbox Windows PowerShell for Windows DISM servicing.
if ($PSVersionTable.PSEdition -eq 'Core') {
    $windowsPowerShell = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $windowsPowerShell = Join-Path $env:WINDIR 'Sysnative\WindowsPowerShell\v1.0\powershell.exe'
    }
    if (Test-Path -LiteralPath $windowsPowerShell) {
        $hostArguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath))
        if ($SkipLegacyDirectX) { $hostArguments += '-SkipLegacyDirectX' }
        if ($SkipDefaultAppsSettings) { $hostArguments += '-SkipDefaultAppsSettings' }
        if ($WhatIfPreference) { $hostArguments += '-WhatIf' }
        $hostProcess = Start-Process -FilePath $windowsPowerShell -ArgumentList $hostArguments -Wait -PassThru
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
$logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
try {
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch { Add-WarningMessage ("Could not start transcript logging: {0}" -f $_.Exception.Message) }

try {
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ' FLASH WINDOWS LEGACY MEDIA + DIRECTX SETUP' -ForegroundColor Cyan
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ("[FLASH] Log: {0}" -f $logPath) -ForegroundColor DarkGray
    try { Import-Module Dism -ErrorAction Stop }
    catch {
        Add-Failure ("The Windows DISM PowerShell module could not be loaded: {0}" -f $_.Exception.Message)
        throw
    }

    $windowsVersion = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction Stop
    $editionId = [string]$windowsVersion.EditionID
    Write-Host ("[FLASH] Detected edition: {0}; build: {1}" -f $editionId, $windowsVersion.CurrentBuild) -ForegroundColor DarkGray

    Write-Section 'Enabling DirectPlay'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    Write-Section 'Restoring Windows Media Player Legacy'
    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities; will try optional-feature path: {0}" -f $_.Exception.Message) }

    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    }

    $wmpCapabilities = @($capabilities | Where-Object { $_.Name -like 'Media.WindowsMediaPlayer*' })
    if ($wmpCapabilities.Count -gt 0) {
        $wmpReady = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.WindowsMediaPlayer*' -FriendlyName 'Windows Media Player Legacy'
    }
    else { $wmpReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer' }
    if (-not $wmpReady) { Add-Failure 'Windows Media Player Legacy is not available or could not be installed from this Windows image.' }

    if (-not (Register-WindowsPhotoViewer)) { Add-Failure 'Windows Photo Viewer could not be registered on this Windows image.' }
    if (-not $SkipLegacyDirectX) { [void](Install-LegacyDirectXRuntime) }
    else { Write-Host '[FLASH] Legacy DirectX redistributable installation skipped by request.' -ForegroundColor Yellow }

    Write-Section 'Default application selection'
    Write-Host '[FLASH] Windows protects per-user default-app choices. Photo Viewer is registered, but file associations are not forced.' -ForegroundColor Yellow
    Write-Host '[FLASH] In Default apps, select Photo Viewer for image extensions and Windows Media Player Legacy for audio/video extensions.' -ForegroundColor Yellow
    if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
        if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for manual default-app selection')) {
            Start-Process 'ms-settings:defaultapps'
        }
    }
    elseif ($script:RestartRequired) {
        Write-Host '[FLASH] Restart Windows first; then open Settings > Apps > Default apps.' -ForegroundColor Yellow
    }

    Write-Section 'Result'
    if ($script:RestartRequired) {
        Write-Host '[FLASH] A Windows restart is required to complete one or more installations.' -ForegroundColor Yellow
    }
    else { Write-Host '[FLASH] No servicing restart was reported.' -ForegroundColor Green }
    Write-Host ("[FLASH] Log saved to: {0}" -f $logPath) -ForegroundColor DarkGray
    if ($script:Warnings.Count -gt 0) { Write-Host ("[FLASH] Warnings: {0}" -f $script:Warnings.Count) -ForegroundColor Yellow }
    if ($script:Failures.Count -gt 0) {
        Write-Host ("[FLASH] Failed operations: {0}" -f $script:Failures.Count) -ForegroundColor Red
        foreach ($failure in $script:Failures) { Write-Host ("  - {0}" -f $failure) -ForegroundColor Red }
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure $_.Exception.Message
    Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
) {
        $hive = [Microsoft.Win32.RegistryHive]::CurrentUser
        $subKey = $Matches[1] -replace '/', '\'
    }
    else {
        throw ("Unsupported registry path for safe 64-bit write: {0}" -f $Path)
    }

    $view = if ([Environment]::Is64BitOperatingSystem) {
        [Microsoft.Win32.RegistryView]::Registry64
    }
    else {
        [Microsoft.Win32.RegistryView]::Registry32
    }
    $baseKey = $null
    $key = $null
    try {
        $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey($hive, $view)
        $key = $baseKey.CreateSubKey($subKey, $true)
        if ($null -eq $key) {
            throw ("Windows did not grant write access to registry key: {0}" -f $Path)
        }
        $key.SetValue($Name, $Value, $Kind)
        $key.Flush()
        $readBack = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        if ($null -eq $readBack -or [string]$readBack -ne [string]$Value) {
            throw ("Registry read-back verification failed for {0}\{1}." -f $Path, $Name)
        }
    }
    catch [System.Security.SecurityException] {
        throw ("Access denied writing {0}\{1}. Run this script from an elevated administrator session. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Run this script from an elevated administrator session. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    finally {
        if ($key) { $key.Dispose() }
        if ($baseKey) { $baseKey.Dispose() }
    }
}
function Set-RegistryString {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Value
    )
    Set-RegistryValue -Path $Path -Name $Name -Value $Value -Kind ([Microsoft.Win32.RegistryValueKind]::String) -Action 'Set machine registry string'
}
function Set-RegistryDword {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][int]$Value
    )
    Set-RegistryValue -Path $Path -Name $Name -Value $Value -Kind ([Microsoft.Win32.RegistryValueKind]::DWord) -Action 'Set machine registry DWORD'
}
function Set-RegistryDefaultString {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Value
    )
    Set-RegistryValue -Path $Path -Name '' -Value $Value -Kind ([Microsoft.Win32.RegistryValueKind]::String) -Action 'Set machine registry default value'
}
function Enable-OptionalWindowsFeature {
    param([Parameter(Mandatory = $true)][string]$FeatureName)
    try { $feature = Get-WindowsOptionalFeature -Online -FeatureName $FeatureName -ErrorAction Stop }
    catch {
        Add-WarningMessage ("Windows optional feature '{0}' is not exposed by this image: {1}" -f $FeatureName, $_.Exception.Message)
        return $false
    }
    if ($feature.State -eq 'Enabled' -or $feature.State -eq 'EnablePending') {
        Write-Host ("[FLASH] {0} is already enabled." -f $FeatureName) -ForegroundColor Green
        if ($feature.State -eq 'EnablePending') { $script:RestartRequired = $true }
        return $true
    }
    if (-not $script:CommandRuntime.ShouldProcess($FeatureName, 'Enable Windows optional feature')) { return $false }
    try {
        $result = Enable-WindowsOptionalFeature -Online -FeatureName $FeatureName -All -NoRestart -ErrorAction Stop
        if ($result -and $result.PSObject.Properties['RestartNeeded'] -and $result.RestartNeeded) { $script:RestartRequired = $true }
        $verified = Get-WindowsOptionalFeature -Online -FeatureName $FeatureName -ErrorAction Stop
        if ($verified.State -eq 'Enabled' -or $verified.State -eq 'EnablePending') {
            if ($verified.State -eq 'EnablePending') { $script:RestartRequired = $true }
            Write-Host ("[FLASH] Enabled and verified: {0}" -f $FeatureName) -ForegroundColor Green
            return $true
        }
        Add-Failure ("Windows did not report feature '{0}' as enabled (state: {1})." -f $FeatureName, $verified.State)
        return $false
    }
    catch {
        Add-Failure ("Could not enable Windows feature '{0}': {1}" -f $FeatureName, $_.Exception.Message)
        return $false
    }
}
function Install-WindowsCapabilitiesByPattern {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyCollection()][object[]]$Capabilities,
        [Parameter(Mandatory = $true)][string]$NamePattern,
        [Parameter(Mandatory = $true)][string]$FriendlyName
    )
    $matches = @($Capabilities | Where-Object { $_.Name -like $NamePattern })
    if ($matches.Count -eq 0) { return $false }
    $allReady = $true
    foreach ($capability in $matches) {
        if ($capability.State -eq 'Installed') {
            Write-Host ("[FLASH] {0} capability is already installed: {1}" -f $FriendlyName, $capability.Name) -ForegroundColor Green
            continue
        }
        if ($capability.State -eq 'InstallPending') {
            Write-Host ("[FLASH] {0} capability is pending a restart: {1}" -f $FriendlyName, $capability.Name) -ForegroundColor Yellow
            $script:RestartRequired = $true
            continue
        }
        if ($capability.State -notin @('NotPresent', 'Staged')) {
            Add-WarningMessage ("Skipping {0}; current capability state is '{1}'." -f $capability.Name, $capability.State)
            $allReady = $false
            continue
        }
        if (-not $script:CommandRuntime.ShouldProcess($capability.Name, ("Install {0} from Windows servicing" -f $FriendlyName))) {
            $allReady = $false
            continue
        }
        try {
            [void](Invoke-DismCapabilityInstall -CapabilityName $capability.Name)
            $confirmed = Get-WindowsCapability -Online -Name $capability.Name -ErrorAction Stop
            if ($confirmed.State -eq 'Installed') {
                Write-Host ("[FLASH] Installed and verified: {0}" -f $capability.Name) -ForegroundColor Green
            }
            elseif ($confirmed.State -eq 'InstallPending') {
                Write-Host ("[FLASH] Installation is pending a restart: {0}" -f $capability.Name) -ForegroundColor Yellow
                $script:RestartRequired = $true
            }
            else {
                Add-Failure ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-Failure ("Could not install {0} capability '{1}': {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Call inbox DISM directly instead of Add-WindowsCapability. This avoids
    # PowerShell DISM-provider/module-loading failures while using the same
    # Windows servicing capability API and the exact capability name reported
    # by Get-WindowsCapability.
    $dismExecutable = Join-Path $env:WINDIR 'System32\dism.exe'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $sysnativeDism = Join-Path $env:WINDIR 'Sysnative\dism.exe'
        if (Test-Path -LiteralPath $sysnativeDism) { $dismExecutable = $sysnativeDism }
    }
    if (-not (Test-Path -LiteralPath $dismExecutable)) {
        throw ("The inbox DISM executable was not found: {0}" -f $dismExecutable)
    }

    $tempPrefix = Join-Path $env:TEMP ("FLASH-DISM-Capability-{0}-{1}" -f $PID, [Guid]::NewGuid().ToString('N'))
    $stdoutPath = $tempPrefix + '.stdout.log'
    $stderrPath = $tempPrefix + '.stderr.log'
    try {
        $arguments = @(
            '/Online',
            '/Add-Capability',
            ('/CapabilityName:{0}' -f $CapabilityName),
            '/NoRestart',
            '/English'
        )
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Start-Process -FilePath $dismExecutable -ArgumentList $arguments -Wait -PassThru -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -ErrorAction Stop

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) {
            $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue)
        }
        if (Test-Path -LiteralPath $stderrPath) {
            $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue)
        }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) {
                Write-Host ("[DISM] {0}" -f $line)
            }
        }

        if ($process.ExitCode -eq 3010 -or $process.ExitCode -eq 1641) {
            $script:RestartRequired = $true
            Write-Host ("[FLASH] DISM completed with restart required (exit code {0})." -f $process.ExitCode) -ForegroundColor Yellow
        }
        elseif ($process.ExitCode -ne 0) {
            $details = ($outputLines | Select-Object -Last 12) -join ' | '
            if ([string]::IsNullOrWhiteSpace($details)) { $details = 'DISM did not return additional diagnostic text.' }
            throw ("DISM /Add-Capability failed with exit code {0}: {1}" -f $process.ExitCode, $details)
        }
        else {
            Write-Host ("[FLASH] DISM completed successfully for {0}." -f $CapabilityName) -ForegroundColor Green
        }
        return $process.ExitCode
    }
    finally {
        Remove-Item -LiteralPath $stdoutPath, $stderrPath -Force -ErrorAction SilentlyContinue
    }
}

function Register-WindowsPhotoViewer {
    Write-Section 'Registering Windows Photo Viewer'
    $candidateDlls = @()
    if ($env:ProgramFiles) { $candidateDlls += (Join-Path $env:ProgramFiles 'Windows Photo Viewer\PhotoViewer.dll') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidateDlls += (Join-Path $programFilesX86 'Windows Photo Viewer\PhotoViewer.dll') }
    $photoViewerDll = $candidateDlls | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $photoViewerDll) {
        Add-WarningMessage 'PhotoViewer.dll was not found. This Windows image may have removed Windows Photo Viewer; no unofficial DLL will be downloaded.'
        return $false
    }

    # Register the image formats exposed by Windows' built-in WIC codecs.
    # This includes bitmap, GIF, ICO, JPEG, JPEG XR/HD Photo, PNG, TIFF and DDS.
    $extensions = @(
        '.bmp', '.dib', '.gif', '.ico', '.jfif', '.jpe', '.jpeg',
        '.jpg', '.jxr', '.png', '.tif', '.tiff', '.wdp', '.dds'
    )
    $capabilitiesPath = 'HKLM:\SOFTWARE\Microsoft\Windows Photo Viewer\Capabilities'
    $associationsPath = Join-Path $capabilitiesPath 'FileAssociations'
    $registeredApplicationsPath = 'HKLM:\SOFTWARE\RegisteredApplications'
    $classesRoot = 'HKLM:\SOFTWARE\Classes'
    $progIdPath = Join-Path $classesRoot 'PhotoViewer.FileAssoc.Tiff'
    $iconPath = Join-Path $progIdPath 'DefaultIcon'
    $openPath = Join-Path $progIdPath 'shell\open'
    $commandPath = Join-Path $openPath 'command'
    $dropTargetPath = Join-Path $openPath 'DropTarget'
    $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
    $applicationOpenPath = Join-Path $applicationPath 'shell\open'
    $applicationCommandPath = Join-Path $applicationOpenPath 'command'
    $applicationDropTargetPath = Join-Path $applicationOpenPath 'DropTarget'
    $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
    $rundll32 = Join-Path $env:WINDIR 'System32\rundll32.exe'
    $openCommand = '"{0}" "{1}", ImageView_Fullscreen "%1"' -f $rundll32, $photoViewerDll
    try {
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationName' -Value 'Windows Photo Viewer'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'View and print pictures using Windows Photo Viewer.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",-1' -f $photoViewerDll)
        foreach ($extension in $extensions) {
            Set-RegistryString -Path $associationsPath -Name $extension -Value 'PhotoViewer.FileAssoc.Tiff'
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
        Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
        Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
        Set-RegistryDefaultString -Path $iconPath -Value ('"{0}",-1' -f $photoViewerDll)
        Set-RegistryDefaultString -Path $commandPath -Value $openCommand
        Set-RegistryString -Path $dropTargetPath -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path $applicationCommandPath -Value $openCommand
        Set-RegistryString -Path $applicationDropTargetPath -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        Write-Host ("[FLASH] Registered Windows Photo Viewer ({0}) for {1} image extensions." -f $photoViewerDll, $extensions.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Install-LegacyDirectXRuntime {
    Write-Section 'Installing Microsoft DirectX legacy side-by-side libraries'
    $downloadUrl = 'https://download.microsoft.com/download/8/4/a/84a35bf1-dafe-4ae8-82af-ad2ae20b6b14/directx_Jun2010_redist.exe'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install Microsoft DirectX End-User Runtimes (June 2010)')) { return $false }
    $workDirectory = Join-Path $env:TEMP ('FLASH-DirectX-June2010-{0}' -f $PID)
    $extractDirectory = Join-Path $workDirectory 'Extracted'
    $installerPath = Join-Path $workDirectory 'directx_Jun2010_redist.exe'
    try {
        New-Item -Path $extractDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft 95.6 MB DirectX redistributable...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 5 -ErrorAction Stop
        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 80MB -or $download.Length -gt 120MB) { throw ("Unexpected DirectX package size: {0} bytes." -f $download.Length) }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }
        $extractArguments = '/Q /T:"{0}"' -f $extractDirectory
        $extractProcess = Start-Process -FilePath $installerPath -ArgumentList $extractArguments -Wait -PassThru
        if ($extractProcess.ExitCode -ne 0) { throw ("DirectX extraction exited with code {0}." -f $extractProcess.ExitCode) }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Start-Process -FilePath $dxSetup.FullName -ArgumentList '/silent' -Wait -PassThru
        if ($installProcess.ExitCode -eq 3010) { $script:RestartRequired = $true }
        elseif ($installProcess.ExitCode -ne 0) { throw ("DirectX setup exited with code {0}." -f $installProcess.ExitCode) }
        Write-Host '[FLASH] Microsoft DirectX legacy side-by-side runtime installation completed.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("DirectX legacy runtime installation failed: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

# Use inbox Windows PowerShell for Windows DISM servicing.
if ($PSVersionTable.PSEdition -eq 'Core') {
    $windowsPowerShell = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $windowsPowerShell = Join-Path $env:WINDIR 'Sysnative\WindowsPowerShell\v1.0\powershell.exe'
    }
    if (Test-Path -LiteralPath $windowsPowerShell) {
        $hostArguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath))
        if ($SkipLegacyDirectX) { $hostArguments += '-SkipLegacyDirectX' }
        if ($SkipDefaultAppsSettings) { $hostArguments += '-SkipDefaultAppsSettings' }
        if ($WhatIfPreference) { $hostArguments += '-WhatIf' }
        $hostProcess = Start-Process -FilePath $windowsPowerShell -ArgumentList $hostArguments -Wait -PassThru
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
$logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
try {
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch { Add-WarningMessage ("Could not start transcript logging: {0}" -f $_.Exception.Message) }

try {
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ' FLASH WINDOWS LEGACY MEDIA + DIRECTX SETUP' -ForegroundColor Cyan
    Write-Host '============================================================' -ForegroundColor Cyan
    Write-Host ("[FLASH] Log: {0}" -f $logPath) -ForegroundColor DarkGray
    try { Import-Module Dism -ErrorAction Stop }
    catch {
        Add-Failure ("The Windows DISM PowerShell module could not be loaded: {0}" -f $_.Exception.Message)
        throw
    }

    $windowsVersion = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction Stop
    $editionId = [string]$windowsVersion.EditionID
    Write-Host ("[FLASH] Detected edition: {0}; build: {1}" -f $editionId, $windowsVersion.CurrentBuild) -ForegroundColor DarkGray

    Write-Section 'Enabling DirectPlay'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    Write-Section 'Restoring Windows Media Player Legacy'
    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities; will try optional-feature path: {0}" -f $_.Exception.Message) }

    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    }

    $wmpCapabilities = @($capabilities | Where-Object { $_.Name -like 'Media.WindowsMediaPlayer*' })
    if ($wmpCapabilities.Count -gt 0) {
        $wmpReady = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.WindowsMediaPlayer*' -FriendlyName 'Windows Media Player Legacy'
    }
    else { $wmpReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer' }
    if (-not $wmpReady) { Add-Failure 'Windows Media Player Legacy is not available or could not be installed from this Windows image.' }

    if (-not (Register-WindowsPhotoViewer)) { Add-Failure 'Windows Photo Viewer could not be registered on this Windows image.' }
    if (-not $SkipLegacyDirectX) { [void](Install-LegacyDirectXRuntime) }
    else { Write-Host '[FLASH] Legacy DirectX redistributable installation skipped by request.' -ForegroundColor Yellow }

    Write-Section 'Default application selection'
    Write-Host '[FLASH] Windows protects per-user default-app choices. Photo Viewer is registered, but file associations are not forced.' -ForegroundColor Yellow
    Write-Host '[FLASH] In Default apps, select Photo Viewer for image extensions and Windows Media Player Legacy for audio/video extensions.' -ForegroundColor Yellow
    if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
        if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for manual default-app selection')) {
            Start-Process 'ms-settings:defaultapps'
        }
    }
    elseif ($script:RestartRequired) {
        Write-Host '[FLASH] Restart Windows first; then open Settings > Apps > Default apps.' -ForegroundColor Yellow
    }

    Write-Section 'Result'
    if ($script:RestartRequired) {
        Write-Host '[FLASH] A Windows restart is required to complete one or more installations.' -ForegroundColor Yellow
    }
    else { Write-Host '[FLASH] No servicing restart was reported.' -ForegroundColor Green }
    Write-Host ("[FLASH] Log saved to: {0}" -f $logPath) -ForegroundColor DarkGray
    if ($script:Warnings.Count -gt 0) { Write-Host ("[FLASH] Warnings: {0}" -f $script:Warnings.Count) -ForegroundColor Yellow }
    if ($script:Failures.Count -gt 0) {
        Write-Host ("[FLASH] Failed operations: {0}" -f $script:Failures.Count) -ForegroundColor Red
        foreach ($failure in $script:Failures) { Write-Host ("  - {0}" -f $failure) -ForegroundColor Red }
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure $_.Exception.Message
    Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
