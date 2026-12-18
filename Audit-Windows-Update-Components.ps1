#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'
$Root = Join-Path $env:ProgramData 'FLASH\WindowsUpdateDisable'
$AuditRoot = Join-Path $Root 'Audits'
$Timestamp = Get-Date -Format 'yyyyMMdd_HHmmss'
if ([string]::IsNullOrWhiteSpace($OutputPath)) {
    $OutputPath = Join-Path $AuditRoot "WindowsUpdateComponentAudit_$Timestamp.json"
}

function Get-PolicyKeySnapshot {
    param([Parameter(Mandatory)][string]$Path)

    $values = [ordered]@{}
    if (Test-Path -LiteralPath $Path) {
        try {
            $item = Get-ItemProperty -LiteralPath $Path -ErrorAction Stop
            foreach ($property in $item.PSObject.Properties) {
                if ($property.Name -notlike 'PS*') {
                    $values[$property.Name] = $property.Value
                }
            }
        }
        catch {
            $values['_ReadError'] = $_.Exception.Message
        }
    }
    return [pscustomobject]$values
}

function Resolve-ServiceDll {
    param([AllowNull()][string]$Value)

    if ([string]::IsNullOrWhiteSpace($Value)) {
        return $null
    }

    $expanded = [Environment]::ExpandEnvironmentVariables($Value.Trim('"'))
    $expanded = $expanded -replace '^\\SystemRoot', $env:SystemRoot
    return $expanded
}

function Get-ServiceSnapshot {
    param([Parameter(Mandatory)][string]$Name)

    $service = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $Name) -ErrorAction SilentlyContinue
    $serviceController = Get-Service -Name $Name -ErrorAction SilentlyContinue
    $registryPath = "HKLM:\SYSTEM\CurrentControlSet\Services\$Name"
    $serviceDll = $null
    $startValue = $null
    $imagePath = $null
    $serviceType = $null
    $svchostGroup = $null

    if (Test-Path -LiteralPath $registryPath) {
        try {
            $serviceKey = Get-ItemProperty -LiteralPath $registryPath -ErrorAction Stop
            $imagePath = $serviceKey.ImagePath
            $startValue = $serviceKey.Start
            $serviceType = $serviceKey.Type
            if ($serviceKey.ImagePath -match '(?:^|\s)-k\s+([^\s]+)') {
                $svchostGroup = $Matches[1]
            }
        }
        catch {
            Write-Verbose ("Could not read service registry values for " + $Name + ": " + $_.Exception.Message)
        }

        $parametersPath = Join-Path $registryPath 'Parameters'
        if (Test-Path -LiteralPath $parametersPath) {
            try {
                $parameters = Get-ItemProperty -LiteralPath $parametersPath -Name ServiceDll -ErrorAction Stop
                $serviceDll = Resolve-ServiceDll -Value ([string]$parameters.ServiceDll)
            }
            catch {
                $serviceDll = $null
            }
        }
    }

    $scConfig = $null
    $scTriggers = $null
    $scExe = Join-Path $env:SystemRoot 'System32\sc.exe'
    if (Test-Path -LiteralPath $scExe) {
        try { $scConfig = (& $scExe qc $Name 2>&1 | Out-String).Trim() } catch {}
        try { $scTriggers = (& $scExe qtriggerinfo $Name 2>&1 | Out-String).Trim() } catch {}
    }

    if ($null -eq $service) {
        return [pscustomobject]@{
            Name = $Name
            Installed = $false
            State = $null
            StartMode = $null
            ProcessId = $null
            Account = $null
            BinaryPath = $imagePath
            ServiceDll = $serviceDll
            RegistryStartValue = $startValue
            ServiceType = $serviceType
            SvchostGroup = $svchostGroup
            Dependencies = @()
            ScQueryConfig = $scConfig
            ScTriggerInfo = $scTriggers
        }
    }

    return [pscustomobject]@{
        Name = $Name
        Installed = $true
        State = [string]$service.State
        StartMode = [string]$service.StartMode
        ProcessId = [int]$service.ProcessId
        Account = [string]$service.StartName
        BinaryPath = [string]$service.PathName
        ServiceDll = $serviceDll
        RegistryStartValue = $startValue
        ServiceType = $serviceType
        SvchostGroup = $svchostGroup
        Dependencies = @($serviceController.ServicesDependedOn | ForEach-Object { $_.Name })
        ScQueryConfig = $scConfig
        ScTriggerInfo = $scTriggers
    }
}

