# FLASH Windows Tools

Windows configuration utilities, update-management profiles, installers and recovery helpers.

This README is the repository's **single documentation hub**. The former standalone Markdown guides and the VAIN OEM note have been consolidated below so that setup instructions, limitations, Microsoft references and credits stay together.

## Contents

- [Windows Update and Insider Experimental enabler](#windows-update-and-insider-experimental-enabler)
- [Windows Update shutdown and restore profile](#windows-update-shutdown-and-restore-profile)
- [VAIN OEM apply/revert and credits](#vain-oem-applyrevert-and-credits)
- [FLASH Noir Windows shell preset](#flash-noir-windows-shell-preset)
- [Documentation maintenance](#documentation-maintenance)
- [Repository files](#repository-files)

> **Profile warning:** The Windows Update enabler and shutdown profile are mutually exclusive configurations. Restore the currently active profile before applying the other. The shutdown profile intentionally suspends normal automatic security-update delivery while active; read its limitations and rollback instructions before using it.


## Documentation Maintenance

**Keep this README synchronized with every meaningful repository change.** Whenever a feature, fix, behavior change, compatibility adjustment, installer/build change, safety or rollback behavior, dependency, or supported-platform change is introduced, update the relevant README sections as part of the same change set (preferably the same pull request and commit).

For each change, document the user-visible behavior and scope, affected files or components, prerequisites and supported Windows versions, important side effects or security implications, failure handling and rollback where relevant, and the correct usage or validation steps. Update the contents list when adding a new top-level section. Remove or correct obsolete instructions instead of allowing stale guidance to accumulate.

Documentation must describe the implementation that actually exists. Distinguish tested behavior from static inspection or assumptions; never claim a Windows build, installation, runtime test, or hardware validation succeeded unless it was actually executed and verified. Keep external references current when they are material to the documented behavior.

Before finishing a repository change, review `README.md` against the changed source, tests, scripts, installers, and release assets. A change is not documentation-complete until the README has been updated where needed and its accuracy has been checked.

## Windows Update and Insider Experimental Enabler

The enablement profile configures Windows Update on a personally managed Windows 11 PC. It does not enroll a Microsoft account into Windows Insider or replace account eligibility and program terms.

This package configures Windows Update on a personally managed Windows 11 PC and requests the earliest Windows Insider preview track descended from Canary. It is not intended for domain-, Entra-, WSUS-, Intune-, or other organization-managed PCs.

### What it configures

- Automatic Windows Update downloads and scheduled installation (daily at 03:00).
- Microsoft's update service for supported Microsoft products, including eligible Office products.
- Public Windows Update as the scan source for all four update classes: Quality, Feature, Driver, and Other.
- Driver updates offered by Windows Update, including OEM drivers/firmware only when the hardware maker publishes them to Microsoft's catalog for that device.
- Microsoft Store application auto-updates.
- Optional updates and monthly servicing feature enablement.
- Windows Insider preview policy: `ManagePreviewBuildsPolicyValue=2` and `BranchReadinessLevel=128` (the legacy Canary selector).
- Optional diagnostic data (`AllowTelemetry=3`), which is required for Insider Preview eligibility.
- "Get the latest updates as soon as they're available" preference where supported.

### Important: Canary is now Experimental

Microsoft transitioned the former Canary channel into the **Experimental** channel in April 2026. Former Canary 29500-series devices moved to **Experimental (Future Platforms)**; former Canary 28000-series devices moved to Experimental (26H1). The package writes the documented legacy Canary CSP value `128` as the preview-channel policy selector. Current Windows Insider naming and enrollment are managed in Settings, so the registry value alone does not enroll the Microsoft account or guarantee that the current Insider UI will offer the desired Future Platforms option.

After running the BAT launcher:

1. Open Settings > Windows Update > Windows Insider Program.
2. Select **Get started**, sign in with the Microsoft account enrolled in the Windows Insider Program, and accept the program terms.
3. Choose **Experimental** and, where offered, select **Future Platforms** under the advanced/version choices to follow the earliest platform builds.
4. Return to Settings > Windows Update and select **Check for updates**.

Keep feature-update deferral at zero. The package removes local deferrals, pause markers, and target-release pins.

### Risks and limitations

- Experimental / Future Platforms builds are pre-release software, can be unstable, and may contain bugs, breaking changes, unfinished features, or features that never ship.
- Microsoft documents that leaving Experimental (Future Platforms) for a different Windows core version can require a clean Windows 11 installation. Back up files and recovery keys before enrolling.
- Optional diagnostic data is enabled to meet Insider Preview requirements. This sends additional device diagnostic information to Microsoft; review Windows diagnostic-data privacy controls before proceeding.
- Windows Insider enrollment also requires a supported, activated Windows edition, a linked and eligible Microsoft account, and acceptance of the Insider Program terms. Some enterprise Insider scenarios have separate Entra/Intune requirements.
- The tool does not disable Microsoft's compatibility safeguard holds.
- It does not enroll Windows Insider by itself, create an account, accept terms, or force the selected track through a Microsoft account.
- If domain join, Entra ID join, or WSUS configuration is detected, the launcher exits without modifying the device. Managed PCs must be configured by their administrator.
- It does not set fixed update server URLs. Microsoft chooses the appropriate Windows Update endpoints and CDN servers dynamically. The tool selects the public Windows Update service for all four update classes; it cannot force Windows to contact every server on the Internet.
- Microsoft Update and Microsoft Store are separate update services. Traditional desktop OEM utilities and OEM firmware tools still need their vendor updater unless the OEM publishes the relevant payload to Microsoft Update/Store.
- The tool does not force downloads on metered networks, disable services, or configure deadline-based forced restarts.

### Backups and rollback

Before applying changes, the PowerShell engine exports the affected registry trees to:

`%ProgramData%\FLASH\WindowsUpdatePolicy\Backups`

Run **Restore-Windows-Update-Policies.bat** as administrator to select and restore a saved snapshot. This restores registry state and, where appropriate, reverses Microsoft Update registration. It does not uninstall an Insider build or return the OS to a previous channel/build.

### Files

- `Enable-Windows-Update-Policies.bat` — administrator launcher.
- `Enable-Windows-Update-Policies.reg` — direct policy import; unlike the BAT, this bypasses managed-device detection and backup.
- `WindowsUpdatePolicyEngine.ps1` — configuration, source selection, logging, backup and scan engine.
- `Restore-Windows-Update-Policies.bat` — registry rollback launcher.

### Microsoft references

- [Manage Insider Preview builds for your organization](https://learn.microsoft.com/en-us/windows-insider/business/manage-builds)
- [Windows Insider Flight Hub](https://learn.microsoft.com/en-us/windows-insider/flight-hub/)
- [Update Policy CSP - BranchReadinessLevel and Canary value 128](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-Update)
- [Get started with the Windows Insider Program](https://learn.microsoft.com/en-us/windows-insider/get-started)
- [Configure Windows Update client policies](https://learn.microsoft.com/en-us/windows/deployment/update/waas-configure-wufb)
- [Windows Update scan-source policy details](https://learn.microsoft.com/en-us/intune/configmgr/sum/deploy-use/integrate-windows-update-client-policies)
- [Windows 10 end of support](https://support.microsoft.com/windows/windows-10-support-has-ended-on-october-14-2025)

## Windows Update Shutdown and Restore Profile

The shutdown profile is a separate, reversible, best-effort restriction profile for personally managed Windows 10/11 devices. It combines Windows policy, service-scoped firewall rules, service startup/stop attempts and scheduled-task restrictions. Protected Windows components may reject or reverse some changes; the tool reports partial enforcement rather than claiming success.

This package applies a reversible, machine-wide Windows Update restriction profile for a personally managed Windows 10/11 PC. It is intentionally separate from the repository's Windows Update enablement tools.

> **Security warning:** This is an aggressive, reversible Windows Update shutdown profile. It disables Automatic Updates, adds service-scoped firewall blocks, and best-effort stops/disables update-related services and scheduled tasks. Windows may protect or restore some components, especially Update Orchestrator and Windows Update Medic; the tool logs any operation it cannot complete. While active, normal security-update delivery is suspended. BITS and Delivery Optimization are shared services, so disabling them can disrupt unrelated downloads. Leaving Windows unpatched increases exposure to vulnerabilities. Restore the saved state before installing updates. This is not a supported way to remove Windows servicing from the operating system.

### What the profile changes

The engine applies three enforcement layers:

1. Windows policy values disable Automatic Updates and restrict Windows Update UX and update-source selection.
2. Windows Defender Firewall outbound block rules restrict network access for the principal update-related service identities.
3. Service Control Manager settings are changed to Disabled for update-related services where permitted, and dedicated Windows Update/Orchestrator/Medic/Assistant scheduled tasks are disabled where permitted. Original states are saved for rollback.


| Area | Policy / setting | Result |
|---|---|---|
| Automatic Updates | `NoAutoUpdate=1`, `AUOptions=1` under `WindowsUpdate\AU` | Disables Automatic Updates. This is the primary automatic-servicing control in this profile. |
| Windows Update UI | `SetDisableUXWUAccess=1` | Removes the user-facing **Check for updates** option. Microsoft explicitly notes that background scans, downloads, and installations continue as otherwise configured; this value is not the automatic-update shutdown control. |
| Windows Update internet | `DoNotConnectToWindowsUpdateInternetLocations=1` | Restricts public Windows Update Internet locations only when the device is configured to use an intranet update service. This profile does not configure a fake WSUS server, and the launcher skips existing WSUS-managed devices. |
| Legacy Windows Update access | `DisableWindowsUpdateAccess=1` | Adds the legacy access restriction value. Its enforcement depends on the applicable Windows policy path and edition; it is not treated as a stand-alone guarantee that every servicing path is blocked. |
| Pause controls | `SetDisablePauseUXAccess=1` | Removes the Pause updates control. |
| Update classes | `ExcludeWUDriversInQualityUpdate=1` | Excludes driver-classified updates from Windows quality updates. |
| Optional content | `SetAllowOptionalContent=0` | Does not receive optional Windows Update content. |
| Insider previews | `ManagePreviewBuildsPolicyValue=1` | Stops preview flights once the next public release is available (the documented least-disruptive exit path). |
| Other Microsoft products | `AllowMUUpdateService=0` | Does not opt the Windows Update client into Microsoft Update for other Microsoft products. |
| Metered connections | `AllowAutoWindowsUpdateDownloadOverMeteredNetwork=0` | Does not allow automatic Windows Update downloads over metered connections. |
| Microsoft Store | `WindowsStore\AutoDownload=2` | Turns off automatic download and installation of Store app updates. Store is a separate update surface. |
| Delivery Optimization | `DODownloadMode=0` | Disables peer-to-peer caching; it does **not** disable downloads from the original HTTP source. |
| Driver search | `SearchOrderConfig=0`, `DontSearchWindowsUpdate=1` | Disables the Windows Update driver-search preference for device driver discovery. |
| Device metadata | `Device Metadata\PreventDeviceMetadataFromNetwork=1` | Prevents Windows from downloading applications associated with device metadata. |

#### Service-scoped outbound network restrictions

For each service present on the PC, the engine creates a local Windows Firewall outbound block rule:

| Service | Purpose of restriction | Important scope |
|---|---|---|
| `wuauserv` | Blocks outbound traffic from Windows Update service identity. | Core Windows Update network path. |
| `UsoSvc` | Blocks outbound traffic from Update Orchestrator. | Service startup and UpdateOrchestrator tasks are also disabled on a best-effort basis below. |
| `WaaSMedicSvc` | Blocks outbound traffic from Windows Update Medic. | Service startup and WaaSMedic tasks are also disabled on a best-effort basis below. |
| `BITS` | Blocks outbound traffic from Background Intelligent Transfer Service. | **Affects every application using BITS**, not only Windows Update. |
| `DoSvc` | Blocks outbound traffic from Delivery Optimization. | Can affect other Microsoft content transfers that use Delivery Optimization. |
| `uhssvc` | Blocks outbound traffic from Microsoft Update Health Service. | Optional service; only added when installed and its executable path can be resolved. |
| `sedsvc` | Blocks outbound traffic from Windows Remediation Service. | Optional service; only added when installed and its executable path can be resolved. |

The rules are named `FLASH-WU-Block-<service>-Outbound`, verified after creation, and listed in the backup manifest with whether each rule already existed and whether it was enabled. Restore removes only rules created by the current run, preserves the original enabled state of pre-existing FLASH rules (including rules from the earlier firewall-only profile), and refuses to modify rules whose ownership description or filters changed. Existing rules with a reserved name but a different description are never overwritten. Services that are not installed are skipped; the core `wuauserv` service must exist or the operation aborts before changing registry policy.

These rules block outbound traffic generated by those service identities; they do **not** prevent the services from starting or stop a DLL from being loaded. Windows Firewall must be enabled for the relevant network profile, and Group Policy or another firewall product can override local rules. The engine reports disabled firewall profiles but does not enable the firewall or change global firewall configuration.

**Collateral impact:** BITS and Delivery Optimization are shared Windows services. Disabling them can break downloads performed by unrelated software using those services. This profile does not disable Cryptographic Services (`CryptSvc`), Windows Modules Installer (`TrustedInstaller`), the servicing stack, or component-based servicing; those support certificate validation, program installation, DISM, SFC, Windows features and repair.

#### Service and scheduled-task hard stop

The engine attempts to set the following installed services to **Disabled** and stop them:

| Service | Component | Scope / caveat |
|---|---|---|
| `wuauserv` | Windows Update | The core Windows Update Agent service. |
| `UsoSvc` | Update Orchestrator | Windows may protect or restore its configuration. |
| `WaaSMedicSvc` | Windows Update Medic | Protected remediation service; Windows may reject the change or restore it. |
| `BITS` | Background Intelligent Transfer Service | Shared download service; non-update applications using BITS are affected. |
| `DoSvc` | Delivery Optimization | Shared content-delivery service; other Microsoft downloads can be affected. |
| `uhssvc` | Microsoft Update Health Service | Optional; processed only when installed. |
| `sedsvc` | Windows Remediation Service | Optional; processed only when installed. |

It also disables enabled tasks in these dedicated folders when present: `\Microsoft\Windows\UpdateOrchestrator\`, `\Microsoft\Windows\WindowsUpdate\`, `\Microsoft\Windows\WaaSMedic\`, and `\Microsoft\Windows\UpdateAssistant\`. Running matching tasks are asked to stop before disablement. Tasks and service registrations are **not deleted**.

Each backup stores service startup mode, delayed-auto-start state and whether each service was running, plus the prior enabled/disabled state of each matching task. Restore re-applies those original states. Older backups without service/task metadata remain supported. If Windows denies a protected service or task change, the operation continues where possible and records a warning in `%ProgramData%\FLASH\WindowsUpdateDisable\WindowsUpdateDisable.log`.

The engine also removes stale update-source and preview-channel values written by this repository's enablement package, including the four `SetPolicyDrivenUpdateSourceFor*` selectors and `BranchReadinessLevel`. It also removes a previously registered Microsoft Update service when present; its original registration state is saved in the manifest and restored during rollback. The `AllowMUUpdateService=0` policy alone does not remove a service that was already registered. These enablement values do not disable updates themselves and could conflict with this profile. The `DoNotConnectToWindowsUpdateInternetLocations` policy is retained for compatibility with the documented intranet-update scenario, but it does not independently block public Windows Update traffic on an ordinary unmanaged PC with no intranet update service configured.

### Apply

Run `Disable-Windows-Update-Policies.bat` as Administrator. The launcher calls `WindowsUpdateDisablePolicyEngine.ps1`, which:

1. Checks for domain join, Entra ID join, and existing WSUS configuration. If detected, it exits with code `3` without changing the registry.
2. Exports the affected registry trees before writing anything.
3. Applies the policies and verifies critical values by reading them back.
4. Automatically attempts to restore the saved snapshot if application or verification fails.
5. Best-effort stops/disables update-related services and disables matching Update/Orchestrator/Medic/Assistant scheduled tasks after saving their original states.
6. Writes a log and a PowerShell transcript under `%ProgramData%\FLASH\WindowsUpdateDisable`.

The tool can be run again after its own successful application, but each run creates a new timestamped snapshot. It does not create startup tasks, scheduled re-apply tasks, new services, service triggers, or background persistence. Each snapshot records original registry, firewall, service and scheduled-task states.

### Restore

Run `Restore-Windows-Update-Disable-Policies.bat` as Administrator. It restores the newest snapshot by default; when multiple snapshots are available, choose one from the displayed list. It restores the original registry trees and Microsoft Update registration state, removes only the firewall rules owned by this profile, restores each saved service startup/running state, and re-enables or re-disables the scheduled tasks to match their prior state. Older snapshots without firewall or service/task metadata remain supported. If Windows protects a service or task from restoration, review the log.

Backups are kept under:

`%ProgramData%\FLASH\WindowsUpdateDisable\Backups`

To restore a specific backup from an elevated PowerShell prompt:

```powershell
.\WindowsUpdateDisablePolicyEngine.ps1 -Mode Restore -BackupId 20261218_010203_456
```

Use the actual directory name under `Backups` in place of the example identifier.

### Direct registry import

`Disable.Automatic.Updates.reg` contains the same principal policy values for manual import. Directly importing it bypasses the engine's managed-device check, backups, firewall enforcement, service/task shutdown, read-back verification, automatic rollback, and Microsoft Update COM-service unregister/restore handling. The REG file is policy-only. Use the BAT launcher for the full profile.

### Deliberate non-actions and limitations

- The tool attempts to disable startup and stop `wuauserv`, `UsoSvc`, `WaaSMedicSvc`, `BITS`, `DoSvc`, and optional update-health/remediation services where installed. It also disables matching Windows Update scheduled tasks. Protected components can deny or later reverse these changes; the tool reports this rather than bypassing Windows service security. Services are stopped without forcing dependent services to stop, to avoid cascading shutdowns into unrelated applications.
- It does **not** delete service registrations, unregister protected tasks, remove/rename `.exe` or `.dll` files, modify service security descriptors, take ownership of protected files, or change ACLs. There is no supported safe way to strip Windows Update binaries from the component store while retaining a healthy Windows installation.
- It does **not** disable Cryptographic Services, TrustedInstaller, the servicing stack, CBS, DISM or SFC. Those components are used by application installation, Windows feature servicing, integrity checks and repair. Microsoft's servicing-stack documentation describes these dependencies. Deleting update executables, DLLs, service registry trees or component-store manifests can leave servicing, SFC/DISM and future repair operations broken, and Windows servicing may recreate files anyway.
- It does not block DLL loading or executable launch. It does **not** deny execution of `.exe` files or loading of `.dll` files. There is no safe universal deny list for Windows Update binaries: Windows components share system hosts and libraries. Microsoft AppLocker DLL enforcement requires allow rules for every DLL used by every allowed application, including Windows system files, and checks each DLL load. A deny policy for guessed update DLLs can break unrelated Windows components and recovery.
- This profile cannot guarantee that every local update API, offline package install, repair operation, component-specific update or third-party updater is disabled. Windows can recreate/repair protected services or tasks, and Group Policy/MDM can reapply configuration. Service/task results must be checked in the log and validated on the target Windows build.
- BITS and Delivery Optimization are shared services. Blocking their outbound traffic and disabling them can disrupt non-update applications that depend on them.
- Active update-worker processes and an installation already in progress are not forcibly terminated. The engine does not kill arbitrary `MoUsoCoreWorker`, `TiWorker`, `TrustedInstaller`, or servicing processes because terminating an in-flight component transaction can damage servicing state. The audit tool can show remaining processes.


- Group Policy, Intune/MDM, domain policy, Windows edition, and later feature upgrades can override or ignore local policy-backed registry values. A managed device must be changed through its management authority.
- Microsoft documents that `SetDisableUXWUAccess` only removes the user-facing Check for updates option; background scans, downloads, and installations continue as otherwise configured. `NoAutoUpdate=1` disables Automatic Updates, but this package does not claim to block every servicing API or component-specific update path.
- Microsoft documents that `DoNotConnectToWindowsUpdateInternetLocations` applies only when the device is configured to use an intranet update service. This launcher skips devices with an existing WSUS configuration and does not create placeholder WSUS server values.
- The full set of policy values is not guaranteed to be enforced identically on every Windows edition/build. Microsoft documents some connectivity restrictions specifically for Enterprise and Server editions; Home editions may not honor every administrative-template policy.
- Disabling Windows Update can also prevent security servicing and can affect update experiences for components that share Windows Update infrastructure. Do not assume Microsoft Defender platform or intelligence updates will remain current; verify those update paths separately.
- Delivery Optimization `DownloadMode=0` only disables peer-to-peer transfer. It is not a Windows Update kill switch.
- Store auto-update policy is separate and may be ignored on some Store or Windows editions.

### Microsoft documentation

- [Manage additional Windows Update settings](https://learn.microsoft.com/en-us/windows/deployment/update/waas-wu-settings) — `NoAutoUpdate`, `AUOptions`, Configure Automatic Updates, and the Windows Update UX policies.
- [Update Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-update) — `AllowAutoUpdate`, `SetDisableUXWUAccess`, `SetDisablePauseUXAccess`, optional content, preview builds, and driver policy mappings.
- [Manage connections from Windows operating system components to Microsoft services](https://learn.microsoft.com/en-us/windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services) — Windows Update endpoint restriction guidance and security caveats.
- [ApplicationManagement Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-applicationmanagement) — Microsoft Store automatic app-update policy.
- [DeviceInstallation Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-deviceinstallation) — device metadata retrieval policy.
- [Delivery Optimization FAQ](https://learn.microsoft.com/en-us/windows/deployment/do/waas-delivery-optimization-faq) — download mode `0` disables peer-to-peer; it does not stop HTTP downloads.
- [New-NetFirewallRule](https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallrule) — service-specific firewall rule filter support.
- [Disable-ScheduledTask](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/disable-scheduledtask) and [Enable-ScheduledTask](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/enable-scheduledtask) — reversible scheduled-task control.
- [How Windows Update works](https://learn.microsoft.com/en-us/windows/deployment/update/how-windows-update-works) — scan/download/install/commit workflow coordinated by Update Orchestrator.
- [Servicing stack updates](https://learn.microsoft.com/en-us/windows/deployment/update/servicing-stack-updates) — the servicing stack underpins CBS, DISM, SFC, Windows features and component repair.

### Files

- `Disable-Windows-Update-Policies.bat` — elevated launcher.
- `WindowsUpdateDisablePolicyEngine.ps1` — managed-device guard, snapshot, apply, verification, logging, and restore engine.
- `Disable.Automatic.Updates.reg` — direct-import alternative; no backup or guard.
- `Restore-Windows-Update-Disable-Policies.bat` — rollback launcher.
- `tests/test_windows_update_disable.py` — static policy-contract tests; run with `python -m unittest discover -s tests -v`.


#### Missing-helper recovery

The disable and restore BAT launchers first look for `WindowsUpdateDisablePolicyEngine.ps1` beside the BAT. They verify the file against the SHA-256 digest pinned to the merged release. If it is absent or modified, they download the exact helper from the immutable Git commit over HTTPS with TLS 1.2, verify the SHA-256 digest before use, and cache it at `%ProgramData%\FLASH\Tools\WindowsUpdateDisablePolicyEngine.ps1`. A mismatched download is rejected. This also supports users who downloaded only a BAT file from GitHub instead of the full repository ZIP. The recovery path requires access to `raw.githubusercontent.com`; the full repository ZIP includes the helper and works without that download step.

### Deep component boundary and audit

The disable profile combines policy restrictions, service-scoped outbound firewall blocks, best-effort service shutdown, and best-effort scheduled-task disablement. It does not delete protected Windows binaries, service registrations or component-store payloads. There is no Microsoft-supported procedure to remove all Windows Update internals while keeping standard Windows servicing and recovery intact.

Microsoft's service guidance for Windows IoT Enterprise classifies:
- wuauserv (Windows Update): OK to disable for the specialized IoT fixed-function service-optimization scenario.
- UsoSvc (Update Orchestrator): **Don't disable**; Windows Update and WSUS depend on it.
- WaaSMedicSvc (Windows Update Medic): **Don't disable**.
- BITS: disabling prevents dependent applications, including Windows Update, from automatically downloading data.
- CryptSvc: **Don't disable**; it supports signature verification, trusted root certificates and program installation.

These service recommendations are scoped to Windows IoT Enterprise and are not an automatic instruction to change services on Windows 11 Pro/Home. Microsoft's general Windows Update guidance recommends the Configure Automatic Updates policy instead of disabling the Windows Update service as the method for turning off automatic updates. The service/task hard-stop in this package is an explicit best-effort, unsupported desktop override: it tries to disable even the services Microsoft labels **Don't disable**, but records access-denied or self-repair behavior and does not attempt to defeat protected-service security.

AppLocker DLL rules are not a safe substitute for service policy. Microsoft requires DLL allow rules for every DLL used by every allowed application, including Windows system files, and warns that the DLL collection can reduce performance. Denying service-hosted update DLLs can prevent svchost.exe service groups or other components from loading and can break repair/servicing. WDAC/App Control is a system-wide application-control platform, not a supported Windows Update kill switch.

#### Read-only component inventory

Run from an elevated PowerShell prompt:

```powershell
.\Audit-Windows-Update-Components.ps1
```

The report is saved under %ProgramData%\FLASH\WindowsUpdateDisable\Audits. It captures:
- Windows edition/build and computer model.
- Installed state, start mode, process ID, account, registry start value and executable path for wuauserv, UsoSvc, WaaSMedicSvc, BITS, CryptSvc, DoSvc, and TrustedInstaller.
- Service-hosted ServiceDll registry values, svchost group, service dependencies and sc.exe trigger information.
- Scheduled tasks under Windows Update, Update Orchestrator and WaaSMedic task folders, including actions and last/next run times.
- Running update-related processes and executable paths.
- Candidate update executables/DLLs present on that specific Windows build, file versions and Authenticode signature state.
- Local Windows Update, Store and Delivery Optimization policy values and active Code Integrity policy files.

The audit is **read-only with respect to Windows configuration**: it does not change policy, services, tasks, ACLs, binaries or DLL files. It writes one JSON report. The file candidate list is intentionally version-tolerant, not a claim that it enumerates every private Windows implementation detail. Use the actual service DLLs and task actions on the machine before designing additional application-control policy.

#### Microsoft references

- [Windows IoT Enterprise — OS updates](https://learn.microsoft.com/en-us/windows/iot/iot-enterprise/os-features/updates) — use Configure Automatic Updates policy to turn off automatic updates; disabling the service is no longer the general supported method.
- [Windows IoT Enterprise — system service guidance](https://learn.microsoft.com/en-us/windows/iot/iot-enterprise/optimize/services) — service-specific disable classifications for wuauserv, UsoSvc, WaaSMedicSvc, BITS and CryptSvc.
- [Update Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-Update) — AllowAutoUpdate=5 means turn off automatic updates; SetDisableUXWUAccess removes the Windows Update scan UX.
- [AppLocker DLL rules](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/applocker/dll-rules-in-applocker) — DLL allow-rule requirements and performance warning.
- [AppLocker rule collections](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/windows-defender-application-control/applocker/understanding-applocker-rule-collections) — compatibility implications of DLL blocking.

## VAIN OEM apply/revert and credits

The repository includes two VAIN OEM registry helpers:

- `VAIN_OEM_Apply.reg`
- `VAIN_OEM_Revert.reg`

The original VAIN OEM note describes these as registry apply/revert helpers for using VAIN tools without applying the complete VAIN Playbook. They are not a replacement for the full playbook. For the broader Windows configuration approach, the original note recommends the VAIN Playbook, which covers areas such as telemetry configuration, scheduling and power policy.

**Credit / acknowledgement:** VAIN_OEM — **Piotrek** and **Flash (flashhez)**.

Related projects and profiles:

- [VAIN Playbook](https://github.com/flashhez/VAIN-Playbook)
- [VainTools](https://github.com/flashhez/VainTools/tree/main)
- [Flash / flashhez](https://github.com/flashhez)
- [Piotrek](https://github.com/P467121)

The VAIN OEM apply/revert files are kept in the repository; this section records their purpose and attribution.

## FLASH Noir Windows shell preset

`Set-Shell-Color1F-SegoeUI.bat` retains its historical filename for compatibility. It now launches `WindowsNoirTheme.ps1` and applies a reversible FLASH Noir black-and-white appearance preset.

### Apply and restore

Run `Set-Shell-Color1F-SegoeUI.bat` normally from the Windows account whose appearance should change. Administrator elevation is not required.

To restore the saved settings, run:

```bat
Set-Shell-Color1F-SegoeUI.bat RESTORE
```

The original values are saved at:

`%LOCALAPPDATA%\FLASH\WindowsNoir\active-backup.json`

After a successful restore, the snapshot is retained in the same folder with a `restored-` filename.

### What changes

- Enables Windows' built-in dark color mode for apps and system surfaces, including File Explorer where supported.
- Disables transparency and accent-color overlays for a cleaner monochrome appearance.
- Applies a 16-step grayscale palette to the per-user Console Host defaults and existing CMD / Windows PowerShell / PowerShell console profiles. The target is black background with bright white text; popup attributes are reversed for readable selection.
- Changes the standard Windows non-client fonts through `SystemParametersInfo(SPI_SETNONCLIENTMETRICS)`. It prefers **Yu Gothic UI**, falls back to **Bahnschrift** when installed, and preserves the current font if neither is available. Console text prefers **Cascadia Mono**, with **Consolas** as the fallback.

### Scope and limitations

The launcher and engine write only to the signed-in user's profile. They do not edit machine-wide font substitution, install or replace font files, patch Explorer binaries, modify drivers or services, or require administrator access. The exact registry values and five non-client font structures are backed up before applying; restore puts back values that existed and removes only values/empty keys created by the preset.

The preset intentionally changes the selected appearance controls (dark mode, transparency, accent display, UI non-client fonts, and console appearance). It preserves unrelated personalization such as the desktop image, display scaling, taskbar layout, Start layout, shortcuts, and other Explorer preferences. Some modern Windows 11 Fluent surfaces may continue to use their own Segoe UI typography, because Windows does not expose one supported universal font override for every modern shell component. A sign-out/sign-in may be needed for some legacy surfaces to refresh.

This is a supported-API/current-user appearance preset, not a third-party full shell replacement. Visual details can vary by Windows build and installed fonts. The script does not claim that Windows' appearance APIs can guarantee an identical Explorer skin across every release.

### Tests

Run the static contract tests from the repository root:

```powershell
python -m unittest discover -s tests -v
```

### Microsoft references

- [Windows color-mode settings and related registry values](https://learn.microsoft.com/en-us/windows/apps/develop/settings/settings-common)
- [SystemParametersInfoW and SPI_SETNONCLIENTMETRICS](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-systemparametersinfow)
- [NONCLIENTMETRICSW structure](https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-nonclientmetricsw)
- [Windows font substitution guidance](https://learn.microsoft.com/en-us/globalization/input/font-technology)

## Repository files

### Windows Update enablement

- [Enable launcher](Enable-Windows-Update-Policies.bat)
- [Registry settings](Enable-Windows-Update-Policies.reg)
- [PowerShell configuration and backup engine](WindowsUpdatePolicyEngine.ps1)
- [Restore launcher](Restore-Windows-Update-Policies.bat)

### Windows Update shutdown

- [Disable launcher](Disable-Windows-Update-Policies.bat)
- [Policy-only REG file](Disable.Automatic.Updates.reg)
- [PowerShell enforcement and rollback engine](WindowsUpdateDisablePolicyEngine.ps1)
- [Restore launcher](Restore-Windows-Update-Disable-Policies.bat)
- [Read-only component audit](Audit-Windows-Update-Components.ps1)

### VAIN OEM

- [Apply registry helper](VAIN_OEM_Apply.reg)
- [Revert registry helper](VAIN_OEM_Revert.reg)

### Other Windows utilities

The repository also contains Windows installer/configuration scripts for Python, Helium, Node/FFmpeg, Intel Graphics Command Center, Notepad++, shell defaults and power-plan restoration. The [Flash 7-Zip lean installer](Flash-7Zip-Installer.bat) downloads the latest stable architecture-matched release, verifies its SHA-256 digest before execution, installs quietly, and includes an uninstall option.

### Tests

Run the static contract suites from the repository root:

```powershell
python -m unittest discover -s tests -v
```

### VAIN Playbook finalization

- [Vain-12-Finalize.bat](Vain-12-Finalize.bat) — an elevated batch workflow derived from the VAIN Playbook finalization sequence. It requests UAC elevation when launched normally; approve it while signed in as the Windows user whose per-user VAIN configuration and Desktop should be changed.
- Official Playbook sources: [01-setup.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/01-setup.yml), [02-security.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/02-security.yml), [03-apps.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/03-apps.yml), [04-debloat.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/04-debloat.yml), [05-services.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/05-services.yml), [06-performance.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/06-performance.yml), [07-scheduled-tasks.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/07-scheduled-tasks.yml), [08-tweaks.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/08-tweaks.yml), [09-privacy.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/09-privacy.yml), [10-explorer.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/10-explorer.yml), [11-system.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/11-system.yml), [12-finalize.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/12-finalize.yml), [13-network.yml](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/Configuration/vain/13-network.yml). The source revision is pinned to `df70492bafc522c6adbfa1f077ec2e26d43cb038`.
- The executable package includes [`vain.pow`](Executables/vain.pow), [`SetFileTypeAssociation.ps1`](Executables/SetFileTypeAssociation.ps1), [`user.png`](Executables/user.png), [`blank.ico`](Executables/blank.ico), [`RunAsTi.reg`](Executables/RunAsTi.reg), [`hosts`](Executables/hosts), [`Apply-VainUserPicture.ps1`](Executables/Apply-VainUserPicture.ps1), [`Apply-VainConfiguration.ps1`](Executables/Apply-VainConfiguration.ps1), [`Install-VainCommonApps.ps1`](Executables/Install-VainCommonApps.ps1), and the bundled [Notepad++ setup method](Executables/NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat). The wallpaper is downloaded from the pinned VAIN Playbook revision at runtime and checked against its Git blob SHA-1 before use.
- The finalizer downloads **all 13 original YAML profiles** from the official Vain-Playbook repository into `%ProgramData%\Vain\Assets\Configuration\vain` (or the local `Executables\Configuration\vain` directory when running from a checkout). It verifies each file against the expected Git blob SHA-1 for the pinned upstream commit. The YAML files are staged for local inspection; this finalizer does **not** blindly execute every action in all 13 profiles. The existing PowerShell/BAT conversions execute only the actions explicitly implemented in those tools.
- **Important source-profile warning:** the official VAIN Playbook describes itself as intended for a fresh Windows 11 installation. Its documentation states that the security profile turns off UAC/VBS/CPU mitigations and removes Windows Defender, which cannot be restored by this script short of reinstalling Windows. These raw profiles are downloaded for inspection, not automatically run as a single all-in-one operation. Review each profile and its collateral effects before applying it.
- The configuration helper converts **402 registry-value actions and 6 registry-key actions** from setup, performance and the common apps configuration. It applies the VAIN power scheme `01010110-0110-0001-0110-100101101110`, VAIN account picture, hosts file, wallpaper/lock screen, common setup settings, device/power/performance settings, and common Start/Search/app registry settings. It also installs `blank.ico` for the Explorer shell-icon override and configures `.pow` files to import power plans.
- The common application phase installs the VAIN Playbook's shared Visual C++ runtimes (2005, 2008, 2010, 2012, 2013 and 2015–2026), DirectX June 2010 components and 7-Zip. The browser-specific optional branches and browser-specific taskbar layouts from `03-apps.yml` are intentionally not selected, so this batch does not silently install Firefox, Chrome, Brave, LibreWolf or Helium.
- File associations use the bundled `SetFileTypeAssociation.ps1`; the Notepad++ stage uses this repository's existing install/configure/replace-Notepad BAT method, rather than inventing a second Notepad++ configuration path.
- [`VAIN_OEM_Apply.reg`](VAIN_OEM_Apply.reg) is represented by five explicit machine-wide registry writes: Model `VAIN`, Manufacturer `Flashhez`, SupportURL `https://vain.zone`, EditionSubVersion `VAIN`, and RegisteredOrganization `VAIN`.
- [`RunAsTi.reg`](Executables/RunAsTi.reg) adds AveYo's RunAsTI context-menu entries for launching selected file types and folders as TrustedInstaller. Its MIT attribution and related third-party notices are retained in [`THIRD-PARTY-NOTICES.txt`](Executables/THIRD-PARTY-NOTICES.txt). TrustedInstaller-level commands have broad system access; use that context-menu option only when you understand the operation being launched.
- The batch downloads **VainViewer v1.0.2** from the [official release](https://github.com/flashhez/VainViewer/releases/tag/v1.0.2), verifies SHA-256 `276b51064757a26940ac6ecde7abac4c6da1aa948bbd480e881cc3551b1811a8`, and places the portable executable at `C:\Program Files\vain\VainViewer.exe`. It creates **Vain Viewer** Desktop and Start Menu shortcuts alongside **Vain Toolbox** and **Vain Tools**. VainViewer requests administrator consent itself because it reads hardware registers; it may offer to install the PawnIO driver on first launch. VainViewer is not configured as a background scheduled task.
- **Vain Tools** is registered as an interactive Task Scheduler logon task for the current user with **Run with highest privileges** enabled. At the end of finalization, the script restarts Windows Explorer and starts that task immediately. VainViewer remains a normal user-launched application with its own UAC prompt.
- **Important system-impact warning:** `06-performance.yml` changes low-level CPU/device, USB, storage, NDIS, watchdog, memory and power-management settings. Disabling device idle states or power-management features can increase idle power use, heat and battery drain, and may affect USB/storage/network device behavior. It also deletes and recreates the shared Windows Firewall rule registry tree, so existing custom firewall rules may be lost. Watchdog, crash-reporting and diagnostic changes can reduce useful troubleshooting information. These source-playbook values do not guarantee higher performance or stability on every device. Test on the target hardware and retain a recovery path.
- **Setup/security warning:** `01-setup.yml` changes PowerShell execution policy to `Unrestricted`, disables PowerShell module/script-block logging, sets `VerifiedAndReputablePolicyState=0` (Smart App Control policy), replaces the Windows hosts file, removes the packaged Windows Notepad app for the current user, and applies account-picture and lock-screen settings. These are material security and system-configuration changes; review them before running. Disabling Smart App Control may not be readily reversible on every Windows installation.
- **Power-plan behavior:** the importer verifies the pinned `vain.pow` asset and staged source copy, then normalizes a separate working copy without requesting write access to the ACL-protected source hive. It filters subgroup/setting GUIDs against the target Windows installation's local `PowerSettings` definitions, rebuilds supported values under a temporary `HKCU\Software` key, converts four-byte binary `ACSettingIndex` / `DCSettingIndex` values to DWORDs where required, and exports the rebuilt hive with `reg.exe save`. The pinned source asset and verified source copy remain unchanged. Before replacement, it backs up the existing VAIN plan to `%ProgramData%\Vain\PowerPlanBackups`; it identifies older VAIN installations by the requested GUID, a saved GUID marker, the VAIN V14 display name, or read-only power-scheme registry description metadata matching the original VAIN asset (`dsc.gg/vainn` / `VAIN LLC`). The importer always omits the optional GUID argument to `powercfg /import`, allowing Windows to generate a unique GUID and avoiding collisions with the legacy fixed VAIN GUID. It first extracts the GUID explicitly returned by a successful `powercfg /import`; that native result is authoritative even when an immediate `powercfg /list` snapshot temporarily omits the just-imported scheme. A reported GUID already present in the pre-import snapshot is rejected. Only when native import output omits a parseable GUID does the helper fall back to comparing `powercfg /list` before and after import, requiring exactly one newly listed scheme. The adopted GUID is used for naming, querying, activation, marker persistence, and rollback. It requires exactly one new scheme, renames it `VAIN V14` when possible, saves its actual GUID in `%ProgramData%\Vain\PowerPlanImports\active-vain-guid.txt`, queries the full setting tree, and verifies activation. If more than one existing VAIN candidate is found, the importer stops and reports their GUIDs rather than guessing which scheme to remove. Rollback removes only scheme GUIDs created after the pre-import snapshot and restores the saved VAIN plan and prior active scheme. Windows Balanced and unrelated OEM/custom power schemes are preserved.
- **Cleanup warning:** the final stage removes `%SystemDrive%\PerfLogs` and `%SystemDrive%\inetpub` when present, deletes files under `%WINDIR%\Temp`, deletes all Volume Shadow Copies, and clears Windows event logs. This can remove restore points and useful diagnostic history.
- Run from a normal desktop session and approve UAC with the intended user account. Some registry or device settings can be rejected by Windows on particular builds or protected devices; the helper reports failures where possible. The batch has been statically checked against its repository assets, but it has not been executed on a live Windows installation in this session.

#### Final WLAN/WAN/Bluetooth lockdown

The finalization batch now runs `Executables/Disable-VainConnectivity.ps1` as stage **18/18**, after the installers, VainViewer download, shortcuts, scheduled-task registration, and Vain Tools launch are complete.

- It disables matching Wi-Fi/WLAN and Wi-Fi Direct adapters, WWAN/cellular adapters, all detected WAN Miniport devices, Bluetooth PnP devices, and Bluetooth PAN network adapters.
- It additionally disables SD/MMC host controllers and identifiable memory-card readers; printer/print-queue devices and print/fax services; Thunderbolt/USB4 devices; camera/webcam devices; and microphone/capture endpoints.
- It disables the related WLAN/WWAN, Bluetooth, Remote Access, RAS, SSTP and IPsec VPN services when present, including per-user Bluetooth service instances. Printing is stopped through the Print Spooler/Fax services, and camera capture through the Windows Camera Frame Server services.
- Ordinary wired network adapters and core Windows networking/firewall services (TCP/IP, DHCP, DNS, NLA, Base Filtering Engine and Windows Defender Firewall) are deliberately left enabled. WAN Miniport shutdown disables VPN, PPPoE and related WAN virtual networking functionality.
- Before making changes, the helper saves original device, adapter, service-startup and running-state information to `%ProgramData%\Vain\ConnectivityLockdown\state.json`; its execution log is `connectivity.log`. Re-running the helper preserves the original snapshot.
- **Restore connectivity:** run this from an elevated PowerShell prompt when the helper was staged under ProgramData:
  ```powershell
  & "$env:ProgramData\Vain\Assets\Disable-VainConnectivity.ps1" -Restore
  ```
  When the repository copy was used directly, run `.\Executables\Disable-VainConnectivity.ps1 -Restore` from the repository root instead. Restoration re-enables only devices/adapters that were enabled before lockdown and returns captured services to their previous startup and running states.
- The script does not delete `.sys`, `.inf`, `.cat` or DriverStore packages. PnP devices and their services are disabled while their signed driver files remain available for Windows servicing and restoration. SD card readers, camera devices, microphone endpoints and other selected peripherals are disabled as PnP devices only; Windows driver packages remain staged, and their original enabled states are included in the restore snapshot. Generic USB controllers, ordinary USB peripherals, speaker/playback endpoints and core audio services are preserved. Windows-protected devices or services can reject a change; those failures are written to the log.

**Connectivity warning:** this final stage will disconnect Wi-Fi, Bluetooth networking, cellular broadband and WAN Miniport/VPN connections.

- Matched optional peripheral targets now also include Smart Card readers, RDP/RemoteFX/RDP bus devices, Hyper-V integration devices, BTH/Bluetooth child devices and Intel Display Audio. Dedicated Smart Card (`SCardSvr`, `ScDeviceEnum`, `SCPolicySvc`), Remote Desktop (`TermService`, `SessionEnv`, `UmRdpService`) and dynamically discovered `vmic*` services are stopped and disabled. `DiagTrack` and `dmwappushservice` are also targeted. Only discovered PnP instances and dedicated services are disabled; the helper does not delete driver binaries or DriverStore packages.
- Before changes, the helper records the original IPv4 DHCP/static addresses, subnet masks, gateways, DNS servers, NetBIOS state and DNS-registration flags for active physical Ethernet adapters. It enables the DHCP Client service and IPv4 DHCP, sets DNS to `94.140.14.14` and `94.140.14.15`, disables NetBIOS over TCP/IP and enables DNS address/suffix registration. `-Restore` reconstructs the saved configuration. This applies to physical wired NICs left enabled; disabled Wi-Fi/WAN and virtual adapters are deliberately excluded.
- The helper disables automatic sleep and hibernation for the active plan, recording the prior AC/DC standby timeouts and whether `hiberfil.sys` existed. `-Restore` restores those values and the hibernation-enabled state. Hibernation-off also disables hybrid sleep and Fast Startup.
- Telemetry/privacy policy values and selected Explorer visual settings are applied with original-value snapshots: diagnostic telemetry policy, Windows Error Reporting/AppCompat inventory, tailored experiences, animation/transparency and file-extension/hidden-file visibility. Windows edition, policy precedence and OS servicing can still override or ignore telemetry policies; this is not a claim that every OS-level diagnostic signal is removed.
- **Driver safety boundary:** ACPI/thermal, Intel DPTF/ESIF/HECI/PMAX, battery/charging, MMCSS, composite/user-mode buses, Hyper-V core `vid` and NDIS virtual networking remain enabled. `SoftwareComponent` devices are not blanket-disabled. Disabling these can remove thermal control, charging, device enumeration, multimedia scheduling, virtualization or networking dependencies. Unknown vendor-named files such as `fn.sys` and `litsdrv.sys` are not disabled by filename alone because the device/service mapping is hardware-specific.
- **Security boundary:** Windows Defender Firewall, Base Filtering Engine, Defender/antimalware, Code Integrity, Secure Boot, UAC and SmartScreen remain enabled. RDP and Remote Assistance are disabled through their specific accept-path policy values and dedicated services; the firewall service is preserved.

- The state-backed helper also disables matched Smart Card readers/services, Remote Desktop and Remote Assistance policy/services, Hyper-V Integration (`vmic*`) services, Bluetooth PnP functions (including BTH-named child devices), Intel Display Audio endpoints, cameras, microphones, Thunderbolt/USB4, printer and SD-reader devices. It disables discovered PnP **instances** and dedicated services; it does not delete driver packages or globally disable shared driver services.
- The helper configures only surviving **active physical Ethernet** interfaces: starts the DHCP Client service, enables IPv4 DHCP, applies DNS `94.140.14.14` and `94.140.14.15`, disables NetBIOS over TCP/IP, and enables dynamic DNS address/suffix registration. It records original DHCP/static IPv4 addresses, gateways, DNS servers, NetBIOS settings and DNS-registration flags so `-Restore` can reconstruct the previous configuration. DNS remains statically assigned even when IP addressing uses DHCP; these public resolvers may override DNS supplied by a router, VPN or organization. `UseSuffixWhenRegistering` enables registration using an existing connection-specific DNS suffix; it does not invent or change the computer's primary DNS suffix. Windows IP forwarding (`IPEnableRouter`) is left unchanged because enabling it turns this PC into a router.
- Automatic sleep and hibernation are disabled for the active power plan. The helper records the prior AC/DC standby timeouts and whether hibernation was enabled, then restores them through `-Restore`. Hibernation-off also disables hybrid sleep and Fast Startup. No ACPI/thermal service, firmware thermal zone or CPU power-management driver is disabled.
- **Driver safety boundary:** ACPI/thermal (`acpipagr`, `acpidev`, `acpipmi`, `acpitime`, `acpiex`, `wmiacpi`), Intel DPTF/ESIF/HECI, battery and USB-C charging (`battc`, `cmbatt`, `ucmucsiacpiclient`), MMCSS, `compositebus`, `umbus`, Hyper-V core (`vid`) and NDIS virtual networking are preserved. `SoftwareComponent` devices are not blanket-disabled. Disabling these shared or platform-critical drivers can remove thermal throttling/fan policy, battery/charging controls, device enumeration, multimedia scheduling, virtual networking or boot-time dependencies.
- **Security boundary:** Windows Defender Firewall, Base Filtering Engine, Defender/antimalware, Code Integrity, Secure Boot, UAC, SmartScreen and core security services remain enabled. The RDP/Remote Assistance accept paths are disabled without stopping the firewall service. Windows Firewall is not an optimization toggle; Microsoft recommends keeping it enabled and warns that stopping `MpsSvc` is unsupported and can break Windows components.
- Noverse's notes on TimerCoalescing, PnP instance parameters, xHCI interrupt moderation, power values and MMCSS include reverse-engineered or build-specific behavior. This conversion uses supported PnP, DNS, IP, service and `powercfg` interfaces instead of blindly writing undocumented timer/interrupt/driver registry values. Broad TCP/UDP registry tweaks and direct xHCI IMOD writes are deliberately not applied. Do not run the batch through a remote session that depends on one of those links. A wired adapter remains enabled by design. Disabling a Thunderbolt/USB4 dock controller can also disconnect dock-attached displays, storage, Ethernet and other peripherals; do not rely on a Thunderbolt dock for remote control during this stage.

#### Finalization reliability and driver/compression behavior

- Power-plan imports verify the pinned `vain.pow` Git-blob SHA-1, copy it to a short fully qualified path under `%ProgramData%\\Vain\\PowerPlanImports`, verify the staged copy again, and invoke the native 64-bit `powercfg.exe` and `reg.exe` when PowerShell is running under WOW64. For compatibility normalization, the imported hive is mounted as a read-only source. Supported power-setting values are rebuilt in a new temporary `HKCU\\Software` tree, avoiding write access to ACL-protected source keys; unsupported subgroup/setting GUIDs are filtered and four-byte binary AC/DC indexes are converted to DWORD. The helper saves that rebuilt registry tree as a new hive with `reg.exe save`, unloads the source, validates the normalized bytes and only then replaces the import `.pow` working copy. The pinned source and verified staged copy remain unchanged. It captures the current scheme list before import and always calls `powercfg /import` without the optional GUID argument, so Windows creates a unique scheme identity instead of failing when the legacy fixed VAIN GUID already exists. It first adopts the GUID printed by successful `powercfg /import`, so a delayed or stale immediate `/list` response does not produce a false import failure. It refuses to adopt a GUID already present in the pre-import snapshot. If the command output omits a parseable GUID, it falls back to the before/after `/list` comparison and requires exactly one new entry. The actual GUID is used for query, activation, marker persistence, and rollback. A marker at `%ProgramData%\\Vain\\PowerPlanImports\\active-vain-guid.txt` tracks the successful scheme across runs; the `VAIN V14` name and read-only registry Description metadata (`dsc.gg/vainn` / `VAIN LLC`) provide additional recovery signals if that marker is removed or the console's Unicode display is inconsistent. Rollback deletes only GUIDs newly created after the snapshot, restores any previously exported VAIN plan, and returns to the previous active scheme. Balanced, OEM and unrelated custom power schemes are preserved. A missing or failed VAIN import returns exit code `1`, causing the finalizer to stop rather than continue silently.
- PowerShell confirmation prompts are disabled for the helper's scripted operations. Start-menu CloudStore cleanup explicitly uses recursive, forced, noninteractive deletion, fixing the previous child-key confirmation prompt.
- Lock-screen conversion selects the one-parameter WinRT `AsTask` overloads and supplies explicit one-element argument arrays, avoiding reflection parameter-count mismatches.
- MobSync disablement now uses a temporary local-Administrators-only permission grant, attempts the rename, and restores the original owner plus inherited ACL on the renamed file. It deliberately does **not** grant `Everyone` full control, which would expose a Windows system binary to modification by every local account. Windows Resource Protection or an in-use file can still prevent the rename.
- Driver handling removes only `Zone.Identifier` (Mark-of-the-Web) metadata from driver package files already in the Windows driver locations. It does not force-load drivers, disable signature enforcement, turn off kernel Code Integrity, or bypass the vulnerable-driver blocklist. A driver rejected by Windows needs a compatible, properly signed vendor package.
- The script enables Windows `CompactOS:always`, the supported OS-aware method for compressing Windows binaries. It does not recursively force LZX compression over protected system files; that can interfere with servicing, updates, boot and performance. CompactOS status is queried after the operation.




## Flash VAIN maximum-performance batch conversion

- [Flash-Vain-MaxPerformance.bat](Flash-Vain-MaxPerformance.bat) — batch conversion of four VAIN Playbook configuration stages: Explorer (10-explorer.yml), scheduled tasks (07-scheduled-tasks.yml), debloat (04-debloat.yml), and security (02-security.yml).
- Sources: [10-explorer.yml](https://github.com/flashhez/Vain-Playbook/blob/main/Configuration/vain/10-explorer.yml), [07-scheduled-tasks.yml](https://github.com/flashhez/Vain-Playbook/blob/main/Configuration/vain/07-scheduled-tasks.yml), [04-debloat.yml](https://github.com/flashhez/Vain-Playbook/blob/main/Configuration/vain/04-debloat.yml), and [02-security.yml](https://github.com/flashhez/Vain-Playbook/blob/main/Configuration/vain/02-security.yml).
- The Explorer appearance and visual-effects block is excluded. The BAT provides separate menu sections for Explorer, scheduled tasks, debloating, and security, plus an all-sections option.
- **Caution:** the source configurations include disabling Windows Update and maintenance tasks, removing Windows components and applications, enabling Remote Desktop with weakened authentication settings, and disabling Defender and UAC. Review the selected sections before running; a reboot may be required.
