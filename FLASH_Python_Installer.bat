@echo off
setlocal EnableExtensions
set "FLASH_PS=%TEMP%\FLASH_Python_Installer_%RANDOM%_%RANDOM%.ps1"
set "FLASH_WORKER_LINE="
for /f "tokens=1 delims=: " %%N in ('findstr /n /r "^# FLASH_POWERSHELL_WORKER$" "%~f0"') do set "FLASH_WORKER_LINE=%%N"
if not defined FLASH_WORKER_LINE (
    echo [FLASH ERROR] PowerShell worker marker was not found.
    pause
    exit /b 1
)
set /a FLASH_SKIP=FLASH_WORKER_LINE
more +%FLASH_SKIP% "%~f0" > "%FLASH_PS%"
if not exist "%FLASH_PS%" (
    echo [FLASH ERROR] Could not create the temporary installer worker.
    pause
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%FLASH_PS%"
set "FLASH_EXIT=%ERRORLEVEL%"
del /q "%FLASH_PS%" >nul 2>&1
if not "%FLASH_EXIT%"=="0" (
    echo.
    echo [FLASH ERROR] Installer exited with code %FLASH_EXIT%.
    echo Diagnostic log: %LOCALAPPDATA%\Flash\Logs\FLASH_Python_Installer.log
    pause
)
exit /b %FLASH_EXIT%
# FLASH_POWERSHELL_WORKER
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$logDirectory = Join-Path $env:LOCALAPPDATA 'Flash\Logs'
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$logFile = Join-Path $logDirectory 'FLASH_Python_Installer.log'

function Write-FlashLog {
    param(
        [Parameter(Mandatory = $true)][string]$Message,
        [ValidateSet('INFO', 'WARN', 'ERROR', 'OK')][string]$Level = 'INFO'
    )
    $line = '[{0}] [{1}] {2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Level, $Message
    Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8
    Write-Host ('[FLASH] ' + $Message)
}

function Invoke-FlashCommand {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$Label
    )
    Write-FlashLog $Label
    $output = & $FilePath @Arguments 2>&1
    $code = $LASTEXITCODE
    foreach ($entry in $output) {
        $text = [string]$entry
        if (-not [string]::IsNullOrWhiteSpace($text)) {
            Add-Content -LiteralPath $logFile -Value $text -Encoding UTF8
        }
    }
    if ($code -ne 0) {
        $diagnosticLines = @($output | ForEach-Object { ([string]$_).Trim() } | Where-Object { $_ } | Select-Object -Last 12)
        $diagnosticText = $diagnosticLines -join ' | '
        if ([string]::IsNullOrWhiteSpace($diagnosticText)) {
            $diagnosticText = "No command output was captured. See $logFile"
        }
        throw "$Label failed with exit code $code. $diagnosticText. Full log: $logFile"
    }
}

function Get-LatestPythonDevelopmentTag {
    Write-FlashLog 'Checking python.org for the newest CPython development/pre-release build...'
    $page = Invoke-WebRequest -Uri 'https://www.python.org/downloads/windows/' -UseBasicParsing -TimeoutSec 60
    $matches = [regex]::Matches([string]$page.Content, '(?i)\bPython\s+(?<major>\d+)\.(?<minor>\d+)\.(?<patch>\d+)(?<stage>rc|b|a)(?<serial>\d+)\b')
    $versions = @()
    foreach ($match in $matches) {
        $stageRank = 1
        switch ($match.Groups['stage'].Value.ToLowerInvariant()) {
            'a'  { $stageRank = 1 }
            'b'  { $stageRank = 2 }
            'rc' { $stageRank = 3 }
        }
        $versions += [pscustomobject]@{
            Major = [int]$match.Groups['major'].Value
            Minor = [int]$match.Groups['minor'].Value
            Patch = [int]$match.Groups['patch'].Value
            StageRank = $stageRank
            Serial = [int]$match.Groups['serial'].Value
            Version = $match.Value -replace '^.*?Python\s+', ''
        }
    }

    $latest = $versions | Sort-Object -Property @{ Expression = { $_.Major }; Descending = $true }, @{ Expression = { $_.Minor }; Descending = $true }, @{ Expression = { $_.Patch }; Descending = $true }, @{ Expression = { $_.StageRank }; Descending = $true }, @{ Expression = { $_.Serial }; Descending = $true } | Select-Object -First 1
    if (-not $latest) {
        throw 'python.org did not publish a discoverable CPython pre-release. No version was guessed.'
    }

    return [pscustomobject]@{ Version = $latest.Version }
}

function Get-LatestComfyPythonVersion {
    Write-FlashLog 'Checking python.org for the newest stable Python 3.13 runtime supported by ComfyUI...'
    $page = Invoke-WebRequest -Uri 'https://www.python.org/downloads/windows/' -UseBasicParsing -TimeoutSec 60
    $matches = [regex]::Matches([string]$page.Content, '(?i)\bPython\s+3\.13\.(?<patch>\d+)\b')
    $patches = @()
    foreach ($match in $matches) {
        $patches += [int]$match.Groups['patch'].Value
    }

    if ($patches.Count -eq 0) {
        throw 'Could not discover a stable Python 3.13 release on python.org.'
    }

    $latestPatch = ($patches | Sort-Object -Descending | Select-Object -First 1)
    return ('3.13.{0}' -f $latestPatch)
}