function Get-UpdateTaskSnapshot {
    $taskCmd = Get-Command -Name Get-ScheduledTask -ErrorAction SilentlyContinue
    if ($null -eq $taskCmd) {
        return @([pscustomobject]@{
            Available = $false
            Error = 'ScheduledTasks PowerShell module is not available.'
        })
    }

    try {
        $tasks = @(Get-ScheduledTask -ErrorAction Stop | Where-Object {
            $_.TaskPath -match '\\Microsoft\\Windows\\(UpdateOrchestrator|WindowsUpdate|WaaSMedic|UpdateAssistant)\\'
        })

        foreach ($task in $tasks) {
            $info = $null
            try { $info = Get-ScheduledTaskInfo -TaskName $task.TaskName -TaskPath $task.TaskPath -ErrorAction Stop } catch {}

            [pscustomobject]@{
                TaskName = [string]$task.TaskName
                TaskPath = [string]$task.TaskPath
                State = [string]$task.State
                Author = [string]$task.Author
                Actions = @($task.Actions | ForEach-Object {
                    [pscustomobject]@{
                        Execute = [string]$_.Execute
                        Arguments = [string]$_.Arguments
                        WorkingDirectory = [string]$_.WorkingDirectory
                    }
                })
                Triggers = @($task.Triggers | ForEach-Object {
                    [pscustomobject]@{
                        CimClass = [string]$_.CimClass.CimClassName
                        Enabled = $_.Enabled
                        StartBoundary = $_.StartBoundary
                    }
                })
                LastRunTime = if ($info) { $info.LastRunTime } else { $null }
                NextRunTime = if ($info) { $info.NextRunTime } else { $null }
                LastTaskResult = if ($info) { $info.LastTaskResult } else { $null }
            }
        }
    }
    catch {
        return @([pscustomobject]@{
            Available = $true
            Error = $_.Exception.Message
        })
    }
}

