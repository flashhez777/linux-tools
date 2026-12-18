#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [ValidateSet('Disable', 'Restore')]
    [string]$Mode = 'Disable',

    [ValidatePattern('^\d{8}_\d{6}_\d{3}$')]
    [string]$BackupId
)

$ErrorActionPreference = 'Stop'
$script:Root = Join-Path $env:ProgramData 'FLASH\WindowsUpdateDisable'
$script:BackupRoot = Join-Path $script:Root 'Backups'
$script:LogFile = Join-Path $script:Root 'WindowsUpdateDisable.log'
$script:TranscriptFile = Join-Path $script:Root 'WindowsUpdateDisable.transcript.log'
$script:RegExe = Join-Path $env:SystemRoot 'System32\reg.exe'
$script:ScExe = Join-Path $env:SystemRoot 'System32\sc.exe'
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $script:RegExe = Join-Path $env:SystemRoot 'Sysnative\reg.exe'
    $script:ScExe = Join-Path $env:SystemRoot 'Sysnative\sc.exe'
}
$script:MicrosoftUpdateServiceId = '7971f918-a847-4430-9279-4a52d1efe18d'
$script:FirewallServices = @('wuauserv', 'UsoSvc', 'WaaSMedicSvc', 'BITS', 'DoSvc', 'uhssvc', 'sedsvc')
$script:UpdateServices = @('wuauserv', 'UsoSvc', 'WaaSMedicSvc', 'BITS', 'DoSvc', 'uhssvc', 'sedsvc')
$script:UpdateTaskRoots = @(
    '\Microsoft\Windows\UpdateOrchestrator\',
    '\Microsoft\Windows\WindowsUpdate\',
    '\Microsoft\Windows\WaaSMedic\',
    '\Microsoft\Windows\UpdateAssistant\'
)
$script:ServiceSnapshot = @()
$script:TaskSnapshot = @()
$script:RestoreWarnings = @()
$script:DisableWarnings = @()
$script:FirewallRulePrefix = 'FLASH-WU-Block-'
$script:FirewallRuleDescription = 'Managed by FLASH Windows Update Disable profile. Removed by the matching restore point.'
$script:PlannedFirewallRules = @()
$script:RegistryKeys = @(
    'HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate',
    'HKLM\SOFTWARE\Policies\Microsoft\WindowsStore',
    'HKLM\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization',
    'HKLM\SOFTWARE\Policies\Microsoft\Windows\Device Metadata',
    'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching'
)

function Write-Log {
    param([Parameter(Mandatory)][string]$Message)

    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff'), $Message
    Write-Host $line
    try {
        New-Item -ItemType Directory -Path $script:Root -Force | Out-Null
        Add-Content -LiteralPath $script:LogFile -Value $line -Encoding UTF8
    }
    catch {
        Write-Warning "Could not append to the log: $($_.Exception.Message)"
    }
}

function Invoke-Reg {
    param(
        [Parameter(Mandatory)][string[]]$Arguments,
        [switch]$AllowFailure
    )

    $output = & $script:RegExe @Arguments 2>&1
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0 -and -not $AllowFailure) {
        throw "reg.exe $($Arguments -join ' ') failed with exit code $exitCode. $($output -join ' ')"
    }
    return $exitCode
}

function Convert-RegistryKeyToProviderPath {
    param([Parameter(Mandatory)][string]$Key)

    if ($Key -notmatch '^HKLM\\') {
        throw "Unsupported registry hive in backup manifest: $Key"
    }
    return ($Key -replace '^HKLM\\', 'HKLM:\')
}

function Get-RegistryValue {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        return $null
    }
    try {
        $item = Get-ItemProperty -LiteralPath $Path -Name $Name -ErrorAction Stop
        return $item.$Name
    }
    catch {
        return $null
    }
}

function Test-ManagedUpdateConfiguration {
    $domainJoined = $false
    try {
        $computer = Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop
        $domainJoined = [bool]$computer.PartOfDomain
    }
    catch {
        Write-Log "Could not determine domain membership: $($_.Exception.Message)"
    }

    $azureAdJoined = $false
    try {
        $dsregPath = Join-Path $env:SystemRoot 'System32\dsregcmd.exe'
        if (Test-Path -LiteralPath $dsregPath) {
            $dsregOutput = & $dsregPath /status 2>$null
            $azureAdJoined = [bool]($dsregOutput | Select-String -Pattern '^\s*AzureAdJoined\s*:\s*YES\s*$')
        }
    }
    catch {
        Write-Log "Could not determine Entra ID join state: $($_.Exception.Message)"
    }

    $wuPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
    $auPath = Join-Path $wuPath 'AU'
    $useWuServer = Get-RegistryValue -Path $auPath -Name 'UseWUServer'
    $wuServer = Get-RegistryValue -Path $wuPath -Name 'WUServer'
    $wuStatusServer = Get-RegistryValue -Path $wuPath -Name 'WUStatusServer'
    $hasWsusConfiguration = ($useWuServer -eq 1) -or
        (-not [string]::IsNullOrWhiteSpace([string]$wuServer)) -or
        (-not [string]::IsNullOrWhiteSpace([string]$wuStatusServer))

    # Never overwrite a domain-, Entra-, or WSUS-managed update configuration.
    $managed = $domainJoined -or $azureAdJoined -or $hasWsusConfiguration

    return [pscustomobject]@{
        Managed = [bool]$managed
        DomainJoined = [bool]$domainJoined
        AzureAdJoined = [bool]$azureAdJoined
        UseWUServer = $useWuServer
        WUServer = [string]$wuServer
        WUStatusServer = [string]$wuStatusServer
        HasWsusConfiguration = [bool]$hasWsusConfiguration
    }
}

function Get-MicrosoftUpdateRegistration {
    try {
        $manager = New-Object -ComObject 'Microsoft.Update.ServiceManager'
        foreach ($service in $manager.Services) {
            if ([string]$service.ServiceID -eq $script:MicrosoftUpdateServiceId) {
                return $true
            }
        }
        return $false
    }
    catch {
        Write-Log "Could not query Microsoft Update service registration: $($_.Exception.Message)"
        return $null
    }
}

function Set-MicrosoftUpdateRegistration {
    param([Parameter(Mandatory)][bool]$Registered)

    try {
        $manager = New-Object -ComObject 'Microsoft.Update.ServiceManager'
        $isRegistered = $false
        foreach ($service in $manager.Services) {
            if ([string]$service.ServiceID -eq $script:MicrosoftUpdateServiceId) {
                $isRegistered = $true
                break
            }
        }

        if ($Registered -and -not $isRegistered) {
            $null = $manager.AddService2($script:MicrosoftUpdateServiceId, 7, '')
            Write-Log 'Restored the Microsoft Update service registration.'
        }
        elseif (-not $Registered -and $isRegistered) {
            $null = $manager.RemoveService($script:MicrosoftUpdateServiceId)
            Write-Log 'Removed the Microsoft Update service registration.'
        }
        else {
            Write-Log ('Microsoft Update service registration already matches requested state: {0}.' -f $Registered)
        }
        return $true
    }
    catch {
        Write-Log "Microsoft Update service registration change failed: $($_.Exception.Message)"
        return $false
    }
}

