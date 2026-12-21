@echo off
setlocal

rem Preserve the original user's SID when the script relaunches elevated.
if /i "%~1"=="--target-sid" set "FLASH_TARGET_SID=%~2"
set "SCRIPT_PATH=%~f0"

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -Command "$file=$env:SCRIPT_PATH; $text=[IO.File]::ReadAllText($file); $marker='#<POWERSHELL>'; $index=$text.IndexOf($marker,[StringComparison]::Ordinal); if($index -lt 0){ Write-Error 'Embedded PowerShell section was not found.'; exit 2 }; $code=$text.Substring($index+$marker.Length); & ([scriptblock]::Create($code))"
set "RESULT=%ERRORLEVEL%"
exit /b %RESULT%

#<POWERSHELL>
$ErrorActionPreference = 'Stop'

function Write-Status {
    param([string]$Message)
    Write-Host ('[{0:HH:mm:ss}] {1}' -f (Get-Date), $Message)
}

function Clear-WaveAssignments {
    param([Parameter(Mandatory = $true)][Microsoft.Win32.RegistryKey]$Key)

    # Clear sound-file references recursively while retaining unrelated registry values.
    $defaultValue = $Key.GetValue('', $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
    if (($defaultValue -is [string]) -and ($defaultValue -match '(?i)\.wav(?:$|["\s])')) {
        $Key.SetValue('', '', [Microsoft.Win32.RegistryValueKind]::String)
        $script:SoundMappingsCleared++
    }

    foreach ($childName in $Key.GetSubKeyNames()) {
        $childKey = $null
        try {
            $childKey = $Key.OpenSubKey($childName, $true)
            if ($null -ne $childKey) {
                Clear-WaveAssignments -Key $childKey
            }
        }
        finally {
            if ($null -ne $childKey) { $childKey.Dispose() }
        }
    }
}

function Clear-RegistryValues {
    param([Parameter(Mandatory = $true)][Microsoft.Win32.RegistryKey]$Key)

    foreach ($valueName in @($Key.GetValueNames())) {
        # Preserve the unnamed/default registry value; remove all named scheme entries.
        if (-not [string]::IsNullOrEmpty($valueName)) {
            $Key.DeleteValue($valueName, $false)
            $script:CursorSchemesRemoved++
        }
    }
}

try {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $targetSid = $env:FLASH_TARGET_SID
    if ([string]::IsNullOrWhiteSpace($targetSid)) {
        $targetSid = $identity.User.Value
    }
    if ($targetSid -notmatch '^S-1-\d+(?:-\d+)+$') {
        throw 'The target Windows user SID is invalid.'
    }

    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Status 'Administrator permission is required to remove the built-in pointer scheme registrations.'
        Write-Status 'Requesting UAC elevation...'
        $arguments = '/c ""{0}" --target-sid {1}' -f $env:SCRIPT_PATH, $targetSid
        $elevated = Start-Process -FilePath $env:ComSpec -ArgumentList $arguments -Verb RunAs -Wait -PassThru
        exit $elevated.ExitCode
    }

    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    if (([version]$os.Version).Major -ne 10 -or [int]$os.BuildNumber -lt 10240 -or [int]$os.ProductType -ne 1) {
        throw 'This script is intended for Windows 10 and Windows 11 client editions.'
    }

    $userRoot = "Registry::HKEY_USERS\$targetSid"
    if (-not (Test-Path -LiteralPath $userRoot)) {
        throw "The original user's registry hive is not loaded: $targetSid"
    }

    Write-Status "Detected Windows: $($os.Caption) ($($os.Version))"
    Write-Status "Target user SID: $targetSid"

    # -------------------------------------------------------------------------
    # SOUND: use the built-in No Sounds scheme and remove other per-user schemes.
    # -------------------------------------------------------------------------
    Write-Status 'Disabling Windows event sounds...'

    $usersRoot = [Microsoft.Win32.Registry]::Users
    $soundSchemes = $usersRoot.OpenSubKey("$targetSid\AppEvents\Schemes", $true)
    if ($null -eq $soundSchemes) {
        throw 'The current user AppEvents\Schemes registry key is unavailable.'
    }

    $appsKey = $soundSchemes.OpenSubKey('Apps', $true)
    if ($null -eq $appsKey) {
        $appsKey = $soundSchemes.CreateSubKey('Apps')
    }

    $script:SoundMappingsCleared = 0
    Clear-WaveAssignments -Key $appsKey

    # Ensure every Windows/app event has an empty .None and .Current assignment.
    foreach ($appName in $appsKey.GetSubKeyNames()) {
        $appKey = $null
        try {
            $appKey = $appsKey.OpenSubKey($appName, $true)
            if ($null -eq $appKey) { continue }

            foreach ($eventName in $appKey.GetSubKeyNames()) {
                $eventKey = $null
                try {
                    $eventKey = $appKey.OpenSubKey($eventName, $true)
                    if ($null -eq $eventKey) { continue }

                    # Remove other per-event scheme definitions; retain only None/current.
                    foreach ($schemeName in @($eventKey.GetSubKeyNames())) {
                        if (($schemeName -ne '.None') -and ($schemeName -ne '.Current')) {
                            $eventKey.DeleteSubKeyTree($schemeName, $false)
                        }
                    }

                    foreach ($schemeName in @('.None', '.Current')) {
                        $schemeKey = $eventKey.CreateSubKey($schemeName)
                        try {
                            $schemeKey.SetValue('', '', [Microsoft.Win32.RegistryValueKind]::String)
                        }
                        finally {
                            $schemeKey.Dispose()
                        }
                    }
                }
                finally {
                    if ($null -ne $eventKey) { $eventKey.Dispose() }
                }
            }
        }
        finally {
            if ($null -ne $appKey) { $appKey.Dispose() }
        }
    }

    # Select the built-in .None scheme and leave only its display-name registration.
    $soundSchemes.SetValue('', '.None', [Microsoft.Win32.RegistryValueKind]::String)
    $namesKey = $soundSchemes.CreateSubKey('Names')
    try {
        foreach ($schemeName in @($namesKey.GetSubKeyNames())) {
            if ($schemeName -ne '.None') {
                $namesKey.DeleteSubKeyTree($schemeName, $false)
            }
        }
        $noneNameKey = $namesKey.CreateSubKey('.None')
        try {
            $noneNameKey.SetValue('', 'No Sounds', [Microsoft.Win32.RegistryValueKind]::String)
        }
        finally {
            $noneNameKey.Dispose()
        }
    }
    finally {
        $namesKey.Dispose()
    }

    $appsKey.Dispose()
    $soundSchemes.Dispose()
    Write-Status "Cleared $script:SoundMappingsCleared Windows sound-file assignments; selected the No Sounds (.None) scheme."

    # -------------------------------------------------------------------------
    # CURSORS: select the blank (None) scheme and remove other scheme entries.
    # -------------------------------------------------------------------------
    Write-Status 'Removing pointer scheme registrations and selecting (None)...'

    $cursorKey = $usersRoot.OpenSubKey("$targetSid\Control Panel\Cursors", $true)
    if ($null -eq $cursorKey) {
        throw 'The current user Control Panel\Cursors registry key is unavailable.'
    }

    # Windows represents the (None) pointer scheme with an empty scheme name.
    $cursorKey.SetValue('', '', [Microsoft.Win32.RegistryValueKind]::String)

    $cursorRoles = @(
        'Arrow', 'Help', 'AppStarting', 'Wait', 'Crosshair', 'IBeam', 'NWPen',
        'No', 'SizeNS', 'SizeWE', 'SizeNWSE', 'SizeNESW', 'SizeAll', 'UpArrow',
        'Hand', 'Pin', 'Person'
    )
    foreach ($role in $cursorRoles) {
        $cursorKey.SetValue($role, '', [Microsoft.Win32.RegistryValueKind]::String)
    }

    $script:CursorSchemesRemoved = 0
    $userSchemesKey = $cursorKey.OpenSubKey('Schemes', $true)
    if ($null -ne $userSchemesKey) {
        try { Clear-RegistryValues -Key $userSchemesKey }
        finally { $userSchemesKey.Dispose() }
    }
    $cursorKey.Dispose()

    # Built-in Windows pointer scheme registrations are machine-wide. Remove their
    # named entries so the blank (None) selection is the only remaining scheme.
    $machineSchemesKey = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey(
        'SOFTWARE\Microsoft\Windows\CurrentVersion\Control Panel\Cursors\Schemes',
        $true
    )
    if ($null -ne $machineSchemesKey) {
        try { Clear-RegistryValues -Key $machineSchemesKey }
        finally { $machineSchemesKey.Dispose() }
    }

    # Reload the active cursor table immediately.
    $nativeCode = @'
using System;
using System.Runtime.InteropServices;
public static class WindowsCursorRefresh {
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SystemParametersInfo(uint action, uint param, IntPtr data, uint flags);
}
'@
    if (-not ('WindowsCursorRefresh' -as [type])) {
        Add-Type -TypeDefinition $nativeCode -ErrorAction Stop
    }
    $refreshSucceeded = [WindowsCursorRefresh]::SystemParametersInfo(0x0057, 0, [IntPtr]::Zero, 0x0002)

    Write-Status "Removed $script:CursorSchemesRemoved named pointer scheme entries."
    if ($refreshSucceeded) {
        Write-Status 'Windows cursor settings were refreshed.'
    }
    else {
        Write-Status 'Windows did not confirm an immediate cursor refresh; sign out and back in to apply the pointer change.'
    }

    Write-Host ''
    Write-Host 'Completed.' -ForegroundColor Green
    Write-Host 'Sound scheme: No Sounds (.None)' -ForegroundColor Green
    Write-Host 'Pointer scheme: (None)' -ForegroundColor Green
    Write-Host ''
    Write-Host 'Windows inbox .wav, .cur and .ani files were intentionally retained.'
    Write-Host 'A sign-out/sign-in may be needed for all applications to reflect the changes.'

    exit 0
}
catch {
    Write-Host ''
    Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
