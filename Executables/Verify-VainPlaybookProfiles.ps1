[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ProfileDirectory
)

$ErrorActionPreference = 'Stop'

$expectedGitBlobs = [ordered]@{
    '01-setup.yml'           = '43376d05780a92a69968ccaeba2cccc95e7d5862'
    '02-security.yml'        = 'd6087679a3eae565e97eac68dabca1d8cb02629b'
    '03-apps.yml'            = '5d32ffb4c6b3a598a5366dba0e151076a48f46c3'
    '04-debloat.yml'         = '6a17e60a15c11f6746f7c4b544327966ce30d444'
    '05-services.yml'        = '1272ffb73befcfcc3ea7020a85c2a73472c7700f'
    '06-performance.yml'     = '7d3ec2ee751affcec5dfad5e947695e1fa3e0608'
    '07-scheduled-tasks.yml' = 'fae45f5c196cc8f53f32f452d41399e277cd2b3c'
    '08-tweaks.yml'          = 'e8b39863f46d88035d2baf8798208cffaa54fa09'
    '09-privacy.yml'         = '716bc4e62e654f7dd200b0c310ad1ac1f7bf9d62'
    '10-explorer.yml'        = '6c287ab3ab2db765f3511f339f5939fee0910718'
    '11-system.yml'          = '42f4382bcec76cc639afe548f3df5a6436e58c71'
    '12-finalize.yml'        = '866dc3b0220ee0913472f42fd4dfae5a494d2554'
    '13-network.yml'         = 'e6c8a8db0328492d6ffa15e6b174b5f96727ded9'
}

try {
    if (-not (Test-Path -LiteralPath $ProfileDirectory -PathType Container)) {
        throw "VAIN profile directory does not exist: $ProfileDirectory"
    }

    $verified = 0
    foreach ($name in $expectedGitBlobs.Keys) {
        $path = Join-Path $ProfileDirectory $name
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "Required VAIN profile is missing: $name"
        }

        $bytes = [IO.File]::ReadAllBytes($path)
        $header = [Text.Encoding]::ASCII.GetBytes(('blob {0}' -f $bytes.Length) + [char]0)
        $payload = New-Object byte[] ($header.Length + $bytes.Length)
        [Array]::Copy($header, 0, $payload, 0, $header.Length)
        [Array]::Copy($bytes, 0, $payload, $header.Length, $bytes.Length)

        $sha1Provider = [Security.Cryptography.SHA1]::Create()
        try {
            $actual = [BitConverter]::ToString($sha1Provider.ComputeHash($payload)).Replace('-', '').ToLowerInvariant()
        } finally {
            $sha1Provider.Dispose()
        }

        $expected = $expectedGitBlobs[$name]
        if ($actual -ne $expected) {
            throw ("VAIN profile integrity mismatch for {0}. Expected {1}; got {2}." -f $name, $expected, $actual)
        }
        $verified++
        Write-Host ("[OK] {0} ({1})" -f $name, $actual)
    }

    Write-Host ("Verified all {0} VAIN Playbook profiles from the pinned source revision." -f $verified)
    exit 0
} catch {
    Write-Error $_.Exception.Message
    exit 1
}