function Resolve-ServiceExecutablePath {
    param([Parameter(Mandatory)][string]$ImagePath)

    $expanded = [Environment]::ExpandEnvironmentVariables($ImagePath.Trim())
    if ($expanded -match '^"([^"]+)"') {
        return $Matches[1]
    }
    if ($expanded -match '^(.*?\.exe)(?:\s|$)') {
        return $Matches[1].Trim()
    }
    throw "Could not safely parse a service executable path: $ImagePath"
}

function Initialize-WindowsUpdateFirewallRules {
    # Use service-scoped filters with each service's actual executable path.
    # This avoids blocking every application hosted by svchost.exe and does not
    # deny the executable/DLL files themselves.
    Import-Module NetSecurity -ErrorAction Stop
    foreach ($commandName in @('Get-NetFirewallRule', 'Get-NetFirewallServiceFilter', 'Get-NetFirewallApplicationFilter', 'New-NetFirewallRule', 'Set-NetFirewallRule', 'Get-NetFirewallProfile')) {
        if (-not (Get-Command -Name $commandName -ErrorAction SilentlyContinue)) {
            throw "Required Windows Firewall cmdlet is unavailable: $commandName"
        }
    }

    $script:PlannedFirewallRules = @()
    foreach ($serviceName in $script:FirewallServices) {
        $service = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $serviceName) -ErrorAction SilentlyContinue
        if ($null -eq $service) {
            Write-Log "Firewall restriction skipped because service is not installed: $serviceName"
            continue
        }
        try {
            $serviceProgram = Resolve-ServiceExecutablePath -ImagePath ([string]$service.PathName)
            if (-not (Test-Path -LiteralPath $serviceProgram -PathType Leaf)) {
                throw "Service executable does not exist: $serviceProgram"
            }
        }
        catch {
            Write-Log "WARNING: Could not establish the executable path for firewall restriction $serviceName. $($_.Exception.Message)"
            continue
        }

        $ruleName = $script:FirewallRulePrefix + $serviceName + '-Outbound'
        $existing = @(Get-NetFirewallRule -Name $ruleName -PolicyStore PersistentStore -ErrorAction SilentlyContinue)
        $effectiveExisting = @(Get-NetFirewallRule -Name $ruleName -PolicyStore ActiveStore -ErrorAction SilentlyContinue)
        if ($existing.Count -gt 1 -or $effectiveExisting.Count -gt 1) {
            throw "Multiple firewall rules use the reserved name $ruleName."
        }
        if ($existing.Count -eq 0 -and $effectiveExisting.Count -gt 0) {
            throw "An effective firewall policy already uses the reserved name $ruleName; refusing to override it."
        }
        $wasPresent = ($existing.Count -eq 1)
        $wasEnabled = if ($wasPresent) { [bool]$existing[0].Enabled } else { $false }
        if ($existing.Count -eq 1) {
            if ([string]$existing[0].Description -ne $script:FirewallRuleDescription) {
                throw "A firewall rule already uses the reserved name $ruleName; refusing to overwrite it."
            }
            if ([string]$existing[0].Direction -ne 'Outbound' -or [string]$existing[0].Action -ne 'Block') {
                throw "The existing FLASH firewall rule has unexpected action/direction settings: $ruleName."
            }
            $serviceFilter = @(Get-NetFirewallServiceFilter -AssociatedNetFirewallRule $existing[0] -ErrorAction Stop)
            if ($serviceFilter.Count -ne 1 -or [string]$serviceFilter[0].Service -ine $serviceName) {
                throw "The existing FLASH firewall rule has an unexpected service filter: $ruleName."
            }
            $applicationFilter = @(Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $existing[0] -ErrorAction Stop)
            if ($applicationFilter.Count -ne 1 -or [string]$applicationFilter[0].Program -ine $serviceProgram) {
                throw "The existing FLASH firewall rule has an unexpected program filter: $ruleName."
            }
            if ($effectiveExisting.Count -ne 1 -or [string]$effectiveExisting[0].Description -ne $script:FirewallRuleDescription) {
                throw "The existing local FLASH firewall rule is not present in the effective ActiveStore: $ruleName."
            }
        }

        $script:PlannedFirewallRules += [pscustomobject]@{
            Name = $ruleName
            Service = $serviceName
            DisplayName = ('FLASH - Block outbound {0} traffic' -f $serviceName)
            Program = $serviceProgram
            WasPresent = [bool]$wasPresent
            WasEnabled = [bool]$wasEnabled
        }
    }

    if ($script:PlannedFirewallRules.Service -notcontains 'wuauserv') {
        throw 'The Windows Update service (wuauserv) was not found; refusing to apply a partial update lockdown.'
    }

    try {
        $disabledProfiles = @(Get-NetFirewallProfile -ErrorAction Stop | Where-Object { -not [bool]$_.Enabled })
        if ($disabledProfiles.Count -gt 0) {
            $names = ($disabledProfiles | ForEach-Object { [string]$_.Name }) -join ', '
            Write-Log "WARNING: Windows Firewall is disabled for profile(s): $names. Service block rules will not enforce traffic restrictions for those profiles."
        }
    }
    catch {
        Write-Log "Could not inspect Windows Firewall profile state: $($_.Exception.Message)"
    }
}

function Add-WindowsUpdateFirewallRules {
    foreach ($entry in $script:PlannedFirewallRules) {
        $existing = @(Get-NetFirewallRule -Name $entry.Name -PolicyStore PersistentStore -ErrorAction SilentlyContinue)
        if ($existing.Count -eq 0) {
            $null = New-NetFirewallRule -Name $entry.Name -DisplayName $entry.DisplayName -Description $script:FirewallRuleDescription -Program $entry.Program -Service $entry.Service -Direction Outbound -Action Block -Enabled True -Profile Any -Protocol Any -ErrorAction Stop
            Write-Log "Created outbound service-scoped firewall block for $($entry.Service)."
        }
        else {
            Set-NetFirewallRule -Name $entry.Name -PolicyStore PersistentStore -Enabled True -Direction Outbound -Action Block -Profile Any -ErrorAction Stop | Out-Null
            Write-Log "Re-enabled the existing FLASH outbound firewall block for $($entry.Service)."
        }

        $actual = Get-NetFirewallRule -Name $entry.Name -PolicyStore PersistentStore -ErrorAction Stop
        if (-not [bool]$actual.Enabled -or [string]$actual.Direction -ne 'Outbound' -or [string]$actual.Action -ne 'Block') {
            throw "Firewall rule verification failed for service $($entry.Service)."
        }
        $serviceFilter = @(Get-NetFirewallServiceFilter -AssociatedNetFirewallRule $actual -ErrorAction Stop)
        if ($serviceFilter.Count -ne 1 -or [string]$serviceFilter[0].Service -ine [string]$entry.Service) {
            throw "Firewall service-filter verification failed for $($entry.Service)."
        }

        # PersistentStore confirms the local rule was saved; ActiveStore confirms
        # it is visible in the effective merged firewall policy.
        $effective = Get-NetFirewallRule -Name $entry.Name -PolicyStore ActiveStore -ErrorAction SilentlyContinue
        if ($null -eq $effective -or -not [bool]$effective.Enabled -or [string]$effective.Action -ne 'Block' -or [string]$effective.Direction -ne 'Outbound') {
            throw "Firewall rule is not present and enabled in the effective ActiveStore: $($entry.Name). Local firewall-rule merging may be disabled by policy."
        }
        $effectiveServiceFilter = @(Get-NetFirewallServiceFilter -AssociatedNetFirewallRule $effective -ErrorAction Stop)
        if ($effectiveServiceFilter.Count -ne 1 -or [string]$effectiveServiceFilter[0].Service -ine [string]$entry.Service) {
            throw "Effective firewall service-filter verification failed for $($entry.Service)."
        }
        $effectiveApplicationFilter = @(Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $effective -ErrorAction Stop)
        if ($effectiveApplicationFilter.Count -ne 1 -or [string]$effectiveApplicationFilter[0].Program -ine [string]$entry.Program) {
            throw "Effective firewall application-filter verification failed for $($entry.Service)."
        }
    }
    Write-Log 'Outbound Windows Update service firewall rules passed read-back verification.'
}

