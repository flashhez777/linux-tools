[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [ValidateScript({ Test-Path -LiteralPath $_ -PathType Leaf })]
    [string]$FilePath
)

$ErrorActionPreference = 'Stop'
$ExpectedGitBlobSha1 = '5956fa3ec20035ce3e1506f4ba93c86b8942ed7c'
$ExpectedSourceCommit = 'df70492bafc522c6adbfa1f077ec2e26d43cb038'
$fullPath = [IO.Path]::GetFullPath($FilePath)
$sourceBytes = [IO.File]::ReadAllBytes($fullPath)
if ($sourceBytes.Length -lt 1024 -or [Text.Encoding]::ASCII.GetString($sourceBytes,0,4) -ne 'regf') {
    throw 'The pinned VAIN power-plan asset is not a valid registry hive.'
}

$blobHeader = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $sourceBytes.Length) + [char]0)
$blobPayload = New-Object byte[] ($blobHeader.Length + $sourceBytes.Length)
[Array]::Copy($blobHeader,0,$blobPayload,0,$blobHeader.Length)
[Array]::Copy($sourceBytes,0,$blobPayload,$blobHeader.Length,$sourceBytes.Length)
$sha1 = [Security.Cryptography.SHA1]::Create()
try {
    $actualGitBlobSha1 = [BitConverter]::ToString($sha1.ComputeHash($blobPayload)).Replace('-','').ToLowerInvariant()
} finally {
    $sha1.Dispose()
}
if ($actualGitBlobSha1 -ne $ExpectedGitBlobSha1) {
    throw ("Pinned VAIN power-plan Git blob mismatch. Expected {0}; got {1}." -f $ExpectedGitBlobSha1,$actualGitBlobSha1)
}

if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $regExe = Join-Path $env:SystemRoot 'Sysnative\reg.exe'
} else {
    $regExe = Join-Path $env:SystemRoot 'System32\reg.exe'
}
if (-not (Test-Path -LiteralPath $regExe -PathType Leaf)) {
    throw ("reg.exe not found: {0}" -f $regExe)
}

$mountName = 'VAINHIVE_DIAG_' + [Guid]::NewGuid().ToString('N')
$mountPath = 'HKLM\' + $mountName
$workingCopy = Join-Path ([IO.Path]::GetDirectoryName($fullPath)) ('vain-hive-inspect-' + [Guid]::NewGuid().ToString('N') + '.hiv')
$loaded = $false
$baseKey = $null
$sourceRoot = $null
try {
    # Never load the canonical .pow file itself: registry hive loading operates
    # on a disposable working copy so the pinned upstream bytes stay untouched.
    [IO.File]::Copy($fullPath,$workingCopy,$false)
    $loadOutput = @(& $regExe load $mountPath $workingCopy 2>&1)
    $loadExitCode = $LASTEXITCODE
    if ($loadExitCode -ne 0) {
        throw ("Could not mount the disposable VAIN .pow copy (exit {0}): {1}" -f $loadExitCode,($loadOutput -join ' '))
    }
    $loaded = $true

    $view = [Microsoft.Win32.RegistryView]::Default
    if ([Environment]::Is64BitOperatingSystem) {
        $view = [Microsoft.Win32.RegistryView]::Registry64
    }
    $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine,$view)
    $sourceRoot = $baseKey.OpenSubKey($mountName,$false)
    if (-not $sourceRoot) {
        throw ("Mounted VAIN hive could not be opened read-only at HKLM\{0}." -f $mountName)
    }

    $guidPattern = '^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$'
    $rootChildren = @($sourceRoot.GetSubKeyNames())
    $groups = @()
    foreach ($childName in $rootChildren) {
        if ($childName -notmatch $guidPattern) { continue }
        $child = $null
        try {
            $child = $sourceRoot.OpenSubKey($childName,$false)
            if (-not $child) { continue }
            $settingCount = @($child.GetSubKeyNames() | Where-Object { $_ -match $guidPattern }).Count
            $groups += [pscustomobject]@{
                Guid = $childName.ToLowerInvariant()
                SettingCount = $settingCount
            }
        } finally {
            if ($child) { $child.Close() }
        }
    }

    if ($groups.Count -eq 0) {
        throw 'The canonical VAIN .pow hive contains no top-level GUID subgroups.'
    }
    $requiredCoreSubgroups = @(
        '0012ee47-9041-4b5d-9b77-535fba8b1442', # Disk
        '238c9fa8-0aad-41ed-83f4-97be242c8f20', # Sleep
        '4f971e89-eebd-4455-a8de-9e59040e7347', # System buttons
        '54533251-82be-4824-96c1-47b60b740d00'  # Processor
    )
    $missingCoreSubgroups = @($requiredCoreSubgroups | Where-Object { $groups.Guid -notcontains $_ })
    if ($missingCoreSubgroups.Count -gt 0) {
        throw ("The pinned VAIN hive is missing expected core subgroup(s): {0}" -f ($missingCoreSubgroups -join ', '))
    }

    if (@($groups | Where-Object { $_.SettingCount -gt 0 }).Count -eq 0) {
        throw 'The canonical VAIN .pow hive contains no nested power settings.'
    }

    Write-Host ("[POW DIAGNOSTIC] Source commit: {0}" -f $ExpectedSourceCommit)
    Write-Host ("[POW DIAGNOSTIC] Git blob SHA-1: {0}" -f $actualGitBlobSha1)
    Write-Host ("[POW DIAGNOSTIC] Top-level registry children: {0}; GUID subgroups: {1}" -f $rootChildren.Count,$groups.Count)
    foreach ($group in ($groups | Sort-Object Guid)) {
        Write-Host ("[POW DIAGNOSTIC] Subgroup {0}: {1} setting(s)" -f $group.Guid,$group.SettingCount)
    }
} finally {
    if ($sourceRoot) { try { $sourceRoot.Close() } catch {} }
    if ($baseKey) { try { $baseKey.Close() } catch {} }
    if ($loaded) {
        $unloadOutput = @(& $regExe unload $mountPath 2>&1)
        $unloadExitCode = $LASTEXITCODE
        if ($unloadExitCode -ne 0) {
            Write-Warning ("Could not unload diagnostic VAIN hive {0} (exit {1}): {2}" -f $mountPath,$unloadExitCode,($unloadOutput -join ' '))
        } else {
            $loaded = $false
        }
    }
    if (-not $loaded -and (Test-Path -LiteralPath $workingCopy -PathType Leaf)) {
        Remove-Item -LiteralPath $workingCopy -Force -ErrorAction SilentlyContinue
    }
}

$finalBytes = [IO.File]::ReadAllBytes($fullPath)
$finalHeader = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $finalBytes.Length) + [char]0)
$finalPayload = New-Object byte[] ($finalHeader.Length + $finalBytes.Length)
[Array]::Copy($finalHeader,0,$finalPayload,0,$finalHeader.Length)
[Array]::Copy($finalBytes,0,$finalPayload,$finalHeader.Length,$finalBytes.Length)
$finalSha1 = [Security.Cryptography.SHA1]::Create()
try {
    $finalGitBlobSha1 = [BitConverter]::ToString($finalSha1.ComputeHash($finalPayload)).Replace('-','').ToLowerInvariant()
} finally {
    $finalSha1.Dispose()
}
if ($finalGitBlobSha1 -ne $ExpectedGitBlobSha1) {
    throw ("The source-preservation check failed. Expected {0}; got {1}." -f $ExpectedGitBlobSha1,$finalGitBlobSha1)
}
Write-Host '[POW DIAGNOSTIC] The original pinned .pow file is unchanged.'
