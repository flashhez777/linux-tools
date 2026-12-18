# FLASH — Windows Update Disable Policies

This package applies a reversible, machine-wide Windows Update restriction profile for a personally managed Windows 10/11 PC. It is intentionally separate from the repository's Windows Update enablement tools.

> **Security warning:** This profile blocks Windows Update scan/download/install access and automatic servicing while its policies are effective. That includes monthly cumulative security updates and feature updates. Leaving a PC unpatched increases exposure to vulnerabilities, reliability issues, and compatibility problems. Do not use this as a permanent security posture. Restore the saved registry state before installing Windows updates.

## What the profile changes

| Area | Policy / setting | Result |
|---|---|---|
| Automatic Updates | `NoAutoUpdate=1`, `AUOptions=1` under `WindowsUpdate\AU` | Disables Automatic Updates. |
| Windows Update UI | `SetDisableUXWUAccess=1` | Removes user access to Windows Update scan, download, and install. |
| Windows Update internet | `DoNotConnectToWindowsUpdateInternetLocations=1` | Blocks Windows Update from connecting to public Windows Update Internet locations where this policy is supported. |
| Legacy Windows Update access | `DisableWindowsUpdateAccess=1` | Applies the legacy Windows Update access restriction described in Microsoft's Windows connectivity guidance. |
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

The engine also removes stale update-source and preview-channel values written by this repository's enablement package, including the four `SetPolicyDrivenUpdateSourceFor*` selectors and `BranchReadinessLevel`. It also removes a previously registered Microsoft Update service when present; its original registration state is saved in the manifest and restored during rollback. The `AllowMUUpdateService=0` policy alone does not remove a service that was already registered. These enablement values do not disable updates themselves and could conflict with this profile.

## Apply

Run `Disable-Windows-Update-Policies.bat` as Administrator. The launcher calls `WindowsUpdateDisablePolicyEngine.ps1`, which:

1. Checks for domain join, Entra ID join, and existing WSUS configuration. If detected, it exits with code `3` without changing the registry.
2. Exports the affected registry trees before writing anything.
3. Applies the policies and verifies critical values by reading them back.
4. Automatically attempts to restore the saved snapshot if application or verification fails.
5. Writes a log and a PowerShell transcript under `%ProgramData%\FLASH\WindowsUpdateDisable`.

The tool is safe to run again after its own successful application. It does not create startup tasks, scheduled re-apply tasks, services, service triggers, or background persistence.

## Restore

Run `Restore-Windows-Update-Disable-Policies.bat` as Administrator. It restores the newest snapshot by default; when multiple snapshots are available, choose one from the displayed list. The original state of each affected registry tree, including whether the tree existed, is restored from its export. The snapshot also records whether Microsoft Update was registered and restores that state when known.

Backups are kept under:

`%ProgramData%\FLASH\WindowsUpdateDisable\Backups`

To restore a specific backup from an elevated PowerShell prompt:

```powershell
.\WindowsUpdateDisablePolicyEngine.ps1 -Mode Restore -BackupId 20261218_010203_456
```

Use the actual directory name under `Backups` in place of the example identifier.

## Direct registry import

`Disable.Automatic.Updates.reg` contains the same principal policy values for manual import. Directly importing it bypasses the engine's managed-device check, backups, read-back verification, automatic rollback, and Microsoft Update COM-service unregister/restore handling. Prefer the BAT launcher.

## Deliberate non-actions and limitations

- The tool does **not** disable `wuauserv`, `UsoSvc`, `WaaSMedicSvc`, `BITS`, Cryptographic Services, or other Windows servicing services.
- It does **not** disable or delete Update Orchestrator, Windows Update, maintenance, or repair scheduled tasks.
- It does **not** change service ACLs, take ownership of system files, tamper with Windows Update Medic, or install a task that repeatedly reapplies registry values.
- Group Policy, Intune/MDM, domain policy, Windows edition, and later feature upgrades can override or ignore local policy-backed registry values. A managed device must be changed through its management authority.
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

## Files

- `Disable-Windows-Update-Policies.bat` — elevated launcher.
- `WindowsUpdateDisablePolicyEngine.ps1` — managed-device guard, snapshot, apply, verification, logging, and restore engine.
- `Disable.Automatic.Updates.reg` — direct-import alternative; no backup or guard.
- `Restore-Windows-Update-Disable-Policies.bat` — rollback launcher.
- `tests/test_windows_update_disable.py` — static policy-contract tests; run with `python -m unittest discover -s tests -v`.