function Restore-WindowsUpdateFirewallRules {
    param(
        [object[]]$RuleNames,
        [object[]]$RuleStates
    )

    if (($null -eq $RuleNames -or $RuleNames.Count -eq 0) -and
        ($null -eq $RuleStates -or $RuleStates.Count -eq 0)) {
        return
    }

    Import-Module NetSecurity -ErrorAction Stop
    $allowedServices = @($script:FirewallServices)
    $allowedNames = @($script:FirewallServices | ForEach-Object { $script:FirewallRulePrefix + $_ + '-Outbound' })

    if ($null -ne $RuleStates -and $RuleStates.Count -gt 0) {
        foreach ($state in $RuleStates) {
            $name = [string]$state.Name
            $serviceName = [string]$state.Service
            if ($name -notin $allowedNames -or
                $serviceName -notin $allowedServices -or
                $name -ne ($script:FirewallRulePrefix + $serviceName + '-Outbound')) {
                throw "Backup manifest contains an unsupported firewall rule state: $name"
            }

            $existing = @(Get-NetFirewallRule -Name $name -PolicyStore PersistentStore -ErrorAction SilentlyContinue)
            if ([bool]$state.WasPresent) {
                if ($existing.Count -ne 1) {
                    $script:RestoreWarnings += ('Pre-existing firewall rule missing: ' + $name)
                    Write-Log "WARNING: Pre-existing FLASH firewall rule was missing and could not be restored automatically: $name"
                    continue
                }

                $rule = $existing[0]
                if ([string]$rule.Description -ne $script:FirewallRuleDescription) {
                    $script:RestoreWarnings += ('Firewall rule ownership changed: ' + $name)
                    Write-Log "WARNING: Refusing to modify a pre-existing firewall rule whose ownership marker changed: $name"
                    continue
                }

                try {
                    $serviceFilter = @(Get-NetFirewallServiceFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop)
                    $applicationFilter = @(Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop)
                    if ($serviceFilter.Count -ne 1 -or [string]$serviceFilter[0].Service -ine $serviceName -or
                        $applicationFilter.Count -ne 1 -or [string]$applicationFilter[0].Program -ine [string]$state.Program) {
                        throw "The pre-existing rule filters no longer match their saved state."
                    }

                    Set-NetFirewallRule -Name $name -PolicyStore PersistentStore -Enabled ([bool]$state.WasEnabled) -Direction Outbound -Action Block -ErrorAction Stop | Out-Null
                    $verified = Get-NetFirewallRule -Name $name -PolicyStore PersistentStore -ErrorAction Stop
                    if ([bool]$verified.Enabled -ne [bool]$state.WasEnabled -or
                        [string]$verified.Direction -ne 'Outbound' -or [string]$verified.Action -ne 'Block') {
                        throw "Pre-existing firewall rule restore verification failed."
                    }
                    Write-Log "Restored pre-existing FLASH firewall rule state: $name (Enabled=$($state.WasEnabled))."
                }
                catch {
                    $script:RestoreWarnings += ('Pre-existing firewall rule restore failed: ' + $name)
                    Write-Log "WARNING: Could not restore pre-existing firewall rule $name. $($_.Exception.Message)"
                }
                continue
            }

            foreach ($rule in $existing) {
                if ([string]$rule.Description -ne $script:FirewallRuleDescription) {
                    throw "Refusing to remove a firewall rule not owned by this profile: $name"
                }
                $rule | Remove-NetFirewallRule -ErrorAction Stop
            }
            if (@(Get-NetFirewallRule -Name $name -PolicyStore PersistentStore -ErrorAction SilentlyContinue).Count -ne 0) {
                throw "Firewall rollback verification failed; rule remains: $name"
            }
            Write-Log "Removed FLASH outbound firewall restriction created by this run: $name"
        }
        return
    }

    # Legacy manifests store names only; those rules were created by the older
    # profile, so remove only rules carrying this tool's ownership description.
    foreach ($ruleName in $RuleNames) {
        $name = [string]$ruleName
        if ($name -notin $allowedNames) {
            throw "Backup manifest contains an unsupported firewall rule name: $name"
        }
        $existing = @(Get-NetFirewallRule -Name $name -PolicyStore PersistentStore -ErrorAction SilentlyContinue)
        foreach ($rule in $existing) {
            if ([string]$rule.Description -ne $script:FirewallRuleDescription) {
                throw "Refusing to remove a firewall rule not owned by this profile: $name"
            }
            $rule | Remove-NetFirewallRule -ErrorAction Stop
        }
        if (@(Get-NetFirewallRule -Name $name -PolicyStore PersistentStore -ErrorAction SilentlyContinue).Count -ne 0) {
            throw "Firewall rollback verification failed; rule remains: $name"
        }
        Write-Log "Removed FLASH outbound firewall restriction: $name"
    }
}