function Install-FlashPythonRuntime {
    param(
        [Parameter(Mandatory = $true)][string]$Version,
        [Parameter(Mandatory = $true)][string]$InstallDirectory,
        [Parameter(Mandatory = $true)][string]$Description,
        [switch]$SkipPackagingUpgrade
    )

    $versionMatch = [regex]::Match($Version, '^(?<major>\d+)\.(?<minor>\d+)\.(?<patch>\d+)(?<suffix>(?:a|b|rc)\d+)?$')
    if (-not $versionMatch.Success) {
        throw "Invalid Python release version from python.org: $Version"
    }

    $majorMinor = '{0}.{1}' -f $versionMatch.Groups['major'].Value, $versionMatch.Groups['minor'].Value
    $numericVersion = '{0}.{1}.{2}' -f $versionMatch.Groups['major'].Value, $versionMatch.Groups['minor'].Value, $versionMatch.Groups['patch'].Value
    $manifestUrl = "https://www.python.org/ftp/python/$numericVersion/windows-$Version.json"

    Write-FlashLog "Reading official Python release manifest for $Description ($Version)..."
    $manifestResponse = Invoke-WebRequest -Uri $manifestUrl -UseBasicParsing -TimeoutSec 60
    $manifest = ([string]$manifestResponse.Content) | ConvertFrom-Json

    $runtimeId = "pythoncore-$majorMinor-64"
    $runtime = @($manifest.versions | Where-Object { $_.id -eq $runtimeId } | Select-Object -First 1)
    if ($runtime.Count -eq 0) {
        throw "The official Python release manifest does not contain $runtimeId for $Version."
    }

    $packageUrl = [string]$runtime[0].url
    $expectedHash = [string]$runtime[0].hash.sha256
    if ([string]::IsNullOrWhiteSpace($packageUrl) -or $expectedHash -notmatch '^[0-9a-fA-F]{64}$') {
        throw "The Python release manifest has a missing download URL or invalid SHA-256 for $Version."
    }

    $InstallDirectory = [System.IO.Path]::GetFullPath($InstallDirectory)
    $parentDirectory = Split-Path -Parent $InstallDirectory
    New-Item -ItemType Directory -Path $parentDirectory -Force | Out-Null

    $downloadPath = Join-Path $env:TEMP ("FLASH-Python-$Version-$([guid]::NewGuid().ToString('N')).zip")
    $extractDirectory = Join-Path $env:TEMP ("FLASH-Python-Extract-$([guid]::NewGuid().ToString('N'))")

    try {
        Write-FlashLog "Downloading $Description directly from python.org..."
        Invoke-WebRequest -Uri $packageUrl -OutFile $downloadPath -UseBasicParsing -TimeoutSec 600

        Write-FlashLog "Verifying official Python $Version SHA-256..."
        $actualHash = (Get-FileHash -LiteralPath $downloadPath -Algorithm SHA256).Hash
        if ($actualHash -ne $expectedHash) {
            throw "Python $Version SHA-256 verification failed. Expected $expectedHash, received $actualHash."
        }

        if (Test-Path -LiteralPath $InstallDirectory) {
            Remove-Item -LiteralPath $InstallDirectory -Recurse -Force
        }
        New-Item -ItemType Directory -Path $InstallDirectory -Force | Out-Null
        New-Item -ItemType Directory -Path $extractDirectory -Force | Out-Null

        Write-FlashLog "Extracting verified Python $Version runtime..."
        Expand-Archive -LiteralPath $downloadPath -DestinationPath $extractDirectory -Force
        $extractedPython = Join-Path $extractDirectory 'python.exe'
        if (-not (Test-Path -LiteralPath $extractedPython -PathType Leaf)) {
            throw "The official Python runtime archive did not contain python.exe at its root: $packageUrl"
        }

        Copy-Item -Path (Join-Path $extractDirectory '*') -Destination $InstallDirectory -Recurse -Force
    }
    finally {
        Remove-Item -LiteralPath $downloadPath -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $extractDirectory -Recurse -Force -ErrorAction SilentlyContinue
    }

    $pythonPath = Join-Path $InstallDirectory 'python.exe'
    if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
        throw "Python $Version extraction failed; python.exe is missing from $InstallDirectory."
    }

    $versionOutput = (& $pythonPath --version 2>&1 | Out-String).Trim()
    $versionExitCode = $LASTEXITCODE
    if ($versionExitCode -ne 0 -or $versionOutput -notmatch [regex]::Escape($Version)) {
        throw "Extracted Python runtime version check failed. Expected $Version, received: $versionOutput"
    }
    Write-FlashLog "Verified $versionOutput." 'OK'

    Write-FlashLog "Bootstrapping pip for Python $Version..."
    $ensurePipOutput = & $pythonPath -m ensurepip --upgrade 2>&1
    $ensurePipExitCode = $LASTEXITCODE
    foreach ($entry in $ensurePipOutput) {
        Add-Content -LiteralPath $logFile -Value ([string]$entry) -Encoding UTF8
    }

    if ($ensurePipExitCode -ne 0) {
        Write-FlashLog 'ensurepip is not available in this runtime. Using the official PyPA get-pip bootstrap...' 'WARN'
        $getPipPath = Join-Path $env:TEMP ("FLASH-get-pip-$([guid]::NewGuid().ToString('N')).py")
        try {
            Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile $getPipPath -UseBasicParsing -TimeoutSec 180
            Invoke-FlashCommand -FilePath $pythonPath -Arguments @($getPipPath, '--disable-pip-version-check') -Label "Bootstrapping pip for Python $Version..."
        }
        finally {
            Remove-Item -LiteralPath $getPipPath -Force -ErrorAction SilentlyContinue
        }
    }

    # Make this runtime's script entry points available to this installer process.
    # Python's own interpreter is always invoked by absolute path; no global PATH
    # or machine-level environment settings are changed.
    $scriptsDirectory = Join-Path $InstallDirectory 'Scripts'
    $env:PATH = $scriptsDirectory + ';' + $InstallDirectory + ';' + $env:PATH

    $isPreRelease = ($Version -match '(?i)(?:a|b|rc)\d+
        try {
            Invoke-FlashCommand -FilePath $pythonPath -Arguments @('-m', 'pip', 'install', '--upgrade', '--disable-pip-version-check', '--no-warn-script-location', 'pip', 'setuptools', 'wheel') -Label "Updating pip, setuptools, and wheel for Python $Version..."
        }
        catch {
            Write-FlashLog ("Optional packaging-tool upgrade failed for Python {0}; keeping the working bundled pip. Details: {1}" -f $Version, $_.Exception.Message) 'WARN'
        }
    }

    Invoke-FlashCommand -FilePath $pythonPath -Arguments @('-m', 'pip', '--version') -Label "Verifying pip for Python $Version..."

    return $pythonPath
}

