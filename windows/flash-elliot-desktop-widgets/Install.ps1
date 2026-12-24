param([switch]$Launch)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion -lt [Version]'5.1') {
    throw 'FLASH Elliot HUD installation requires Windows PowerShell 5.1.'
}
$osVersion = [Environment]::OSVersion.Version
if ($osVersion.Major -ne 10 -or $osVersion.Build -lt 10240) {
    throw 'FLASH Elliot HUD requires Windows 10 or later (NT 10.0, build 10240+).'
}

$sourceRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$appDirectory = Join-Path $env:LOCALAPPDATA 'Programs\FLASH Elliot HUD'
$appScript = Join-Path $appDirectory 'Flash-Elliot-Windows-HUD.ps1'
$uninstallScript = Join-Path $appDirectory 'Uninstall.ps1'
$desktopDirectory = [Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)
$startMenuDirectory = Join-Path ([Environment]::GetFolderPath([Environment+SpecialFolder]::Programs)) 'FLASH'
$desktopShortcut = Join-Path $desktopDirectory 'FLASH Elliot HUD.lnk'
$startMenuShortcut = Join-Path $startMenuDirectory 'FLASH Elliot HUD.lnk'
$windowsPowerShell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'

if (-not (Test-Path -LiteralPath $windowsPowerShell -PathType Leaf)) {
    throw 'Windows PowerShell 5.1 was not found.'
}
foreach ($required in @('Flash-Elliot-Windows-HUD.ps1', 'Uninstall.ps1')) {
    if (-not (Test-Path -LiteralPath (Join-Path $sourceRoot $required) -PathType Leaf)) {
        throw "Required installation file is missing: $required"
    }
}

New-Item -ItemType Directory -Path $appDirectory -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $sourceRoot 'Flash-Elliot-Windows-HUD.ps1') -Destination $appScript -Force
Copy-Item -LiteralPath (Join-Path $sourceRoot 'Uninstall.ps1') -Destination $uninstallScript -Force
if (Test-Path -LiteralPath (Join-Path $sourceRoot 'README.md')) {
    Copy-Item -LiteralPath (Join-Path $sourceRoot 'README.md') -Destination (Join-Path $appDirectory 'README.md') -Force
}

New-Item -ItemType Directory -Path $startMenuDirectory -Force | Out-Null
$arguments = '-NoLogo -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $appScript + '"'
$wsh = New-Object -ComObject WScript.Shell
foreach ($shortcutPath in @($desktopShortcut, $startMenuShortcut)) {
    $shortcut = $wsh.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = $windowsPowerShell
    $shortcut.Arguments = $arguments
    $shortcut.WorkingDirectory = $appDirectory
    $shortcut.Description = 'Compact FLASH system, memory, network and process HUD.'
    $shortcut.IconLocation = "$windowsPowerShell,0"
    $shortcut.Save()
}

Write-Host ''
Write-Host 'FLASH Elliot Windows HUD installed.' -ForegroundColor Cyan
Write-Host "Application: $appDirectory"
Write-Host "Desktop shortcut: $desktopShortcut"
Write-Host "Start Menu shortcut: $startMenuShortcut"
Write-Host 'No services, drivers, registry settings or automatic startup entries were created.'
Write-Host 'Run the desktop shortcut to open the HUD.'

if ($Launch) {
    Start-Process -FilePath $windowsPowerShell -ArgumentList $arguments -WorkingDirectory $appDirectory
}
