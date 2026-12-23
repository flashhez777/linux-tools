#requires -Version 5.1
<#
.SYNOPSIS
  Restores Windows Photo Viewer registration and installs supported legacy media components.
.DESCRIPTION
  Enables DirectPlay and Windows Media Player Legacy where exposed by the Windows image,
  installs the Media Feature Pack on Windows N editions when available, registers the inbox
  Windows Photo Viewer, and optionally installs Microsoft's June 2010 DirectX side-by-side runtime.

  Registers machine-wide application capabilities and file handlers. On supported Windows
  editions it configures Microsoft's device-level default-associations policy; DISM image
  import provisions defaults for new user profiles on editions without that policy.
  It does not write protected per-user UserChoice registry data or manufacture hashes.
#>
[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param([switch]$SkipLegacyDirectX, [switch]$SkipDefaultAppsSettings, [string]$NetFx3SourcePath)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$script:CommandRuntime = $PSCmdlet
$script:RestartRequired = $false
$script:Failures = New-Object 'System.Collections.Generic.List[string]'
$script:Warnings = New-Object 'System.Collections.Generic.List[string]'
$script:TranscriptStarted = $false
$script:PhotoViewerRegistryScope = $null
$script:MediaPlayerRegistryScope = $null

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
function Wait-ForFailureAcknowledgement {
    if ($env:FLASH_NO_FAILURE_PAUSE -eq '1') {
        Write-Host '[FLASH] Failure pause disabled by FLASH_NO_FAILURE_PAUSE=1.' -ForegroundColor DarkGray
        return
    }
    try {
        Write-Host ''
        Write-Host '[FLASH] The operation failed. The error details and log path are shown above.' -ForegroundColor Red
        [void](Read-Host -Prompt 'Press Enter to close this window')
    }
    catch {
        Write-Warning ("Could not pause for acknowledgement: {0}" -f $_.Exception.Message)
    }
}
function Invoke-CheckedProcess {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$ArgumentList,
        [Parameter(Mandatory = $true)][string]$ProcessName,
        [string]$RedirectStandardOutput,
        [string]$RedirectStandardError,
        [int[]]$AllowedExitCodes = @(0),
        [int[]]$RestartExitCodes = @(),
        [switch]$NoNewWindow,
        [switch]$RunAsAdministrator,
        [switch]$NonFatal
    )

    if (-not (Test-Path -LiteralPath $FilePath -PathType Leaf)) {
        $message = ("Could not start process '{0}': executable was not found at '{1}'." -f $ProcessName, $FilePath)
        if ($NonFatal) { Add-WarningMessage $message } else { Add-Failure $message }
        return $null
    }

    try {
        $startParameters = @{
            FilePath = $FilePath
            ArgumentList = $ArgumentList
            Wait = $true
            PassThru = $true
            ErrorAction = 'Stop'
        }
        if ($NoNewWindow) { $startParameters.NoNewWindow = $true }
        if ($RunAsAdministrator) { $startParameters.Verb = 'RunAs' }
        if ($RedirectStandardOutput) { $startParameters.RedirectStandardOutput = $RedirectStandardOutput }
        if ($RedirectStandardError) { $startParameters.RedirectStandardError = $RedirectStandardError }

        Write-Host ("[FLASH] Starting process: {0}" -f $ProcessName) -ForegroundColor DarkGray
        $process = Start-Process @startParameters
        if ($null -eq $process) {
            $message = ("Process '{0}' did not return a process result." -f $ProcessName)
            if ($NonFatal) { Add-WarningMessage $message } else { Add-Failure $message }
            return $null
        }
    }
    catch {
        $message = ("Could not start process or wait for process '{0}' (executable: '{1}'): {2}" -f $ProcessName, $FilePath, $_.Exception.Message)
        if ($NonFatal) { Add-WarningMessage $message } else { Add-Failure $message }
        return $null
    }

    $exitCode = [int]$process.ExitCode
    if ($RestartExitCodes -contains $exitCode) {
        $script:RestartRequired = $true
        Write-Host ("[FLASH] Process '{0}' completed with exit code {1}; a restart is required." -f $ProcessName, $exitCode) -ForegroundColor Yellow
        return $process
    }
    if ($AllowedExitCodes -notcontains $exitCode) {
        $message = ("Process '{0}' exited with code {1}. Executable: '{2}'. Arguments: {3}" -f $ProcessName, $exitCode, $FilePath, ($ArgumentList -join ' '))
        if ($NonFatal) { Add-WarningMessage $message } else { Add-Failure $message }
        return $null
    }

    Write-Host ("[FLASH] Process '{0}' completed successfully (exit code {1})." -f $ProcessName, $exitCode) -ForegroundColor Green
    return $process
}
function Get-DismExecutablePath {
    $dismExecutable = Join-Path $env:WINDIR 'System32\dism.exe'
    if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
        $sysnativeDism = Join-Path $env:WINDIR 'Sysnative\dism.exe'
        if (Test-Path -LiteralPath $sysnativeDism) { $dismExecutable = $sysnativeDism }
    }
    if (-not (Test-Path -LiteralPath $dismExecutable -PathType Leaf)) {
        throw ("The inbox DISM executable was not found: {0}" -f $dismExecutable)
    }
    return $dismExecutable
}
function Invoke-DismCommand {
    param(
        [Parameter(Mandatory = $true)][string[]]$ArgumentList,
        [Parameter(Mandatory = $true)][string]$ProcessName,
        [int[]]$AllowedExitCodes = @(0),
        [int[]]$RestartExitCodes = @(),
        [switch]$NonFatal
    )
    $dismExecutable = Get-DismExecutablePath
    $tempPrefix = Join-Path $env:TEMP ("FLASH-DISM-{0}-{1}" -f $PID, [Guid]::NewGuid().ToString('N'))
    $stdoutPath = $tempPrefix + '.stdout.log'
    $stderrPath = $tempPrefix + '.stderr.log'
    try {
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $ArgumentList -ProcessName $ProcessName -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes $AllowedExitCodes -RestartExitCodes $RestartExitCodes -NonFatal:$NonFatal
        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) -ForegroundColor DarkGray }
        }
        return [pscustomobject]@{
            Succeeded = ($null -ne $process)
            ExitCode = if ($null -ne $process) { [int]$process.ExitCode } else { -1 }
            Output = @($outputLines)
        }
    }
    finally {
        Remove-Item -LiteralPath $stdoutPath, $stderrPath -Force -ErrorAction SilentlyContinue
    }
}
function Get-DismOptionalFeatureState {
    param([Parameter(Mandatory = $true)][string]$FeatureName)
    $result = Invoke-DismCommand -ArgumentList @('/Online', '/English', '/Get-FeatureInfo', ("/FeatureName:{0}" -f $FeatureName)) -ProcessName ("DISM query optional feature: {0}" -f $FeatureName) -NonFatal
    if (-not $result.Succeeded) { return $null }
    $stateLine = $result.Output | Where-Object { $_ -match '^\s*State\s*:\s*(?<State>.+?)\s*function Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
 } | Select-Object -First 1
    if (-not $stateLine -or $stateLine -notmatch '^\s*State\s*:\s*(?<State>.+?)\s*function Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
) {
        Add-WarningMessage ("DISM did not return a feature state for '{0}'." -f $FeatureName)
        return $null
    }
    $state = ([string]$Matches.State -replace '\s+', ' ').Trim()
    switch -Regex ($state) {
        '^Enable Pendingfunction Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
 { return 'EnablePending' }
        '^Disable Pendingfunction Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
 { return 'DisablePending' }
        '^Enabledfunction Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
 { return 'Enabled' }
        '^Disabledfunction Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
 { return 'Disabled' }
        '^Disabled with Payload Removedfunction Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
 { return 'DisabledWithPayloadRemoved' }
        default { return $state }
    }
}
function Get-OnlineWindowsCapabilities {
    $result = Invoke-DismCommand -ArgumentList @('/Online', '/English', '/Get-Capabilities', '/Format:Table') -ProcessName 'DISM enumerate Windows capabilities' -NonFatal
    if (-not $result.Succeeded) { return @() }
    $capabilities = @()
    foreach ($line in $result.Output) {
        if ([string]$line -match '^\s*(?<Identity>[A-Za-z0-9._~+\-]+)\s*\|\s*(?<State>[^|]+?)\s*function Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
) {
            $identity = [string]$Matches.Identity
            $state = ([string]$Matches.State -replace '\s+', ' ').Trim()
            switch -Regex ($state) {
                '^Not Presentfunction Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
 { $state = 'NotPresent'; break }
                '^Install Pendingfunction Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
 { $state = 'InstallPending'; break }
                '^Uninstall Pendingfunction Start-ElevatedRelaunch {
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
 { $state = 'UninstallPending'; break }
            }
            $capabilities += [pscustomobject]@{ Name = $identity; State = $state }
        }
    }
    if ($capabilities.Count -eq 0) {
        Add-WarningMessage 'DISM returned no parseable capability rows. Optional capability-based media installation may not be available on this image.'
    }
    return @($capabilities)
}
function Test-IsRegistryAccessDenied {
    param([Parameter(Mandatory = $true)][System.Management.Automation.ErrorRecord]$ErrorRecord)
    $exception = $ErrorRecord.Exception
    while ($null -ne $exception) {
        if ($exception -is [System.Security.SecurityException] -or $exception -is [System.UnauthorizedAccessException]) { return $true }
        if ($exception.Message -match '(?i)access is denied|access denied|requested registry access is not allowed|unauthorized') { return $true }
        $exception = $exception.InnerException
    }
    return $false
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
    $child = Invoke-CheckedProcess -FilePath $powerShellExe -ArgumentList $childArguments -ProcessName 'Elevated FLASH media installer' -RunAsAdministrator
    if ($null -eq $child) {
        Wait-ForFailureAcknowledgement
        exit 1
    }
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
        throw ("Unsupported registry path for safe registry write: {0}" -f $Path)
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
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
    }
    catch [System.UnauthorizedAccessException] {
        throw ("Access denied writing {0}\{1}. Ensure this script is elevated. Original error: {2}" -f $Path, $Name, $_.Exception.Message)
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
function Install-NetFx3Framework {
    param([Parameter(Mandatory = $true)][int]$WindowsBuild)

    Write-Section 'Enabling .NET Framework 3.5'
    if ($WindowsBuild -lt 28000) {
        Write-Host ("[FLASH] Windows build {0}: using the built-in NetFx3 Windows feature." -f $WindowsBuild) -ForegroundColor DarkGray
        return (Enable-OptionalWindowsFeature -FeatureName 'NetFx3')
    }

    # Windows 11 26H1 (build 28000) removed NetFx3 from Features on Demand.
    # Microsoft's version-specific standalone installer is required instead.
    $downloadUrl = 'https://go.microsoft.com/fwlink/?LinkID=2337635'
    if (-not $script:CommandRuntime.ShouldProcess($downloadUrl, 'Download and install the Microsoft .NET Framework 3.5 standalone installer')) {
        return $false
    }

    $workDirectory = Join-Path $env:TEMP ('FLASH-NetFx35-{0}' -f $PID)
    $installerPath = Join-Path $workDirectory 'NDP35-26H1-Setup.exe'
    try {
        New-Item -Path $workDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Write-Host '[FLASH] Downloading the official Microsoft .NET Framework 3.5 installer for Windows 11 26H1+...' -ForegroundColor Cyan
        Invoke-WebRequest -Uri $downloadUrl -OutFile $installerPath -UseBasicParsing -MaximumRedirection 10 -ErrorAction Stop

        $download = Get-Item -LiteralPath $installerPath -ErrorAction Stop
        if ($download.Length -lt 1MB -or $download.Length -gt 250MB) {
            throw ("Unexpected .NET Framework 3.5 installer size: {0} bytes." -f $download.Length)
        }
        $signature = Get-AuthenticodeSignature -FilePath $installerPath
        if ($signature.Status -ne 'Valid' -or -not $signature.SignerCertificate -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
            $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'unknown' }
            throw ("Microsoft signature verification failed for .NET Framework 3.5 (status: {0}; signer: {1})." -f $signature.Status, $signer)
        }

        $process = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList @('/q') -ProcessName '.NET Framework 3.5 standalone installer' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { return $false }

        $netFxRegistryPath = 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5'
        $netFxInstalled = $false
        try {
            $netFxState = Get-ItemProperty -LiteralPath $netFxRegistryPath -Name 'Install' -ErrorAction Stop
            $netFxInstalled = ([int]$netFxState.Install -eq 1)
        }
        catch {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation requested a restart; registry verification is deferred until the next run.'
                return $true
            }
            throw ("Could not verify .NET Framework 3.5 installation from '{0}': {1}" -f $netFxRegistryPath, $_.Exception.Message)
        }
        if (-not $netFxInstalled) {
            if ($script:RestartRequired) {
                Add-WarningMessage '.NET Framework 3.5 installation is pending completion after restart.'
                return $true
            }
            throw 'The Microsoft .NET Framework 3.5 installer exited successfully, but Windows does not report .NET 3.5 as installed.'
        }
        Write-Host '[FLASH] .NET Framework 3.5 installed and verified.' -ForegroundColor Green
        return $true
    }
    catch {
        Add-Failure ("Could not install .NET Framework 3.5: {0}" -f $_.Exception.Message)
        return $false
    }
    finally {
        if (Test-Path -LiteralPath $workDirectory) {
            Remove-Item -LiteralPath $workDirectory -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
function Enable-WindowsMediaFeatures {
    Write-Section 'Enabling Windows Media Features and Windows Media Player Legacy'
    $desiredFeatures = @('MediaPlayback', 'WindowsMediaPlayer')
    $availableFeatures = @()
    try {
        $featureCatalog = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop)
        $availableFeatures = @($featureCatalog | Where-Object { $_.FeatureName -in $desiredFeatures })
    }
    catch {
        Add-Failure ("Could not enumerate Windows optional media features: {0}" -f $_.Exception.Message)
        return [pscustomobject]@{ MediaPlayback = $false; WindowsMediaPlayer = $false }
    }

    foreach ($featureName in $desiredFeatures) {
        if (-not ($availableFeatures | Where-Object { $_.FeatureName -eq $featureName })) {
            Add-WarningMessage ("Windows media optional feature '{0}' is not present in this edition/image." -f $featureName)
        }
    }

    $mediaPlaybackReady = $false
    $windowsMediaPlayerReady = $false
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'MediaPlayback' }) {
        $mediaPlaybackReady = Enable-OptionalWindowsFeature -FeatureName 'MediaPlayback'
    }
    if ($availableFeatures | Where-Object { $_.FeatureName -eq 'WindowsMediaPlayer' }) {
        $windowsMediaPlayerReady = Enable-OptionalWindowsFeature -FeatureName 'WindowsMediaPlayer'
    }

    if (-not $windowsMediaPlayerReady) {
        Add-WarningMessage 'Windows Media Player Legacy was not confirmed as an enabled optional feature. Check Media Feature Pack state and rerun after any required restart.'
    }
    return [pscustomobject]@{
        MediaPlayback = $mediaPlaybackReady
        WindowsMediaPlayer = $windowsMediaPlayerReady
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
                Add-WarningMessage ("Windows did not confirm installation of '{0}' (state: {1})." -f $capability.Name, $confirmed.State)
                $allReady = $false
            }
        }
        catch {
            Add-WarningMessage ("Could not install {0} capability '{1}' through inbox DISM: {2}" -f $FriendlyName, $capability.Name, $_.Exception.Message)
            $allReady = $false
        }
    }
    return $allReady
}
function Invoke-DismCapabilityInstall {
    param([Parameter(Mandatory = $true)][string]$CapabilityName)

    # Use inbox DISM directly; this avoids Add-WindowsCapability provider/module
    # loading failures while using the capability identity returned by Windows.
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
        $arguments = @('/Online', '/Add-Capability', ('/CapabilityName:{0}' -f $CapabilityName), '/NoRestart', '/English')
        Write-Host ("[FLASH] Installing capability with inbox DISM: {0}" -f $CapabilityName) -ForegroundColor Cyan
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName ("DISM Add-Capability: {0}" -f $CapabilityName) -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $process) { throw ("DISM could not install capability '{0}'. See the process error above." -f $CapabilityName) }

        $outputLines = @()
        if (Test-Path -LiteralPath $stdoutPath) { $outputLines += @(Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue) }
        if (Test-Path -LiteralPath $stderrPath) { $outputLines += @(Get-Content -LiteralPath $stderrPath -ErrorAction SilentlyContinue) }
        foreach ($line in $outputLines) {
            if (-not [string]::IsNullOrWhiteSpace([string]$line)) { Write-Host ("[DISM] {0}" -f $line) }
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
    # Windows Media Player 12 documented video formats and media-playlist types.
    # Actual playback of some containers depends on installed codecs.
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
            Set-RegistryDefaultString -Path $progIdPath -Value 'Windows Photo Viewer image'
            Set-RegistryDword -Path $progIdPath -Name 'ImageOptionFlags' -Value 1
            Set-RegistryString -Path $progIdPath -Name 'FriendlyTypeName' -Value 'Windows Photo Viewer image'
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'DefaultIcon') -Value ('"{0}",-1' -f $photoViewerDll)
            Set-RegistryDefaultString -Path (Join-Path $progIdPath 'shell\open\command') -Value $openCommand
            Set-RegistryString -Path (Join-Path $progIdPath 'shell\open\DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        }

        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Photo Viewer' -Value 'Software\Microsoft\Windows Photo Viewer\Capabilities'
        $applicationPath = Join-Path $classesRoot 'Applications\photoviewer.dll'
        $applicationOpenPath = Join-Path $applicationPath 'shell\open'
        Set-RegistryString -Path $applicationOpenPath -Name 'MuiVerb' -Value 'Windows Photo Viewer'
        Set-RegistryDefaultString -Path (Join-Path $applicationOpenPath 'command') -Value $openCommand
        Set-RegistryString -Path (Join-Path $applicationOpenPath 'DropTarget') -Name 'Clsid' -Value '{FFE2A43C-56B9-4bf5-9A79-CC6D4285608A}'
        $supportedTypesPath = Join-Path $applicationPath 'SupportedTypes'
        foreach ($extension in $imageAssociations.Keys) {
            Set-RegistryString -Path $supportedTypesPath -Name $extension -Value ''
        }

        Write-Host ("[FLASH] Registered Windows Photo Viewer for {0} native image extensions." -f $imageAssociations.Count) -ForegroundColor Green
        return $true
    }
    catch {
        Add-WarningMessage ("Windows Photo Viewer registration failed: {0}" -f $_.Exception.Message)
        return $false
    }
}
function Register-WindowsMediaPlayerLegacy {
    Write-Section 'Registering Windows Media Player Legacy video handlers'
    $candidates = @()
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Windows Media Player\wmplayer.exe') }
    $programFilesX86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    if ($programFilesX86) { $candidates += (Join-Path $programFilesX86 'Windows Media Player\wmplayer.exe') }
    $playerExe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $playerExe) {
        if ($script:RestartRequired) {
            Add-WarningMessage 'wmplayer.exe is not visible yet; restart Windows and rerun the script to finish registering media handlers.'
        }
        else {
            Add-WarningMessage 'wmplayer.exe was not found after the Media Player install. Video handlers were not registered.'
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
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationDescription' -Value 'Play supported video files using Windows Media Player Legacy.'
        Set-RegistryString -Path $capabilitiesPath -Name 'ApplicationIcon' -Value ('"{0}",0' -f $playerExe)
        Set-RegistryString -Path $registeredApplicationsPath -Name 'Windows Media Player Legacy' -Value 'Software\FLASH\WindowsMediaPlayerLegacy\Capabilities'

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
        Add-WarningMessage ("Windows Media Player Legacy registration failed: {0}" -f $_.Exception.Message)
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
        $process = Invoke-CheckedProcess -FilePath $dismExecutable -ArgumentList $arguments -ProcessName 'DISM Import-DefaultAppAssociations' -NoNewWindow -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -AllowedExitCodes @(0)
        if ($null -eq $process) { throw 'DISM default-association import failed. See the process error above.' }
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

    $policySupported = $EditionId -match '^(Professional|Enterprise|Education|IoTEnterprise|EnterpriseS|IoTEnterpriseS)'
    if ($policySupported) {
        $policyPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\System'
        try {
            Set-RegistryString -Path $policyPath -Name 'DefaultAssociationsConfiguration' -Value $xmlPath
            Write-Host '[FLASH] Machine policy configured: default associations apply when users sign in to this PC.' -ForegroundColor Green
            return $true
        }
        catch {
            Add-Failure ("Could not configure the machine-wide default-app policy: {0}" -f $_.Exception.Message)
            return $false
        }
    }

    Add-WarningMessage ("Windows edition '{0}' does not have Microsoft's documented machine-wide default-associations policy. DISM import applies to new profiles on first sign-in; existing users must choose defaults in Settings." -f $EditionId)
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
        $extractArguments = @('/Q', ('/T:"{0}"' -f $extractDirectory))
        $extractProcess = Invoke-CheckedProcess -FilePath $installerPath -ArgumentList $extractArguments -ProcessName 'DirectX June 2010 package extraction' -AllowedExitCodes @(0)
        if ($null -eq $extractProcess) { return $false }
        $dxSetup = Get-ChildItem -LiteralPath $extractDirectory -Filter 'DXSETUP.exe' -File -Recurse -ErrorAction Stop | Select-Object -First 1
        if (-not $dxSetup) { throw 'DXSETUP.exe was not present after extracting the Microsoft package.' }
        $installProcess = Invoke-CheckedProcess -FilePath $dxSetup.FullName -ArgumentList @('/silent') -ProcessName 'DirectX June 2010 runtime setup' -AllowedExitCodes @(0, 3010, 1641) -RestartExitCodes @(3010, 1641)
        if ($null -eq $installProcess) { return $false }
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
        $hostProcess = Invoke-CheckedProcess -FilePath $windowsPowerShell -ArgumentList $hostArguments -ProcessName 'Windows PowerShell 5.1 servicing host'
        if ($null -eq $hostProcess) {
            Wait-ForFailureAcknowledgement
            exit 1
        }
        exit $hostProcess.ExitCode
    }
    throw 'Windows PowerShell 5.1 could not be located. Run this script using Windows PowerShell.'
}
if (-not (Test-IsAdministrator)) { Start-ElevatedRelaunch }

