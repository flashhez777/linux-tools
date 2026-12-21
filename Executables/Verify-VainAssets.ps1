[CmdletBinding()]
param(
    [string]$AssetDirectory,
    [string]$FilePath,
    [string]$ExpectedGitBlobSha1,
    [string]$VainToolsDirectory,
    [string]$VainToolsStageDirectory,
    [switch]$InstallVainToolsComponents
)

$ErrorActionPreference = 'Stop'

$ExpectedAssets = [ordered]@{
    'Apply-VainConfiguration.ps1' = '9936382916133b900e29b45fd74fb761489cd461'
    'Apply-VainGamingProfile.ps1' = 'dc39a996a1a7bfeef0250218fc02077bbb4555c2'
    'Apply-VainUserPicture.ps1' = '26bb9867c036ff499af58a4869a120a7227fc221'
    'Disable-VainConnectivity.ps1' = '24fb3a1c36cb30ce373342b05785a8aa91ab08b4'
    'Disable-VainWindowsSearch.ps1' = '7414a3e75da456b48c53fb1d7ca5ff885d9d3dfb'
    'Inspect-VainKernelSymbols.js' = 'b4aae4833a0f96e80cb8af6eb72ce2bd277a8053'
    'Install-VainCommonApps.ps1' = '509533c34b0048627fe451bd534bcb7f95289d5b'
    'Invoke-VainDynamicTimerResolution.ps1' = 'be773b78721f086a4f5a0835a387457a975d87a6'
    'Invoke-VainMemDrain.ps1' = '907e2f598d3f573668a6815864fb0dc3881ea532'
    'NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat' = 'b8bd223d6063ad37fa0a507d84c049e8907a81a0'
    'RunAsTi.reg' = 'd8523ace2f90cc72aceddee71ae13f782eb9f750'
    'Remove-VainSetupArtifacts.ps1' = '55a0e166fb4e2d46dd53214fe5c12743afb392db'
    'SetFileTypeAssociation.ps1' = 'ac8c0c724f14a0cd82f8b3b95d3730baa29d6ccc'
    'THIRD-PARTY-NOTICES.txt' = '87cdd4b46bcb38751116854a98bc1614fe0c7c0c'
    'Verify-VainPlaybookProfiles.ps1' = 'a3b60566460bb08bbb3a68c881c9ef4161d8f259'
    'blank.ico' = 'f6748fae0aa1bae5c7cb2c4000b9ab71dc30a103'
    'hosts' = 'f21cae7c27bd451eeac62ebacec18d09006dd7b2'
    'user.png' = '4f29c463d1f869ba28c5d388337fa83322bacea6'
    'vain.pow' = '5956fa3ec20035ce3e1506f4ba93c86b8942ed7c'
    'wallpaper.jpg' = '633142fab00807251f36f4e695ca2b4339ef25cf'
}

# Release files published in flashhez/VainTools at immutable commit
# 9f63f864e092b46ad802d89e65f1481af483a069 (Vain Tools 2.0.8).
$ExpectedVainToolsCommit = '9f63f864e092b46ad802d89e65f1481af483a069'
$ExpectedVainTools = [ordered]@{
    'CoreMessagingXP.dll' = '0f8393b36923c208b9732d2e82c92c5bbb8a90db'
    'LICENSE.txt' = 'c84ea3f774aa843a74f2d1a8dab12316a4369c75'
    'MRM.dll' = 'd9ac6ea95bc2e5e81e2dcd9788cd75a0bc04ec7d'
    'Microsoft.DirectManipulation.dll' = 'c481420110794ca54f7acb5bdf388bcb9452a8fb'
    'Microsoft.InputStateManager.dll' = 'c5a90fb05e14e12be49cae66381c7f4004709572'
    'Microsoft.Internal.FrameworkUdk.dll' = '972056da0ff18dda56c0a1664f42bca0bdc8092e'
    'Microsoft.UI.Composition.OSSupport.dll' = 'ea82ec910f3e4e6c13418ea88286ad7b5189fcf6'
    'Microsoft.UI.Input.dll' = '36b2a471dfffcd77a6d09244cf27bbe8d2a97f14'
    'Microsoft.UI.Windowing.Core.dll' = 'f74b8ba7c8cb0c553a8a184738b5df2550a28a60'
    'Microsoft.UI.Windowing.dll' = 'b37be1fff9ab9e2244896c776aa68a53b46ac90e'
    'Microsoft.UI.Xaml.Controls.dll' = '852cf8ab66aa30187b7e7776803c119e7329891b'
    'Microsoft.UI.Xaml.Internal.dll' = 'dfc5fc4be41c698b9a12dc9abcd4c877329dc984'
    'Microsoft.UI.Xaml.Phone.dll' = '08da537281987933de126c67b63bbe11be906a17'
    'Microsoft.UI.dll' = 'db375b1ae7afcba3d226b925120ad10074800c22'
    'Microsoft.Windows.ApplicationModel.Resources.dll' = '12730d5db65f774e0080933cddb020377becd511'
    'Microsoft.WindowsAppRuntime.dll' = 'b34ec0cdef0cb946c185c10ed15f656768e80aa7'
    'Microsoft.ui.xaml.dll' = 'fe9d44e466bf0ff333fd7eaa1d480ab48f1d12ae'
    'Microsoft.ui.xaml.resources.19h1.dll' = 'eaf07332255626952a50314e78a733537690003c'
    'Microsoft.ui.xaml.resources.common.dll' = '5b04b0fea151627ba94660a01e675f30920c40b8'
    'THIRD-PARTY-NOTICES.txt' = 'de07b51b845565f3257e8fb27e7017703caaa57b'
    'Vain Governor.exe' = 'cbc74d35fea36164384a1b4e686a00f0bff240f2'
    'Vain Governor.pri' = '3b24ca5c08557cdd02de4fef4df15539e51516ce'
    'Vain Start.exe' = '1e6a86c4db72fa639b67d5ace4c7239008d799d1'
    'Vain Start.pri' = '5d51fcfb77277258f5ae7530000a19e78d804da0'
    'Vain Toolbox.exe' = 'ea76b797b6d6dda8c212841d5783a63ec5c8421b'
    'Vain Toolbox.pri' = 'eb0290bbcf8fef18bde860a074ea81ae0ec38c48'
    'Vain Tools.exe' = '4cd988e370a63aa2bf4b858d5c13a098823349b0'
    'VainShell.dll' = '94983563dcc8f141998a327315b78bad96ca26e5'
    'VainWindows.dll' = 'da44650ea18c7a56bbca3b5802d6370a8d0d1ae7'
    'WinUIEdit.dll' = '989689abd6726f57ea18375af08ec0070f324c9d'
    'dcompi.dll' = '30c799cfcd63e6647ac8b5156a6931f674e87f4f'
    'dwmcorei.dll' = '51a5f5fb18457094f083fe544f1f7c070d098208'
    'en-us\Microsoft.ui.xaml.dll.mui' = '0819509484b231d7fd6e8b53695324a0adc68441'
    'marshal.dll' = '8c00632cd1f1db7ff5191e67998b35d76c126fa1'
    'wuceffectsi.dll' = 'b0a134513922a6de2decbe69a616771489172d0e'
}