function Install-FlashComfyRepository {
    param([string]$TargetDirectory)
    if (Test-Path -LiteralPath (Join-Path $TargetDirectory 'main.py')) { return }

    if (Test-Path -LiteralPath $TargetDirectory) {
        $existingItems = @(Get-ChildItem -LiteralPath $TargetDirectory -Force -ErrorAction SilentlyContinue)
        if ($existingItems.Count -gt 0) {
            throw "The selected ComfyUI directory exists but is not a ComfyUI checkout: $TargetDirectory. Set FLASH_COMFYUI_DIR to an empty folder or an existing ComfyUI folder."
        }
    }
    else {
        New-Item -ItemType Directory -Path $TargetDirectory -Force | Out-Null
    }

    Write-FlashLog 'Downloading the official Comfy-Org/ComfyUI source archive...'
    $archive = Join-Path $env:TEMP ('ComfyUI-' + [guid]::NewGuid().ToString('N') + '.zip')
    $extractRoot = Join-Path $env:TEMP ('ComfyUI-' + [guid]::NewGuid().ToString('N'))
    try {
        Invoke-WebRequest -Uri 'https://github.com/Comfy-Org/ComfyUI/archive/refs/heads/master.zip' -OutFile $archive -UseBasicParsing -TimeoutSec 300
        Expand-Archive -LiteralPath $archive -DestinationPath $extractRoot -Force
        $sourceDirectory = Join-Path $extractRoot 'ComfyUI-master'
        if (-not (Test-Path -LiteralPath (Join-Path $sourceDirectory 'main.py'))) {
            throw 'The downloaded ComfyUI source archive did not contain main.py.'
        }
        Copy-Item -Path (Join-Path $sourceDirectory '*') -Destination $TargetDirectory -Recurse -Force
    }
    finally {
        Remove-Item -LiteralPath $archive -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $extractRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Install-FlashOpenVINOForIntel {
    param([string]$Python, [string]$ComfyDirectory, [string]$TempDirectory)
    $nodeDirectory = Join-Path $ComfyDirectory 'custom_nodes\comfyui_openvino'
    if (-not (Test-Path -LiteralPath $nodeDirectory)) {
        Write-FlashLog 'Installing the official Intel OpenVINO ComfyUI custom node for compatible Intel iGPUs...'
        $archive = Join-Path $TempDirectory 'comfyui-openvino.zip'
        $extract = Join-Path $TempDirectory 'comfyui-openvino'
        Invoke-WebRequest -Uri 'https://github.com/openvino-dev-samples/comfyui_openvino/archive/refs/heads/main.zip' -OutFile $archive -UseBasicParsing -TimeoutSec 300
        Expand-Archive -LiteralPath $archive -DestinationPath $extract -Force
        $source = Join-Path $extract 'comfyui_openvino-main'
        New-Item -ItemType Directory -Path (Split-Path -Parent $nodeDirectory) -Force | Out-Null
        Move-Item -LiteralPath $source -Destination $nodeDirectory
    }

    $nodeRequirements = Join-Path $nodeDirectory 'requirements.txt'
    if (-not (Test-Path -LiteralPath $nodeRequirements)) { throw 'The OpenVINO node requirements.txt was not found.' }
    $requirements = @(Get-Content -LiteralPath $nodeRequirements | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') })
    $torchRequirements = @($requirements | Where-Object { $_ -match '^(torch|torchvision|torchaudio)(==|>=|<=|~=|!=)' })
    $otherRequirements = @($requirements | Where-Object { $_ -notmatch '^(torch|torchvision|torchaudio)(==|>=|<=|~=|!=)' })

    if ($torchRequirements.Count -gt 0) {
        Invoke-FlashCommand -FilePath $Python -Arguments (@('-m', 'pip', 'install', '--disable-pip-version-check', '--index-url', 'https://download.pytorch.org/whl/cpu') + $torchRequirements) -Label 'Installing the OpenVINO node compatible CPU PyTorch build...'
    }
    if ($otherRequirements.Count -gt 0) {
        $filteredRequirements = Join-Path $TempDirectory 'openvino-node-requirements.txt'
        [System.IO.File]::WriteAllLines($filteredRequirements, $otherRequirements, [System.Text.Encoding]::UTF8)
        Invoke-FlashCommand -FilePath $Python -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', '-r', $filteredRequirements) -Label 'Installing OpenVINO runtime and node dependencies...'
    }
}

try {
    Write-FlashLog 'Starting FLASH Python installer build 2026.12.22-r3 (direct Python runtime, no Python install manager)...'
    Write-FlashLog 'Development Python packaging-tool upgrades are intentionally disabled; bundled pip will be checked instead.'
    if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA) -or [string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
        throw 'A normal interactive Windows user profile is required for per-user installation.'
    }

    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    $osBuild = [int]$os.BuildNumber
    if ($osBuild -lt 17763) { throw 'Windows 10 version 1809 or newer (or Windows 11) is required.' }
    $isWindows11 = ($osBuild -ge 22000)
    Write-FlashLog ("Detected {0}, build {1}." -f $(if ($isWindows11) { 'Windows 11' } else { 'Windows 10' }), $osBuild)

    $nativeArchitecture = $env:PROCESSOR_ARCHITEW6432
    if ([string]::IsNullOrWhiteSpace($nativeArchitecture)) { $nativeArchitecture = $env:PROCESSOR_ARCHITECTURE }
    if ($nativeArchitecture -notmatch '^(AMD64|x64)$') {
        Write-FlashLog "Detected architecture $nativeArchitecture. Python development runtime installation may work, but the ComfyUI PyTorch setup is supported here only on 64-bit x64 Windows; skipping the ComfyUI GPU stack." 'WARN'
        $dev = Get-LatestPythonDevelopmentTag
        $devDirectory = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python-Development'
        $null = Install-FlashPythonRuntime -Version $dev.Version -InstallDirectory $devDirectory -Description 'latest Python development runtime' -SkipPackagingUpgrade
        Write-FlashLog ("Installed latest development Python {0}. ComfyUI setup skipped on this architecture." -f $dev.Version) 'OK'
        exit 0
    }

    $dev = Get-LatestPythonDevelopmentTag
    $devDirectory = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python-Development'
    $devPython = Install-FlashPythonRuntime -Version $dev.Version -InstallDirectory $devDirectory -Description 'latest Python development runtime' -SkipPackagingUpgrade
    $devVersion = (& $devPython --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $devVersion -notmatch '(?i)(a|b|rc)\d+') {
        throw "The requested development runtime did not verify as a pre-release: $devVersion"
    }
    Write-FlashLog ("Verified development runtime: {0}" -f $devVersion) 'OK'
    Invoke-FlashCommand -FilePath $devPython -Arguments @('-m', 'pip', '--version') -Label 'Verifying development Python pip...'

    # Python 3.13 is the current ComfyUI compatibility baseline. Keep it separate from
    # the newest experimental CPython build so PyTorch and custom nodes remain usable.
    $comfyPythonRelease = Get-LatestComfyPythonVersion
    $comfyPythonDirectory = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313'
    $comfyBasePython = Install-FlashPythonRuntime -Version $comfyPythonRelease -InstallDirectory $comfyPythonDirectory -Description 'ComfyUI-compatible Python runtime'
    $comfyPythonVersion = (& $comfyBasePython --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'The ComfyUI Python runtime failed its version check.' }
    Write-FlashLog ("Verified ComfyUI runtime: {0}" -f $comfyPythonVersion) 'OK'

    $videoControllers = @(Get-CimInstance -ClassName Win32_VideoController | Where-Object { $_.Name } )
    $gpuNames = @($videoControllers | ForEach-Object { [string]$_.Name })
    if ($gpuNames.Count -eq 0) { $gpuNames = @('Unknown / Microsoft Basic Display Adapter') }
    foreach ($gpuName in $gpuNames) { Write-FlashLog ("Detected display adapter: {0}" -f $gpuName) }

    $hasNvidia = [bool](@($gpuNames | Where-Object { $_ -match '(?i)nvidia|geforce|quadro|tesla' }).Count)
    $hasAmd = [bool](@($gpuNames | Where-Object { $_ -match '(?i)amd|radeon' }).Count)
    $intelNames = @($gpuNames | Where-Object { $_ -match '(?i)intel' })
    $hasIntel = ($intelNames.Count -gt 0)
    $hasIntelArc = [bool](@($intelNames | Where-Object { $_ -match '(?i)\bArc\b' }).Count)

    $backend = 'CPU'
    if ($hasNvidia) {
        $backend = 'NVIDIA'
    }
    elseif ($hasAmd -and $isWindows11) {
        $backend = 'AMD'
    }
    elseif ($hasIntelArc) {
        $backend = 'INTEL_XPU'
    }
    elseif ($hasIntel) {
        $backend = 'INTEL_OPENVINO'
    }

    if (-not [string]::IsNullOrWhiteSpace($env:FLASH_BACKEND) -and $env:FLASH_BACKEND -ne 'AUTO') {
        $requestedBackend = $env:FLASH_BACKEND.Trim().ToUpperInvariant()
        if ($requestedBackend -notin @('CPU', 'NVIDIA', 'AMD', 'INTEL_XPU', 'INTEL_OPENVINO')) {
            throw 'FLASH_BACKEND must be AUTO, CPU, NVIDIA, AMD, INTEL_XPU, or INTEL_OPENVINO.'
        }
        $backend = $requestedBackend
    }
    if ($backend -eq 'AMD' -and -not $isWindows11) {
        throw 'The current official ComfyUI AMD ROCm 10 Windows setup requires Windows 11. Use FLASH_BACKEND=CPU on Windows 10.'
    }
    Write-FlashLog ("Selected ComfyUI backend: {0}" -f $backend)

    $comfyDirectory = $env:FLASH_COMFYUI_DIR
    if ([string]::IsNullOrWhiteSpace($comfyDirectory)) {
        $candidates = @(
            (Join-Path $env:USERPROFILE 'ComfyUI'),
            (Join-Path $env:USERPROFILE 'Desktop\ComfyUI'),
            (Join-Path $env:USERPROFILE 'Documents\ComfyUI'),
            (Join-Path $env:USERPROFILE 'ComfyUI_windows_portable\ComfyUI')
        )
        $existing = $candidates | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'main.py') } | Select-Object -First 1
        if ($existing) { $comfyDirectory = $existing } else { $comfyDirectory = $candidates[0] }
    }
    $comfyDirectory = [System.IO.Path]::GetFullPath($comfyDirectory)
    Install-FlashComfyRepository -TargetDirectory $comfyDirectory

    $venvDirectory = Join-Path $comfyDirectory '.venv-flash-py313'
    $venvPython = Join-Path $venvDirectory 'Scripts\python.exe'

    if (Test-Path -LiteralPath $venvDirectory -PathType Container) {
        $existingVenvPython = Test-Path -LiteralPath $venvPython -PathType Leaf
        if (-not $existingVenvPython) {
            Write-FlashLog 'Removing an incomplete FLASH ComfyUI virtual environment from an interrupted previous run...' 'WARN'
            Remove-Item -LiteralPath $venvDirectory -Recurse -Force
        }
        else {
            $existingVersion = (& $venvPython -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>&1 | Out-String).Trim()
            $existingVersionExitCode = $LASTEXITCODE
            if ($existingVersionExitCode -ne 0 -or $existingVersion -ne '3.13') {
                Write-FlashLog ("Replacing an incompatible or damaged FLASH virtual environment (detected: {0})..." -f $existingVersion) 'WARN'
                Remove-Item -LiteralPath $venvDirectory -Recurse -Force
            }
        }
    }

    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        Invoke-FlashCommand -FilePath $comfyBasePython -Arguments @('-m', 'venv', $venvDirectory) -Label 'Creating an isolated ComfyUI Python 3.13 virtual environment...'
    }

    $venvVersion = (& $venvPython -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>&1 | Out-String).Trim()
    $venvVersionExitCode = $LASTEXITCODE
    if ($venvVersionExitCode -ne 0 -or $venvVersion -ne '3.13') {
        throw "The dedicated ComfyUI environment is not Python 3.13: $venvVersion"
    }

    Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--upgrade', '--disable-pip-version-check', 'pip', 'setuptools', 'wheel') -Label 'Updating pip, setuptools, and wheel...'

    try {
        switch ($backend) {
            'NVIDIA' {
                $nvidiaText = ($gpuNames | Where-Object { $_ -match '(?i)nvidia|geforce|quadro|tesla' } | Select-Object -First 1)
                if ($nvidiaText -match '(?i)GTX\s*(?:[4-9]\d{2}|10\d{2})\b') {
                    Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--extra-index-url', 'https://download.pytorch.org/whl/cu126') -Label 'Installing stable NVIDIA PyTorch CUDA 12.6 for a legacy GTX GPU...'
                }
                else {
                    Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--extra-index-url', 'https://download.pytorch.org/whl/cu130') -Label 'Installing stable NVIDIA PyTorch CUDA 13.0...'
                }
            }
            'AMD' {
                $amdName = ($gpuNames | Where-Object { $_ -match '(?i)amd|radeon' } | Select-Object -First 1)
                $amdDevice = 'device-all'
                if ($amdName -match '(?i)RX\s*9070|R9700') { $amdDevice = 'device-gfx1201' }
                elseif ($amdName -match '(?i)RX\s*9060') { $amdDevice = 'device-gfx1200' }
                elseif ($amdName -match '(?i)RX\s*7900') { $amdDevice = 'device-gfx1100' }
                elseif ($amdName -match '(?i)RX\s*(7700|7800)') { $amdDevice = 'device-gfx1101' }
                elseif ($amdName -match '(?i)RX\s*7600') { $amdDevice = 'device-gfx1102' }
                elseif ($amdName -match '(?i)Ryzen\s*AI\s*Max') { $amdDevice = 'device-gfx1151' }
                $amdSpecs = @(
                    "torch[$amdDevice]==2.13.0+rocm10.0.0",
                    "torchvision[$amdDevice]==0.28.0+rocm10.0.0",
                    'torchaudio==2.11.0.2+rocm10.0.0'
                )
                Invoke-FlashCommand -FilePath $venvPython -Arguments (@('-m', 'pip', 'install', '--disable-pip-version-check', '--index-url', 'https://stable.repo.amd.com/rocm/whl-next/') + $amdSpecs) -Label ("Installing official AMD ROCm 10 PyTorch packages ($amdDevice)...")
            }
            'INTEL_XPU' {
                Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--index-url', 'https://download.pytorch.org/whl/xpu') -Label 'Installing Intel Arc native PyTorch XPU packages...'
            }
            default {
                Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--index-url', 'https://download.pytorch.org/whl/cpu') -Label 'Installing the isolated CPU PyTorch fallback...'
            }
        }
    }
    catch {
        if ($backend -eq 'CPU') { throw }
        Write-FlashLog ("The selected $backend PyTorch backend could not be installed. Falling back to CPU so ComfyUI remains usable. Details: {0}" -f $_.Exception.Message) 'WARN'
        $backend = 'CPU'
        Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--index-url', 'https://download.pytorch.org/whl/cpu') -Label 'Installing CPU PyTorch fallback...'
    }

    $tempDirectory = Join-Path $env:TEMP ('FLASH-Python-Setup-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tempDirectory -Force | Out-Null
    try {
        $requirementsFile = Join-Path $comfyDirectory 'requirements.txt'
        if (-not (Test-Path -LiteralPath $requirementsFile)) { throw 'ComfyUI requirements.txt was not found.' }
        Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', '-r', $requirementsFile) -Label 'Installing the complete official ComfyUI requirements.txt...'

        # Install the Intel node after ComfyUI requirements so its documented PyTorch
        # pins are the final versions in this dedicated environment.
        if ($backend -eq 'INTEL_OPENVINO') {
            try {
                Install-FlashOpenVINOForIntel -Python $venvPython -ComfyDirectory $comfyDirectory -TempDirectory $tempDirectory
            }
            catch {
                Write-FlashLog ("OpenVINO node setup did not complete; ComfyUI will remain available in CPU mode. Details: {0}" -f $_.Exception.Message) 'WARN'
            }
        }

        Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'check') -Label 'Checking the installed Python dependency graph...'

        $torchCheck = & $venvPython -c 'import torch; print("torch=" + torch.__version__); print("cuda=" + str(torch.cuda.is_available())); print("xpu=" + str(hasattr(torch, "xpu") and torch.xpu.is_available()))' 2>&1
        $torchCheckCode = $LASTEXITCODE
        foreach ($entry in $torchCheck) { Write-FlashLog ([string]$entry) }
        if ($torchCheckCode -ne 0) { throw 'PyTorch import/accelerator probe failed.' }

        $backendArgs = ''
        if ($backend -eq 'CPU' -or $backend -eq 'INTEL_OPENVINO') { $backendArgs = '--cpu' }
        if ($backend -eq 'INTEL_OPENVINO') { $backendArgs += ' --use-pytorch-cross-attention' }
        $memoryEnvironment = ''
        if ($backend -eq 'NVIDIA') { $memoryEnvironment = 'set "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True"' }

        $launcher = @"
@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"
$memoryEnvironment
set "FLASH_BACKEND_ARGS=$backendArgs"
set "FLASH_MEMORY_ARGS="
if /I "%~1"=="LOWVRAM" set "FLASH_MEMORY_ARGS=--lowvram"
if /I "%~1"=="LOWVRAM" shift
"%~dp0.venv-flash-py313\Scripts\python.exe" -s "%~dp0main.py" %FLASH_BACKEND_ARGS% %FLASH_MEMORY_ARGS% %*
endlocal
"@
        $launcherPath = Join-Path $comfyDirectory 'FLASH_Run_ComfyUI.bat'
        [System.IO.File]::WriteAllText($launcherPath, $launcher, [System.Text.Encoding]::ASCII)

        $summary = @(
            'FLASH Python / ComfyUI environment',
            ('Development Python: ' + $devVersion),
            ('ComfyUI Python: ' + $comfyPythonVersion),
            ('Backend: ' + $backend),
            ('GPU adapters: ' + ($gpuNames -join '; ')),
            ('Virtual environment: ' + $venvDirectory),
            ('Launcher: ' + $launcherPath),
            ('Low-memory launch: FLASH_Run_ComfyUI.bat LOWVRAM'),
            ('Log: ' + $logFile)
        )
        [System.IO.File]::WriteAllLines((Join-Path $comfyDirectory 'FLASH_Python_Environment.txt'), $summary, [System.Text.Encoding]::UTF8)
    }
    finally {
        Remove-Item -LiteralPath $tempDirectory -Recurse -Force -ErrorAction SilentlyContinue
    }

    Write-FlashLog 'Python development runtime and ComfyUI dependencies installed and verified.' 'OK'
    Write-FlashLog ("ComfyUI folder: {0}" -f $comfyDirectory) 'OK'
    Write-FlashLog 'Launch ComfyUI with FLASH_Run_ComfyUI.bat. Add LOWVRAM for the low-memory mode.' 'OK'
}
catch {
    Write-FlashLog $_.Exception.Message 'ERROR'
    Write-FlashLog ("Installation stopped. Diagnostic log: {0}" -f $logFile) 'ERROR'
    exit 1
}
exit 0
)
    if ($SkipPackagingUpgrade -or $isPreRelease) {
        # Always skip packaging-tool upgrades for the newest development runtime.
        # Pre-release CPython versions can be newer than pip's supported matrix,
        # and a failed optional upgrade must never abort the installer.
        Write-FlashLog "Skipping pip/setuptools/wheel upgrades for development Python $Version; retaining its bundled pip." 'WARN'
    }
    else {
        try {
            Invoke-FlashCommand -FilePath $pythonPath -Arguments @('-m', 'pip', 'install', '--upgrade', '--disable-pip-version-check', '--no-warn-script-location', 'pip', 'setuptools', 'wheel') -Label "Updating pip, setuptools, and wheel for Python $Version..."
        }
        catch {
            Write-FlashLog ("Optional packaging-tool upgrade failed for Python {0}; keeping the working bundled pip. Details: {1}" -f $Version, $_.Exception.Message) 'WARN'
        }
    }

    Invoke-FlashCommand -FilePath $pythonPath -Arguments @('-m', 'pip', '--version') -Label "Verifying pip for Python $Version..."

    return $pythonPath
}