function Get-UpdateServiceSnapshot {
    $snapshot = @()
    foreach ($serviceName in $script:UpdateServices) {
        $service = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $serviceName) -ErrorAction Stop
        if ($null -eq $service) {
            Write-Log "Update-related service is not installed; skipping: $serviceName"
            continue
        }

        $startMode = [string]$service.StartMode
        if ($startMode -notin @('Auto', 'Manual', 'Disabled')) {
            throw "Unsupported startup mode '$startMode' for update-related service $serviceName; refusing to create an incomplete restore point."
        }
        if ([string]$service.State -notin @('Running', 'Stopped')) {
            throw "Service $serviceName is currently in state '$($service.State)'; refusing to create a restore point that cannot faithfully restore this transitional state."
        }
        if ($startMode -eq 'Disabled' -and [string]$service.State -eq 'Running') {
            throw "Service $serviceName is running while configured Disabled; refusing to create an incomplete restore point."
        }

        $serviceRegistryPath = 'HKLM:\SYSTEM\CurrentControlSet\Services\' + $serviceName
        $delayedAutoStart = Get-RegistryValue -Path $serviceRegistryPath -Name 'DelayedAutoStart'
        $delayedAutoStartValue = if ($null -eq $delayedAutoStart) { $null } else { [int]$delayedAutoStart }
        $snapshot += [pscustomobject]@{
            Name = $serviceName
            StartMode = $startMode
            DelayedAutoStartValue = $delayedAutoStartValue
            WasRunning = ([string]$service.State -eq 'Running')
        }
    }

    return $snapshot
}

function Get-UpdateTaskSnapshot {
    $snapshot = @()
    Import-Module ScheduledTasks -ErrorAction Stop
    $tasks = @(Get-ScheduledTask -ErrorAction Stop)
    foreach ($task in $tasks) {
        $taskPath = [string]$task.TaskPath
        $isUpdateTask = $false
        foreach ($root in $script:UpdateTaskRoots) {
            if ($taskPath.StartsWith([string]$root, [StringComparison]::OrdinalIgnoreCase)) {
                $isUpdateTask = $true
                break
            }
        }
        if (-not $isUpdateTask) {
            continue
        }

        $snapshot += [pscustomobject]@{
            TaskPath = $taskPath
            TaskName = [string]$task.TaskName
            WasEnabled = ([string]$task.State -ne 'Disabled')
        }
    }

    return $snapshot
}

function Set-UpdateServiceStartMode {
    param(
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][ValidateSet('Auto', 'Manual', 'Disabled')][string]$StartMode,
        [int]$DelayedAutoStartValue = 0
    )

    switch ($StartMode) {
        'Auto' {
            $startArgument = if ($DelayedAutoStartValue -eq 1) { 'delayed-auto' } else { 'auto' }
        }
        'Manual' { $startArgument = 'demand' }
        'Disabled' { $startArgument = 'disabled' }
        default { throw "Unsupported service startup mode: $StartMode" }
    }

    $output = & $script:ScExe config $Name start= $startArgument 2>&1
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        throw "sc.exe config failed for $Name ($StartMode), exit code $exitCode. $($output -join ' ')"
    }
}

function Write-ActiveUpdateWorkerStatus {
    $processNames = @('UsoClient', 'usocoreworker', 'MoUsoCoreWorker', 'WaaSMedicAgent', 'wuauclt', 'wuapihost', 'uhssvc', 'sedsvc')
    $active = @()
    foreach ($processName in $processNames) {
        $active += @(Get-Process -Name $processName -ErrorAction SilentlyContinue)
    }
    foreach ($process in $active) {
        $script:DisableWarnings += ('Update worker remains active: ' + [string]$process.ProcessName + ' PID ' + [string]$process.Id)
        Write-Log "WARNING: Update-related worker remains active after service/task shutdown: $($process.ProcessName) (PID=$($process.Id)). It was not forcibly terminated."
    }
    if ($active.Count -gt 0) {
        Write-Log 'An update worker may be completing an operation already in progress. Forcibly terminating servicing workers is intentionally avoided.'
    }
}

function Disable-UpdateServices {
    foreach ($entry in $script:ServiceSnapshot) {
        $serviceName = [string]$entry.Name

        # Treat startup configuration and stopping as separate best-effort
        # operations. A protected startup setting must not prevent a normal
        # stop request from being attempted, and no dependent service is forced
        # down on behalf of this profile.
        try {
            Set-Service -Name $serviceName -StartupType Disabled -ErrorAction Stop
            Write-Log "Set update-related service startup mode to Disabled: $serviceName"
        }
        catch {
            Write-Log "WARNING: Could not disable startup for update-related service $serviceName. It may be protected by Windows or managed by policy. $($_.Exception.Message)"
        }

        try {
            $current = Get-Service -Name $serviceName -ErrorAction Stop
            if ($current.Status -ne 'Stopped') {
                Stop-Service -Name $serviceName -ErrorAction Stop
            }
        }
        catch {
            Write-Log "WARNING: Could not stop update-related service $serviceName without stopping dependent services. $($_.Exception.Message)"
        }

        try {
            $after = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $serviceName) -ErrorAction Stop
            if ([string]$after.StartMode -ne 'Disabled') {
                $script:DisableWarnings += ('Service startup remains enabled: ' + $serviceName)
                Write-Log "WARNING: Service startup mode did not remain Disabled: $serviceName (actual=$($after.StartMode))."
            }
            if ([string]$after.State -ne 'Stopped') {
                $script:DisableWarnings += ('Service remains active: ' + $serviceName)
                Write-Log "WARNING: Service remains $($after.State); a protected-service restriction or active dependency may apply: $serviceName"
            }
            else {
                Write-Log "Disabled and stopped update-related service: $serviceName"
            }
        }
        catch {
            $script:DisableWarnings += ('Service verification failed: ' + $serviceName)
            Write-Log "WARNING: Could not verify update-related service state $serviceName. $($_.Exception.Message)"
        }
    }
}

function Disable-UpdateTasks {
    Import-Module ScheduledTasks -ErrorAction Stop
    foreach ($entry in $script:TaskSnapshot) {
        if (-not [bool]$entry.WasEnabled) {
            continue
        }

        try {
            $task = Get-ScheduledTask -TaskName ([string]$entry.TaskName) -TaskPath ([string]$entry.TaskPath) -ErrorAction Stop
            if ([string]$task.State -eq 'Running') {
                try { Stop-ScheduledTask -InputObject $task -ErrorAction Stop | Out-Null }
                catch {
                    $script:DisableWarnings += ('Task could not be stopped: ' + [string]$entry.TaskPath + [string]$entry.TaskName)
                    Write-Log "WARNING: Could not stop currently running update task $($entry.TaskPath)$($entry.TaskName): $($_.Exception.Message)"
                }
            }

            Disable-ScheduledTask -InputObject $task -ErrorAction Stop | Out-Null
            $after = Get-ScheduledTask -TaskName ([string]$entry.TaskName) -TaskPath ([string]$entry.TaskPath) -ErrorAction Stop
            if ([string]$after.State -eq 'Disabled') {
                Write-Log "Disabled update scheduled task: $($entry.TaskPath)$($entry.TaskName)"
            }
            else {
                $script:DisableWarnings += ('Task remained enabled: ' + [string]$entry.TaskPath + [string]$entry.TaskName)
                Write-Log "WARNING: Update scheduled task did not remain disabled: $($entry.TaskPath)$($entry.TaskName)"
            }
        }
        catch {
            $script:DisableWarnings += ('Task disable failed: ' + [string]$entry.TaskPath + [string]$entry.TaskName)
            Write-Log "WARNING: Could not disable update scheduled task $($entry.TaskPath)$($entry.TaskName). It may be protected by Windows or policy. $($_.Exception.Message)"
        }
    }
}