function Get-GitBlobSha1 {
    [CmdletBinding()]
    param([Parameter(Mandatory = $true)][string]$LiteralPath)

    if (-not (Test-Path -LiteralPath $LiteralPath -PathType Leaf)) {
        throw "Required integrity-check file does not exist: $LiteralPath"
    }

    $bytes = [IO.File]::ReadAllBytes($LiteralPath)
    $header = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $bytes.Length) + [char]0)
    $payload = New-Object byte[] ($header.Length + $bytes.Length)
    [Array]::Copy($header, 0, $payload, 0, $header.Length)
    [Array]::Copy($bytes, 0, $payload, $header.Length, $bytes.Length)

    $provider = [Security.Cryptography.SHA1]::Create()
    try {
        return [BitConverter]::ToString($provider.ComputeHash($payload)).Replace('-', '').ToLowerInvariant()
    }
    finally {
        $provider.Dispose()
    }
}

function Assert-GitBlob {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string]$LiteralPath,
        [Parameter(Mandatory = $true)][string]$Expected,
        [Parameter(Mandatory = $true)][string]$Label
    )

    $actual = Get-GitBlobSha1 -LiteralPath $LiteralPath
    if ($actual -ne $Expected.ToLowerInvariant()) {
        throw ("Git blob integrity mismatch for {0}. Expected {1}; got {2}." -f $Label, $Expected, $actual)
    }
    Write-Host ("[OK] {0} ({1})" -f $Label, $actual)
}

