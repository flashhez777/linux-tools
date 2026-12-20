# Installs the common, non-browser software from Vain Playbook 03-apps.yml.
# Optional browser-choice branches are intentionally not installed by default.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$work = Join-Path $env:TEMP 'Vain-Apps-Install'
New-Item -Path $work -ItemType Directory -Force | Out-Null
$script:Failures = 0

function Get-VainDownload {
    param([string]$Url,[string]$Destination)
    Write-Host "Downloading: $Url"
    Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing -Headers @{ 'User-Agent' = 'windows-tools VAIN setup' }
    if (-not (Test-Path -LiteralPath $Destination) -or (Get-Item -LiteralPath $Destination).Length -lt 4096) {
        throw "Download was empty or unexpectedly small: $Destination"
    }
}

function Invoke-VainInstaller {
    param([string]$File,[string]$Arguments,[string]$Label)
    if (-not (Test-Path -LiteralPath $File)) { throw "$Label installer is missing: $File" }
    Write-Host "Installing $Label..."
    $process = Start-Process -FilePath $File -ArgumentList $Arguments -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -notin @(0,3010,1638)) {
        $script:Failures++
        Write-Warning "$Label returned exit code $($process.ExitCode). Continuing with the next package."
    }
}

function Install-VainVc2005 {
    param([string]$Architecture,[string]$Url)
    $installer = Join-Path $work ("2005_{0}.exe" -f $Architecture)
    $extract = Join-Path $work ("2005_{0}" -f $Architecture)
    try {
        Get-VainDownload -Url $Url -Destination $installer
        if (Test-Path $extract) { Remove-Item $extract -Recurse -Force -ErrorAction SilentlyContinue }
        New-Item -Path $extract -ItemType Directory -Force | Out-Null
        $extractArgs = '/Q /C /T:"' + $extract + '"'
        Invoke-VainInstaller -File $installer -Arguments $extractArgs -Label "Visual C++ 2005 $Architecture extraction"
        $msi = Join-Path $extract 'vcredist.msi'
        if (Test-Path $msi) {
            $msiArgs = '/i "' + $msi + '" /quiet /norestart'
            Invoke-VainInstaller -File (Join-Path $env:SystemRoot 'System32\msiexec.exe') -Arguments $msiArgs -Label "Visual C++ 2005 $Architecture"
        } else { throw "Visual C++ 2005 $Architecture MSI was not extracted." }
    } catch { $script:Failures++; Write-Warning ("Visual C++ 2005 $Architecture failed: " + $_.Exception.Message) }
}

function Install-VainVc {
    param([string]$Label,[string]$Url,[string]$FileName,[string]$Arguments)
    $file = Join-Path $work $FileName
    try {
        Get-VainDownload -Url $Url -Destination $file
        Invoke-VainInstaller -File $file -Arguments $Arguments -Label $Label
    } catch { $script:Failures++; Write-Warning ("$Label failed: " + $_.Exception.Message) }
}

Install-VainVc2005 -Architecture 'x86' -Url 'https://download.microsoft.com/download/8/B/4/8B42259F-5D70-43F4-AC2E-4B208FD8D66A/vcredist_x86.EXE'
Install-VainVc2005 -Architecture 'x64' -Url 'https://download.microsoft.com/download/8/B/4/8B42259F-5D70-43F4-AC2E-4B208FD8D66A/vcredist_x64.EXE'
Install-VainVc -Label 'Visual C++ 2008 x86' -Url 'https://download.microsoft.com/download/5/D/8/5D8C65CB-C849-4025-8E95-C3966CAFD8AE/vcredist_x86.exe' -FileName '2008_x86.exe' -Arguments '/q'
Install-VainVc -Label 'Visual C++ 2008 x64' -Url 'https://download.microsoft.com/download/5/D/8/5D8C65CB-C849-4025-8E95-C3966CAFD8AE/vcredist_x64.exe' -FileName '2008_x64.exe' -Arguments '/q'
Install-VainVc -Label 'Visual C++ 2010 x86' -Url 'https://download.microsoft.com/download/1/6/5/165255E7-1014-4D0A-B094-B6A430A6BFFC/vcredist_x86.exe' -FileName '2010_x86.exe' -Arguments '/q'
Install-VainVc -Label 'Visual C++ 2010 x64' -Url 'https://download.microsoft.com/download/1/6/5/165255E7-1014-4D0A-B094-B6A430A6BFFC/vcredist_x64.exe' -FileName '2010_x64.exe' -Arguments '/q'
Install-VainVc -Label 'Visual C++ 2012 x86' -Url 'https://download.microsoft.com/download/1/6/B/16B06F60-3B20-4FF2-B699-5E9B7962F9AE/VSU_4/vcredist_x86.exe' -FileName '2012_x86.exe' -Arguments '/install /quiet /norestart'
Install-VainVc -Label 'Visual C++ 2012 x64' -Url 'https://download.microsoft.com/download/1/6/B/16B06F60-3B20-4FF2-B699-5E9B7962F9AE/VSU_4/vcredist_x64.exe' -FileName '2012_x64.exe' -Arguments '/install /quiet /norestart'
Install-VainVc -Label 'Visual C++ 2013 x86' -Url 'https://aka.ms/highdpimfc2013x86enu' -FileName '2013_x86.exe' -Arguments '/install /quiet /norestart'
Install-VainVc -Label 'Visual C++ 2013 x64' -Url 'https://aka.ms/highdpimfc2013x64enu' -FileName '2013_x64.exe' -Arguments '/install /quiet /norestart'
Install-VainVc -Label 'Visual C++ 2015-2026 x86' -Url 'https://aka.ms/vc14/vc_redist.x86.exe' -FileName '2015_2026_x86.exe' -Arguments '/install /quiet /norestart'
Install-VainVc -Label 'Visual C++ 2015-2026 x64' -Url 'https://aka.ms/vc14/vc_redist.x64.exe' -FileName '2015_2026_x64.exe' -Arguments '/install /quiet /norestart'