function Install-FlashComfyRepository {
    param([string]$TargetDirectory)
    if (Test-Path -LiteralPath (Join-Path $TargetDirectory 'main.py')) { return }

    if (Test-Path -LiteralPath $TargetDirectory) {
        $existingItems = @(Get-ChildItem -LiteralPath $TargetDirectory -Force -ErrorAction SilentlyContinue)
        if ($existingItems.Count -gt 0) {
            throw "The selected ComfyUI directory exists but is not a ComfyUI checkout: $TargetDirectory. Set FLASH_COMFYUI_DIR to an empty folder or an existing ComfyUI folder."
        }
    }
    else {
        New-Item -ItemType Directory -Path $TargetDirectory -Force | Out-Null
    }

    Write-FlashLog 'Downloading the official Comfy-Org/ComfyUI source archive...'
    $archive = Join-Path $env:TEMP ('ComfyUI-' + [guid]::NewGuid().ToString('N') + '.zip')
    $extractRoot = Join-Path $env:TEMP ('ComfyUI-' + [guid]::NewGuid().ToString('N'))
    try {
        Invoke-WebRequest -Uri 'https://github.com/Comfy-Org/ComfyUI/archive/refs/heads/master.zip' -OutFile $archive -UseBasicParsing -TimeoutSec 300
        Expand-Archive -LiteralPath $archive -DestinationPath $extractRoot -Force
        $sourceDirectory = Join-Path $extractRoot 'ComfyUI-master'
        if (-not (Test-Path -LiteralPath (Join-Path $sourceDirectory 'main.py'))) {
            throw 'The downloaded ComfyUI source archive did not contain main.py.'
        }
        Copy-Item -Path (Join-Path $sourceDirectory '*') -Destination $TargetDirectory -Recurse -Force
    }
    finally {
        Remove-Item -LiteralPath $archive -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $extractRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Install-FlashOpenVINOForIntel {
    param([string]$Python, [string]$ComfyDirectory, [string]$TempDirectory)
    $nodeDirectory = Join-Path $ComfyDirectory 'custom_nodes\comfyui_openvino'
    if (-not (Test-Path -LiteralPath $nodeDirectory)) {
        Write-FlashLog 'Installing the official Intel OpenVINO ComfyUI custom node for compatible Intel iGPUs...'
        $archive = Join-Path $TempDirectory 'comfyui-openvino.zip'
        $extract = Join-Path $TempDirectory 'comfyui-openvino'
        Invoke-WebRequest -Uri 'https://github.com/openvino-dev-samples/comfyui_openvino/archive/refs/heads/main.zip' -OutFile $archive -UseBasicParsing -TimeoutSec 300
        Expand-Archive -LiteralPath $archive -DestinationPath $extract -Force
        $source = Join-Path $extract 'comfyui_openvino-main'
        New-Item -ItemType Directory -Path (Split-Path -Parent $nodeDirectory) -Force | Out-Null
        Move-Item -LiteralPath $source -Destination $nodeDirectory
    }

    $nodeRequirements = Join-Path $nodeDirectory 'requirements.txt'
    if (-not (Test-Path -LiteralPath $nodeRequirements)) { throw 'The OpenVINO node requirements.txt was not found.' }
    $requirements = @(Get-Content -LiteralPath $nodeRequirements | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') })
    $torchRequirements = @($requirements | Where-Object { $_ -match '^(torch|torchvision|torchaudio)(==|>=|<=|~=|!=)' })
    $otherRequirements = @($requirements | Where-Object { $_ -notmatch '^(torch|torchvision|torchaudio)(==|>=|<=|~=|!=)' })

    if ($torchRequirements.Count -gt 0) {
        Invoke-FlashCommand -FilePath $Python -Arguments (@('-m', 'pip', 'install', '--disable-pip-version-check', '--index-url', 'https://download.pytorch.org/whl/cpu') + $torchRequirements) -Label 'Installing the OpenVINO node compatible CPU PyTorch build...'
    }
    if ($otherRequirements.Count -gt 0) {
        $filteredRequirements = Join-Path $TempDirectory 'openvino-node-requirements.txt'
        [System.IO.File]::WriteAllLines($filteredRequirements, $otherRequirements, [System.Text.Encoding]::UTF8)
        Invoke-FlashCommand -FilePath $Python -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', '-r', $filteredRequirements) -Label 'Installing OpenVINO runtime and node dependencies...'
    }
}

try {
    Write-FlashLog 'Starting silent FLASH Python and ComfyUI setup...'
    if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA) -or [string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
        throw 'A normal interactive Windows user profile is required for per-user installation.'
    }

    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    $osBuild = [int]$os.BuildNumber
    if ($osBuild -lt 17763) { throw 'Windows 10 version 1809 or newer (or Windows 11) is required.' }
    $isWindows11 = ($osBuild -ge 22000)
    Write-FlashLog ("Detected {0}, build {1}." -f $(if ($isWindows11) { 'Windows 11' } else { 'Windows 10' }), $osBuild)

    $nativeArchitecture = $env:PROCESSOR_ARCHITEW6432
    if ([string]::IsNullOrWhiteSpace($nativeArchitecture)) { $nativeArchitecture = $env:PROCESSOR_ARCHITECTURE }
    if ($nativeArchitecture -notmatch '^(AMD64|x64)$') {
        Write-FlashLog "Detected architecture $nativeArchitecture. Python development runtime installation may work, but the ComfyUI PyTorch setup is supported here only on 64-bit x64 Windows; skipping the ComfyUI GPU stack." 'WARN'
        $dev = Get-LatestPythonDevelopmentTag
        $devDirectory = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python-Development'
        $null = Install-FlashPythonRuntime -Version $dev.Version -InstallDirectory $devDirectory -Description 'latest Python development runtime'
        Write-FlashLog ("Installed latest development Python {0}. ComfyUI setup skipped on this architecture." -f $dev.Version) 'OK'
        exit 0
    }

    $dev = Get-LatestPythonDevelopmentTag
    $devDirectory = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python-Development'
    $devPython = Install-FlashPythonRuntime -Version $dev.Version -InstallDirectory $devDirectory -Description 'latest Python development runtime'
    $devVersion = (& $devPython --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $devVersion -notmatch '(?i)(a|b|rc)\d+') {
        throw "The requested development runtime did not verify as a pre-release: $devVersion"
    }
    Write-FlashLog ("Verified development runtime: {0}" -f $devVersion) 'OK'
    Invoke-FlashCommand -FilePath $devPython -Arguments @('-m', 'pip', '--version') -Label 'Verifying development Python pip...'

    # Python 3.13 is the current ComfyUI compatibility baseline. Keep it separate from
    # the newest experimental CPython build so PyTorch and custom nodes remain usable.
    $comfyPythonRelease = Get-LatestComfyPythonVersion
    $comfyPythonDirectory = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313'
    $comfyBasePython = Install-FlashPythonRuntime -Version $comfyPythonRelease -InstallDirectory $comfyPythonDirectory -Description 'ComfyUI-compatible Python runtime'
    $comfyPythonVersion = (& $comfyBasePython --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'The ComfyUI Python runtime failed its version check.' }
    Write-FlashLog ("Verified ComfyUI runtime: {0}" -f $comfyPythonVersion) 'OK'

    $videoControllers = @(Get-CimInstance -ClassName Win32_VideoController | Where-Object { $_.Name } )
    $gpuNames = @($videoControllers | ForEach-Object { [string]$_.Name })
    if ($gpuNames.Count -eq 0) { $gpuNames = @('Unknown / Microsoft Basic Display Adapter') }
    foreach ($gpuName in $gpuNames) { Write-FlashLog ("Detected display adapter: {0}" -f $gpuName) }

    $hasNvidia = [bool](@($gpuNames | Where-Object { $_ -match '(?i)nvidia|geforce|quadro|tesla' }).Count)
    $hasAmd = [bool](@($gpuNames | Where-Object { $_ -match '(?i)amd|radeon' }).Count)
    $intelNames = @($gpuNames | Where-Object { $_ -match '(?i)intel' })
    $hasIntel = ($intelNames.Count -gt 0)
    $hasIntelArc = [bool](@($intelNames | Where-Object { $_ -match '(?i)\bArc\b' }).Count)

    $backend = 'CPU'
    if ($hasNvidia) {
        $backend = 'NVIDIA'
    }
    elseif ($hasAmd -and $isWindows11) {
        $backend = 'AMD'
    }
    elseif ($hasIntelArc) {
        $backend = 'INTEL_XPU'
    }
    elseif ($hasIntel) {
        $backend = 'INTEL_OPENVINO'
    }

    if (-not [string]::IsNullOrWhiteSpace($env:FLASH_BACKEND) -and $env:FLASH_BACKEND -ne 'AUTO') {
        $requestedBackend = $env:FLASH_BACKEND.Trim().ToUpperInvariant()
        if ($requestedBackend -notin @('CPU', 'NVIDIA', 'AMD', 'INTEL_XPU', 'INTEL_OPENVINO')) {
            throw 'FLASH_BACKEND must be AUTO, CPU, NVIDIA, AMD, INTEL_XPU, or INTEL_OPENVINO.'
        }
        $backend = $requestedBackend
    }
    if ($backend -eq 'AMD' -and -not $isWindows11) {
        throw 'The current official ComfyUI AMD ROCm 10 Windows setup requires Windows 11. Use FLASH_BACKEND=CPU on Windows 10.'
    }
    Write-FlashLog ("Selected ComfyUI backend: {0}" -f $backend)

    $comfyDirectory = $env:FLASH_COMFYUI_DIR
    if ([string]::IsNullOrWhiteSpace($comfyDirectory)) {
        $candidates = @(
            (Join-Path $env:USERPROFILE 'ComfyUI'),
            (Join-Path $env:USERPROFILE 'Desktop\ComfyUI'),
            (Join-Path $env:USERPROFILE 'Documents\ComfyUI'),
            (Join-Path $env:USERPROFILE 'ComfyUI_windows_portable\ComfyUI')
        )
        $existing = $candidates | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'main.py') } | Select-Object -First 1
        if ($existing) { $comfyDirectory = $existing } else { $comfyDirectory = $candidates[0] }
    }
    $comfyDirectory = [System.IO.Path]::GetFullPath($comfyDirectory)
    Install-FlashComfyRepository -TargetDirectory $comfyDirectory

    $venvDirectory = Join-Path $comfyDirectory '.venv-flash-py313'
    $venvPython = Join-Path $venvDirectory 'Scripts\python.exe'

    if (Test-Path -LiteralPath $venvDirectory -PathType Container) {
        $existingVenvPython = Test-Path -LiteralPath $venvPython -PathType Leaf
        if (-not $existingVenvPython) {
            Write-FlashLog 'Removing an incomplete FLASH ComfyUI virtual environment from an interrupted previous run...' 'WARN'
            Remove-Item -LiteralPath $venvDirectory -Recurse -Force
        }
        else {
            $existingVersion = (& $venvPython -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>&1 | Out-String).Trim()
            $existingVersionExitCode = $LASTEXITCODE
            if ($existingVersionExitCode -ne 0 -or $existingVersion -ne '3.13') {
                Write-FlashLog ("Replacing an incompatible or damaged FLASH virtual environment (detected: {0})..." -f $existingVersion) 'WARN'
                Remove-Item -LiteralPath $venvDirectory -Recurse -Force
            }
        }
    }

    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        Invoke-FlashCommand -FilePath $comfyBasePython -Arguments @('-m', 'venv', $venvDirectory) -Label 'Creating an isolated ComfyUI Python 3.13 virtual environment...'
    }

    $venvVersion = (& $venvPython -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>&1 | Out-String).Trim()
    $venvVersionExitCode = $LASTEXITCODE
    if ($venvVersionExitCode -ne 0 -or $venvVersion -ne '3.13') {
        throw "The dedicated ComfyUI environment is not Python 3.13: $venvVersion"
    }

    Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--upgrade', '--disable-pip-version-check', 'pip', 'setuptools', 'wheel') -Label 'Updating pip, setuptools, and wheel...'

    try {
        switch ($backend) {
            'NVIDIA' {
                $nvidiaText = ($gpuNames | Where-Object { $_ -match '(?i)nvidia|geforce|quadro|tesla' } | Select-Object -First 1)
                if ($nvidiaText -match '(?i)GTX\s*(?:[4-9]\d{2}|10\d{2})\b') {
                    Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--extra-index-url', 'https://download.pytorch.org/whl/cu126') -Label 'Installing stable NVIDIA PyTorch CUDA 12.6 for a legacy GTX GPU...'
                }
                else {
                    Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--extra-index-url', 'https://download.pytorch.org/whl/cu130') -Label 'Installing stable NVIDIA PyTorch CUDA 13.0...'
                }
            }
            'AMD' {
                $amdName = ($gpuNames | Where-Object { $_ -match '(?i)amd|radeon' } | Select-Object -First 1)
                $amdDevice = 'device-all'
                if ($amdName -match '(?i)RX\s*9070|R9700') { $amdDevice = 'device-gfx1201' }
                elseif ($amdName -match '(?i)RX\s*9060') { $amdDevice = 'device-gfx1200' }
                elseif ($amdName -match '(?i)RX\s*7900') { $amdDevice = 'device-gfx1100' }
                elseif ($amdName -match '(?i)RX\s*(7700|7800)') { $amdDevice = 'device-gfx1101' }
                elseif ($amdName -match '(?i)RX\s*7600') { $amdDevice = 'device-gfx1102' }
                elseif ($amdName -match '(?i)Ryzen\s*AI\s*Max') { $amdDevice = 'device-gfx1151' }
                $amdSpecs = @(
                    "torch[$amdDevice]==2.13.0+rocm10.0.0",
                    "torchvision[$amdDevice]==0.28.0+rocm10.0.0",
                    'torchaudio==2.11.0.2+rocm10.0.0'
                )
                Invoke-FlashCommand -FilePath $venvPython -Arguments (@('-m', 'pip', 'install', '--disable-pip-version-check', '--index-url', 'https://stable.repo.amd.com/rocm/whl-next/') + $amdSpecs) -Label ("Installing official AMD ROCm 10 PyTorch packages ($amdDevice)...")
            }
            'INTEL_XPU' {
                Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--index-url', 'https://download.pytorch.org/whl/xpu') -Label 'Installing Intel Arc native PyTorch XPU packages...'
            }
            default {
                Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--index-url', 'https://download.pytorch.org/whl/cpu') -Label 'Installing the isolated CPU PyTorch fallback...'
            }
        }
    }
    catch {
        if ($backend -eq 'CPU') { throw }
        Write-FlashLog ("The selected $backend PyTorch backend could not be installed. Falling back to CPU so ComfyUI remains usable. Details: {0}" -f $_.Exception.Message) 'WARN'
        $backend = 'CPU'
        Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', 'torchvision', 'torchaudio', '--index-url', 'https://download.pytorch.org/whl/cpu') -Label 'Installing CPU PyTorch fallback...'
    }

    $tempDirectory = Join-Path $env:TEMP ('FLASH-Python-Setup-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tempDirectory -Force | Out-Null
    try {
        $requirementsFile = Join-Path $comfyDirectory 'requirements.txt'
        if (-not (Test-Path -LiteralPath $requirementsFile)) { throw 'ComfyUI requirements.txt was not found.' }
        Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'install', '--disable-pip-version-check', '-r', $requirementsFile) -Label 'Installing the complete official ComfyUI requirements.txt...'

        # Install the Intel node after ComfyUI requirements so its documented PyTorch
        # pins are the final versions in this dedicated environment.
        if ($backend -eq 'INTEL_OPENVINO') {
            try {
                Install-FlashOpenVINOForIntel -Python $venvPython -ComfyDirectory $comfyDirectory -TempDirectory $tempDirectory
            }
            catch {
                Write-FlashLog ("OpenVINO node setup did not complete; ComfyUI will remain available in CPU mode. Details: {0}" -f $_.Exception.Message) 'WARN'
            }
        }

        Invoke-FlashCommand -FilePath $venvPython -Arguments @('-m', 'pip', 'check') -Label 'Checking the installed Python dependency graph...'

        $torchCheck = & $venvPython -c 'import torch; print("torch=" + torch.__version__); print("cuda=" + str(torch.cuda.is_available())); print("xpu=" + str(hasattr(torch, "xpu") and torch.xpu.is_available()))' 2>&1
        $torchCheckCode = $LASTEXITCODE
        foreach ($entry in $torchCheck) { Write-FlashLog ([string]$entry) }
        if ($torchCheckCode -ne 0) { throw 'PyTorch import/accelerator probe failed.' }

        $backendArgs = ''
        if ($backend -eq 'CPU' -or $backend -eq 'INTEL_OPENVINO') { $backendArgs = '--cpu' }
        if ($backend -eq 'INTEL_OPENVINO') { $backendArgs += ' --use-pytorch-cross-attention' }
        $memoryEnvironment = ''
        if ($backend -eq 'NVIDIA') { $memoryEnvironment = 'set "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True"' }

        $launcher = @"
@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"
$memoryEnvironment
set "FLASH_BACKEND_ARGS=$backendArgs"
set "FLASH_MEMORY_ARGS="
if /I "%~1"=="LOWVRAM" set "FLASH_MEMORY_ARGS=--lowvram"
if /I "%~1"=="LOWVRAM" shift
"%~dp0.venv-flash-py313\Scripts\python.exe" -s "%~dp0main.py" %FLASH_BACKEND_ARGS% %FLASH_MEMORY_ARGS% %*
endlocal
"@
        $launcherPath = Join-Path $comfyDirectory 'FLASH_Run_ComfyUI.bat'
        [System.IO.File]::WriteAllText($launcherPath, $launcher, [System.Text.Encoding]::ASCII)

        $summary = @(
            'FLASH Python / ComfyUI environment',
            ('Development Python: ' + $devVersion),
            ('ComfyUI Python: ' + $comfyPythonVersion),
            ('Backend: ' + $backend),
            ('GPU adapters: ' + ($gpuNames -join '; ')),
            ('Virtual environment: ' + $venvDirectory),
            ('Launcher: ' + $launcherPath),
            ('Low-memory launch: FLASH_Run_ComfyUI.bat LOWVRAM'),
            ('Log: ' + $logFile)
        )
        [System.IO.File]::WriteAllLines((Join-Path $comfyDirectory 'FLASH_Python_Environment.txt'), $summary, [System.Text.Encoding]::UTF8)
    }
    finally {
        Remove-Item -LiteralPath $tempDirectory -Recurse -Force -ErrorAction SilentlyContinue
    }

    Write-FlashLog 'Python development runtime and ComfyUI dependencies installed and verified.' 'OK'
    Write-FlashLog ("ComfyUI folder: {0}" -f $comfyDirectory) 'OK'
    Write-FlashLog 'Launch ComfyUI with FLASH_Run_ComfyUI.bat. Add LOWVRAM for the low-memory mode.' 'OK'
}
catch {
    Write-FlashLog $_.Exception.Message 'ERROR'
    Write-FlashLog ("Installation stopped. Diagnostic log: {0}" -f $logFile) 'ERROR'
    exit 1
}
exit 0
