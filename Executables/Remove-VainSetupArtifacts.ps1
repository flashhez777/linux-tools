[CmdletBinding()]
param(
    [string]$AssetDirectory,
    [switch]$PurgeRollbackState
)

$ErrorActionPreference = 'Continue'
$script:CleanupWarnings = 0

function Write-CleanupStatus {
    param([string]$Message, [ValidateSet('INFO','WARN')][string]$Level = 'INFO')
    Write-Host ("[VAIN CLEANUP] [{0}] {1}" -f $Level,$Message)
    if ($Level -eq 'WARN') { $script:CleanupWarnings++ }
}

function Remove-VainOwnedPath {
    param(
        [Parameter(Mandatory = $true)][string]$LiteralPath,
        [Parameter(Mandatory = $true)][string]$AllowedRoot,
        [string]$Description = $LiteralPath
    )

    try {
        $root = [IO.Path]::GetFullPath($AllowedRoot).TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
        $candidate = [IO.Path]::GetFullPath($LiteralPath)
        if (-not $candidate.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)) {
            throw "Refusing to delete a path outside the cleanup allowlist root: $candidate"
        }
        if (Test-Path -LiteralPath $candidate) {
            Remove-Item -LiteralPath $candidate -Recurse -Force -ErrorAction Stop
            Write-CleanupStatus ("Removed {0}" -f $Description)
        }
    }
    catch {
        Write-CleanupStatus ("Could not remove {0}: {1}" -f $Description,$_.Exception.Message) 'WARN'
    }
}

function Remove-VainTempMatches {
    param([string]$Pattern)

    if ([string]::IsNullOrWhiteSpace($env:TEMP) -or -not (Test-Path -LiteralPath $env:TEMP -PathType Container)) {
        return
    }

    try {
        $items = @(Get-ChildItem -LiteralPath $env:TEMP -Force -ErrorAction Stop |
            Where-Object { $_.Name -like $Pattern })
        foreach ($item in $items) {
            Remove-VainOwnedPath -LiteralPath $item.FullName -AllowedRoot $env:TEMP -Description ("temporary item " + $item.Name)
        }
    }
    catch {
        Write-CleanupStatus ("Could not enumerate temporary pattern {0}: {1}" -f $Pattern,$_.Exception.Message) 'WARN'
    }
}

