# FLASH — Windows Update Disable Policies

This package applies a reversible, machine-wide Windows Update restriction profile for a personally managed Windows 10/11 PC. It is intentionally separate from the repository's Windows Update enablement tools.

> **Security warning:** `NoAutoUpdate=1` disables Automatic Updates while the policy is effective, so normal automatic delivery of monthly security and feature updates is suspended. The other settings restrict supported user-facing Windows Update access. This is not a service kill switch and is not a guarantee that every Windows servicing, API, repair, Defender, or component-specific update path is blocked. Leaving a PC unpatched increases exposure to vulnerabilities, reliability issues, and compatibility problems. Do not use this as a permanent security posture. Restore the saved registry state before installing Windows updates.

## What the profile changes

The engine applies two enforcement layers:

1. Windows policy values disable Automatic Updates and restrict Windows Update UX and related update sources.
2. Windows Defender Firewall outbound block rules are created for the Windows Update service identities listed below. These are service-scoped filters on `svchost.exe`, rather than process-wide blocks on the shared host binary.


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

### Service-scoped outbound network restrictions

For each service present on the PC, the engine creates a local Windows Firewall outbound block rule:

| Service | Purpose of restriction | Important scope |
|---|---|---|
| `wuauserv` | Blocks outbound traffic from Windows Update service identity. | Core Windows Update network path. |
| `UsoSvc` | Blocks outbound traffic from Update Orchestrator. | Does not disable the orchestrator service or its scheduled tasks. |
| `WaaSMedicSvc` | Blocks outbound traffic from Windows Update Medic. | Does not disable Medic repair or protected service startup. |
| `BITS` | Blocks outbound traffic from Background Intelligent Transfer Service. | **Affects every application using BITS**, not only Windows Update. |
| `DoSvc` | Blocks outbound traffic from Delivery Optimization. | Can affect other Microsoft content transfers that use Delivery Optimization. |

The rules are named `FLASH-WU-Block-<service>-Outbound`, verified after creation, and listed in the backup manifest. Restore removes only those exact local rules whose ownership description matches this tool. Existing rules with a reserved name but a different description are never overwritten. Services that are not installed are skipped; the core `wuauserv` service must exist or the operation aborts before changing registry policy.

These rules block outbound traffic generated by those service identities; they do **not** prevent the services from starting or stop a DLL from being loaded. Windows Firewall must be enabled for the relevant network profile, and Group Policy or another firewall product can override local rules. The engine reports disabled firewall profiles but does not enable the firewall or change global firewall configuration.

**Collateral impact:** BITS and Delivery Optimization are shared Windows services. Blocking their network traffic can break downloads performed by unrelated software using those services. This profile does not block Cryptographic Services (`CryptSvc`) or Windows Modules Installer (`TrustedInstaller`), because they support certificate validation, program installation, component servicing, and recovery.

The engine also removes stale update-source and preview-channel values written by this repository's enablement package, including the four `SetPolicyDrivenUpdateSourceFor*` selectors and `BranchReadinessLevel`. It also removes a previously registered Microsoft Update service when present; its original registration state is saved in the manifest and restored during rollback. The `AllowMUUpdateService=0` policy alone does not remove a service that was already registered. These enablement values do not disable updates themselves and could conflict with this profile. The `DoNotConnectToWindowsUpdateInternetLocations` policy is retained for compatibility with the documented intranet-update scenario, but it does not independently block public Windows Update traffic on an ordinary unmanaged PC with no intranet update service configured.

## Apply

Run `Disable-Windows-Update-Policies.bat` as Administrator. The launcher calls `WindowsUpdateDisablePolicyEngine.ps1`, which:

1. Checks for domain join, Entra ID join, and existing WSUS configuration. If detected, it exits with code `3` without changing the registry.
2. Exports the affected registry trees before writing anything.
3. Applies the policies and verifies critical values by reading them back.
4. Automatically attempts to restore the saved snapshot if application or verification fails.
5. Writes a log and a PowerShell transcript under `%ProgramData%\FLASH\WindowsUpdateDisable`.

The tool can be run again after its own successful application, but each run creates a new timestamped snapshot. It does not create startup tasks, scheduled re-apply tasks, services, service triggers, or background persistence. Each new snapshot also records the exact firewall rules managed by that run.

## Restore