function Install-VainToolsPinnedComponents {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][string]$StageDirectory,
        [Parameter(Mandatory=$true)][string]$InstallDirectory
    )

    $sourceBaseUrl = "https://raw.githubusercontent.com/flashhez/VainTools/$ExpectedVainToolsCommit/vain"
    $curl = Get-Command curl.exe -ErrorAction Stop
    $stageRoot = [IO.Path]::GetFullPath($StageDirectory).TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
    $installRoot = [IO.Path]::GetFullPath($InstallDirectory)
    New-Item -Path $stageRoot -ItemType Directory -Force | Out-Null
    New-Item -Path $installRoot -ItemType Directory -Force | Out-Null

    $downloaded = 0
    foreach ($relativePath in $ExpectedVainTools.Keys) {
        $segments = @($relativePath -replace '\\','/' -split '/')
        if ([string]::IsNullOrWhiteSpace($relativePath) -or
            [IO.Path]::IsPathRooted($relativePath) -or
            ($segments -contains '..') -or ($segments -contains '.')) {
            throw ("Unsafe relative path in the pinned Vain Tools manifest: '{0}'." -f $relativePath)
        }

        $localRelativePath = $relativePath.Replace('/','\')
        $stagePath = [IO.Path]::GetFullPath((Join-Path $stageRoot $localRelativePath))
        if (-not $stagePath.StartsWith($stageRoot,[StringComparison]::OrdinalIgnoreCase)) {
            throw ("Vain Tools staging path escaped its root: {0}" -f $relativePath)
        }
        $stageParent = Split-Path -Path $stagePath -Parent
        New-Item -Path $stageParent -ItemType Directory -Force | Out-Null

        $escapedPath = (($segments | ForEach-Object { [Uri]::EscapeDataString($_) }) -join '/')
        $sourceUrl = $sourceBaseUrl + '/' + $escapedPath
        $downloadOutput = @(& $curl.Source -fL --retry 3 --silent --show-error --output $stagePath $sourceUrl 2>&1)
        $downloadExitCode = $LASTEXITCODE
        if ($downloadExitCode -ne 0) {
            throw ("Could not download pinned Vain Tools component '{0}' from commit {1} (curl exit {2}): {3}" -f $relativePath,$ExpectedVainToolsCommit,$downloadExitCode,($downloadOutput -join ' '))
        }
        Assert-GitBlob -LiteralPath $stagePath -Expected $ExpectedVainTools[$relativePath] -Label ("staged Vain Tools component " + $relativePath)
        $downloaded++
    }

    if ($downloaded -ne $ExpectedVainTools.Count) {
        throw ("Only {0} of {1} pinned Vain Tools components were staged." -f $downloaded,$ExpectedVainTools.Count)
    }

    # Do not modify the installation directory until all 35 source files have
    # downloaded and passed their immutable Git blob checks.
    foreach ($relativePath in $ExpectedVainTools.Keys) {
        $localRelativePath = $relativePath.Replace('/','\')
        $stagePath = Join-Path $stageRoot $localRelativePath
        $targetPath = Join-Path $installRoot $localRelativePath
        $targetParent = Split-Path -Path $targetPath -Parent
        New-Item -Path $targetParent -ItemType Directory -Force | Out-Null
        try {
            Copy-Item -LiteralPath $stagePath -Destination $targetPath -Force -ErrorAction Stop
        } catch {
            throw ("Could not install pinned Vain Tools component '{0}' to '{1}': {2}" -f $relativePath,$targetPath,$_.Exception.Message)
        }
    }

    foreach ($relativePath in $ExpectedVainTools.Keys) {
        $localRelativePath = $relativePath.Replace('/','\')
        $targetPath = Join-Path $installRoot $localRelativePath
        Assert-GitBlob -LiteralPath $targetPath -Expected $ExpectedVainTools[$relativePath] -Label ("installed Vain Tools component " + $relativePath)
    }

    Write-Host ("Downloaded, installed and verified all {0} immutable Vain Tools 2.0.8 components from commit {1}." -f $downloaded,$ExpectedVainToolsCommit)
}

$targets = 0
try {
    if ($InstallVainToolsComponents) {
        if (-not $VainToolsDirectory) {
            throw 'VainToolsDirectory is required when InstallVainToolsComponents is selected.'
        }
        if (-not $VainToolsStageDirectory) {
            throw 'VainToolsStageDirectory is required when InstallVainToolsComponents is selected.'
        }
        Install-VainToolsPinnedComponents -StageDirectory $VainToolsStageDirectory -InstallDirectory $VainToolsDirectory
    }

    if ($AssetDirectory) {
        if (-not (Test-Path -LiteralPath $AssetDirectory -PathType Container)) {
            throw "VAIN asset staging directory does not exist: $AssetDirectory"
        }

        foreach ($name in $ExpectedAssets.Keys) {
            # vain.pow is supplied directly by flashhez/Vain-Playbook and verified
            # with FilePath; the windows-tools cache must never become its source.
            if ($name -eq 'vain.pow') { continue }
            $path = Join-Path $AssetDirectory $name
            Assert-GitBlob -LiteralPath $path -Expected $ExpectedAssets[$name] -Label $name
            $targets++
        }
    }

    if ($FilePath) {
        if (-not $ExpectedGitBlobSha1 -or $ExpectedGitBlobSha1 -notmatch '^[0-9a-fA-F]{40}$') {
            throw 'A valid ExpectedGitBlobSha1 is required when FilePath is supplied.'
        }
        Assert-GitBlob -LiteralPath $FilePath -Expected $ExpectedGitBlobSha1 -Label $FilePath
        $targets++
    }

    if ($VainToolsDirectory) {
        if (-not (Test-Path -LiteralPath $VainToolsDirectory -PathType Container)) {
            throw "Vain Tools installation directory does not exist: $VainToolsDirectory"
        }

        foreach ($relativePath in $ExpectedVainTools.Keys) {
            $path = Join-Path $VainToolsDirectory $relativePath
            Assert-GitBlob -LiteralPath $path -Expected $ExpectedVainTools[$relativePath] -Label $relativePath
            $targets++
        }
    }

    if ($targets -eq 0) {
        throw 'Specify AssetDirectory, FilePath, or VainToolsDirectory so at least one integrity target is checked.'
    }

    Write-Host ("Verified {0} pinned VAIN file(s)." -f $targets)
    exit 0
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}