function Get-UpdateFileCandidates {
    $directories = @(
        (Join-Path $env:SystemRoot 'System32'),
        (Join-Path $env:SystemRoot 'SysWOW64'),
        (Join-Path $env:ProgramFiles 'Microsoft Update Health Tools')
    ) | Where-Object { Test-Path -LiteralPath $_ }

    # Version-tolerant candidate names; service DLLs and task actions above
    # provide additional machine-specific paths.
    $names = @(
        'UsoClient.exe',
        'usocoreworker.exe',
        'MoUsoCoreWorker.exe',
        'WaaSMedicAgent.exe',
        'wuauclt.exe',
        'wuapihost.exe',
        'uhssvc.exe',
        'sedsvc.exe',
        'wuaueng.dll',
        'wuapi.dll',
        'wups.dll',
        'wups2.dll',
        'wucltux.dll'
    )

    foreach ($directory in $directories) {
        foreach ($name in $names) {
            $path = Join-Path $directory $name
            if (Test-Path -LiteralPath $path) {
                try {
                    $file = Get-Item -LiteralPath $path -ErrorAction Stop
                    $signature = Get-AuthenticodeSignature -FilePath $path -ErrorAction SilentlyContinue
                    [pscustomobject]@{
                        Path = $file.FullName
                        Length = $file.Length
                        Version = [string]$file.VersionInfo.FileVersion
                        Product = [string]$file.VersionInfo.ProductName
                        Company = [string]$file.VersionInfo.CompanyName
                        SignatureStatus = if ($signature) { [string]$signature.Status } else { 'Unknown' }
                        Signer = if ($signature -and $signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { $null }
                        LastWriteTimeUtc = $file.LastWriteTimeUtc
                    }
                }
                catch {
                    [pscustomobject]@{
                        Path = $path
                        Error = $_.Exception.Message
                    }
                }
            }
        }
    }
}

$os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop
$osVersionKey = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$osVersion = if (Test-Path -LiteralPath $osVersionKey) { Get-ItemProperty -LiteralPath $osVersionKey -ErrorAction SilentlyContinue } else { $null }
$computer = Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction SilentlyContinue
$serviceNames = @(
    'wuauserv',
    'UsoSvc',
    'WaaSMedicSvc',
    'BITS',
    'CryptSvc',
    'DoSvc',
    'uhssvc',
    'sedsvc',
    'TrustedInstaller'
)
$serviceSnapshots = @($serviceNames | ForEach-Object { Get-ServiceSnapshot -Name $_ })

$processNames = @(
    'svchost.exe',
    'UsoClient.exe',
    'usocoreworker.exe',
    'MoUsoCoreWorker.exe',
    'WaaSMedicAgent.exe',
    'uhssvc.exe',
    'sedsvc.exe',
    'wuauclt.exe',
    'wuapihost.exe'
)
$processSnapshots = @(
    Get-CimInstance -ClassName Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { ($_.Name -in $processNames) -and ($_.Name -ne 'svchost.exe' -or $_.ProcessId -in @($serviceSnapshots.ProcessId)) } |
        ForEach-Object {
            [pscustomobject]@{
                Name = [string]$_.Name
                ProcessId = [int]$_.ProcessId
                ParentProcessId = [int]$_.ParentProcessId
                ExecutablePath = [string]$_.ExecutablePath
                CommandLine = [string]$_.CommandLine
            }
        }
)

$policySnapshots = [ordered]@{
    WindowsUpdate = Get-PolicyKeySnapshot -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
    WindowsUpdateAU = Get-PolicyKeySnapshot -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU'
    WindowsStore = Get-PolicyKeySnapshot -Path 'HKLM:\SOFTWARE\Policies\Microsoft\WindowsStore'
    DeliveryOptimization = Get-PolicyKeySnapshot -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization'
}

$codeIntegrityPath = Join-Path $env:SystemRoot 'System32\CodeIntegrity\CiPolicies\Active'
$codeIntegrityPolicies = @()
if (Test-Path -LiteralPath $codeIntegrityPath) {
    $codeIntegrityPolicies = @(Get-ChildItem -LiteralPath $codeIntegrityPath -Filter '*.cip' -File -ErrorAction SilentlyContinue |
        Select-Object FullName, Length, LastWriteTimeUtc)
}

$report = [pscustomobject]@{
    SchemaVersion = 1
    GeneratedUtc = (Get-Date).ToUniversalTime().ToString('o')
    Computer = [pscustomobject]@{
        Name = $env:COMPUTERNAME
        Manufacturer = [string]$computer.Manufacturer
        Model = [string]$computer.Model
        WindowsCaption = [string]$os.Caption
        ProductName = [string]$osVersion.ProductName
        EditionID = [string]$osVersion.EditionID
        DisplayVersion = [string]$osVersion.DisplayVersion
        UpdateBuildRevision = [string]$osVersion.UBR
        WindowsVersion = [string]$os.Version
        BuildNumber = [string]$os.BuildNumber
        Architecture = [string]$os.OSArchitecture
        LastBootUpTime = $os.LastBootUpTime
    }
    Safety = [pscustomobject]@{
        AuditOnly = $true
        ChangesServices = $false
        ChangesRegistry = $false
        ChangesScheduledTasks = $false
        ChangesSystemFiles = $false
        WritesAuditReport = $true
        Notes = @(
            'This report inventories current configuration; it does not disable or block any component.',
            'ServiceDll and executable paths are discovered from the local machine and can vary by Windows build.',
            'App Control and AppLocker policies and Windows servicing can change binary availability after future updates.'
        )
    }
    Services = $serviceSnapshots
    ScheduledTasks = @(Get-UpdateTaskSnapshot)
    RunningProcesses = $processSnapshots
    WindowsUpdateFileCandidates = @(Get-UpdateFileCandidates)
    PolicyRegistry = $policySnapshots
    ActiveCodeIntegrityPolicyFiles = $codeIntegrityPolicies
}

New-Item -ItemType Directory -Path (Split-Path -Parent $OutputPath) -Force | Out-Null
$report | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $OutputPath -Encoding UTF8
Write-Host ''
Write-Host '[SUCCESS] Windows Update component audit completed.'
Write-Host "Report: $OutputPath"
Write-Host 'No services, scheduled tasks, registry values, or system files were modified.'