Run `Restore-Windows-Update-Disable-Policies.bat` as Administrator. It restores the newest snapshot by default; when multiple snapshots are available, choose one from the displayed list. The original state of each affected registry tree, including whether the tree existed, is restored from its export. The snapshot also records whether Microsoft Update was registered and restores that state when known. For snapshots created by the enforcement version, Restore also removes the exact FLASH service-scoped outbound firewall rules recorded in that manifest. Older snapshots without firewall metadata remain supported.

Backups are kept under:

`%ProgramData%\FLASH\WindowsUpdateDisable\Backups`

To restore a specific backup from an elevated PowerShell prompt:

```powershell
.\WindowsUpdateDisablePolicyEngine.ps1 -Mode Restore -BackupId 20261218_010203_456
```

Use the actual directory name under `Backups` in place of the example identifier.

## Direct registry import

`Disable.Automatic.Updates.reg` contains the same principal policy values for manual import. Directly importing it bypasses the engine's managed-device check, backups, firewall enforcement, read-back verification, automatic rollback, and Microsoft Update COM-service unregister/restore handling. The REG file is policy-only. Prefer the BAT launcher for the full profile. Prefer the BAT launcher.

## Deliberate non-actions and limitations

- The tool does **not** disable service startup for `wuauserv`, `UsoSvc`, `WaaSMedicSvc`, `BITS`, or `DoSvc`. Instead, it blocks outbound traffic for those service identities with reversible firewall rules. It does not disable Cryptographic Services or Windows Modules Installer.
- It does **not** disable or delete Update Orchestrator, Windows Update, maintenance, or repair scheduled tasks.
- It does **not** change service ACLs, take ownership of system files, tamper with Windows Update Medic, or install a task that repeatedly reapplies registry values.
- It does not block DLL loading or executable launch. It does **not** deny execution of `.exe` files or loading of `.dll` files. There is no safe universal deny list for Windows Update binaries: Windows components share system hosts and libraries. Microsoft AppLocker DLL enforcement requires allow rules for every DLL used by every allowed application, including Windows system files, and checks each DLL load. A deny policy for guessed update DLLs can break unrelated Windows components and recovery.
- Firewall restrictions are outbound-network controls, not a guarantee that every local update API, servicing operation, offline package install, repair action, or third-party updater is disabled. Local firewall rules may be superseded by domain/MDM policy or another firewall product.
- BITS and Delivery Optimization are shared services. Blocking their outbound traffic can disrupt non-update applications that depend on them.


- The tool does **not** disable `wuauserv`, `UsoSvc`, `WaaSMedicSvc`, `BITS`, Cryptographic Services, or other Windows servicing services.
- It does **not** disable or delete Update Orchestrator, Windows Update, maintenance, or repair scheduled tasks.
- It does **not** change service ACLs, take ownership of system files, tamper with Windows Update Medic, or install a task that repeatedly reapplies registry values.
- Group Policy, Intune/MDM, domain policy, Windows edition, and later feature upgrades can override or ignore local policy-backed registry values. A managed device must be changed through its management authority.
- Microsoft documents that `SetDisableUXWUAccess` only removes the user-facing Check for updates option; background scans, downloads, and installations continue as otherwise configured. `NoAutoUpdate=1` disables Automatic Updates, but this package does not claim to block every servicing API or component-specific update path.
- Microsoft documents that `DoNotConnectToWindowsUpdateInternetLocations` applies only when the device is configured to use an intranet update service. This launcher skips devices with an existing WSUS configuration and does not create placeholder WSUS server values.
- The full set of policy values is not guaranteed to be enforced identically on every Windows edition/build. Microsoft documents some connectivity restrictions specifically for Enterprise and Server editions; Home editions may not honor every administrative-template policy.
- Disabling Windows Update can also prevent security servicing and can affect update experiences for components that share Windows Update infrastructure. Do not assume Microsoft Defender platform or intelligence updates will remain current; verify those update paths separately.
- Delivery Optimization `DownloadMode=0` only disables peer-to-peer transfer. It is not a Windows Update kill switch.
- Store auto-update policy is separate and may be ignored on some Store or Windows editions.

## Microsoft documentation

