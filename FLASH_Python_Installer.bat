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
        throw "$Label failed with exit code $code. See $logFile"
    }
}

function Get-FlashPowerShellCommand {
    # Prefer the dedicated Python install-manager alias. The legacy py.exe launcher
    # may also exist and must not shadow the new manager.
    foreach ($commandName in @('pymanager.exe', 'pymanager')) {
        $candidate = Get-Command -Name $commandName -CommandType Application -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($candidate) {
            if ($candidate.Path -and (Test-Path -LiteralPath $candidate.Path -PathType Leaf)) {
                return $candidate.Path
            }
            if ($candidate.Definition -and (Test-Path -LiteralPath $candidate.Definition -PathType Leaf)) {
                return $candidate.Definition
            }
        }
    }

    $candidatePaths = @(
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\pymanager.exe'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\py.exe')
    )
    foreach ($candidatePath in $candidatePaths) {
        if (Test-Path -LiteralPath $candidatePath -PathType Leaf) {
            return $candidatePath
        }
    }

    return $null
}

function Install-FlashPythonManager {
    $manager = Get-FlashPowerShellCommand
    if ($manager) { return $manager }

    Write-FlashLog 'Installing the official Python install manager silently...'
    $winget = Get-Command -Name 'winget.exe' -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    $wingetInstalled = $false
    if ($winget) {
        $wingetPath = if ($winget.Path) { $winget.Path } else { $winget.Definition }
        $wingetOutput = & $wingetPath install --id 9NQ7512CXL7T --exact --silent --accept-source-agreements --accept-package-agreements --disable-interactivity 2>&1
        $wingetExitCode = $LASTEXITCODE
        foreach ($entry in $wingetOutput) {
            Add-Content -LiteralPath $logFile -Value ([string]$entry) -Encoding UTF8
        }
        $wingetInstalled = ($wingetExitCode -eq 0)
        if (-not $wingetInstalled) {
            Write-FlashLog 'WinGet did not complete successfully; trying the official Python.org MSIX package.' 'WARN'
        }
    }

    $env:PATH = (Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps') + ';' +
                (Join-Path $env:LOCALAPPDATA 'Python\bin') + ';' + $env:PATH
    $manager = Get-FlashPowerShellCommand
    if ($manager) { return $manager }

    # Fallback: resolve the current manager version and its checksum from Python.org.
    $windowsPage = Invoke-WebRequest -Uri 'https://www.python.org/downloads/windows/' -UseBasicParsing -TimeoutSec 60
    $managerVersionMatch = [regex]::Match([string]$windowsPage.Content, '(?i)Python install manager\s+(?<version>\d+\.\d+)')
    if (-not $managerVersionMatch.Success) {
        throw 'Could not discover the current Python install manager on python.org, and WinGet was unavailable.'
    }
    $managerVersion = $managerVersionMatch.Groups['version'].Value
    $releaseSlug = 'pymanager-' + ($managerVersion -replace '\.', '')
    $releaseUrl = 'https://www.python.org/downloads/release/' + $releaseSlug + '/'
    $releasePage = Invoke-WebRequest -Uri $releaseUrl -UseBasicParsing -TimeoutSec 60
    $releaseHtml = [string]$releasePage.Content
    $msixMatch = [regex]::Match($releaseHtml, '(?is)<a\b[^>]*href\s*=\s*["''](?<url>[^"'']+\.msix)["'']')
    if (-not $msixMatch.Success) { throw 'Could not find the official Python install manager MSIX link.' }

    $msixUrl = ([uri]::new([uri]'https://www.python.org', $msixMatch.Groups['url'].Value)).AbsoluteUri
    $rowStart = $releaseHtml.LastIndexOf('<tr', $msixMatch.Index, [System.StringComparison]::OrdinalIgnoreCase)
    $rowEnd = $releaseHtml.IndexOf('</tr>', $msixMatch.Index, [System.StringComparison]::OrdinalIgnoreCase)
    if ($rowStart -lt 0 -or $rowEnd -lt $rowStart) { throw 'Could not locate the MSIX checksum row on python.org.' }
    $rowHtml = $releaseHtml.Substring($rowStart, ($rowEnd + 5) - $rowStart)
    $hashMatch = [regex]::Match($rowHtml, '(?i)(?<first>[0-9a-f]{32})\s+(?<second>[0-9a-f]{32})')
    if (-not $hashMatch.Success) { throw 'Could not read the Python install manager SHA-256 checksum.' }
    $expectedHash = ($hashMatch.Groups['first'].Value + $hashMatch.Groups['second'].Value).ToUpperInvariant()

    $downloadPath = Join-Path $env:TEMP ('python-manager-' + $managerVersion + '.msix')
    Invoke-WebRequest -Uri $msixUrl -OutFile $downloadPath -UseBasicParsing -TimeoutSec 300
    $actualHash = (Get-FileHash -LiteralPath $downloadPath -Algorithm SHA256).Hash.ToUpperInvariant()
    if ($actualHash -ne $expectedHash) { throw 'Python install manager MSIX SHA-256 verification failed.' }
    Add-AppxPackage -Path $downloadPath

    $env:PATH = (Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps') + ';' +
                (Join-Path $env:LOCALAPPDATA 'Python\bin') + ';' + $env:PATH
    $manager = Get-FlashPowerShellCommand
    if (-not $manager) { throw 'Python install manager was installed, but pymanager.exe is not available in PATH.' }
    return $manager
}

function Get-LatestPythonDevelopmentTag {
    Write-FlashLog 'Checking python.org for the newest CPython development/pre-release build...'
    $page = Invoke-WebRequest -Uri 'https://www.python.org/downloads/windows/' -UseBasicParsing -TimeoutSec 60
    $matches = [regex]::Matches(
        [string]$page.Content,
        '(?i)\bPython\s+(?<major>\d+)\.(?<minor>\d+)\.(?<patch>\d+)(?<stage>rc|b|a)(?<serial>\d+)\b'
    )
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
    if (-not $latest) { throw 'python.org did not publish a discoverable CPython pre-release. No version was guessed.' }
    return [pscustomobject]@{ Tag = ('{0}.{1}' -f $latest.Major, $latest.Minor); Version = $latest.Version }
}

function Install-FlashPythonRuntime {
    param([string]$Manager, [string]$Tag, [string]$Description)
    Invoke-FlashCommand -FilePath $Manager -Arguments @('install', '--update', '--quiet', $Tag) -Label ("Installing/updating $Description (Python $Tag)...")
    $listing = & $Manager list --format=exe --one $Tag 2>&1
    $listCode = $LASTEXITCODE
    if ($listCode -ne 0) { throw "Could not resolve the installed Python $Tag runtime. See $logFile" }
    $pythonPath = $null
    foreach ($entry in $listing) {
        $candidate = ([string]$entry).Trim().Trim('"')
        if ($candidate -match '(?i)python\.exe$' -and (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            $pythonPath = $candidate
            break
        }
    }
    if (-not $pythonPath) { throw "Python $Tag installed, but its executable path could not be resolved." }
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
        $manager = Install-FlashPythonManager
        $dev = Get-LatestPythonDevelopmentTag
        $null = Install-FlashPythonRuntime -Manager $manager -Tag $dev.Tag -Description 'latest Python development runtime'
        Write-FlashLog ("Installed latest development Python {0}. ComfyUI setup skipped on this architecture." -f $dev.Version) 'OK'
        exit 0
    }

    $manager = Install-FlashPythonManager
    $dev = Get-LatestPythonDevelopmentTag
    $devPython = Install-FlashPythonRuntime -Manager $manager -Tag $dev.Tag -Description ("latest development release {0}" -f $dev.Version)
    $devVersion = (& $devPython --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $devVersion -notmatch '(?i)(a|b|rc)\d+') {
        throw "The requested development runtime did not verify as a pre-release: $devVersion"
    }
    Write-FlashLog ("Verified development runtime: {0}" -f $devVersion) 'OK'
    Invoke-FlashCommand -FilePath $devPython -Arguments @('-m', 'ensurepip', '--upgrade') -Label 'Initializing pip in the development Python runtime...'
    Invoke-FlashCommand -FilePath $devPython -Arguments @('-m', 'pip', 'install', '--upgrade', '--disable-pip-version-check', 'pip', 'setuptools', 'wheel') -Label 'Updating development Python packaging tools...'

    # Python 3.13 is the current ComfyUI compatibility baseline. Keep it separate from
    # the newest experimental CPython build so PyTorch and custom nodes remain usable.
    $comfyBasePython = Install-FlashPythonRuntime -Manager $manager -Tag '3.13' -Description 'ComfyUI-compatible Python runtime'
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