function Restore-UpdateServices {
    param([object[]]$Entries)

    foreach ($entry in $Entries) {
        $serviceName = [string]$entry.Name
        try {
            $current = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $serviceName) -ErrorAction Stop
            if ($null -eq $current) {
                $script:RestoreWarnings += ('Service missing: ' + $serviceName)
                Write-Log "WARNING: Service is no longer installed; cannot restore its prior state: $serviceName"
                continue
            }

            $targetDelayed = if ($null -eq $entry.DelayedAutoStartValue) { 0 } else { [int]$entry.DelayedAutoStartValue }
            $currentDelayed = Get-RegistryValue -Path ('HKLM:\SYSTEM\CurrentControlSet\Services\' + $serviceName) -Name 'DelayedAutoStart'
            $currentDelayedValue = if ($null -eq $currentDelayed) { 0 } else { [int]$currentDelayed }
            if ([string]$current.StartMode -ne [string]$entry.StartMode -or
                ([string]$entry.StartMode -eq 'Auto' -and $currentDelayedValue -ne $targetDelayed)) {
                Set-UpdateServiceStartMode -Name $serviceName -StartMode ([string]$entry.StartMode) -DelayedAutoStartValue $targetDelayed
            }

            # Restore the separately stored delayed-auto-start flag exactly;
            # sc.exe config controls StartMode but may leave this value behind.
            $serviceRegistryPath = 'HKLM:\SYSTEM\CurrentControlSet\Services\' + $serviceName
            if ($null -eq $entry.DelayedAutoStartValue) {
                if ($null -ne (Get-RegistryValue -Path $serviceRegistryPath -Name 'DelayedAutoStart')) {
                    Remove-ItemProperty -LiteralPath $serviceRegistryPath -Name 'DelayedAutoStart' -ErrorAction Stop
                }
            }
            else {
                New-ItemProperty -LiteralPath $serviceRegistryPath -Name 'DelayedAutoStart' -Value ([int]$entry.DelayedAutoStartValue) -PropertyType DWord -Force -ErrorAction Stop | Out-Null
            }

            $service = Get-Service -Name $serviceName -ErrorAction Stop
            if ([bool]$entry.WasRunning -and $service.Status -ne 'Running') {
                if ([string]$entry.StartMode -ne 'Disabled') {
                    Start-Service -Name $serviceName -ErrorAction Stop
                }
            }
            elseif (-not [bool]$entry.WasRunning -and $service.Status -eq 'Running') {
                Stop-Service -Name $serviceName -ErrorAction Stop
            }

            $verified = Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $serviceName) -ErrorAction Stop
            if ([string]$verified.StartMode -ne [string]$entry.StartMode) {
                throw "Startup-mode restore verification failed for $serviceName (expected=$($entry.StartMode), actual=$($verified.StartMode))."
            }
            if ([bool]$entry.WasRunning -and [string]$verified.State -ne 'Running') {
                throw "Running-state restore verification failed for $serviceName (actual=$($verified.State))."
            }
            if (-not [bool]$entry.WasRunning -and [string]$verified.State -ne 'Stopped') {
                throw "Stopped-state restore verification failed for $serviceName (actual=$($verified.State))."
            }
            if ([string]$entry.StartMode -eq 'Auto') {
                $actualDelayed = Get-RegistryValue -Path ('HKLM:\SYSTEM\CurrentControlSet\Services\' + $serviceName) -Name 'DelayedAutoStart'
                $actualDelayedValue = if ($null -eq $actualDelayed) { 0 } else { [int]$actualDelayed }
                if ($actualDelayedValue -ne $targetDelayed) {
                    throw "Delayed-auto-start restore verification failed for $serviceName (expected=$targetDelayed, actual=$actualDelayedValue)."
                }
            }
            Write-Log "Restored and verified update service configuration: $serviceName (StartMode=$($entry.StartMode), WasRunning=$($entry.WasRunning))."
        }
        catch {
            $script:RestoreWarnings += ('Service restore failed: ' + $serviceName)
            Write-Log "WARNING: Could not fully restore update service $serviceName. $($_.Exception.Message)"
        }
    }
}

function Restore-UpdateTasks {
    param([object[]]$Entries)

    if ($null -eq $Entries -or $Entries.Count -eq 0) {
        return
    }

    Import-Module ScheduledTasks -ErrorAction Stop
    foreach ($entry in $Entries) {
        try {
            $task = Get-ScheduledTask -TaskName ([string]$entry.TaskName) -TaskPath ([string]$entry.TaskPath) -ErrorAction Stop
            $isEnabled = ([string]$task.State -ne 'Disabled')
            if ([bool]$entry.WasEnabled -and -not $isEnabled) {
                Enable-ScheduledTask -InputObject $task -ErrorAction Stop | Out-Null
                Write-Log "Re-enabled update scheduled task: $($entry.TaskPath)$($entry.TaskName)"
            }
            elseif (-not [bool]$entry.WasEnabled -and $isEnabled) {
                Disable-ScheduledTask -InputObject $task -ErrorAction Stop | Out-Null
                Write-Log "Restored originally-disabled update scheduled task: $($entry.TaskPath)$($entry.TaskName)"
            }
            $verified = Get-ScheduledTask -TaskName ([string]$entry.TaskName) -TaskPath ([string]$entry.TaskPath) -ErrorAction Stop
            $verifiedEnabled = ([string]$verified.State -ne 'Disabled')
            if ($verifiedEnabled -ne [bool]$entry.WasEnabled) {
                throw "Scheduled-task restore verification failed for $($entry.TaskPath)$($entry.TaskName)."
            }
        }
        catch {
            $script:RestoreWarnings += ('Task restore failed: ' + [string]$entry.TaskPath + [string]$entry.TaskName)
            Write-Log "WARNING: Could not restore update scheduled task $($entry.TaskPath)$($entry.TaskName). $($_.Exception.Message)"
        }
    }
}