- [Manage additional Windows Update settings](https://learn.microsoft.com/en-us/windows/deployment/update/waas-wu-settings) — `NoAutoUpdate`, `AUOptions`, Configure Automatic Updates, and the Windows Update UX policies.
- [Update Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-update) — `AllowAutoUpdate`, `SetDisableUXWUAccess`, `SetDisablePauseUXAccess`, optional content, preview builds, and driver policy mappings.
- [Manage connections from Windows operating system components to Microsoft services](https://learn.microsoft.com/en-us/windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services) — Windows Update endpoint restriction guidance and security caveats.
- [ApplicationManagement Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-applicationmanagement) — Microsoft Store automatic app-update policy.
- [DeviceInstallation Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-deviceinstallation) — device metadata retrieval policy.
- [Delivery Optimization FAQ](https://learn.microsoft.com/en-us/windows/deployment/do/waas-delivery-optimization-faq) — download mode `0` disables peer-to-peer; it does not stop HTTP downloads.
- [New-NetFirewallRule](https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallrule) — service-specific firewall rule filter support.

## Files

- `Disable-Windows-Update-Policies.bat` — elevated launcher.
- `WindowsUpdateDisablePolicyEngine.ps1` — managed-device guard, snapshot, apply, verification, logging, and restore engine.
- `Disable.Automatic.Updates.reg` — direct-import alternative; no backup or guard.
- `Restore-Windows-Update-Disable-Policies.bat` — rollback launcher.
- `tests/test_windows_update_disable.py` — static policy-contract tests; run with `python -m unittest discover -s tests -v`.


### Missing-helper recovery

The disable and restore BAT launchers first look for `WindowsUpdateDisablePolicyEngine.ps1` beside the BAT. They verify the file against the SHA-256 digest pinned to the merged release. If it is absent or modified, they download the exact helper from the immutable Git commit over HTTPS with TLS 1.2, verify the SHA-256 digest before use, and cache it at `%ProgramData%\FLASH\Tools\WindowsUpdateDisablePolicyEngine.ps1`. A mismatched download is rejected. This also supports users who downloaded only a BAT file from GitHub instead of the full repository ZIP. The recovery path requires access to `raw.githubusercontent.com`; the full repository ZIP includes the helper and works without that download step.

## Deep component boundary and audit

The disable profile is policy- and firewall-based. It sets Configure Automatic Updates to Disabled (NoAutoUpdate=1), removes the supported Windows Update user scan UX, and blocks outbound traffic for the principal update-related service identities. It does not deny the execution of Windows system binaries or DLLs. There is no Microsoft-supported universal policy that blocks every Windows Update-related executable, service-hosted DLL, scheduled task, and servicing API while preserving normal Windows servicing and recovery.

Microsoft's service guidance for Windows IoT Enterprise classifies:
- wuauserv (Windows Update): OK to disable for the specialized IoT fixed-function service-optimization scenario.
- UsoSvc (Update Orchestrator): **Don't disable**; Windows Update and WSUS depend on it.
- WaaSMedicSvc (Windows Update Medic): **Don't disable**.
- BITS: disabling prevents dependent applications, including Windows Update, from automatically downloading data.
- CryptSvc: **Don't disable**; it supports signature verification, trusted root certificates and program installation.

These service recommendations are scoped to Windows IoT Enterprise and are not an automatic instruction to change services on Windows 11 Pro/Home. Microsoft's general Windows Update guidance recommends the Configure Automatic Updates policy instead of disabling the Windows Update service as the method for turning off automatic updates.

AppLocker DLL rules are not a safe substitute for service policy. Microsoft requires DLL allow rules for every DLL used by every allowed application, including Windows system files, and warns that the DLL collection can reduce performance. Denying service-hosted update DLLs can prevent svchost.exe service groups or other components from loading and can break repair/servicing. WDAC/App Control is a system-wide application-control platform, not a supported Windows Update kill switch.

### Read-only component inventory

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

### Microsoft references

- [Windows IoT Enterprise — OS updates](https://learn.microsoft.com/en-us/windows/iot/iot-enterprise/os-features/updates) — use Configure Automatic Updates policy to turn off automatic updates; disabling the service is no longer the general supported method.
- [Windows IoT Enterprise — system service guidance](https://learn.microsoft.com/en-us/windows/iot/iot-enterprise/optimize/services) — service-specific disable classifications for wuauserv, UsoSvc, WaaSMedicSvc, BITS and CryptSvc.
- [Update Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-Update) — AllowAutoUpdate=5 means turn off automatic updates; SetDisableUXWUAccess removes the Windows Update scan UX.
- [AppLocker DLL rules](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/applocker/dll-rules-in-applocker) — DLL allow-rule requirements and performance warning.
- [AppLocker rule collections](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/windows-defender-application-control/applocker/understanding-applocker-rule-collections) — compatibility implications of DLL blocking.
