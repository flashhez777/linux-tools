# FLASH Windows Tools

![FLASH Windows Tools banner](assets/flash-windows-tools-banner.svg)

![Windows 10 and 11](https://img.shields.io/badge/Windows-10%20%2F%2011-8b9bff?style=for-the-badge&logo=windows11&logoColor=white)
![PowerShell](https://img.shields.io/badge/PowerShell-Automation-6ee7f9?style=for-the-badge&logo=powershell&logoColor=08111f)
![Batch](https://img.shields.io/badge/Native-Batch%20%2B%20PowerShell-d18cff?style=for-the-badge)
![Validation](https://img.shields.io/badge/Validation-Windows%20CI-8b9bff?style=for-the-badge&logo=githubactions&logoColor=white)

**A practical collection of Windows configuration tools, update profiles, native installers, performance helpers and state-aware recovery scripts.**

This README is the central documentation hub. It describes what each tool changes, its prerequisites, known trade-offs, verification steps and available rollback paths. Individual scripts and tests remain the source of truth for implementation details.

**FLASH profile palette:** `#080d1b` midnight navy | `#6ee7f9` cyan | `#8b9bff` periwinkle | `#d18cff` lavender.


**Quick access:** [Update profiles](#windows-update-and-insider-experimental-enabler) | [Telemetry](#windows-telemetry-and-privacy-controls) | [VAIN OEM apply/revert](#vain-oem-applyrevert-and-credits) | [FLASH Noir](#flash-noir-windows-shell-preset) | [Display DPI](#flash-custom-display-dpi-override-70) | [Repository files](#repository-files) | [Tests](#tests)

> **Before applying system changes:** read the scope and rollback notes for the selected profile. The Windows Update enabler and shutdown profile are mutually exclusive. Restore the currently active update profile before applying the other.


## Contents

- [Windows Update and Insider Experimental enabler](#windows-update-and-insider-experimental-enabler)
- [Windows Update shutdown and restore profile](#windows-update-shutdown-and-restore-profile)
- [Windows telemetry and privacy controls](#windows-telemetry-and-privacy-controls)
- [VAIN OEM apply/revert and credits](#vain-oem-applyrevert-and-credits)
- [FLASH Noir Windows shell preset](#flash-noir-windows-shell-preset)
- [FLASH custom display DPI override (70%)](#flash-custom-display-dpi-override-70)
- [Documentation and fork maintenance](#documentation-and-fork-maintenance)
- [Repository files](#repository-files)

> **Profile warning:** The Windows Update enabler and shutdown profile are mutually exclusive configurations. Restore the currently active profile before applying the other. The shutdown profile intentionally suspends normal automatic security-update delivery while active; read its limitations and rollback instructions before using it.


## Documentation and fork maintenance

**Keep this README synchronized with every meaningful repository change.** Whenever a feature, fix, behavior change, compatibility adjustment, installer/build change, safety or rollback behavior, dependency, or supported-platform change is introduced, update the relevant README sections as part of the same change set (preferably the same pull request and commit).

For each change, document the user-visible behavior and scope, affected files or components, prerequisites and supported Windows versions, important side effects or security implications, failure handling and rollback where relevant, and the correct usage or validation steps. Update the contents list when adding a new top-level section. Remove or correct obsolete instructions instead of allowing stale guidance to accumulate.

Documentation must describe the implementation that actually exists. Distinguish tested behavior from static inspection or assumptions; never claim a Windows build, installation, runtime test, or hardware validation succeeded unless it was actually executed and verified. Keep external references current when they are material to the documented behavior.

Before finishing a repository change, review `README.md` against the changed source, tests, scripts, installers, and release assets. A change is not documentation-complete until the README has been updated where needed and its accuracy has been checked.


### Forking this repository

1. Fork the repository on GitHub and preserve the repository licence and third-party notices.
2. Review repository-owned identifiers before applying changes: project branding, support URLs, repository owner paths, release URLs, scheduled-task names, and any account-specific defaults.
3. Keep upstream assets pinned to immutable commits. Do not silently replace a pinned URL with a moving `main` or `master` branch.
4. Update the tests and documentation in the same pull request. Run `python -m unittest discover -s tests -v` and review the Windows Actions validation before publishing a fork release.

Never publish credentials, personal backups, private URLs, or user-specific state files in a fork.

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

The rules are named `FLASH-WU-Block-SERVICE-Outbound`, verified after creation, and listed in the backup manifest with whether each rule already existed and whether it was enabled. Restore removes only rules created by the current run, preserves the original enabled state of pre-existing FLASH rules (including rules from the earlier firewall-only profile), and refuses to modify rules whose ownership description or filters changed. Existing rules with a reserved name but a different description are never overwritten. Services that are not installed are skipped; the core `wuauserv` service must exist or the operation aborts before changing registry policy.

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

## Windows telemetry and privacy controls

`Disable-Windows-Telemetry.ps1` applies Windows 10/11 privacy and diagnostic-data policies, disables Connected User Experiences and Telemetry (`DiagTrack`) and Windows Error Reporting (`WerSvc`), and turns off selected optional diagnostics and feedback tasks.

### What it configures

- Windows Diagnostic Data policy: `AllowTelemetry=0` on supported Enterprise/Education editions; `AllowTelemetry=1` (Required diagnostic data) on other client editions, including Home and Pro.
- Customer Experience Improvement Program (CEIP/SQM), Application Impact Telemetry (AIT), and compatibility inventory.
- Feedback notifications, optional diagnostic log/dump collection, and Windows Error Reporting uploads.
- Advertising ID, tailored experiences, activity-history upload, app diagnostic-info access, typing/inking personalization, and Start app-launch tracking.
- Selected Application Experience, CEIP, Disk Diagnostic, Feedback, and Windows Error Reporting scheduled tasks.
- `DiagTrack` and `WerSvc` services.

### Important limitations and deliberate non-actions

- **Windows Home/Pro cannot be forced to diagnostic-data-off through this policy.** Microsoft documents `AllowTelemetry=0` for supported Enterprise/Education/Server editions; the script sets the minimum Required level (`1`) on other client editions. This reduces optional collection but does not stop every Windows or application connection.
- No backup, restore point, transcript, log file, or rollback state is created. Changes are applied directly and there is no automatic restore operation.
- Data already received by Microsoft is not erased by this script. Review **Settings → Privacy & security → Diagnostics & feedback** for the diagnostic-data deletion control where available.
- Third-party and Microsoft applications can have separate telemetry and connected-experience settings. This script does not claim to disable every application or service's data collection.
- Windows Update, Update Orchestrator, BITS, Delivery Optimization, Microsoft Defender, Windows Firewall, Microsoft Store, licensing, and the MDM/WAP push service (`dmwappushservice`) are left intact. No hosts-file or endpoint blocks are added.
- Disabling Windows Error Reporting prevents normal Windows crash-report submissions and can reduce diagnostic information available for troubleshooting.
- A restart is recommended after applying the policy and service changes.

### Apply

Run the script from an elevated PowerShell session, or launch it normally and approve the UAC prompt:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\Disable-Windows-Telemetry.ps1"
```

Preview supported changes without applying them:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\Disable-Windows-Telemetry.ps1" -WhatIf
```

The script supports Windows PowerShell 5.1 and PowerShell 7 on Windows. It verifies registry values, service startup/running state, and scheduled-task state after attempting each change. Missing tasks and services are skipped; unsupported or protected changes are reported as warnings.

### References

- [privacy.sexy — Windows scripts](https://privacy.sexy/Windows/) — privacy-script catalogue and selected Windows privacy controls.
- [privacy.sexy source — Windows collection](https://github.com/endpointlabs/privacy/blob/master/src/application/collections/windows.yaml) — upstream reference for CEIP/SQM, AIT, DiagTrack, diagnostic tasks, and Windows Error Reporting.
- [Microsoft — Windows Privacy Compliance Guide](https://learn.microsoft.com/en-us/windows/privacy/windows-privacy-compliance-guide) — diagnostic data, tailored experiences, advertising ID, activity history, and connected experiences.
- [Microsoft — System Policy CSP: AllowTelemetry](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-system#allowtelemetry) — diagnostic-data levels and edition support.
- [Reddit — Windows 11 telemetry discussion](https://www.reddit.com/r/Windows11/comments/1ihg7vg/) — community discussion; anecdotal reports are not a substitute for Microsoft's policy documentation.
- [Reddit — Windows LTSC discussion of AllowTelemetry=0](https://www.reddit.com/r/WindowsLTSC/comments/1gt1hfh/) — community discussion of edition-dependent behavior.

## VAIN OEM apply/revert and credits

The repository retains exactly these two OEM registry snippets:

- `VAIN_OEM_Apply.reg` — applies the VAIN OEM identity values.
- `VAIN_OEM_Revert.reg` — removes those same values.

These files are kept for inclusion in a separately maintained AME Wizard `.apbx` package. This repository does not build, launch, or execute that package. Review the registry entries and apply/revert them only on a device you administer.

**Credit / acknowledgement:** VAIN_OEM — **Piotrek** and **Flash (flashhez)**.

## FLASH Noir OLED pitch-black full-window theme

**WindowsNoirTheme.bat** launches **WindowsNoirTheme.ps1** and applies a reversible FLASH Noir **AveYo-inspired pitch-black shell theme** for Windows 10 and Windows 11.

### Apply and restore

Run WindowsNoirTheme.bat from the Windows account whose appearance should change. The script automatically requests UAC administrator elevation because the complete preset also configures the system .DEFAULT profile and machine-level sign-in/Ctrl+Alt+Del colors.

To restore the saved settings, run:

~~~bat
WindowsNoirTheme.bat RESTORE
~~~

The original registry values are saved at:

%LOCALAPPDATA%\FLASH\WindowsNoir\active-backup.json

The version 3 restore point records the original value, registry type, key-existence state and registry hive for every managed entry. Existing version 1 and version 2 restore points are migrated without replacing previously captured values. Restore reinstates values across HKCU, HKU\.DEFAULT and HKLM and archives the completed snapshot.

### Pitch-black shell palette

This implementation follows the uploaded AveYo “. Pitch Black Theme.reg” shell layout but removes **all gray accent and color values**. It uses only pure black (#000000) and pure white (#FFFFFF):

- **Taskbar, Start menu and Action Center:** Explorer AccentPalette entries for the Start/Action Center background and taskbar front/background are pure black (#000000).
- **Window frames and title bars:** AccentColorMenu, StartColorMenu, active DWM accent and inactive DWM accent are opaque black (0xFF000000).
- **App and system theme:** dark mode enabled, accent-color prevalence enabled, transparency and blur disabled.
- **AccentPalette:** hover/accent/Settings icon slots are white; title bar, Start, Action Center and taskbar background slots remain black. No gray accent bytes are retained.
- **Classic Win32 surfaces:** windows, menus, button faces, borders, title bars, information panes and other managed backgrounds are pitch black. Text remains white.
- **Logon, secure desktop and lock-screen policy:** system Winlogon background is set to 0 0 0; acrylic and the logon background image are disabled; the Personalization policy sets the Ctrl+Alt+Del background and accent to #000000 and applies AveYo's NoLockScreen = 1.
- **System profile:** corresponding Explorer accent, DWM, dark-mode and classic color settings are also applied to HKEY_USERS\.DEFAULT so the shell preset covers the system sign-in context as in AveYo's preset.
- **Console:** the 16-entry Console Host palette remains strict black/white: slot 0 is black and slots 1–15 are white; popup attributes are the inverse.
- **Typography:** uses Segoe UI Variable when installed, with Segoe UI fallback, for the supported non-client font metrics. Console text prefers Cascadia Mono, then Consolas.

The uploaded AveYo preset's NoLockScreen = 1 policy is retained. Windows may honor this policy differently depending on edition and build.

### Backup, restore and scope

Before applying anything, the script snapshots each managed registry value, including its hive, exact value type and whether the key/value existed. Binary values such as AccentPalette are stored losslessly as Base64. On failure it attempts to restore the captured registry values, live system colors and non-client fonts. RESTORE restores all captured hives and retains the completed snapshot as an archive.

The current-user classic system-color table is also updated live through SetSysColors. No Windows services, drivers, system binaries, protected theme files, Explorer binaries or wallpaper are modified. The script does not use a forced high-contrast color scheme.

Modern Fluent/UWP applications and third-party applications can draw their own surfaces and may ignore classic Windows system colors. Windows does not provide a universal supported override that forces every independently-rendered application to #000000; those apps may require their own in-app theme setting. A sign-out/sign-in may be needed for some shell and sign-in surfaces to refresh. The exact appearance is dependent on Windows build and shell implementation, and must be checked on the target Windows installation.

### Reference and attribution

- [AveYo — “. Pitch Black Theme.reg”](https://gist.github.com/AveYo/80fc6677b9f34939e44364880fbf3768) — inspiration and source reference for the Windows shell accent palette, default-profile settings, black title bars, taskbar/Start/Action Center and logon/Ctrl+Alt+Del colors.
- [SetSysColors function](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setsyscolors) — applies the selected system colors to the current session.
- [GetSysColor function](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getsyscolor) — reads the current colors for reversible snapshots.
- [SystemParametersInfoW and SPI_SETNONCLIENTMETRICS](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-systemparametersinfow) — updates legacy window font metrics.

### Tests

Run the contract tests:

~~~powershell
python -m unittest discover -s tests -v
~~~

Windows CI parses the engine with Windows PowerShell, runs its non-mutating -ValidateOnly configuration smoke test, and runs the repository contract suite. These checks validate implementation and configuration generation; actual appearance still needs to be checked on the target Windows installation.

## FLASH custom display DPI override (70%)

`Set-Windows-Display-DPI-70.bat` writes a **per-user experimental DPI override** for the signed-in Windows account:

- `HKCU\Control Panel\Desktop\LogPixels = 67` (67 DPI, approximately 69.8% of the 96-DPI baseline).
- `HKCU\Control Panel\Desktop\Win8DpiScaling = 1` requests one common scale factor for all displays rather than independent per-monitor factors.
- The script snapshots only those two original registry values before changing them. The snapshot is stored at `%LOCALAPPDATA%\FLASH\DisplayDPI70\original-state.ini`.

### Apply and restore

Run normally, without administrator elevation:

```bat
Set-Windows-Display-DPI-70.bat
```

Restore the exact prior values captured by the utility:

```bat
Set-Windows-Display-DPI-70.bat restore
```

A sign-out/sign-in is normally needed to reload user DPI settings. The script offers to sign out after applying; choosing No leaves the current session running.

### Important Windows limitation

**70% is below Microsoft's documented supported custom system-scaling range.** Microsoft documents custom LogPixels scaling from 100% to 500%, and its Windows text-size feature ranges from 100% to 225%. The value 67 is therefore a best-effort registry hint, not a supported 70% mode. Windows may ignore it, normalize it to 100%, or behave differently across Windows builds and display drivers.

System DPI scaling also does not force every application to render at the same effective size: DPI-aware applications can manage their own scaling, and per-application High DPI compatibility overrides are separate settings. Windows does not expose a supported universal control that forces every desktop and Store application, every font and every monitor below 100%.

The utility does not edit machine-wide settings, install fonts, change display resolution, or alter per-application compatibility entries. It runs in the current user's context and deliberately does not request administrator or SYSTEM elevation.

### Microsoft references

- [DPI-related APIs and registry settings](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/dpi-related-apis-and-registry-settings?view=windows-11) — LogPixels, Win8DpiScaling, supported scaling modes and DPI-aware applications.
- [Windows text scaling](https://learn.microsoft.com/en-us/windows/apps/design/input/text-scaling) — native text-size scaling range and behavior.

### Tests

Run the repository contract tests:

```powershell
python -m unittest discover -s tests -v
```

The contract tests inspect the batch script and documentation. Actual effective scaling, especially with the unsupported 70% value, must be validated on the target Windows 10/11 device.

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

- [Windows telemetry and privacy hardening](Disable-Windows-Telemetry.ps1) — Windows 10/11 diagnostic policies, CEIP/AIT, feedback/WER, advertising ID/activity/typing diagnostics, and selected service/task controls. No backups, restore points, or logs are created.
- [Experimental 70% display DPI override and restore utility](Set-Windows-Display-DPI-70.bat) — current-user only; includes a scoped original-value snapshot.
- [Disable Windows event sounds and pointer schemes](Windows_None_Sounds_Cursors.bat) — selects No Sounds and the blank (None) pointer scheme; removes other registered schemes.
The repository also contains Windows installer/configuration scripts for Python, Helium, Node/FFmpeg, Intel Graphics Command Center, Notepad++, shell defaults and power-plan restoration. The [Flash 7-Zip lean installer](Flash-7Zip-Installer.bat) downloads the latest stable architecture-matched release, verifies its SHA-256 digest before execution, installs quietly, and includes an uninstall option.

### Tests

Run the static contract suites from the repository root:

```powershell
python -m unittest discover -s tests -v
```