$logPath = $null
try {
    $logDirectory = Join-Path $env:ProgramData 'FLASH\Logs'
    New-Item -Path $logDirectory -ItemType Directory -Force -ErrorAction Stop | Out-Null
    $logPath = Join-Path $logDirectory ('Windows-Legacy-Media-Setup-{0}.log' -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
    Start-Transcript -Path $logPath -Force -ErrorAction Stop | Out-Null
    $script:TranscriptStarted = $true
}
catch {
    Add-Failure ("Could not initialize installer logging: {0}" -f $_.Exception.Message)
    Wait-ForFailureAcknowledgement
    exit 1
}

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

    $netFx35Ready = Install-NetFx3Framework -WindowsBuild ([int]$windowsVersion.CurrentBuild)
    if (-not $netFx35Ready) {
        Add-Failure '.NET Framework 3.5 is not installed or could not be enabled on this Windows build.'
    }

    Write-Section 'Enabling Windows Legacy Components'
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'LegacyComponents')) {
        Add-WarningMessage 'The Legacy Components parent feature is not available or could not be enabled.'
    }
    if (-not (Enable-OptionalWindowsFeature -FeatureName 'DirectPlay')) {
        Add-Failure 'DirectPlay is not enabled and could not be enabled on this Windows image.'
    }

    $capabilities = @()
    try { $capabilities = @(Get-WindowsCapability -Online -ErrorAction Stop) }
    catch { Add-WarningMessage ("Could not enumerate Windows capabilities: {0}" -f $_.Exception.Message) }

    $mediaPackInstalled = $false
    if ($editionId -match 'N$') {
        Write-Section 'Checking the Windows N-edition Media Feature Pack'
        $mediaPackBefore = @($capabilities | Where-Object { $_.Name -like 'Media.MediaFeaturePack*' })
        $mediaPackWasInstalled = ($mediaPackBefore.Count -gt 0 -and $mediaPackBefore[0].State -eq 'Installed')
        $mediaPackInstalled = Install-WindowsCapabilitiesByPattern -Capabilities $capabilities -NamePattern 'Media.MediaFeaturePack*' -FriendlyName 'Media Feature Pack'
        if (-not $mediaPackInstalled) {
            Add-Failure 'This is a Windows N edition but Media Feature Pack was not found or could not be installed. Use Settings > Apps > Optional features.'
        }
        else {
            if (-not $mediaPackWasInstalled) { $script:RestartRequired = $true }
            $capabilities = @(Get-WindowsCapability -Online -ErrorAction SilentlyContinue)
        }
    }

    $mediaFeatureState = Enable-WindowsMediaFeatures
    $wmpReady = [bool]$mediaFeatureState.WindowsMediaPlayer
    if (-not $wmpReady -and $editionId -match 'N$' -and $mediaPackInstalled -and $script:RestartRequired) {
        Add-WarningMessage 'The Media Feature Pack is installed and a restart is pending. Windows Media Player Legacy will be checked again after restart.'
        $wmpReady = $true
    }
    if (-not $wmpReady) {
        Add-Failure 'Windows Media Player Legacy is not available or could not be enabled from this Windows image.'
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
        Write-Host '[FLASH] System-wide defaults are configured and will be applied when users next sign in.' -ForegroundColor Green
    }
    else {
        Write-Host '[FLASH] This Windows edition does not support the documented machine-wide association policy. DISM import covers new profiles; configure defaults for existing users in Settings.' -ForegroundColor Yellow
        if (-not $SkipDefaultAppsSettings -and -not $script:RestartRequired) {
            if ($script:CommandRuntime.ShouldProcess('Windows Default Apps settings', 'Open Settings for this user to select default apps')) {
                try { Start-Process 'ms-settings:defaultapps' -ErrorAction Stop }
                catch { Add-WarningMessage ("Could not open Windows Default Apps settings: {0}" -f $_.Exception.Message) }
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
        Wait-ForFailureAcknowledgement
        exit 1
    }
    Write-Host '[FLASH] Setup tasks completed. Verify the desired defaults in Windows Settings.' -ForegroundColor Green
    exit 0
}
catch {
    Add-Failure ("Unexpected installer failure in the main workflow: {0}" -f $_.Exception.Message)
    if ($_.ScriptStackTrace) { Write-Host ("[FLASH] Stack: {0}" -f $_.ScriptStackTrace) -ForegroundColor DarkGray }
    if ($logPath) { Write-Host ("[FLASH] See log: {0}" -f $logPath) -ForegroundColor DarkGray }
    Wait-ForFailureAcknowledgement
    exit 1
}
finally {
    if ($script:TranscriptStarted) { Stop-Transcript -ErrorAction SilentlyContinue | Out-Null }
}
