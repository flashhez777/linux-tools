[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ImagePath
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $ImagePath -PathType Leaf)) {
    throw "VAIN account-picture source image was not found: $ImagePath"
}

Add-Type -AssemblyName System.Drawing

$source = [System.Drawing.Image]::FromFile((Resolve-Path -LiteralPath $ImagePath).Path)

function Save-VainSquareImage {
    param(
        [Parameter(Mandatory = $true)]
        [System.Drawing.Image]$SourceImage,

        [Parameter(Mandatory = $true)]
        [ValidateRange(1, 4096)]
        [int]$Size,

        [Parameter(Mandatory = $true)]
        [string]$Destination,

        [Parameter(Mandatory = $true)]
        [System.Drawing.Imaging.ImageFormat]$Format
    )

    $bitmap = New-Object System.Drawing.Bitmap($Size, $Size)
    try {
        $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
        try {
            $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
            $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
            $graphics.DrawImage($SourceImage, 0, 0, $Size, $Size)
            $bitmap.Save($Destination, $Format)
        }
        finally {
            $graphics.Dispose()
        }
    }
    finally {
        $bitmap.Dispose()
    }
}

try {
    # Default Windows account pictures used by the sign-in and account UI.
    $commonDirectory = Join-Path $env:ProgramData 'Microsoft\User Account Pictures'
    New-Item -Path $commonDirectory -ItemType Directory -Force | Out-Null

    $commonImages = @(
        @{ Name = 'user.png';     Size = 448; Format = [System.Drawing.Imaging.ImageFormat]::Png },
        @{ Name = 'user.bmp';     Size = 448; Format = [System.Drawing.Imaging.ImageFormat]::Bmp },
        @{ Name = 'guest.png';    Size = 448; Format = [System.Drawing.Imaging.ImageFormat]::Png },
        @{ Name = 'guest.bmp';    Size = 448; Format = [System.Drawing.Imaging.ImageFormat]::Bmp },
        @{ Name = 'user-192.png'; Size = 192; Format = [System.Drawing.Imaging.ImageFormat]::Png },
        @{ Name = 'user-48.png';  Size = 48;  Format = [System.Drawing.Imaging.ImageFormat]::Png },
        @{ Name = 'user-40.png';  Size = 40;  Format = [System.Drawing.Imaging.ImageFormat]::Png },
        @{ Name = 'user-32.png';  Size = 32;  Format = [System.Drawing.Imaging.ImageFormat]::Png }
    )

    foreach ($entry in $commonImages) {
        $destination = Join-Path $commonDirectory $entry.Name
        Save-VainSquareImage -SourceImage $source -Size $entry.Size -Destination $destination -Format $entry.Format
    }

    # Per-user account picture registration, keyed by the actual elevated user's SID.
    $sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    if ([string]::IsNullOrWhiteSpace($sid)) {
        throw 'Could not resolve the current Windows user SID.'
    }

    $accountDirectory = Join-Path (Join-Path $env:PUBLIC 'AccountPictures') $sid
    New-Item -Path $accountDirectory -ItemType Directory -Force | Out-Null

    $registryPath = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AccountPicture\Users\' + $sid
    New-Item -Path $registryPath -Force | Out-Null

    foreach ($size in @(1080, 448, 424, 240, 208, 192, 96, 64, 48, 40, 32)) {
        $destination = Join-Path $accountDirectory ("Image{0}.png" -f $size)
        Save-VainSquareImage -SourceImage $source -Size $size -Destination $destination -Format ([System.Drawing.Imaging.ImageFormat]::Png)
        New-ItemProperty -Path $registryPath -Name ("Image{0}" -f $size) -Value $destination -PropertyType String -Force | Out-Null
    }

    Write-Host "Applied VAIN account picture for SID $sid."
}
finally {
    $source.Dispose()
}