try {
    $directX = Join-Path $work 'DirectX.exe'
    $directXDir = Join-Path $work 'DirectX'
    Get-VainDownload -Url 'https://download.microsoft.com/download/8/4/A/84A35BF1-DAFE-4AE8-82AF-AD2AE20B6B14/directx_Jun2010_redist.exe' -Destination $directX
    if (Test-Path $directXDir) { Remove-Item $directXDir -Recurse -Force -ErrorAction SilentlyContinue }
    New-Item -Path $directXDir -ItemType Directory -Force | Out-Null
    $extractArgs = '/Q /C /T:"' + $directXDir + '"'
    Invoke-VainInstaller -File $directX -Arguments $extractArgs -Label 'DirectX June 2010 extraction'
    $dxSetup = Join-Path $directXDir 'DXSETUP.exe'
    if (Test-Path $dxSetup) { Invoke-VainInstaller -File $dxSetup -Arguments '/silent' -Label 'DirectX June 2010' }
    else { throw 'DXSETUP.exe was not extracted.' }
} catch { $script:Failures++; Write-Warning ("DirectX installation failed: " + $_.Exception.Message) }

try {
    $release = Invoke-RestMethod -Uri 'https://api.github.com/repos/ip7z/7zip/releases/latest' -Headers @{ 'User-Agent' = 'windows-tools VAIN setup' }
    $asset = $release.assets | Where-Object { $_.name -match '^7z.*-x64\.exe$' } | Select-Object -First 1
    if (-not $asset) { throw 'The latest ip7z release did not contain an x64 setup executable.' }
    $sevenZip = Join-Path $work '7Zip-x64.exe'
    Get-VainDownload -Url $asset.browser_download_url -Destination $sevenZip
    if ($asset.digest -match '^sha256:([a-fA-F0-9]{64})$') {
        $expectedHash = $Matches[1].ToUpperInvariant()
        $actualHash = (Get-FileHash -LiteralPath $sevenZip -Algorithm SHA256).Hash
        if ($actualHash -ne $expectedHash) { throw '7-Zip SHA-256 did not match the GitHub release digest.' }
    } else {
        $signature = Get-AuthenticodeSignature -FilePath $sevenZip
        if ($signature.Status -ne 'Valid') { throw 'No GitHub SHA-256 digest was published and 7-Zip Authenticode validation failed.' }
    }
    Invoke-VainInstaller -File $sevenZip -Arguments '/S' -Label '7-Zip x64'
} catch { $script:Failures++; Write-Warning ("7-Zip installation failed: " + $_.Exception.Message) }

Write-Host ("[VAIN] Common app installation phase completed. Packages with reported failures: {0}." -f $script:Failures)
Write-Host '[VAIN] Optional browser installs and browser-specific taskbar layouts were not selected.'
if ($script:Failures -gt 0) {
    Write-Warning 'One or more common VAIN application packages failed. The caller must report this as a partial installation.'
    exit 1
}
exit 0
