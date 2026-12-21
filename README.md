# FLASH Windows Tools

![FLASH Windows Tools banner](assets/flash-windows-tools-banner.svg)

![Windows 10 and 11](https://img.shields.io/badge/Windows-10%20%2F%2011-8b9bff?style=for-the-badge&logo=windows11&logoColor=white)
![PowerShell](https://img.shields.io/badge/PowerShell-Automation-6ee7f9?style=for-the-badge&logo=powershell&logoColor=08111f)
![Batch](https://img.shields.io/badge/Native-Batch%20%2B%20PowerShell-d18cff?style=for-the-badge)
![Validation](https://img.shields.io/badge/Validation-Windows%20CI-8b9bff?style=for-the-badge&logo=githubactions&logoColor=white)

**A practical collection of Windows configuration tools, update profiles, native installers, performance helpers and state-aware recovery scripts.**

This README is the central documentation hub. It describes what each tool changes, its prerequisites, known trade-offs, verification steps and available rollback paths. Individual scripts and tests remain the source of truth for implementation details.

**FLASH profile palette:** `#080d1b` midnight navy | `#6ee7f9` cyan | `#8b9bff` periwinkle | `#d18cff` lavender.


**Quick access:** [VAIN finalizer](#guided-ame-free-vain-entry-point) | [Windows component cleanup](#windows-search-media-player-and-notepad-removal) | [Update profiles](#windows-update-and-insider-experimental-enabler) | [Repository files](#repository-files) | [Tests](#tests)

> **Before applying system changes:** read the scope and rollback notes for the selected profile. The Windows Update enabler and shutdown profile are mutually exclusive. The VAIN connectivity stage disables Wi-Fi, Bluetooth, cellular and WAN/VPN connectivity; do not run it through a remote connection that depends on one of those links.


## Contents

- [Windows Update and Insider Experimental enabler](#windows-update-and-insider-experimental-enabler)
- [Windows Update shutdown and restore profile](#windows-update-shutdown-and-restore-profile)
- [VAIN OEM apply/revert and credits](#vain-oem-applyrevert-and-credits)
- [Windows Search, Media Player and Notepad removal](#windows-search-media-player-and-notepad-removal)
- [FLASH Noir Windows shell preset](#flash-noir-windows-shell-preset)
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
4. When changing a helper downloaded by `Vain-12-Finalize.bat`, calculate its Git blob SHA-1, update the expected hash in `Executables/Verify-VainAssets.ps1`, create a new immutable asset commit containing both files, then update `ASSET_COMMIT` and `ASSET_VERIFY_HELPER_GIT_SHA1` in the launcher and the corresponding test expectations.
5. Update the tests and documentation in the same pull request. Run `python -m unittest discover -s tests -v` and review the Windows Actions validation before publishing a fork release.

The finalizer's helper manifest is intentionally independent from the upstream VAIN Playbook and Vain Tools pins. A fork that changes the helper, verifier, or either upstream source should use its own reviewed immutable revision and re-check the entire hash chain. Never publish credentials, personal backups, private URLs, or user-specific state files in a fork.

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

Run the contract tests from the repository root:

```powershell
python -m unittest discover -s tests -v
```

The Windows GitHub Actions validation job also parses the VAIN PowerShell helpers with Windows PowerShell, checks the read-only WinDbg JavaScript with Node.js, and runs the Python contract suite. VAIN coverage checks pinned helper assets, Windows-generated power-plan GUID adoption and ownership resolution, Thread Director rules, timer calibration/task lifetime, manual-only MemDrain behavior, kernel-symbol read-only boundaries, rollback contracts and peripheral/network safety boundaries. These checks validate source contracts and syntax; actual timer behavior, scheduled-task registration and hardware-specific performance still require testing on the target Windows installation.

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
- Component cleanup and verification helpers: [Disable-VainWindowsSearch.ps1](Executables/Disable-VainWindowsSearch.ps1), [Verify-VainAssets.ps1](Executables/Verify-VainAssets.ps1), and [Verify-VainPlaybookProfiles.ps1](Executables/Verify-VainPlaybookProfiles.ps1).
- State-backed VAIN scripts: [Apply-VainGamingProfile.ps1](Executables/Apply-VainGamingProfile.ps1), [Invoke-VainDynamicTimerResolution.ps1](Executables/Invoke-VainDynamicTimerResolution.ps1), [Invoke-VainMemDrain.ps1](Executables/Invoke-VainMemDrain.ps1), and the read-only [Inspect-VainKernelSymbols.js](Executables/Inspect-VainKernelSymbols.js) WinDbg symbol/RVA report.
- The executable package includes [`vain.pow`](Executables/vain.pow), [`SetFileTypeAssociation.ps1`](Executables/SetFileTypeAssociation.ps1), [`user.png`](Executables/user.png), [`blank.ico`](Executables/blank.ico), [`RunAsTi.reg`](Executables/RunAsTi.reg), [`hosts`](Executables/hosts), [`Apply-VainUserPicture.ps1`](Executables/Apply-VainUserPicture.ps1), [`Apply-VainConfiguration.ps1`](Executables/Apply-VainConfiguration.ps1), [`Install-VainCommonApps.ps1`](Executables/Install-VainCommonApps.ps1), and the bundled [Notepad++ setup method](Executables/NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat), plus [Remove-VainSetupArtifacts.ps1](Executables/Remove-VainSetupArtifacts.ps1) for the final scoped cleanup. The wallpaper is downloaded from the pinned VAIN Playbook revision at runtime and checked against its Git blob SHA-1 before use.
- **AME-free runtime:** No AME Wizard installation or .apbx package is required. This is a native BAT/PowerShell conversion; it does not install or launch AME Wizard, build or bundle an `.apbx` file, or execute `playbook.conf`. The official YAML profiles are downloaded at runtime (all 13 profiles) from the pinned [Vain-Playbook](https://github.com/flashhez/Vain-Playbook) revision into temporary staging/cache storage and every Git blob is verified before a converted stage runs. The official files are not committed or mirrored in this repository.
- **Upstream licence boundary:** the official [Vain-Playbook licence](https://github.com/flashhez/Vain-Playbook/blob/df70492bafc522c6adbfa1f077ec2e26d43cb038/LICENSE.txt) says the playbook is distributed only from its official repository and prohibits hosting, mirroring, bundling or distributing modified copies. This repository therefore links to the source and downloads the exact official files at runtime; it does not republish their YAML or AME package.
- **Profile coverage:** this is a standalone conversion of selected supported behavior, **not a one-to-one execution of all 13 upstream profiles**. Profile 01 is converted in part by the configuration and user-picture helpers; profile 02's Defender removal/UAC shutdown is intentionally excluded; profile 03's common runtimes, 7-Zip, selected registry settings and native app configuration are converted while optional browser-choice branches are omitted; profile 04's blanket AppX/Windows-feature removal is not run; profile 05's broad service, BCD, Hyper-V and driver shutdowns are not run; profile 06's undocumented kernel, watchdog, NDIS and device/power-manager overrides are not imported; profile 07 is limited to the VAIN-owned timer and manual MemDrain tasks rather than mass task deletion; profile 08/09/10 apply only selected reversible UI and configuration settings rather than the whole registry/tweak set; profile 11's CPU mitigations, VBS/HVCI and device-removal actions are not applied; profile 12 is the native finalizer sequence; and profile 13 uses the state-backed connectivity helper only for its explicitly implemented, supported targets. The original source profiles are fetched and verified for traceability, not executed blindly; the temporary profile cache is removed by the final cleanup helper.
- **Important source-profile warning:** upstream describes the Playbook as intended for a fresh Windows 11 installation. It includes security-sensitive and destructive actions, including disabling UAC/VBS/CPU mitigations, removing Windows Defender, removing AppX packages, deleting scheduled tasks and changing boot/driver policies. Those operations are not automatically reproduced by this conversion.
- The configuration helper applies **293 retained registry-value actions and 4 registry-key actions** (20 setup actions and 273 common-app actions; no upstream `06-performance` registry action is imported). It applies the VAIN power scheme `01010110-0110-0001-0110-100101101110`, VAIN account picture, hosts file, wallpaper/lock screen, common setup settings, device/power/performance settings, and common Start/Search/app registry settings. It also installs `blank.ico` for the Explorer shell-icon override and configures `.pow` files to import power plans.
- The common application phase installs the VAIN Playbook's shared Visual C++ runtimes (2005, 2008, 2010, 2012, 2013 and 2015–2026), DirectX June 2010 components and 7-Zip. The browser-specific optional branches and browser-specific taskbar layouts from `03-apps.yml` are intentionally not selected, so this batch does not silently install Firefox, Chrome, Brave, LibreWolf or Helium. Common-app child installers are launched hidden with their publisher-supported quiet arguments; Notepad++ is invoked with `/silent`, which suppresses its post-install Default Apps UI and app launch.
- File associations use the bundled `SetFileTypeAssociation.ps1`; the Notepad++ stage uses this repository's existing install/configure/replace-Notepad BAT method, rather than inventing a second Notepad++ configuration path.
- [`VAIN_OEM_Apply.reg`](VAIN_OEM_Apply.reg) is represented by five explicit machine-wide registry writes: Model `VAIN`, Manufacturer `Flashhez`, SupportURL `https://vain.zone`, EditionSubVersion `VAIN`, and RegisteredOrganization `VAIN`.
- [`RunAsTi.reg`](Executables/RunAsTi.reg) adds AveYo's RunAsTI context-menu entries for launching selected file types and folders as TrustedInstaller. Its MIT attribution and related third-party notices are retained in [`THIRD-PARTY-NOTICES.txt`](Executables/THIRD-PARTY-NOTICES.txt). TrustedInstaller-level commands have broad system access; use that context-menu option only when you understand the operation being launched.
- The batch downloads **VainViewer v1.0.2** from the [official release](https://github.com/flashhez/VainViewer/releases/tag/v1.0.2), verifies SHA-256 `276b51064757a26940ac6ecde7abac4c6da1aa948bbd480e881cc3551b1811a8`, and places the portable executable at `C:\Program Files\vain\VainViewer.exe`. It creates **Vain Viewer** Desktop and Start Menu shortcuts alongside **Vain Toolbox** and **Vain Tools**. VainViewer requests administrator consent itself because it reads hardware registers; it may offer to install the PawnIO driver on first launch. VainViewer is not configured as a background scheduled task.
- **Vain Tools** is registered as an interactive Task Scheduler logon task for the current user with **Run with highest privileges** enabled, replacing the upstream `HKLM` Run value with one explicit single-writer startup mechanism. At the end of finalization, the script restarts Windows Explorer and starts that task immediately. VainViewer remains a normal user-launched application with its own UAC prompt.
- **Important source-profile boundary:** the raw `06-performance.yml` contains low-level CPU/device, USB, storage, NDIS, watchdog, memory and power-manager overrides, as well as firewall notification/logging changes and broad outbound blocks for Explorer, Settings and Search. This conversion applies **none** of those upstream `06-performance` registry actions. It does not recreate the firewall-rule tree, disable Windows diagnostics or write undocumented kernel/driver values. The separate gaming helper only imports the VAIN Governor/Tools profile, selected reversible UI preferences and its explicitly scoped timer-resolution tasks. This prevents future writes but does not automatically delete values or per-device state left by earlier VAIN runs; without a pre-change snapshot, blind cleanup could destroy intentionally configured settings. Audit an existing installation before removing legacy values.
- **Setup/security warning:** `01-setup.yml` changes PowerShell execution policy to `Unrestricted`, disables PowerShell module/script-block logging, sets `VerifiedAndReputablePolicyState=0` (Smart App Control policy), replaces the Windows hosts file, removes the packaged Windows Notepad app for the current user, and applies account-picture and lock-screen settings. These are material security and system-configuration changes; review them before running. Disabling Smart App Control may not be readily reversible on every Windows installation.
- **Power-plan behavior:** the importer verifies the pinned `vain.pow` asset and staged source copy, then normalizes a separate working copy without requesting write access to the ACL-protected source hive. It filters subgroup/setting GUIDs against the target Windows installation's local `PowerSettings` definitions, rebuilds supported values under a temporary `HKCU\Software` key, converts four-byte binary `ACSettingIndex` / `DCSettingIndex` values to DWORDs where required, and exports the rebuilt hive with `reg.exe save`. If the local catalog matches zero usable settings, it preserves the verified `.pow` bytes unchanged and defers compatibility validation to native `powercfg /import` and the complete `/query` instead of producing an empty hive. The pinned source asset and verified source copy remain unchanged. When replacing an existing VAIN plan, it first exports that plan to `%ProgramData%\Vain\PowerPlanBackups` and leaves it installed (and active, when it was active) while the replacement is imported with a Windows-generated GUID. The importer identifies older VAIN installations by the requested GUID, a saved GUID marker, the legacy VAIN V14 display name (migration-only), or read-only power-scheme registry description metadata matching the original VAIN asset (`dsc.gg/vainn` / `VAIN LLC`). It omits the optional GUID argument to `powercfg /import`, so Windows creates a unique scheme identity without colliding with the legacy fixed VAIN GUID. It first extracts the GUID explicitly returned by successful `powercfg /import`; that native result is authoritative even when an immediate `powercfg /list` snapshot temporarily omits the just-imported scheme. A reported GUID already present in the pre-import snapshot is rejected. Only when native import output omits a parseable GUID does the helper compare `powercfg /list` before and after import, requiring exactly one newly listed scheme. It then renames the new scheme `VAIN Playbook` when possible, queries its complete setting tree, activates it, verifies that activation, and atomically persists the actual GUID in `%ProgramData%\Vain\PowerPlanImports\active-vain-guid.txt`. **Only after the replacement is verified active and its marker is saved does the importer attempt to delete the selected old VAIN scheme.** This ordering works even when the previous VAIN plan is the machine's only installed scheme; no temporary switch to Balanced or another plan is required. If import, query, activation or marker persistence fails, the original scheme remains installed and can be restored as the active plan; the rollback imports the backup only if the original scheme had actually been removed. Failure to delete the old inactive plan after activation is non-fatal and leaves it installed while the new plan remains active. When multiple VAIN-looking schemes are present, ownership is resolved in this order: persisted actual-GUID marker, explicit prior VAIN GUID `e38432d7-2317-4218-8bd1-c13df3d06007`, reserved legacy GUID, unique `VAIN Playbook` display name, then a legacy `VAIN V14` display name, then a sole detected candidate. Additional unselected candidates are preserved. When no single candidate has trustworthy ownership evidence, the importer leaves every ambiguous scheme untouched, imports a fresh uniquely identified VAIN plan, and records the new GUID marker for deterministic replacement on subsequent runs. Windows Balanced and unrelated OEM/custom power schemes are preserved.
- **Cleanup behavior:** every exit path invokes the scoped VAIN cleanup helper. It removes the downloaded YAML profile cache, VAIN-generated timer/MemDrain/connectivity logs, timer calibration cache/CSV, installer downloads, temporary staging files and VAIN-owned temporary folders. On a clean success (exit 0) it also removes `%ProgramData%\Vain\PowerPlanBackups`, the gaming-profile snapshot and Notepad++ rollback backups. **The active connectivity snapshot and its restore archives are intentionally preserved even on success** because IPv6, network-adapter, PnP-device, service, DNS and power changes remain active and require a working rollback path. Run `Disable-VainConnectivity.ps1 -Restore`; the active snapshot is archived only after every restore action succeeds. On a warning/failure exit, transient files and logs are removed but recovery state is retained. The runtime scripts under `%ProgramData%\Vain\Assets` and the active power-plan GUID marker are preserved for scheduled tasks and future VAIN updates. Windows Event Logs, Volume Shadow Copies, PerfLogs, inetpub and unrelated Windows Temp content are preserved.
- The finalizer stores runtime assets under `%ProgramData%\Vain\Assets` rather than executing helpers from the repository directory. It creates a unique staging directory under `%ProgramData%\Vain\Staging`, protects runtime and staging paths with verified ACLs (Administrators/SYSTEM write; standard Users read/execute only), rejects reparse-point directories, and stages updater/viewer downloads inside that protected directory. Required assets are fetched from immutable revisions, Git-blob verified, and only then promoted. **The canonical `vain.pow` source is `flashhez/Vain-Playbook/Executables/vain.pow` at the pinned Playbook commit**, not a copy from this repository; it is downloaded directly from that upstream URL and separately blob-verified before import. VainUpdater is pinned to the immutable Vain Tools 2.0.8 repository commit. After the updater runs, the finalizer reconciles the complete **35-file** payload directly from that same immutable commit: Vain Tools, Toolbox, Governor, Start, Shell libraries, WinUI/runtime DLLs, PRI/MUI resources, the license and third-party notices. Every source component is Git-blob verified before installation, and every installed component is verified again before later stages use it, preventing mutable upstream `main` from leaving a partial or mixed-version installation.
- The finalizer returns exit code 0 when all reported stages succeed, 2 when optional package/performance-counter/connectivity or cleanup stages report warnings, and 1 on a fatal error. A clean successful run purges the VAIN power-plan export and gaming-profile snapshots, but deliberately retains the active connectivity snapshot and its restore archives until the user runs the connectivity restore command; warning/failure runs retain all recovery state.
- Run from a normal desktop session and approve UAC with the intended user account. Some registry or device settings can be rejected by Windows on particular builds or protected devices; the helper reports failures where possible. GitHub Actions performs Windows PowerShell parsing and contract tests, but no full live run against your Windows installation or hardware has been performed in this session.



#### VAIN gaming profile, calibrated timer resolution and kernel-symbol audit

The state-backed VAIN profile is applied at finalization stage 12/18 by [Apply-VainGamingProfile.ps1](Executables/Apply-VainGamingProfile.ps1). It snapshots every registry value it changes and the previous definitions of its scheduled tasks under %ProgramData%\Vain\GamingProfile\state.json. Missing registry paths are created through the Windows Registry provider before the helper opens the exact hive-relative key with write access; each registry write is read back with its value type and data checked before it is treated as successful. Failed writes include the affected path, exception type and HRESULT to distinguish invalid paths from access-denied or protected-key failures. DWORD values are compared as unsigned 32-bit bit patterns, including the Vain Tools taskbar color value `0x80000000`. The state schema records AppliedAt and Warnings explicitly, and also adds those properties when loading older state files that predate them, so final metadata updates remain compatible with existing snapshots.

- **VAIN OLED palette:** the pinned Playbook `12-finalize.yml` values are applied exactly (`VainTools\Theme\Palette=0` and `VainGovernor\Settings\Theme=0`), with Windows dark mode enabled. The upstream YAML publishes numeric selectors, not a symbolic `VAIN_OLED` name, so the finalizer does not guess another theme enum. The complete decision record is in [the Noverse win-config review](docs/VAIN-Noverse-Win-Config.md).
- **VAIN Governor / Thread Director:** the settings are ported from the pinned VAIN Playbook revision. The 34 listed game executables receive Thread Director mode 1 (Game), and 17 launcher/background executables receive mode 3 (Background). The complete upstream Vain Tools settings are applied, including `SelectedProfile=1` and `VainToolbox Theme=2`. The screenshot key uses the pinned Playbook values `HotkeyVk=83` and `HotkeyMods=12`. and Windows' Print Screen-to-Snipping Tool interception is disabled. The root ThreadDirector registry key is created; per-process rules remain under Profiles\1\Rules.
- **Window presentation preferences:** the selected reversible animation, minimize/maximize and Snap UI preferences are applied. Basic edge snapping remains enabled. DWM composition, MPO/independent flip, HAGS mode, FSO, per-game heap overrides and monitor-specific scaling are not forced or globally patched.
- **Processor power policy is preserved:** the helper does not force processor minimum/maximum to 100%, change boost mode or EPP, or unpark all cores. Existing VAIN/OEM AC/DC values and inherited CPMinCores/CPMaxCores settings remain in place. Thermal management and firmware limits are untouched.
- **Security and platform policy is preserved:** no BCD clock, HPET, TSC synchronization, Hyper-V, VBS, HVCI/Memory Integrity, Credential Guard, Secure Boot, Defender or UAC settings are changed. Windows Search, accessibility features, toast notifications and hardware power-management services are left alone by this gaming helper.
- **Dynamic timer-resolution task:** Task Scheduler registers \VAIN\VAIN Dynamic Timer Resolution for the current interactive user with highest privileges, hidden execution, and a logon trigger. The script [Invoke-VainDynamicTimerResolution.ps1](Executables/Invoke-VainDynamicTimerResolution.ps1) queries the kernel-supported timer range, then sweeps from the reported minimum through the next 1000 hns in 10-hns (1-microsecond) increments. It measures Sleep(1) mean latency and standard deviation after warm-up samples, caches the result by Windows build/UBR, CPU model and timer range, and prefers a higher interval when its measured score is within 0.01 ms of the best. Automatic calibration waits for AC power and pauses between candidates if AC is disconnected; the currently measured request is released before waiting. A manual -CalibrateOnly run is permitted on battery by explicit request. This is a per-machine measurement, not a hard-coded 5000 or 5070 hns recommendation. If another application already holds a tighter timer request or all candidates resolve to the same effective interval, the calibration records that condition and falls back without claiming a false optimum.
- **Gaming-only request lifetime:** after calibration, the task requests the selected resolution only while one of the listed VAIN games is the foreground process and the machine is on AC power. It releases its own request when focus changes, the PC switches to battery, or the task exits. It runs below normal process priority while monitoring and logs the effective value and transitions to TimerResolution.log. Calibration JSON and CSV are stored alongside the log. Recalibrate manually after a Windows update or hardware/firmware change with:

  ~~~powershell
  & "$env:ProgramData\Vain\Assets\Invoke-VainDynamicTimerResolution.ps1" -Recalibrate -CalibrateOnly
  ~~~
- **GlobalTimerResolutionRequests:** on Windows builds 20348 and later, the helper enables the setting required by the ZwTimerResolution source for global timer-resolution requests. Its previous value is captured and restored with the profile. The actual request remains process-owned and foreground-game gated.
- **MemDrain task:** Task Scheduler registers \VAIN\VAIN MemDrain Manual (Combine Memory) with highest privileges and hidden execution, but without a trigger. The companion [Invoke-VainMemDrain.ps1](Executables/Invoke-VainMemDrain.ps1) implements the source-equivalent -mcl / SystemCombinePhysicalMemoryInformation operation, enables the required SeProfileSingleProcessPrivilege in its own token and checks NTSTATUS. Run the task manually only when desired. It does not invoke -all, empty working sets, flush modified pages or purge standby lists; no periodic memory purge is installed.
- **PawnIO relationship:** PawnIO is a controlled hardware-I/O/MSR driver and does not expose the Windows system timer-resolution request API. The timer task calls ntdll ZwQueryTimerResolution/ZwSetTimerResolution directly; it works alongside PawnIO and does not need PawnIO to be installed. PawnIO modules should remain CPU-vendor/model-specific, signed and allowlisted. Arbitrary MSR writes are not part of this timer profile.
- **Kernel offsets and source review:** [Inspect-VainKernelSymbols.js](Executables/Inspect-VainKernelSymbols.js) is a read-only WinDbg JavaScript helper. Load matching Microsoft public symbols with .symfix C:\Symbols and .reload /f nt; record vertarget, lmvm nt and !lmi nt, then call .scriptload followed by dx @$scriptContents.inspectSymbols() or the vainksymbols alias. It reports resolvable public/private symbol addresses and RVAs relative to the loaded nt image, plus dt layouts for _KTHREAD, _KPRCB, _KPROCESS, _EPROCESS, _ETHREAD, _KTIMER, _KDPC, _KINTERRUPT and _DISPATCHER_HEADER. Unavailable private symbols and structure fields are reported as unavailable. Every RVA/layout is valid only for the exact ntoskrnl image/PDB identity in the report. It does not modify memory.
- **Hyyote source findings:** the PC-Tuningnew research documents machine-dependent Sleep(1) precision results and why timer sweet spots differ; those findings inform the calibration rather than a universal constant. AutoGpuAffinity applies static single-CPU interrupt-affinity masks and restarts the display driver, so this conversion does not copy its affinity write. The files- kernel patch.js overwrites core kernel routines with RET bytes, and Usage and personal settings.txt writes directly to private timer/scheduler/hypervisor globals; none of those writes are automated. HPET/TSC/clock and broad MSR changes remain unchanged pending measured, exact-platform evidence.
- **Kernel debugging workflow:** use matching symbols for the target system. RVAs and private data layouts move between kernel builds; never transplant a symbol address from a different ntoskrnl/PDB version. This helper is for inspection and offset verification, not patching.

**Restore the VAIN gaming profile:** run from an elevated PowerShell session belonging to the intended Windows user:

~~~powershell
& "$env:ProgramData\Vain\Assets\Apply-VainGamingProfile.ps1" -Restore
~~~

Restoration returns the saved registry values and restores any scheduled tasks that existed before this profile. The timer watcher is stopped and its process-owned request released. The original state file remains available for audit. The helper deliberately leaves processor power policy, core parking, BCD timer settings, Hyper-V/VBS and hardware-driver configuration unchanged.

**Source review and limitations:** [PawnIO](https://github.com/namazso/PawnIO), [PawnIO.Modules](https://github.com/namazso/PawnIO.Modules), [LuSlower/MemDrain](https://github.com/LuSlower/MemDrain), [LuSlower/ZwTimerResolution](https://github.com/LuSlower/ZwTimerResolution), [Hyyote/ZwTimerResolution](https://github.com/Hyyote/ZwTimerResolution), [Hyyote/In-depth-Windows-tweaking](https://github.com/Hyyote/In-depth-Windows-tweaking), [Hyyote/PC-Tuningnew](https://github.com/Hyyote/PC-Tuningnew), [Hyyote/AutoGpuAffinity](https://github.com/Hyyote/AutoGpuAffinity), and [Hyyote/files-](https://github.com/Hyyote/files-), [vex02912/Win11Src](https://github.com/vex02912/Win11Src), [vex02912/windows-nt5](https://github.com/vex02912/windows-nt5), and [vex02912/Ultimate-Windows-Optimization-Guide](https://github.com/vex02912/Ultimate-Windows-Optimization-Guide) were reviewed. PawnIO is licensed GPL-2.0-or-later with a stated exception for independent modules communicating through its IOCTL interface; Pawn modules themselves must comply with its licensing terms. The WinDbg kernel helper does not copy or execute the upstream patcher. The Win11Src repository is a partial reconstruction/resource extraction rather than complete authoritative Windows 11 kernel source; windows-nt5 contains Windows XP/Server 2003-era material and is not a Windows 10/11 offset source. The Ultimate Windows Optimization Guide includes conflicting/anecdotal BCD, HPET, TSC and TCP recommendations; no blanket boot-clock/network changes are copied into this profile.

#### Final WLAN/WAN/Bluetooth lockdown

The finalization batch now runs `Executables/Disable-VainConnectivity.ps1` as stage **19/19**, after the installers, VainViewer download, shortcuts, scheduled-task registration, and Vain Tools launch are complete.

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

**Connectivity warning:** this final stage will disconnect Wi-Fi, Bluetooth networking, cellular broadband and WAN Miniport/VPN connections. Do not run it through a remote session that depends on one of those links. A wired adapter remains enabled by design; a Thunderbolt/USB4 dock may also carry displays, storage and Ethernet.

- The state-backed helper disables matched optional PnP instances for Wi-Fi/WAN/Bluetooth, Smart Card readers, cameras, microphones, Thunderbolt/USB4, Intel Display Audio, printers, SD readers, RDP/RemoteFX/RDP bus devices and Hyper-V integration devices. It also stops/disables dedicated Smart Card (`SCardSvr`, `ScDeviceEnum`, `SCPolicySvc`), Remote Desktop (`TermService`, `SessionEnv`, `UmRdpService`), Bluetooth, `vmic*`, `DiagTrack` and `dmwappushservice` services. It preserves driver packages and does not globally disable shared driver services.
- For active physical Ethernet adapters left enabled, it enables the DHCP Client service and IPv4 DHCP, sets DNS to `94.140.14.14` and `94.140.14.15`, disables NetBIOS over TCP/IP and enables DNS address/suffix registration. It snapshots IPv4 DHCP/static addresses, masks, gateways, DNS, NetBIOS and DNS-registration state. `-Restore` reconstructs those settings. `UseSuffixWhenRegistering` uses an existing connection-specific DNS suffix; it does not invent or change the computer's primary DNS suffix. Windows IP forwarding (`IPEnableRouter`) is left unchanged.

- **IPv6 lockdown:** the helper snapshots and applies `HKLM\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters\DisabledComponents=0xFF` (DWORD), plus the documented machine policy values `6to4_State=Disabled`, `ISATAP_State=Disabled`, `Teredo_State=Disabled`, and `IPHTTPS_ClientState=Disabled`. It reads each value back and fails the strict IPv6 stage if a write or verification fails; on failure it attempts to restore the complete original IPv6 registry snapshot. `0xFF` disables IPv6 on native and tunnel interfaces and changes address-selection preference to IPv4. **A restart is required** before the mask takes full effect. Microsoft notes that IPv6 cannot be completely removed because Windows uses it internally (including loopback), and warns that `0xFF` can break Routing and Remote Access. This is an intentionally aggressive compatibility trade-off, not a general Microsoft recommendation.
- **Kernel/service safety boundary:** the helper does not disable, delete or unbind `Tcpip6.sys`, the `Tcpip6` driver service, the IP Helper (`iphlpsvc`) service, NDIS, DHCP, DNS, Base Filtering Engine, Windows Defender Firewall or other shared core networking infrastructure. These are dependencies of Windows networking and security; the documented registry mask and transition-technology policies are the supported enforcement layer. It does not remove driver packages or attempt undocumented kernel/registry patches.
- **Rollback retention:** the final cleanup removes VAIN logs, caches and temporary staging but deliberately retains `%ProgramData%\Vain\ConnectivityLockdown\state.json` and restore archives after a successful run. That snapshot contains the prior IPv6 policy, adapter/PnP, service, DNS and power configuration. Run the restore command above to return those values and devices to their original state; the snapshot is archived only when restoration completes without errors.
- When the adapter driver exposes them, supported NetAdapter controls disable DeviceSleepOnDisconnect, SelectiveSuspend and D0 packet coalescing, and enable RSS if it was disabled. The original property values and RSS state are saved for `-Restore`. Wake-on-LAN settings and unrelated offloads are preserved. Drivers that do not expose these properties are logged and left unchanged.
- The helper sets the active plan's AC/DC automatic standby timeout to Never and disables hibernation (which also disables hybrid sleep and Fast Startup). It records the previous timeouts and whether `hiberfil.sys` existed; `-Restore` restores the captured state. If powercfg output cannot be parsed on a localized Windows build, the helper leaves sleep settings unchanged rather than guessing.
- Reversible privacy/Explorer settings include diagnostic telemetry policy, Windows Error Reporting/AppCompat inventory, tailored experiences, battery energy estimation telemetry, window/taskbar animations, transparency, and visibility of file extensions/hidden files. Windows edition, policy precedence and OS servicing can still override or ignore telemetry policies; this does not remove every OS diagnostic signal. Disabling energy estimation can affect battery energy-use reporting.
- **Driver safety boundary:** ACPI/thermal (`acpipagr`, `acpidev`, `acpipmi`, `acpitime`, `acpiex`, `wmiacpi`), Intel DPTF/ESIF/HECI/PMAX, battery/charging (`battc`, `cmbatt`, `ucmucsiacpiclient`), MMCSS, `compositebus`, `umbus`, Hyper-V core `vid` and NDIS virtual networking remain enabled. `SoftwareComponent` devices are not blanket-disabled. The helper also does not force-disable kernel services identified only by names such as `fn.sys`, `litsdrv.sys`, `SmartStandbyComponent`, `gpuenergydrv.sys` or `telemetry.sys`; their role, hardware binding and boot/start dependencies must be identified on the target machine before changing them. Disabling platform-critical drivers can remove thermal control, charging, device enumeration, multimedia scheduling, virtualization or networking dependencies.
- **Security boundary:** Windows Defender Firewall, Base Filtering Engine, Defender/antimalware, Code Integrity, Secure Boot, UAC and SmartScreen remain enabled. RDP and Remote Assistance accept paths are disabled through their specific policy values and dedicated services; the firewall service is preserved.
- Microsoft IPv6 references: [Configure IPv6 for advanced users](https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/configure-ipv6-in-windows) documents the `DisabledComponents=0xFF` maximum mask, the mandatory internal IPv6/loopback behavior, reboot requirement, 6to4/ISATAP/Teredo transition policies, and the Routing and Remote Access caveat; [ADMX_tcpip Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-tcpip) documents the `6to4_State`, `ISATAP_State`, `Teredo_State` and `IPHTTPS_ClientState` policy names and registry mappings.
- Noverse references reviewed: [Timer Coalescing](https://noverse.dev/docs/win-config/power/timer-coalescing/), [Power Values](https://noverse.dev/docs/win-config/power/power-values/), [PnP Device Values](https://noverse.dev/docs/win-config/power/pnp-device-values/), [xHCI IMOD](https://noverse.dev/docs/win-config/power/xhci-imod/), [Energy Estimation](https://noverse.dev/docs/win-config/power/energy-estimation/), [NIC Power Savings](https://noverse.dev/docs/win-config/power/nic-power-savings/), [Hibernation](https://noverse.dev/docs/win-config/power/hibernation/), [Privacy](https://noverse.dev/docs/win-config/privacy), [Explorer Options](https://noverse.dev/docs/win-config/visibility/explorer-options/), [System](https://noverse.dev/docs/win-config/system/), [Windows Firewall](https://noverse.dev/docs/win-config/security/windows-firewall/) and [Peripherals](https://noverse.dev/docs/win-config/peripheral/). Some pages describe build- or device-specific findings. The helper uses supported PnP, WMI, NetAdapter, DNS and powercfg interfaces instead of blindly writing undocumented timer/interrupt/driver values. The Noverse system/performance review also covers MMCSS, timer expiration, DWM presentation, Game Mode, HAGS, heap type, memory compression, page combining, QoS/power values, NVIDIA profiles, RSS, interrupt moderation and interrupt affinity; hardware-specific or speculative overrides remain research-only. Broad TCP/UDP registry tweaks and direct xHCI IMOD register writes are deliberately not applied.

#### Finalization reliability and driver/compression behavior

- Power-plan handling is deliberately direct. The finalizer verifies the pinned upstream `flashhez/Vain-Playbook` `vain.pow` Git-blob SHA-1, stages a byte-identical copy under `%ProgramData%\Vain\PowerPlanImports`, and passes that file straight to native 64-bit `powercfg.exe` as `powercfg /import FILE NEW-GUID`. It does not mount or rewrite the `.pow` hive, enumerate/filter local `PowerSettings` definitions, or normalize settings. After a successful import it names the scheme `VAIN Playbook`, runs `powercfg /setactive NEW-GUID`, and confirms the active GUID with `powercfg /getactivescheme`. A marker at `%ProgramData%\Vain\PowerPlanImports\active-vain-guid.txt` records the installed VAIN scheme. Only after activation and successful marker write does it delete the previous VAIN scheme when the marker or a known legacy GUID identifies it, when exactly one VAIN candidate exists, or when the previously active scheme uniquely identifies one of multiple VAIN candidates. Otherwise ambiguous VAIN-looking schemes are preserved. Balanced, OEM and unrelated custom schemes are never selected for deletion. If import succeeds but a later activation/marker step fails, the previous active scheme is restored and only the newly imported GUID is removed. If import fails, the helper does not assume the requested GUID exists: it removes a partial scheme only when `powercfg /list` confirms that exact GUID. For `ERROR_KEY_DELETED` (`0x3FA`, Win32 1018), it issues no further powercfg rollback command against the stale registry state and directs the user to restart Windows to release the outstanding registry-key handles. Microsoft defines this error as an operation on a registry key marked for deletion; an open handle remains invalid even if a new key is later created with the same name ([error code](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--1000-1299-), [Microsoft explanation](https://devblogs.microsoft.com/oldnewthing/20240821-46/?p=110160)). The original verified `.pow` remains unchanged. Windows itself decides whether the imported settings are supported; native `powercfg` errors are reported and cause the finalizer to stop. See Microsoft's [`powercfg /import`, `/setactive`, and `/getactivescheme` documentation](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/powercfg-command-line-options).
- PowerShell confirmation prompts are disabled for the helper's scripted operations. Start-menu CloudStore cleanup explicitly uses recursive, forced, noninteractive deletion, fixing the previous child-key confirmation prompt.
- Lock-screen conversion selects the one-parameter WinRT `AsTask` overloads and supplies explicit one-element argument arrays, avoiding reflection parameter-count mismatches.
- MobSync disablement now uses a temporary local-Administrators-only permission grant, attempts the rename, and restores the original owner plus inherited ACL on the renamed file. It deliberately does **not** grant `Everyone` full control, which would expose a Windows system binary to modification by every local account. Windows Resource Protection or an in-use file can still prevent the rename.
- Driver handling removes only `Zone.Identifier` (Mark-of-the-Web) metadata from driver package files already in the Windows driver locations. It does not force-load drivers, disable signature enforcement, turn off kernel Code Integrity, or bypass the vulnerable-driver blocklist. A driver rejected by Windows needs a compatible, properly signed vendor package.
- The script enables Windows `CompactOS:always`, the supported OS-aware method for compressing Windows binaries. It does not recursively force LZX compression over protected system files; that can interfere with servicing, updates, boot and performance. CompactOS status is queried after the operation.





## Windows Search, Media Player and Notepad removal

The VAIN finalizer includes an optional-component cleanup stage for the current Windows image and interactive user. It targets the following separate Windows component identities rather than deleting broad system directories by name:

| Component | Removal path |
|---|---|
| Windows Search engine | Disables the `SearchEngine-Client-Package` optional feature when present, stops and disables the `WSearch` service, and deletes the Search data/index directory after stopping the indexer processes. |
| Windows Media Player Legacy | Disables the `WindowsMediaPlayer` optional feature and the `Media.WindowsMediaPlayer~~~~0.0.12.0` capability when the image exposes them. DISM is asked to remove the optional-feature payload where supported. |
| Modern Media Player app | Removes current-user registrations for `Microsoft.ZuneMusic` and `Microsoft.WindowsMediaPlayer` when installed. |
| Classic Notepad | Removes the `Microsoft.Windows.Notepad~~~~0.0.1.0` and `Microsoft.Windows.Notepad.System~~~~0.0.1.0` Features-on-Demand capabilities when present. |
| Store Notepad | Removes the current-user `Microsoft.WindowsNotepad` app registration when installed. |

### Data retention and restoration

- Before removal, the helper writes a versioned state file under `%ProgramData%\\Vain\\WindowsSearch\\state.json`, including the original Windows Search service startup and running state, optional-feature/capability states, app package identities and per-app data locations.
- The Windows Search index database is a disposable cache. The full `%ProgramData%\\Microsoft\\Search\\Data` directory is deleted after the service and indexer processes are stopped. Restore recreates an empty data root; Windows rebuilds the index from the underlying sources. The previous index database is not retained, so the rollback does not restore the old index contents.
- Notepad and Media Player app-data folders are moved into the protected `%ProgramData%\\Vain\\WindowsSearch\\ComponentDataBackups` archive before their current-user app registrations are removed. Restore re-registers the app when its package source is still staged and puts its saved app data back. Newly generated app data is moved into a separate retained archive rather than overwritten.
- The state and app-data backup directories are protected for Administrators and SYSTEM. A pending DISM operation returns a warning exit code and retains the snapshot; restart Windows before running Restore.
- The helper removes UWP registrations for the current interactive user. **Provisioned AppX packages are deliberately retained** so that Windows keeps a repair/re-registration source and new user profiles may still receive those apps. This is not a permanent deprovisioning policy for every user on the image.
- If a Windows build does not expose a named optional feature or capability, that target is reported as absent and the remaining supported targets continue. If DISM refuses payload removal, the helper attempts a normal feature disable and reports that the payload was retained.
- The Start/Search shell surface may still be visible. This cleanup removes the Search engine/indexing component, not shared Explorer shell code, shared Windows libraries or unrelated Settings UI.

### Safety boundary

The helper does not delete personal files or Windows system binaries. Personal Documents, Downloads, Pictures, Music or Videos; Windows known-folder libraries; WindowsApps; WinSxS; shared shell DLLs; protected binaries such as SearchIndexer; driver packages; or other unrelated Windows components. It does not recursively purge user profiles, AppRepository, component-store files or broad AppX package families. Shared Windows libraries are not unique to one application and must not be deleted manually.

After applying, use **Restore → Windows Search/media-player/Notepad** through the unified VAIN menu. This restores the captured service, feature, capability, app registration and app-data state where Windows still has the required package source. Search will create a fresh index rather than restoring the removed cache.

Microsoft references: [Features on Demand](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/features-on-demand-non-language-fod), [Add or remove Windows features](https://learn.microsoft.com/en-us/windows/client-management/client-tools/add-remove-hide-features), [Add-AppxPackage](https://learn.microsoft.com/en-us/powershell/module/appx/add-appxpackage), and [Windows Media Player feature configuration](https://learn.microsoft.com/en-us/windows-server/remote/remote-desktop-services/remote-desktop-services-vdi-optimize-configuration).

## Guided AME-free VAIN entry point

- [Vain-12-Finalize.bat](Vain-12-Finalize.bat) is the **single unified entry point**. It owns the guided Apply / Restore / Exit menu, requests Administrator elevation only after an action is selected, carries that action through UAC relaunch, and runs the native Batch/PowerShell workflow.
- **Apply** runs the 19-stage VAIN finalization sequence from the same file: pinned asset/profile staging and verification, selected supported configuration, application setup, Vain Tools installation and verification, scheduled-task setup, scoped cleanup, stage 18 Windows Search/media-player/Notepad component cleanup, and stage 19 connectivity lockdown.
- **Restore state retention:** cleanup removes generated logs, temporary files, installer caches, and staging data, but it deliberately does not pass `-PurgeRollbackState`. The gaming and connectivity snapshots needed by the Restore menu remain available after a successful Apply; the gaming-profile and connectivity snapshots are preserved separately from the Windows component snapshot; the Windows Search/media-player/Notepad component snapshot is retained separately.
- [Flash-Vain-MaxPerformance.bat](Flash-Vain-MaxPerformance.bat) is retained only as a compatibility forwarder. It passes any command-line action to `Vain-12-Finalize.bat` and returns the finalizer's exit code; it contains no separate menu or setup implementation.
- **AME-free:** no AME Wizard, `.apbx` package, or `playbook.conf` runtime is required. This is a native Batch/PowerShell workflow. Upstream files are source references and verified assets; they are not blindly executed as a complete profile.
- **Restore** attempts the saved gaming-profile, connectivity and Windows component restores independently, even when one fails. It first uses the protected runtime helpers under `%ProgramData%\Vain\Assets`, then falls back to the adjacent `Executables` directory. It reports failure and retains state for retry. It restores only those saved gaming, connectivity and Windows Search/media-player/Notepad snapshots; it does not uninstall applications or reverse every general Windows, OEM, file-association, or power-plan change.
- **Scope:** this remains a selected supported conversion, not a one-to-one execution of all 13 upstream profiles. The finalizer intentionally preserves Windows servicing, Defender, UAC, core networking/firewall services, security mitigations, and critical drivers. It does not mass-disable Windows scheduled tasks or remove broad sets of Windows/AppX packages.
- **Connectivity warning:** the last Apply stage can disable Wi-Fi, Bluetooth, cellular and WAN/VPN connectivity. Ordinary wired Ethernet is preserved by the connectivity helper. Do not run it over a remote connection that depends on a link being disabled.
- **Validation:** run `python -m unittest discover -s tests -v` from the repository root. CI parses the PowerShell helpers with Windows PowerShell, verifies the pinned VAIN assets, checks the read-only WinDbg JavaScript, and runs the contract suite. Static/CI validation does not replace testing on the target Windows build and hardware.