function Save-RegistrySnapshot {
    New-Item -ItemType Directory -Path $script:BackupRoot -Force | Out-Null
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
    $folder = Join-Path $script:BackupRoot $stamp
    New-Item -ItemType Directory -Path $folder -ErrorAction Stop | Out-Null

    try {
        $entries = foreach ($key in $script:RegistryKeys) {
            $providerPath = Convert-RegistryKeyToProviderPath -Key $key
            $exists = Test-Path -LiteralPath $providerPath
            $file = (($key -replace '[:\\]', '_') + '.reg')
            if ($exists) {
                Write-Log "Backing up $key"
                $null = Invoke-Reg -Arguments @('export', $key, (Join-Path $folder $file), '/y')
            }
            [pscustomobject]@{
                Key = $key
                Existed = [bool]$exists
                File = $file
            }
        }

        $manifest = [pscustomobject]@{
            SchemaVersion = 1
            Created = (Get-Date).ToString('o')
            ComputerName = $env:COMPUTERNAME
            Tool = 'FLASH Windows Update Disable Policy Engine'
            MicrosoftUpdateWasRegistered = (Get-MicrosoftUpdateRegistration)
            ManagedFirewallRuleNames = @($script:PlannedFirewallRules | ForEach-Object { [string]$_.Name })
            ManagedFirewallRuleStates = @($script:PlannedFirewallRules | ForEach-Object {
                [pscustomobject]@{
                    Name = [string]$_.Name
                    Service = [string]$_.Service
                    Program = [string]$_.Program
                    WasPresent = [bool]$_.WasPresent
                    WasEnabled = [bool]$_.WasEnabled
                }
            })
            ServiceSnapshot = @($script:ServiceSnapshot)
            TaskSnapshot = @($script:TaskSnapshot)
            Keys = @($entries)
        }
        $manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $folder 'manifest.json') -Encoding UTF8
        Write-Log "Registry snapshot saved to $folder"
        return $folder
    }
    catch {
        Remove-Item -LiteralPath $folder -Recurse -Force -ErrorAction SilentlyContinue
        throw
    }
}

function Set-PolicyDword {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][int]$Value
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        New-Item -Path $Path -Force | Out-Null
    }
    New-ItemProperty -LiteralPath $Path -Name $Name -Value $Value -PropertyType DWord -Force | Out-Null
    Write-Log "Set DWORD $Path\$Name = $Value"
}

function Remove-PolicyValue {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name
    )

    if (Test-Path -LiteralPath $Path) {
        Remove-ItemProperty -LiteralPath $Path -Name $Name -ErrorAction SilentlyContinue
    }
}

function Assert-PolicyDword {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][int]$Expected
    )

    $actual = Get-RegistryValue -Path $Path -Name $Name
    if ($null -eq $actual -or [int]$actual -ne $Expected) {
        throw "Policy verification failed for $Path\$Name. Expected $Expected; found '$actual'."
    }
}

function Apply-DisablePolicies {
    $wuPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
    $auPath = Join-Path $wuPath 'AU'
    $storePath = 'HKLM:\SOFTWARE\Policies\Microsoft\WindowsStore'
    $doPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization'
    $driverPath = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching'
    $metadataPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Device Metadata'

    # Core machine policies: stop automatic updating, public WU endpoint access,
    # and user-initiated scan/download/install UX. These are policy values, not
    # service, ACL, scheduled-task, or Windows Update Medic modifications.
    Set-PolicyDword -Path $auPath -Name 'NoAutoUpdate' -Value 1
    Set-PolicyDword -Path $auPath -Name 'AUOptions' -Value 1
    Set-PolicyDword -Path $auPath -Name 'AllowMUUpdateService' -Value 0

    Set-PolicyDword -Path $wuPath -Name 'DisableWindowsUpdateAccess' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'DoNotConnectToWindowsUpdateInternetLocations' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'SetDisableUXWUAccess' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'SetDisablePauseUXAccess' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'ExcludeWUDriversInQualityUpdate' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'SetAllowOptionalContent' -Value 0
    Set-PolicyDword -Path $wuPath -Name 'ManagePreviewBuildsPolicyValue' -Value 1
    Set-PolicyDword -Path $wuPath -Name 'AllowTemporaryEnterpriseFeatureControl' -Value 0
    Set-PolicyDword -Path $wuPath -Name 'AllowAutoWindowsUpdateDownloadOverMeteredNetwork' -Value 0

    # Remove settings left by the repository's Windows Update enabler. Those
    # select scan sources or preview-channel readiness; they are not disable
    # policies and can conflict with this profile.
    foreach ($name in @(
        'BranchReadinessLevel',
        'AllowOptionalContent',
        'SetPolicyDrivenUpdateSourceForQualityUpdates',
        'SetPolicyDrivenUpdateSourceForFeatureUpdates',
        'SetPolicyDrivenUpdateSourceForDriverUpdates',
        'SetPolicyDrivenUpdateSourceForOtherUpdates'
    )) {
        Remove-PolicyValue -Path $wuPath -Name $name
    }
    Remove-PolicyValue -Path $auPath -Name 'UseUpdateClassPolicySource'
    Write-Log 'Removed stale enablement and update-source selector values.'

    # Store updates are a separate policy surface from Windows Update.
    Set-PolicyDword -Path $storePath -Name 'AutoDownload' -Value 2

    # DownloadMode=0 means HTTP-only/no peer-to-peer. It does NOT turn off
    # Delivery Optimization or prevent downloads from the original source.
    Set-PolicyDword -Path $doPath -Name 'DODownloadMode' -Value 0

    # Additional Windows driver-search preferences; distinct from OS servicing.
    Set-PolicyDword -Path $driverPath -Name 'SearchOrderConfig' -Value 0
    Set-PolicyDword -Path $driverPath -Name 'DontSearchWindowsUpdate' -Value 1
    Set-PolicyDword -Path $metadataPath -Name 'PreventDeviceMetadataFromNetwork' -Value 1

    # The firewall layer is installed after registry policies and verified
    # separately. It blocks network traffic by service identity, not EXE/DLL
    # loading or service startup.
    Add-WindowsUpdateFirewallRules

    # Verify the policy values most critical to this profile before committing state.
    Assert-PolicyDword -Path $auPath -Name 'NoAutoUpdate' -Expected 1
    Assert-PolicyDword -Path $auPath -Name 'AUOptions' -Expected 1
    Assert-PolicyDword -Path $wuPath -Name 'DisableWindowsUpdateAccess' -Expected 1
    Assert-PolicyDword -Path $wuPath -Name 'DoNotConnectToWindowsUpdateInternetLocations' -Expected 1
    Assert-PolicyDword -Path $wuPath -Name 'SetDisableUXWUAccess' -Expected 1
    Assert-PolicyDword -Path $storePath -Name 'AutoDownload' -Expected 2
    Assert-PolicyDword -Path $doPath -Name 'DODownloadMode' -Expected 0
    Assert-PolicyDword -Path $metadataPath -Name 'PreventDeviceMetadataFromNetwork' -Expected 1
    Write-Log 'Policy read-back verification completed successfully.'

    # Microsoft documents that AllowMUUpdateService=0 alone does not remove a
    # previously registered Microsoft Update service. Remove it explicitly;
    # the original registration state is captured in the snapshot for rollback.
    $registrationState = Get-MicrosoftUpdateRegistration
    if ($registrationState -eq $true) {
        if (-not (Set-MicrosoftUpdateRegistration -Registered $false)) {
            throw 'Microsoft Update service registration could not be removed; rolling back the policy profile.'
        }
    }
    elseif ($null -eq $registrationState) {
        Write-Log 'Microsoft Update registration state could not be determined; policy value is still set to not allowed.'
    }
}

