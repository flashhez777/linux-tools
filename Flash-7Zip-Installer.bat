@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Flash 7-Zip Installer

set "FLASH_7ZIP_SCRIPT=%~f0"
set "FLASH_7ZIP_PS1=%TEMP%\Flash-7Zip-Installer-%RANDOM%-%RANDOM%.ps1"

rem Request elevation only when required.
fltmc >nul 2>&1
if errorlevel 1 (
    echo Administrator permission is required to install or remove 7-Zip.
    echo A UAC prompt will appear.
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:ComSpec -ArgumentList ('/d /c ""' + $env:FLASH_7ZIP_SCRIPT + '""') -Verb RunAs"
    exit /b
)

rem Extract the embedded PowerShell payload so this remains a single-file installer.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$lines = Get-Content -LiteralPath $env:FLASH_7ZIP_SCRIPT; $marker = [Array]::IndexOf($lines, ':__FLASH_7ZIP_PS__'); if ($marker -lt 0) { exit 2 }; $payload = $lines[($marker + 1)..($lines.Length - 1)]; Set-Content -LiteralPath $env:FLASH_7ZIP_PS1 -Value $payload -Encoding UTF8"
if errorlevel 1 (
    echo [ERROR] Could not extract the installer engine.
    pause
    exit /b 1
)

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%FLASH_7ZIP_PS1%"
set "FLASH_7ZIP_RESULT=%ERRORLEVEL%"
del /q "%FLASH_7ZIP_PS1%" >nul 2>&1
exit /b %FLASH_7ZIP_RESULT%

:__FLASH_7ZIP_PS__
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Write-Info([string]$Message) { Write-Host "[INFO] $Message" -ForegroundColor Cyan }
function Write-Ok([string]$Message)   { Write-Host "[ OK ] $Message" -ForegroundColor Green }
function Write-Warn([string]$Message) { Write-Host "[WARN] $Message" -ForegroundColor Yellow }
function Write-Fail([string]$Message) { Write-Host "[FAIL] $Message" -ForegroundColor Red }

function Get-InstallDirectories {
    $paths = @()
    if ($env:ProgramFiles) { $paths += (Join-Path $env:ProgramFiles '7-Zip') }
    if (${env:ProgramFiles(x86)}) { $paths += (Join-Path ${env:ProgramFiles(x86)} '7-Zip') }
    return @($paths | Select-Object -Unique)
}