try {
    if ([string]::IsNullOrWhiteSpace($env:ProgramData)) {
        throw 'ProgramData is not defined; refusing to run scoped VAIN cleanup.'
    }

    $vainRoot = Join-Path $env:ProgramData 'Vain'
    $assetRoot = $null
    if (-not [string]::IsNullOrWhiteSpace($AssetDirectory)) {
        $assetRoot = [IO.Path]::GetFullPath($AssetDirectory)
    }

    # Delete downloaded source YAML/profile cache only; keep runtime helper assets
    # because the timer and manual MemDrain scheduled tasks use them after setup.
    if ($assetRoot) {
        Remove-VainOwnedPath -LiteralPath (Join-Path $assetRoot 'Configuration\vain') -AllowedRoot $assetRoot -Description 'downloaded VAIN YAML profile cache'
        $configurationRoot = Join-Path $assetRoot 'Configuration'
        if ((Test-Path -LiteralPath $configurationRoot -PathType Container) -and
            -not (Get-ChildItem -LiteralPath $configurationRoot -Force -ErrorAction SilentlyContinue | Select-Object -First 1)) {
            Remove-VainOwnedPath -LiteralPath $configurationRoot -AllowedRoot $assetRoot -Description 'empty VAIN profile cache folder'
        }
    }

    # Remove runtime logs and the calibration cache; the timer task will recreate
    # them when it next runs. Runtime helper scripts themselves are kept in Assets.
    $gamingRoot = Join-Path $vainRoot 'GamingProfile'
    foreach ($name in @('TimerResolution.log','timer-calibration.json','timer-calibration.csv','MemDrain.log')) {
        Remove-VainOwnedPath -LiteralPath (Join-Path $gamingRoot $name) -AllowedRoot $vainRoot -Description ("VAIN gaming-profile log/cache " + $name)
    }
    $connectivityRoot = Join-Path $vainRoot 'ConnectivityLockdown'
    Remove-VainOwnedPath -LiteralPath (Join-Path $connectivityRoot 'connectivity.log') -AllowedRoot $vainRoot -Description 'VAIN connectivity log'

    # The Notepad++ helper creates this folder for setup backups and working state.
    # It is deleted only after a completed finalizer run requested rollback purge.
    $notepadSetupRoot = Join-Path $env:ProgramData 'NotepadPlusPlusSetup'
    if ($PurgeRollbackState -and (Test-Path -LiteralPath $notepadSetupRoot)) {
        Remove-VainOwnedPath -LiteralPath $notepadSetupRoot -AllowedRoot $env:ProgramData -Description 'Notepad++ setup backup and cache folder'
    }

    if ($PurgeRollbackState) {
        Remove-VainOwnedPath -LiteralPath (Join-Path $vainRoot 'PowerPlanBackups') -AllowedRoot $vainRoot -Description 'VAIN power-plan backup folder'
        Remove-VainOwnedPath -LiteralPath (Join-Path $gamingRoot 'state.json') -AllowedRoot $vainRoot -Description 'VAIN gaming-profile rollback snapshot'
        Remove-VainOwnedPath -LiteralPath (Join-Path $connectivityRoot 'state.json') -AllowedRoot $vainRoot -Description 'VAIN connectivity rollback snapshot'

        if (Test-Path -LiteralPath $connectivityRoot -PathType Container) {
            $restoredStates = @(Get-ChildItem -LiteralPath $connectivityRoot -File -Filter 'state.restored-*.json' -ErrorAction SilentlyContinue)
            foreach ($stateFile in $restoredStates) {
                Remove-VainOwnedPath -LiteralPath $stateFile.FullName -AllowedRoot $vainRoot -Description ("VAIN connectivity restore archive " + $stateFile.Name)
            }
        }
    }

    # The active GUID marker is durable ownership metadata, not a backup:
    # preserve %ProgramData%\Vain\PowerPlanImports\active-vain-guid.txt.
    # Drop empty generated state directories; non-empty recovery state is kept
    # unless -PurgeRollbackState was explicitly passed by a completed finalizer.
    foreach ($directory in @($gamingRoot,$connectivityRoot,(Join-Path $vainRoot 'PowerPlanBackups'))) {
        if ((Test-Path -LiteralPath $directory -PathType Container) -and
            -not (Get-ChildItem -LiteralPath $directory -Force -ErrorAction SilentlyContinue | Select-Object -First 1)) {
            Remove-VainOwnedPath -LiteralPath $directory -AllowedRoot $vainRoot -Description ("empty VAIN cleanup folder " + (Split-Path $directory -Leaf))
        }
    }

    # Remove only this installer’s known temporary/download names from TEMP.
    foreach ($pattern in @(
        'Vain-12-Finalize-*',
        'Vain-Apps-Install',
        'VainUpdater-*.exe',
        'VainViewer-v1.0.2-*.exe',
        'Apply-VainConfiguration-*.ps1',
        'Apply-VainGamingProfile-*.ps1',
        'Disable-VainConnectivity-*.ps1',
        'Invoke-VainDynamicTimerResolution-*.ps1',
        'Invoke-VainMemDrain-*.ps1',
        'Inspect-VainKernelSymbols-*.js',
        'Verify-VainAssets-*.ps1'
    )) {
        Remove-VainTempMatches -Pattern $pattern
    }

    # Remove orphaned atomic-write temp files from the VAIN-owned ProgramData tree.
    if (Test-Path -LiteralPath $vainRoot -PathType Container) {
        try {
            $temporaryFiles = @(Get-ChildItem -LiteralPath $vainRoot -File -Filter '*.tmp' -Recurse -Force -ErrorAction SilentlyContinue)
            foreach ($file in $temporaryFiles) {
                Remove-VainOwnedPath -LiteralPath $file.FullName -AllowedRoot $vainRoot -Description ("orphaned temporary file " + $file.Name)
            }
        }
        catch {
            Write-CleanupStatus ("Could not enumerate VAIN temporary files: {0}" -f $_.Exception.Message) 'WARN'
        }
    }

    Write-CleanupStatus 'The active VAIN power-plan GUID marker and runtime helper assets were preserved.'
    Write-CleanupStatus 'Windows Event Logs and Volume Shadow Copies are intentionally preserved.'
    if ($PurgeRollbackState) {
        Write-CleanupStatus 'Rollback snapshots and power-plan exports were removed; component restore commands no longer have their original state files.'
    } else {
        Write-CleanupStatus 'Rollback snapshots were preserved because this was not a completed finalizer run.'
    }

    if ($script:CleanupWarnings -gt 0) {
        Write-CleanupStatus ("Cleanup completed with {0} warning(s)." -f $script:CleanupWarnings) 'WARN'
        exit 2
    }

    Write-CleanupStatus 'Generated VAIN logs, temporary files, profile cache and installer cache were removed.'
    if ($PurgeRollbackState) { Write-CleanupStatus 'Generated VAIN backup and rollback state was also removed.' }
    exit 0
}
catch {
    Write-CleanupStatus ("Cleanup could not be completed: " + $_.Exception.Message) 'WARN'
    exit 2
}