function Restore-RegistrySnapshot {
    param([string]$RequestedBackupId)

    $script:RestoreWarnings = @()

    if (-not (Test-Path -LiteralPath $script:BackupRoot)) {
        throw "No backup directory exists: $script:BackupRoot"
    }

    $folders = @(Get-ChildItem -LiteralPath $script:BackupRoot -Directory | Sort-Object Name -Descending)
    if ($folders.Count -eq 0) {
        throw 'No saved registry snapshots were found.'
    }

    if (-not [string]::IsNullOrWhiteSpace($RequestedBackupId)) {
        $folder = $folders | Where-Object { $_.Name -eq $RequestedBackupId } | Select-Object -First 1
        if ($null -eq $folder) {
            throw "Backup '$RequestedBackupId' was not found."
        }
    }
    else {
        $folder = $folders[0]
        if ($folders.Count -gt 1) {
            Write-Host ''
            Write-Host 'Available restore points (newest first):'
            for ($i = 0; $i -lt $folders.Count; $i++) {
                Write-Host ('  {0}. {1}' -f ($i + 1), $folders[$i].Name)
            }
            $selection = Read-Host 'Enter a restore point number, or press ENTER for the newest'
            if (-not [string]::IsNullOrWhiteSpace($selection)) {
                $number = 0
                if (-not [int]::TryParse($selection, [ref]$number) -or $number -lt 1 -or $number -gt $folders.Count) {
                    throw 'Invalid restore point selection.'
                }
                $folder = $folders[$number - 1]
            }
        }
    }

    $manifestPath = Join-Path $folder.FullName 'manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw "Backup manifest is missing: $manifestPath"
    }

    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $entries = @($manifest.Keys)
    if ($manifest.SchemaVersion -ne 1 -or $entries.Count -ne $script:RegistryKeys.Count) {
        throw 'The selected backup manifest has an unsupported schema or incomplete key list.'
    }
    if ([string]$manifest.ComputerName -ne [string]$env:COMPUTERNAME) {
        throw 'The selected registry backup was created on a different computer.'
    }

    $manifestKeys = @($entries | ForEach-Object { [string]$_.Key })
    $uniqueManifestKeys = @($manifestKeys | Sort-Object -Unique)
    if ($uniqueManifestKeys.Count -ne $script:RegistryKeys.Count) {
        throw 'Backup manifest contains duplicate registry key entries.'
    }
    foreach ($expectedKey in $script:RegistryKeys) {
        if ($manifestKeys -notcontains $expectedKey) {
            throw "Backup manifest is missing required registry key: $expectedKey"
        }
    }

    # Validate service/task restore metadata before changing any registry key.
    $manifestServiceSnapshot = @()
    if ($null -ne $manifest.PSObject.Properties['ServiceSnapshot']) {
        $manifestServiceSnapshot = @($manifest.ServiceSnapshot)
        $manifestServiceNames = @($manifestServiceSnapshot | ForEach-Object { [string]$_.Name })
        if (@($manifestServiceNames | Sort-Object -Unique).Count -ne $manifestServiceSnapshot.Count) {
            throw 'Backup manifest contains duplicate update-service snapshot entries.'
        }
        foreach ($entry in $manifestServiceSnapshot) {
            if ([string]$entry.Name -notin $script:UpdateServices -or
                [string]$entry.StartMode -notin @('Auto', 'Manual', 'Disabled') -or
                $entry.WasRunning -isnot [bool]) {
                throw 'Backup manifest contains invalid update-service restore metadata.'
            }
            if ($null -ne $entry.DelayedAutoStartValue -and [int]$entry.DelayedAutoStartValue -notin @(0, 1)) {
                throw 'Backup manifest contains an invalid DelayedAutoStart value.'
            }
        }
    }

    $manifestTaskSnapshot = @()
    if ($null -ne $manifest.PSObject.Properties['TaskSnapshot']) {
        $manifestTaskSnapshot = @($manifest.TaskSnapshot)
        $manifestTaskIds = @($manifestTaskSnapshot | ForEach-Object { ([string]$_.TaskPath) + '|' + ([string]$_.TaskName) })
        if (@($manifestTaskIds | Sort-Object -Unique).Count -ne $manifestTaskSnapshot.Count) {
            throw 'Backup manifest contains duplicate update-task snapshot entries.'
        }
        foreach ($entry in $manifestTaskSnapshot) {
            $taskPath = [string]$entry.TaskPath
            $taskName = [string]$entry.TaskName
            $allowedTaskPath = $false
            foreach ($root in $script:UpdateTaskRoots) {
                if ($taskPath.StartsWith([string]$root, [StringComparison]::OrdinalIgnoreCase)) {
                    $allowedTaskPath = $true
                    break
                }
            }
            if (-not $allowedTaskPath -or
                [string]::IsNullOrWhiteSpace($taskName) -or
                $taskName -match '[\\/:*?"<>|]' -or
                $entry.WasEnabled -isnot [bool]) {
                throw 'Backup manifest contains invalid update-task restore metadata.'
            }
        }
    }

    # Validate optional firewall metadata before changing any registry key.
    $manifestFirewallNames = @()
    if ($null -ne $manifest.PSObject.Properties['ManagedFirewallRuleNames']) {
        $manifestFirewallNames = @($manifest.ManagedFirewallRuleNames)
        if ($manifestFirewallNames.Count -gt 0) {
            $allowedFirewallNames = @($script:FirewallServices | ForEach-Object { $script:FirewallRulePrefix + $_ + '-Outbound' })
            foreach ($name in $manifestFirewallNames) {
                if ([string]$name -notin $allowedFirewallNames) {
                    throw "Backup manifest contains an unsupported firewall rule name: $name"
                }
            }
        }
    }

    $manifestFirewallStates = @()
    if ($null -ne $manifest.PSObject.Properties['ManagedFirewallRuleStates']) {
        $manifestFirewallStates = @($manifest.ManagedFirewallRuleStates)
        if ($manifestFirewallStates.Count -ne $manifestFirewallNames.Count) {
            throw 'Backup manifest has an incomplete Windows Firewall rule-state list.'
        }
        $firewallStateNames = @($manifestFirewallStates | ForEach-Object { [string]$_.Name })
        if (@($firewallStateNames | Sort-Object -Unique).Count -ne $manifestFirewallStates.Count) {
            throw 'Backup manifest contains duplicate Windows Firewall rule-state entries.'
        }
        foreach ($stateName in $firewallStateNames) {
            if ($manifestFirewallNames -notcontains $stateName) {
                throw "Backup manifest firewall rule-state has no matching rule name: $stateName"
            }
        }
        foreach ($state in $manifestFirewallStates) {
            $stateName = [string]$state.Name
            $stateService = [string]$state.Service
            if ($stateName -notin @($script:FirewallServices | ForEach-Object { $script:FirewallRulePrefix + $_ + '-Outbound' }) -or
                $stateService -notin $script:FirewallServices -or
                $stateName -ne ($script:FirewallRulePrefix + $stateService + '-Outbound') -or
                [string]::IsNullOrWhiteSpace([string]$state.Program) -or
                $state.WasPresent -isnot [bool] -or
                $state.WasEnabled -isnot [bool] -or
                (-not [bool]$state.WasPresent -and [bool]$state.WasEnabled)) {
                throw 'Backup manifest contains invalid Windows Firewall rule-state metadata.'
            }
        }
    }

    # Validate every manifest entry and export before changing any registry key.
    foreach ($entry in $entries) {
        $entryKey = [string]$entry.Key
        if ($entryKey -notin $script:RegistryKeys) {
            throw "Backup manifest contains an unexpected registry key: $entryKey"
        }
        $expectedFile = (($entryKey -replace '[:\\]', '_') + '.reg')
        if ([string]$entry.File -ne $expectedFile) {
            throw "Backup manifest contains an invalid export filename for $entryKey."
        }
        if ([bool]$entry.Existed) {
            $backupFile = Join-Path $folder.FullName $expectedFile
            if (-not (Test-Path -LiteralPath $backupFile)) {
                throw "Registry export is missing: $backupFile"
            }
        }
    }

    foreach ($entry in $entries) {
        $providerPath = Convert-RegistryKeyToProviderPath -Key ([string]$entry.Key)
        Write-Log "Restoring $($entry.Key)"
        if (Test-Path -LiteralPath $providerPath) {
            Remove-Item -LiteralPath $providerPath -Recurse -Force
        }
        if ([bool]$entry.Existed) {
            $backupFile = Join-Path $folder.FullName ([string]$entry.File)
            $null = Invoke-Reg -Arguments @('import', $backupFile)
        }
    }

    # Older backups without service/task metadata remain fully compatible.
    try {
        Restore-WindowsUpdateFirewallRules -RuleNames $manifestFirewallNames -RuleStates $manifestFirewallStates
    }
    catch {
        $script:RestoreWarnings += 'Firewall restore failed'
        Write-Log "WARNING: Could not remove all managed Windows Update firewall rules. $($_.Exception.Message)"
    }
    Restore-UpdateServices -Entries $manifestServiceSnapshot
    try {
        Restore-UpdateTasks -Entries $manifestTaskSnapshot
    }
    catch {
        $script:RestoreWarnings += 'Scheduled-task restore operation failed'
        Write-Log "WARNING: Could not restore all Windows Update scheduled tasks. $($_.Exception.Message)"
    }

    if ($manifest.MicrosoftUpdateWasRegistered -is [bool]) {
        if (-not (Set-MicrosoftUpdateRegistration -Registered ([bool]$manifest.MicrosoftUpdateWasRegistered))) {
            throw 'Registry settings were restored, but the prior Microsoft Update registration state could not be restored.'
        }
    }
    else {
        Write-Log 'Microsoft Update registration state was unknown in this backup; leaving it unchanged.'
    }

    Write-Log "Registry state restored from $($folder.FullName)"
    Write-Host ''
    if ($script:RestoreWarnings.Count -gt 0) {
        $warningSummary = ($script:RestoreWarnings | Select-Object -Unique) -join '; '
        Write-Log "WARNING: Restore was partial. $warningSummary"
        Write-Warning 'Policy state was restored, but one or more service/task states could not be fully restored. Review the log and verify protected components manually.'
        Write-Host '[WARNING] Restore was partial; see the log for service/task details.' -ForegroundColor Yellow
        throw 'Restore was partial. Registry/firewall rollback completed, but at least one service or task state could not be fully restored.'
    }
    else {
        Write-Host '[SUCCESS] The saved policy, firewall, service and scheduled-task states were restored.'
    }
    Write-Host 'Open Settings > Windows Update and run Check for updates when you are ready.'
}