function Update-MachinePath([string[]]$Add, [string[]]$Remove) {
    $current = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $items = @($current -split ';' | Where-Object { $_ -and $_.Trim() })

    foreach ($entry in $Remove) {
        $items = @($items | Where-Object { $_.TrimEnd('\') -ine $entry.TrimEnd('\') })
    }
    foreach ($entry in $Add) {
        if (-not ($items | Where-Object { $_.TrimEnd('\') -ieq $entry.TrimEnd('\') })) {
            $items += $entry
        }
    }

    $newPath = $items -join ';'
    if ($newPath.Length -gt 30000) {
        Write-Warn 'System PATH is close to its size limit; it was left unchanged.'
        return
    }
    [Environment]::SetEnvironmentVariable('Path', $newPath, 'Machine')
}

function Install-7Zip {
    $api = 'https://api.github.com/repos/ip7z/7zip/releases/latest'
    $headers = @{
        'User-Agent' = 'Flash-7Zip-Installer'
        'Accept' = 'application/vnd.github+json'
        'X-GitHub-Api-Version' = '2022-11-28'
    }

    Write-Info 'Querying the latest official 7-Zip release on GitHub...'
    $release = Invoke-RestMethod -Uri $api -Headers $headers -Method Get -TimeoutSec 30
    if ($release.draft -or $release.prerelease) { throw 'GitHub returned a draft or prerelease instead of a stable release.' }

    $architecture = $env:PROCESSOR_ARCHITEW6432
    if (-not $architecture) { $architecture = $env:PROCESSOR_ARCHITECTURE }
    switch -Regex ($architecture) {
        '^ARM64$' { $assetPattern = '^7z\d+-arm64\.exe$'; break }
        '^(AMD64|IA64)$' { $assetPattern = '^7z\d+-x64\.exe$'; break }
        default { $assetPattern = '^7z\d+\.exe$'; break }
    }

    $asset = $release.assets | Where-Object { $_.name -match $assetPattern } | Select-Object -First 1
    if (-not $asset) { throw "No installer for architecture '$architecture' was found in release $($release.tag_name)." }
    if ($asset.state -ne 'uploaded') { throw 'The selected GitHub release asset is not in the uploaded state.' }

    # Require GitHub's published SHA-256 asset digest; never install an unverified download.
    if ($asset.digest -notmatch '^sha256:([a-fA-F0-9]{64})$') {
        throw 'GitHub did not provide a valid SHA-256 digest for this installer. Installation was stopped.'
    }
    $expectedHash = $asset.digest.Substring(7).ToUpperInvariant()

    $downloadUri = [Uri]$asset.browser_download_url
    if ($downloadUri.Scheme -ne 'https' -or $downloadUri.Host -ne 'github.com') {
        throw 'The release asset URL is not an HTTPS GitHub download. Installation was stopped.'
    }

    $downloadPath = Join-Path $env:TEMP $asset.name
    $installDirectory = Join-Path $env:ProgramFiles '7-Zip'

    try {
        Write-Info ("Downloading 7-Zip {0} ({1})..." -f $release.tag_name, $asset.name)
        Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $downloadPath -Headers $headers -UseBasicParsing -TimeoutSec 180
        if (-not (Test-Path -LiteralPath $downloadPath -PathType Leaf)) { throw 'The installer download did not produce a file.' }

        Write-Info 'Verifying the downloaded installer SHA-256...'
        $actualHash = (Get-FileHash -LiteralPath $downloadPath -Algorithm SHA256).Hash.ToUpperInvariant()
        if ($actualHash -ne $expectedHash) {
            throw "SHA-256 mismatch. Expected $expectedHash; received $actualHash. The installer will not be executed."
        }
        Write-Ok 'SHA-256 verification passed.'

        Write-Info "Installing to $installDirectory ..."
        $arguments = '/S /D="' + $installDirectory + '"'
        $process = Start-Process -FilePath $downloadPath -ArgumentList $arguments -Wait -PassThru
        if ($process.ExitCode -ne 0) { throw "The 7-Zip installer returned exit code $($process.ExitCode)." }

        $requiredFiles = @('7z.exe', '7zFM.exe', '7zG.exe', '7z.dll')
        $missing = @($requiredFiles | Where-Object { -not (Test-Path -LiteralPath (Join-Path $installDirectory $_) -PathType Leaf) })
        if ($missing.Count -gt 0) { throw ('Installation verification failed; missing: ' + ($missing -join ', ')) }

        Update-MachinePath -Add @($installDirectory) -Remove @()
        $version = (Get-Item -LiteralPath (Join-Path $installDirectory '7z.exe')).VersionInfo.ProductVersion
        if (-not $version) { $version = $release.tag_name }

        Write-Ok "7-Zip $version installed and verified."
        Write-Ok 'The command-line tools are now available through the system PATH in newly opened terminals.'
        Write-Info 'The standard Explorer shell integration is retained. File defaults are left under Windows control.'
        Write-Info 'No startup task, background service, updater, bundled offer, or third-party component is added by this script.'
    }
    finally {
        if (Test-Path -LiteralPath $downloadPath) { Remove-Item -LiteralPath $downloadPath -Force -ErrorAction SilentlyContinue }
    }
}

function Uninstall-7Zip {
    $directories = Get-InstallDirectories
    $found = @($directories | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'Uninstall.exe') -PathType Leaf })
    if ($found.Count -eq 0) {
        Write-Warn 'No standard machine-wide 7-Zip installation was found.'
        return
    }

    foreach ($directory in $found) {
        $uninstaller = Join-Path $directory 'Uninstall.exe'
        Write-Info "Removing $directory ..."
        $process = Start-Process -FilePath $uninstaller -ArgumentList '/S' -Wait -PassThru
        if ($process.ExitCode -ne 0) { throw "Uninstaller returned exit code $($process.ExitCode) for $directory." }
        if (Test-Path -LiteralPath $directory) {
            Write-Warn "The directory remains after uninstall: $directory"
        } else {
            Write-Ok "Removed $directory"
        }
    }

    Update-MachinePath -Add @() -Remove $found
    Write-Ok 'Uninstall operation completed.'
}

try {
    Write-Host ''
    Write-Host '============================================================' -ForegroundColor DarkCyan
    Write-Host '             FLASH 7-ZIP - LEAN INSTALLER' -ForegroundColor White
    Write-Host '============================================================' -ForegroundColor DarkCyan
    Write-Host '  1. Install / update latest stable 7-Zip'
    Write-Host '  2. Uninstall 7-Zip'
    Write-Host '  0. Exit'
    Write-Host ''

    $choice = Read-Host 'Choose an action'
    switch ($choice) {
        '1' { Install-7Zip }
        '2' { Uninstall-7Zip }
        '0' { Write-Info 'No changes made.'; exit 0 }
        default { throw 'Invalid selection. Choose 1, 2, or 0.' }
    }
    Write-Host ''
    Write-Ok 'Operation finished.'
}
catch {
    Write-Host ''
    Write-Fail $_.Exception.Message
    Write-Host 'No unverified installer was executed.' -ForegroundColor Yellow
    Read-Host 'Press Enter to close' | Out-Null
    exit 1
}

Write-Host ''
Read-Host 'Press Enter to close' | Out-Null
