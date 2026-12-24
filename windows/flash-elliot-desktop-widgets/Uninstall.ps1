$ErrorActionPreference = 'Stop'

$appDirectory = Join-Path $env:LOCALAPPDATA 'Programs\FLASH Elliot HUD'
$desktopDirectory = [Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)
$startMenuDirectory = Join-Path ([Environment]::GetFolderPath([Environment+SpecialFolder]::Programs)) 'FLASH'
$targets = @(
    (Join-Path $desktopDirectory 'FLASH Elliot HUD.lnk'),
    (Join-Path $startMenuDirectory 'FLASH Elliot HUD.lnk')
)

foreach ($target in $targets) {
    if (Test-Path -LiteralPath $target) {
        Remove-Item -LiteralPath $target -Force
    }
}
if (Test-Path -LiteralPath $startMenuDirectory -PathType Container) {
    $remaining = @(Get-ChildItem -LiteralPath $startMenuDirectory -Force -ErrorAction SilentlyContinue)
    if ($remaining.Count -eq 0) {
        Remove-Item -LiteralPath $startMenuDirectory -Force
    }
}
if (Test-Path -LiteralPath $appDirectory -PathType Container) {
    Remove-Item -LiteralPath $appDirectory -Recurse -Force
}

Write-Host 'FLASH Elliot Windows HUD shortcuts and application files removed.' -ForegroundColor Cyan
Write-Host 'The uninstaller does not alter Windows services, drivers, registry settings or execution policy.'