$exitCode = 0
New-Item -ItemType Directory -Path $script:Root -Force | Out-Null
try {
    try {
        Start-Transcript -Path $script:TranscriptFile -Append -Force | Out-Null
    }
    catch {
        Write-Warning "Transcript logging could not be started: $($_.Exception.Message)"
    }

    Write-Log "Starting Windows Update policy engine. Mode=$Mode"
    if ($Mode -eq 'Restore') {
        Restore-RegistrySnapshot -RequestedBackupId $BackupId
    }
    else {
        $managed = Test-ManagedUpdateConfiguration
        if ($managed.Managed) {
            $reason = 'DomainJoined={0}; AzureAdJoined={1}; HasWUServerConfiguration={2}; UseWUServer={3}' -f `
                $managed.DomainJoined, $managed.AzureAdJoined, $managed.HasWsusConfiguration, $managed.UseWUServer
            Write-Log "Managed update configuration detected: $reason"
            Write-Warning 'No registry changes were made. Use the organization''s Group Policy, Intune, or WSUS administration channel.'
            $exitCode = 3
        }
        else {
            Initialize-WindowsUpdateFirewallRules
            $script:ServiceSnapshot = @(Get-UpdateServiceSnapshot)
            $script:TaskSnapshot = @(Get-UpdateTaskSnapshot)
            $backupFolder = Save-RegistrySnapshot
            try {
                $script:DisableWarnings = @()
                Apply-DisablePolicies
                Disable-UpdateTasks
                Disable-UpdateServices
                Write-ActiveUpdateWorkerStatus
                Write-Log "Disable profile applied. Pre-change backup: $backupFolder"
                Write-Host ''
                if ($script:DisableWarnings.Count -gt 0) {
                    $disableSummary = ($script:DisableWarnings | Select-Object -Unique) -join '; '
                    Write-Log "WARNING: Enforcement is partial. $disableSummary"
                    Write-Warning 'Windows Update policies/firewall restrictions were applied, but one or more services, tasks, or update workers remain active. Review the log and backup before deciding how to proceed.'
                    Write-Host '[WARNING] Partial enforcement; use the backup to restore and review the log.' -ForegroundColor Yellow
                    $exitCode = 4
                }
                else {
                    Write-Host '[SUCCESS] Windows Update policies, firewall restrictions, services and scheduled tasks were applied and verified.'
                }
                Write-Host "Backup: $backupFolder"
                Write-Host "Log: $script:LogFile"
                Write-Host 'Outbound network traffic is blocked for Windows Update, Update Orchestrator, Medic, BITS, and Delivery Optimization services where present.'
                Write-Host 'The engine also attempted to disable update services and Update/Orchestrator/Medic/Assistant scheduled tasks. Protected components may reject the change; check the log.'
                Write-Host 'DLL/EXE files remain intact. Restore re-applies saved service/task states and removes managed firewall rules.'
                Write-Host 'A restart may be needed before every Settings UI change is reflected.'
            }
            catch {
                Write-Log "Apply failed; restoring the pre-change snapshot: $($_.Exception.Message)"
                try {
                    Restore-RegistrySnapshot -RequestedBackupId (Split-Path -Leaf $backupFolder)
                }
                catch {
                    Write-Log "CRITICAL: automatic rollback also failed: $($_.Exception.Message)"
                }
                throw
            }
        }
    }
}
catch {
    $exitCode = 1
    Write-Log "ERROR: $($_.Exception.Message)"
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
}
finally {
    try { Stop-Transcript | Out-Null } catch {}
}

exit $exitCode
