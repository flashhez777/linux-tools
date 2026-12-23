# FLASH Windows Tools

![FLASH Windows Tools banner](assets/flash-windows-tools-banner.svg)

![Windows 10 and 11](https://img.shields.io/badge/Windows-10%20%2F%2011-8b9bff?style=for-the-badge&logo=windows11&logoColor=white)
![PowerShell](https://img.shields.io/badge/PowerShell-Automation-6ee7f9?style=for-the-badge&logo=powershell&logoColor=08111f)
![Batch](https://img.shields.io/badge/Native-Batch%20%2B%20PowerShell-d18cff?style=for-the-badge)
![Validation](https://img.shields.io/badge/Validation-Windows%20CI-8b9bff?style=for-the-badge&logo=githubactions&logoColor=white)

**A practical collection of Windows configuration tools, update profiles, native installers, performance helpers and state-aware recovery scripts.**

This README is the central documentation hub. It describes what each tool changes, its prerequisites, known trade-offs, verification steps and available rollback paths. Individual scripts and tests remain the source of truth for implementation details.

**FLASH profile palette:** `#080d1b` midnight navy | `#6ee7f9` cyan | `#8b9bff` periwinkle | `#d18cff` lavender.


**Quick access:** [IPv6 and automatic DHCP repair](#ipv6-and-automatic-dhcp-network-repair) | [Update profiles](#windows-update-and-insider-experimental-enabler) | [Telemetry](#windows-telemetry-and-privacy-controls) | [VAIN OEM apply/revert](#vain-oem-applyrevert-and-credits) | [FLASH Noir](#flash-noir-windows-shell-preset) | [Mr. Robot desktop](#flash-mr-robot-windows-desktop-preset) | [Display DPI](#flash-custom-display-dpi-override-70) | [Legacy media](#windows-legacy-media-and-directx-setup) | [Repository files](#repository-files) | [Tests](#tests)

> **Before applying system changes:** read the scope and rollback notes for the selected profile. The Windows Update enabler and shutdown profile are mutually exclusive. Restore the currently active update profile before applying the other.


## Contents

- [IPv6 and automatic DHCP network repair](#ipv6-and-automatic-dhcp-network-repair)
- [Windows Update and Insider Experimental enabler](#windows-update-and-insider-experimental-enabler)
- [Windows Update shutdown and restore profile](#windows-update-shutdown-and-restore-profile)
- [Windows telemetry and privacy controls](#windows-telemetry-and-privacy-controls)
- [VAIN OEM apply/revert and credits](#vain-oem-applyrevert-and-credits)
- [FLASH Noir Windows shell preset](#flash-noir-windows-shell-preset)
- [FLASH Mr. Robot Windows desktop preset](#flash-mr-robot-windows-desktop-preset)
- [FLASH custom display DPI override (70%)](#flash-custom-display-dpi-override-70)
- [Windows legacy media and DirectX setup](#windows-legacy-media-and-directx-setup)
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

## IPv6 and automatic DHCP network repair

The Enable-IPv6-Automatic-Network.bat launcher applies automatic IP and DNS configuration to every present, non-loopback adapter that exposes an IPv4 or IPv6 interface, including hidden and virtual TCP/IP adapters. Present extension/miniport devices with no TCP/IP interface are reported and skipped because NetTCPIP cannot configure them. It is designed for personally managed Windows 10/11 PCs.

### What it configures

- Enables the native IPv6 adapter binding (ms_tcpip6) wherever it is disabled.
- Checks the system-wide DisabledComponents IPv6 override. If Windows has a nonzero disable mask, the engine resets it to 0 so native IPv6 components are enabled. A Windows restart is required when this registry value is changed.
- Enables IPv4 DHCP on every present adapter, including adapters that already have DHCP enabled; explicitly removes manually assigned IPv4 addresses and manually managed default IPv4 gateway routes from both the active and persistent policy stores so stale static entries cannot survive an otherwise successful DHCP configuration or reappear after reboot.
- Enables IPv6 DHCPv6 managed-address and other-stateful configuration, plus Router Discovery. Router Advertisements allow SLAAC address configuration and supply the IPv6 default route; DHCPv6 can supply addresses and other settings when the router offers it.
- Enables Router Advertisement DNS (RDNSS/RFC 6106) on Windows 10 version 1709 and later, then resets each adapter's DNS server list to automatically supplied DHCPv4/DHCPv6/Router Advertisement DNS servers.
- Removes manually pinned global IPv6 addresses and manually managed IPv6 default routes from both active and persistent policy stores, while preserving IPv6 link-local addresses and router-advertised/DHCP routes. IPv4 cleanup is performed separately and removes only manual IPv4 addresses and manual default routes from both stores.
- Renews IPv4/IPv6 DHCP leases only on adapters currently reported as connected (`Up`), then flushes the DNS resolver cache. Disconnected virtual/WAN adapters are still configured but are not passed to `ipconfig /renew`, avoiding expected media-disconnected noise. It does not forcibly disable, re-enable or restart adapters.
- `--validate` performs read-only adapter discovery and reports each adapter's IPv6 binding state plus current IPv4/IPv6 DHCP state; it does not change networking settings.

### Important address-family distinction

IPv4 and IPv6 use different address formats and routing information. An IPv4 address, subnet mask and gateway **cannot be copied into IPv6**. The script configures IPv4 and IPv6 independently: DHCP supplies the IPv4 lease, while IPv6 uses DHCPv6 and/or SLAAC from Router Advertisements. IPv6 default gateways are learned from Router Advertisements rather than copied from the IPv4 gateway. The router and ISP must actually provide IPv6 service; enabling Windows IPv6 cannot create upstream IPv6 connectivity.

This enables the native Windows IPv6 stack and adapter bindings; it does not create custom 6to4, ISATAP or Teredo tunnel interfaces.

### Scope and cautions

The tool intentionally resets static IP and DNS configuration on all present adapters, including virtual and VPN adapters. Do not run it on a machine that depends on manually assigned addresses, gateways, DNS servers, or static IPv6 routes unless those settings can be replaced. Disconnected TCP/IP-capable adapters are configured for automatic operation but cannot receive a lease until connected. Present non-IP extension/miniport devices are skipped and logged. Automatic DNS accepts resolver addresses advertised by DHCP or trusted local routers; this replaces manually pinned DNS settings. Individual adapter failures are logged and reported rather than silently treated as success.

Logs are written to %ProgramData%\FLASH\IPv6AutomaticNetwork\IPv6AutomaticNetwork.log.

### Apply and validation

Run Enable-IPv6-Automatic-Network.bat as Administrator. To enumerate adapters and validate the plan without changing network settings:

~~~bat
Enable-IPv6-Automatic-Network.bat --validate
~~~

If the system-wide IPv6 disable mask was changed, restart Windows. Then verify ipconfig /all, IPv6 routes and connectivity to an IPv6-capable destination. A failed IPv6 test can indicate that the local router or ISP does not provide IPv6; it does not necessarily mean the Windows IPv6 stack is disabled.

## Windows Update and Insider Experimental Enabler

The enablement profile configures public Windows Update on personally managed Windows 10 and Windows 11 client PCs. On eligible Windows 11 editions, it also sets the Windows Insider preview policy (default: Experimental) and opens the Insider setup page so the user can finish account linking and agreement acceptance. The registry policy selection is automated; Microsoft account registration and consent are not.

This package is intended for personally managed PCs. It detects domain-, Entra-, and WSUS-managed configurations and exits without modifying them. Windows 10 receives the public servicing configuration only; current Windows Insider channel servicing is configured for Windows 11.

### What it configures

- Automatic Windows Update downloads and scheduled installation (daily at 03:00).
- Microsoft's update service for supported Microsoft products, including eligible Office products.
- Public Windows Update as the scan source for all four update classes: Quality, Feature, Driver, and Other.
- Driver updates offered by Windows Update, including OEM drivers/firmware only when the hardware maker publishes them to Microsoft's catalog for that device.
- Microsoft Store application auto-updates.
- Optional updates and monthly servicing feature enablement.
- Windows Insider preview policy on Windows 11. The default `All` choice resolves to Experimental (`ManagePreviewBuilds=2`, `ManagePreviewBuildsPolicyValue=2`, `BranchReadinessLevel=2`).
- Optional diagnostic data (`AllowTelemetry=3`) when an Insider preview channel is requested, as required for current Insider Preview eligibility.
- "Get the latest updates as soon as they're available" preference where supported.

### Insider channels and servicing scope

Microsoft's April 2026 channel transition consolidated the former Canary and Dev channels into **Experimental**. **Beta** and **Release Preview** remain separate channels. The engine maps the old `Canary` and `Dev` names, plus `All`, to the current Experimental policy value (`BranchReadinessLevel=2`). Beta uses `4`; Release Preview uses `8`. Public release servicing is selected by `Public`, which removes the preview-channel selector.

A device can select only one Insider preview channel at a time. `All` therefore means the earliest current preview channel (Experimental), not simultaneous enrollment in Experimental, Beta and Release Preview. Normal public quality, feature, driver and other update classes remain enabled as the applicable channel and device eligibility allow. The script does not contact every update server or bypass Microsoft's rollout and compatibility controls.

The launcher defaults to `All` / Experimental. To select a different track, pass one of these values as the first argument:

~~~bat
Enable-Windows-Update-Policies.bat
Enable-Windows-Update-Policies.bat Canary
Enable-Windows-Update-Policies.bat Dev
Enable-Windows-Update-Policies.bat Beta
Enable-Windows-Update-Policies.bat ReleasePreview
Enable-Windows-Update-Policies.bat Public
~~~

After a successful preview-policy apply on Windows 11, the BAT launcher opens **Settings > Windows Update > Windows Insider Program**. If you have not joined the program yet, register first at [Microsoft's Windows Insider registration page](https://www.microsoft.com/windowsinsider/register). Then complete the remaining device steps:

1. Select **Get started** and choose **Link an account**.
2. Sign in with the Microsoft account (or eligible work account) used for registration.
3. Choose the channel selected by FLASH, review the Program Agreement and Privacy Statement, and accept them.
4. Restart when prompted, then return to Settings > Windows Update and select **Check for updates**.

Windows 10 does not receive the current Windows 11 Insider channel selection from this helper. The script falls back to public Windows Update policies on Windows 10. Windows 10 22H2 reached end of support on October 14, 2025; continued updates depend on applicable ESU enrollment or a separately supported LTSC lifecycle. The policy helper cannot extend Microsoft's product lifecycle.

Keep feature-update deferral at zero. The package removes local deferrals, pause markers, and target-release pins.

### Risks and limitations

- Experimental / Future Platforms builds are pre-release software, can be unstable, and may contain bugs, breaking changes, unfinished features, or features that never ship.
- Enabling an Insider channel also enables optional diagnostic data (`AllowTelemetry=3`). This sends additional device diagnostic information to Microsoft; review Windows diagnostic-data privacy controls before proceeding.
- Windows 10 22H2 Home, Pro, Enterprise and Education reached end of support on October 14, 2025. The helper does not create ESU entitlement or make unsupported Windows 10 builds eligible for servicing.
- Microsoft documents that leaving Experimental (Future Platforms) for a different Windows core version can require a clean Windows 11 installation. Back up files and recovery keys before enrolling.
- Windows Insider enrollment also requires a supported, activated Windows edition, a linked and eligible Microsoft account, and acceptance of the Insider Program terms. Some enterprise Insider scenarios have separate Entra/Intune requirements.
- The tool does not disable Microsoft's compatibility safeguard holds.
- Registry values select the requested preview servicing policy; they do not create an Insider account, link credentials, accept terms, or independently complete device enrollment.
- If domain join, Entra ID join, or WSUS configuration is detected, the launcher exits without modifying the device. Managed PCs must be configured by their administrator.
- It does not set fixed update server URLs. Microsoft chooses the appropriate Windows Update endpoints and CDN servers dynamically. The tool selects the public Windows Update service for all four update classes; it cannot force Windows to contact every server on the Internet.
- Microsoft Update and Microsoft Store are separate update services. Traditional desktop OEM utilities and OEM firmware tools still need their vendor updater unless the OEM publishes the relevant payload to Microsoft Update/Store.
- The tool does not force downloads on metered networks, disable services, or configure deadline-based forced restarts.

### Windows 10 Public-channel verification fix

When selecting Public servicing, the engine removes `ManagePreviewBuildsPolicyValue` and `BranchReadinessLevel`. It verifies their absence using the registry key's value-name list, so Windows PowerShell 5.1 does not turn an intentionally absent value into a fatal `Get-ItemPropertyValue` error. Both BAT launchers pin the refreshed helper by immutable commit and SHA-256, replacing stale ProgramData cache copies automatically. Required update-policy DWORDs are written, flushed and read back with .NET `RegistryKey` APIs through the native 64-bit HKLM registry view (or the default view on 32-bit Windows). The same native reader verifies required and optional values, and the same registry view is used to remove policy values. This avoids inconsistent PowerShell Registry-provider behavior and 32-bit/64-bit view mismatches.

### Backups and rollback

Before applying changes, the PowerShell engine exports the affected registry trees to:

`%ProgramData%\FLASH\WindowsUpdatePolicy\Backups`

Run **Restore-Windows-Update-Policies.bat** as administrator to select and restore a saved snapshot. This restores registry state and, where appropriate, reverses Microsoft Update registration. It does not uninstall an Insider build or return the OS to a previous channel/build.

### Files

- `Enable-Windows-Update-Policies.bat` — administrator launcher.
- `Enable-Windows-Update-Policies.reg` — direct policy import that requests Experimental preview policy on eligible Windows 11 editions; it does not register/link an account and bypasses the BAT's managed-device detection and backup.
- `WindowsUpdatePolicyEngine.ps1` — configuration, source selection, Insider channel policy, logging, backup and scan engine. If the local helper is missing or fails SHA-256 verification, the BAT launcher retrieves the pinned helper into the FLASH ProgramData cache.
- `Restore-Windows-Update-Policies.bat` — registry rollback launcher with the same verified helper recovery behavior.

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

## Windows telemetry, tracking and privacy hardening

`Disable-Windows-Telemetry.ps1` is the repository's maximum supported Windows 10/11 privacy-hardening profile. It applies system policies, disables selected telemetry and optional tracking services/tasks, restricts location and cross-device data flows, and configures Microsoft Edge's privacy policies.

### What it configures

- **Windows diagnostics:** edition-aware `AllowTelemetry`; CEIP/SQM, Application Impact Telemetry, compatibility inventory, device-name disclosure, optional diagnostic logs/dumps, feedback prompts, and Windows Error Reporting upload/consent.
- **Telemetry services and tasks:** disables `DiagTrack`, `WerSvc`, Connected Devices Platform (`CDPSvc`), Geolocation (`lfsvc`), Windows Search (`WSearch`), and optional diagnostic collector services where present; disables Application Experience, CEIP, Device Information/DeviceCensus, Disk Diagnostic, Feedback, Autochk proxy, Windows Error Reporting, and registered Windows Search-folder tasks.
- **Hosts-file network blocklist:** maintains a script-owned, idempotent block between FLASH WINDOWS TELEMETRY BLOCKLIST markers. It sinkholes exact Microsoft-documented Windows diagnostic, Windows Error Reporting, and Online Crash Analysis hostnames over IPv4 and IPv6. Existing hosts-file content outside the marked block is preserved.
- **Outbound firewall restrictions:** creates service-filtered outbound block rules for DiagTrack and WerSvc hosted by svchost.exe, plus application-specific rules for CompatTelRunner.exe, DeviceCensus.exe, and wsqmcons.exe when those binaries exist. It never blocks all svchost.exe, changes the default outbound policy, or disables Windows Firewall.
- **Advertising and personalization:** disables the Windows advertising ID, tailored experiences, Start app-launch tracking, online input personalization, activity feed upload, Windows Spotlight, consumer suggestions, and cloud-optimized content.
- **Location and Search:** turns off Windows location and the Windows Location Provider, denies Windows app access to location, disables location scripting, Cortana integration, location-aware Search, and web Search suggestions.
- **Windows Search indexing:** disables the `WSearch` service, disables scheduled tasks in the Windows Search task folders, and deletes the local index data under `%ProgramData%\Microsoft\Search\Data\Applications\Windows` (including Windows 10 `Windows.edb` and Windows 11 `Windows.db` / `Windows-gather.db`) when the service is confirmed stopped. It honours a configured Windows Search `DataDirectory`, falling back to the standard ProgramData location when no custom location is set. System32 search binaries are left intact for Windows servicing and OS integrity; protected `SearchIndexer.exe`, `SearchProtocolHost.exe`, `SearchFilterHost.exe`, Search app packages, and DLLs are not removed. On Windows 11 22H2+ it also applies Microsoft's `DisableSearch=1` policy to disable Search UI entry points and hide Start/taskbar Search. On Windows 10 the full UI-disable policy is unavailable; the taskbar search box is hidden and the indexer remains disabled.
- **Connected-device and cloud sync:** disables Connected Devices Platform experiences, Windows clipboard history and cross-device clipboard sync, Windows settings sync, and Messaging cloud sync.
- **Microsoft Edge:** applies `DiagnosticData=0`, `PersonalizationReportingEnabled=0`, `TrackingPrevention=3` (Strict), disables search suggestions and Edge feedback, blocks third-party cookies, and enables the Do Not Track signal.

### Edition and browser limitations

- **Windows Enterprise and Education:** the script uses `AllowTelemetry=0` where Microsoft supports diagnostic-data-off.
- **Windows Home and Pro:** the script uses `AllowTelemetry=1` (Required diagnostic data), the minimum supported diagnostic level on these client editions. Windows cannot be forced to the unsupported diagnostic-data-off level on Home/Pro by setting a registry value. Required diagnostic data remains.
- Microsoft's Edge `DiagnosticData=0` policy is not supported on Windows 10. Microsoft documents separate Edge diagnostic-data handling for Windows 10 22H2+ and Windows 11 23H2+ in the European Economic Area; on unsupported configurations, the Edge setting may be ignored or the Windows diagnostic policy remains authoritative.
- **Strict Edge tracking prevention** blocks known trackers and many additional trackers, but it does not prevent every website or first-party service from collecting data. The Do Not Track signal is a request that sites may ignore.
- **Windows policies cannot completely eliminate browser fingerprinting or make a device anonymous on the web.** Websites can combine IP address, browser version, operating system, fonts, language, time zone, screen dimensions, graphics hardware, canvas/WebGL behavior, and other exposed characteristics. The script does not spoof `MachineGuid`, Windows Product ID, SMBIOS/BIOS serials, hardware UUIDs, or network MAC addresses. Arbitrarily changing identifiers can break activation, application licensing, device management, networking, or updates—and can make a configuration more unique rather than less identifiable. Use a browser designed to reduce fingerprintability (for example Tor Browser) or its built-in fingerprinting protections for browser-layer defense.
- Other browsers and third-party applications have separate telemetry controls. The script does not rewrite every browser profile or every installed application's settings.

### Functionality trade-offs and deliberate non-actions

- Disabling location prevents location-aware apps, Find My Device, and automatic location-based time-zone features from working normally.
- Disabling Connected Devices Platform, clipboard history/roaming, and settings sync affects Phone Link, Nearby Sharing, cross-device clipboard, and Windows settings synchronization.
- Disabling Spotlight/consumer experiences removes Windows promotional recommendations and suggestions.
- Disabling Windows Search removes indexed file/email/document results and stops index maintenance. The taskbar/Start/Search shell components may still be visible and can provide limited non-indexed UI behavior; this is service/indexer disablement, not an unsupported removal of protected Windows Search executables or libraries.
- Disabling Windows Error Reporting reduces crash-report submissions and some diagnostic information available for troubleshooting.
- The WAP push routing service (`dmwappushservice`) is disabled only when the device is not detected as domain-, Entra-, or MDM-managed. It is preserved on managed devices to avoid interfering with device-management workflows. Detection is best-effort; review the output before using this on organizational hardware.
- Windows Update, Update Orchestrator, BITS, Delivery Optimization, Microsoft Defender, Windows Firewall, Microsoft Store, activation/licensing, and core networking remain enabled.
- The exact endpoint list deliberately excludes settings-win.data.microsoft.com (used to remotely configure diagnostic settings), login.live.com (device authentication), Windows Update, Defender, Store, activation/licensing, and broad Azure Blob/CDN domains. Microsoft documents these endpoints for distinct functions; blocking shared infrastructure indiscriminately can break unrelated services.
- The hosts blocklist is not a universal DNS firewall: applications using custom DNS/DoH, a VPN, direct IP addresses, or their own resolver may bypass hosts-file mappings. The process/service firewall rules add a separate egress layer for the named Windows telemetry components only. They are not a guarantee that every installed application stops collecting or transmitting data.
- If a Windows Firewall profile is already disabled, the script reports it but does not silently change the user's firewall-wide policy.
- No backup, restore point, transcript, log file, or automatic rollback state is created. Changes are applied directly. Settings already uploaded to Microsoft or another service are not deleted.

### Apply

Run from an elevated PowerShell session, or launch normally and approve the UAC prompt:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\Disable-Windows-Telemetry.ps1"
```

Preview the supported operations without applying them:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\Disable-Windows-Telemetry.ps1" -WhatIf
```

The script supports Windows PowerShell 5.1 and PowerShell 7 on Windows. It verifies registry values, service startup/running state, and scheduled-task state after attempting each change. Missing tasks and services are skipped; unsupported or protected changes are reported as warnings. Restart Windows after applying the settings.

### References

- [privacy.sexy — Windows scripts](https://privacy.sexy/Windows/) — source catalogue for Windows privacy and OS data-collection controls.
- [privacy.sexy source — Windows collection](https://github.com/endpointlabs/privacy/blob/master/src/application/collections/windows.yaml) — upstream reference for CEIP/SQM, AIT, DiagTrack, Device Census, compatibility tasks, and Windows Error Reporting.
- [Microsoft — System Policy CSP: AllowTelemetry](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-system#allowtelemetry) — diagnostic-data levels, edition support, and the Required-data floor.
- [Microsoft — Privacy Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-privacy) — advertising ID, input personalization, app location, activity feed, and cross-device clipboard policies.
- [Microsoft — System Policy CSP: AllowLocation](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-system#allowlocation) — Force Location Off policy.
- [Microsoft — ADMX Sensors policies](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-sensors) — location and location-scripting policy mappings.
- [Microsoft — Experience Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-experience) — clipboard history and Windows Spotlight/consumer experience policies.
- [Microsoft — Configure Windows diagnostic data in your organization](https://learn.microsoft.com/en-us/windows/configuration/configure-windows-diagnostic-data-in-your-organization) — diagnostic-data upload endpoints, Windows Error Reporting and the settings endpoint that should remain reachable.
- [Microsoft — Windows 11 connection endpoints for non-Enterprise editions](https://learn.microsoft.com/en-us/windows/privacy/windows-11-endpoints-non-enterprise-editions) — documented diagnostic-data and Windows Error Reporting endpoints.
- [Microsoft — New-NetFirewallRule](https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallrule) — outbound firewall rules, application filters, and service scoping.
- [Microsoft — EnableCDP policy](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-admx-grouppolicy) — cross-device experience policy.
- [Microsoft — manage connections from Windows components to Microsoft services](https://learn.microsoft.com/en-us/windows/privacy/manage-connections-from-windows-operating-system-components-to-microsoft-services) — Windows service and settings controls, including settings sync.
- [Microsoft — Troubleshoot Windows Search performance](https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/windows-search-performance-issues) — documents the `WSearch` service and Windows Search index database locations/maintenance.
- [Microsoft — Windows Search service does not start](https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/windows-search-service-not-starting) — Search service and index database recovery considerations.
- [Microsoft Edge — Tracking prevention](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/trackingprevention) — Strict mode behavior and compatibility trade-offs.
- [Microsoft Edge — enterprise privacy settings](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-enterprise-privacy-settings) — Edge diagnostic-data policies and EEA behavior.
- [Microsoft Edge — PersonalizationReportingEnabled](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/personalizationreportingenabled) — controls sending browsing data for personalization.
- [EFF — Cover Your Tracks: browser fingerprinting](https://coveryourtracks.eff.org/about) — explains fingerprint signals and why they are difficult to fully defeat.
- [EFF — fingerprinting self-defense](https://coveryourtracks.eff.org/self-defense) — browser-level defenses and the risks of unusual custom configurations.
- [Reddit — 2026 Windows 11 telemetry/ads/AI discussion](https://www.reddit.com/r/PowerShell/comments/1u3a043/made_a_powershell_script_that_strips_telemetry/) — community implementation example; community reports are anecdotal, not authoritative policy documentation.

## VAIN OEM apply/revert and credits

The repository retains exactly these two OEM registry snippets:

- `VAIN_OEM_Apply.reg` — applies the VAIN OEM identity values.
- `VAIN_OEM_Revert.reg` — removes those same values.

These files are kept for inclusion in a separately maintained AME Wizard `.apbx` package. This repository does not build, launch, or execute that package. Review the registry entries and apply/revert them only on a device you administer.

**Credit / acknowledgement:** VAIN_OEM — **Piotrek** and **Flash (flashhez)**.

## FLASH Noir native Windows dark theme

**WindowsNoirTheme.bat** launches **WindowsNoirTheme.ps1** and applies the supported, per-user Windows dark appearance to Windows 10/11 while keeping the original Windows visual style and native rendering.

### Recovery-first apply

Run WindowsNoirTheme.bat. When a previous FLASH Noir backup exists, the script first restores that snapshot completely, including legacy system colors, non-client fonts, .DEFAULT settings and machine logon/lock-screen policies. It archives the old snapshot, creates a fresh rollback point, then applies the safer native dark-mode settings. This removes stale values from earlier FLASH Noir builds before the new dark mode is enabled.

To restore the saved pre-FLASH appearance without applying dark mode, run:

~~~bat
WindowsNoirTheme.bat RESTORE
~~~

The restore point is stored at:

%LOCALAPPDATA%\FLASH\WindowsNoir\active-backup.json

The version 3 restore engine preserves original value types and data across HKCU, HKU and HKLM, including binary AccentPalette data, live system colors and non-client fonts. Older snapshots are restored and archived before the new per-user preset is created.

### Dark appearance

- **Windows and apps:** AppsUseLightTheme=0 and SystemUsesLightTheme=0.
- **File Explorer:** uses Windows' built-in dark renderer, including its ribbon, navigation pane, address bar, context menus and file view where supported by the installed Windows build.
- **Black accent surfaces:** active/inactive DWM title bars, Explorer accent menu and Start/taskbar accent slots are black (#000000).
- **Readable foregrounds:** the Explorer accent palette uses white (#FFFFFF) for glyph/hover/accent foreground slots and black for background slots.
- **No gray accent overrides:** the script does not write gray RGB values or AveYo's gray interaction accents.
- **No global palette override:** it does not overwrite HKCU\Control Panel\Colors, call SetSysColors during apply, force classic Win32 color tables, or modify the console palette.
- **No font replacement:** it does not change SPI_SETNONCLIENTMETRICS, system fonts or font substitutes.
- **No machine/logon changes:** it does not modify HKLM, .DEFAULT, Winlogon, lock-screen or sign-in policy values. Any such values left by an earlier FLASH Noir version are restored from its snapshot first.
- **No theme patching:** it does not replace .msstyles, patch Explorer binaries, inject hooks, install drivers or stop services. It restarts the Explorer shell after a successful apply or explicit restore so the updated appearance is loaded.

### Compatibility and appearance limits

The native File Explorer dark theme requires **Windows 10 version 1809 (build 17763) or newer**. The script checks this before making changes and stops without writing if the build is older.

Windows 10's built-in dark Explorer is intentionally not a pure-black skin: Microsoft uses dark shades for parts of the ribbon, navigation pane, address bar and view surface. This preset selects the native dark theme and black accents, rather than forcing every classic system color to black. That distinction preserves normal text contrast and avoids the global color-table side effects that can make unrelated Windows dialogs or applications unreadable. Pure #000000 on every Explorer surface requires a separate Explorer rendering/theme modification and is not provided by the supported registry dark-mode switch.

Some older dialogs and third-party applications have independent rendering and may remain light. The script does not claim to recolor applications that ignore Windows' native dark-mode settings. Explorer is restarted automatically after applying or restoring the theme; open File Explorer windows close during this refresh, so save active file operations first. Sign out and back in only if other shell surfaces remain stale.

### Tests

Run the contract tests:

~~~powershell
python -m unittest discover -s tests -v
~~~

Windows CI parses the engine with Windows PowerShell, runs the non-mutating -ValidateOnly configuration smoke test, and runs the repository contract suite. These checks verify script behavior and configuration generation; appearance still needs to be confirmed on the target Windows installation.

## FLASH Mr. Robot Windows desktop preset

`MrRobotDesktop.bat` applies a reversible, current-user Windows interpretation of the desktop setup in the [Mr. Robot Reddit guide](https://www.reddit.com/r/MrRobot/comments/vxwk9v/how_to_make_elliot_aldersons_desktop_aka_mrroboot/). It is designed for Windows 10 and Windows 11 and does not change the desktop wallpaper.

### Windows icon and cursor pack

The installer includes original FLASH monochrome Windows assets:

- Native multi-size `.ico` files for folders, open folders, drives, network locations, This PC, the Recycle Bin, terminal and file types.
- Individual `payloads` and `wordlists` desktop-folder icons, applied through `desktop.ini`.
- A Windows `.cur` pointer scheme for the arrow, text-select, busy, help, link, crosshair, resize and other standard pointer roles.

The source guide links to [RaveH20-4-n Mint remake](https://www.mate-look.org/p/1012151), which is a MATE/GTK icon theme. Windows cannot install that Linux theme as a native Windows icon pack. FLASH therefore supplies a Windows-native monochrome reinterpretation rather than repackaging or claiming a byte-for-byte conversion of the GTK theme. The Reddit guide does not identify a cursor pack; the included cursor artwork is original FLASH artwork, not an asserted recreation of a named cursor theme.

### CMD and Windows PowerShell console appearance

The installer installs the official [Hack Regular font](https://github.com/source-foundry/Hack/releases/tag/v3.003) per-user and configures the classic Windows Console Host registry settings:

- Font face: `Hack` (Regular).
- Character cell: 16 pixels high by 8 pixels wide, approximately 12 pt at 96 DPI. The Console registry stores cell dimensions in pixels rather than a typographic point value.
- Background: pure black, `#000000`.
- Default foreground and all non-background palette slots: `#AAAAAA`.
- Popup text colors use the same monochrome foreground/background selection.

The settings are written under `HKCU\Console` and application-specific subkeys for `cmd.exe` and Windows PowerShell 5.1. The installer leaves machine-wide settings untouched. **Windows Terminal is not modified**: it uses its own profile configuration file rather than the classic Console Host registry settings.

### Registry scope, backup and rollback

- Changes are limited to the signed-in user's `HKCU` registry hive. Administrator elevation is not requested.
- Before applying changes, the script snapshots each managed registry value, including its original value type and data; it also snapshots any pre-existing `desktop.ini` content and folder attributes for the two desktop folders.
- Restore returns the original registry values and folder metadata. It removes only the installer-created font and asset files, and removes a newly created desktop folder only when it is still empty. It does not delete files placed in `payloads` or `wordlists`.
- Explorer is restarted so the shell can reload icons. Open File Explorer windows close during this refresh; save active file operations first.

### Apply, validate and restore

Run normally, without administrator elevation:

~~~bat
MrRobotDesktop.bat
~~~

Validate the embedded icon/cursor archive and its SHA-256 integrity without changing registry values, fonts, folders or shell settings:

~~~bat
MrRobotDesktop.bat --validate
~~~

Restore the exact per-user state captured before the apply:

~~~bat
MrRobotDesktop.bat restore
~~~

The asset archive is embedded as Base64 in `MrRobot-Desktop-Assets.b64`, verified against a pinned SHA-256 digest, and extracted only after validation. The Hack font is downloaded from the upstream source-foundry release URL over HTTPS. Installation logs are written below `%LOCALAPPDATA%\FLASH\Logs`.

### Tests

Run the repository contract tests:

~~~powershell
python -m unittest discover -s tests -v
~~~

The Windows validation workflow parses `MrRobotDesktop.ps1`, runs the non-mutating `--validate` mode, and runs the full contract suite. Actual appearance still needs to be checked on the target Windows installation.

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

## Windows legacy media and DirectX setup

[Set-Windows-Legacy-Media.bat](Set-Windows-Legacy-Media.bat) is the native batch installer for Windows 10 and Windows 11. It uses inbox Windows command-line tools such as DISM, REG, FINDSTR, SCHTASKS and ICACLS. **It does not call PowerShell and has no .ps1 dependency.**

### What it configures

- Enables **.NET Framework 3.5** through the built-in `NetFx3` Windows feature on Windows 10 and Windows 11 versions before build 28000. Windows Update/WSUS is used as the component source by default. A matching installation-media `sources\sxs` directory can be passed with `--netfx-source`.
- On **Windows 11 26H1/build 28000 and later**, .NET Framework 3.5 is no longer a DISM optional feature. The BAT opens Microsoft's version-specific standalone installer instructions, waits for installation to finish, and checks the .NET Framework 3.5 registry state before continuing.
- Enables **LegacyComponents** and **DirectPlay** for older games and applications.
- Enables **MediaPlayback** and **WindowsMediaPlayer** when those optional features are exposed by the installed image. If Windows Media Player Legacy is not exposed as an optional feature, the BAT discovers its identity from the live DISM capability inventory before attempting servicing.
- On **Windows N editions**, queries the target image's live DISM capability inventory and installs `Media.MediaFeaturePack` only when that exact identity is actually advertised. It never guesses an unlisted capability name. If the image does not expose it through DISM, the installer opens the supported Windows Optional Features interface. After the pack is installed and Windows restarted, rerunning the BAT completes WMP registration.
- Registers **Windows Photo Viewer** if `PhotoViewer.dll` exists. Registers **Windows Media Player Legacy** if `wmplayer.exe` exists. Both first try an elevated machine-wide registry write. If registry access is denied, the BAT stages a one-shot Task Scheduler job running as `NT AUTHORITY\SYSTEM`, with its worker and result directory ACL-restricted to LocalSystem and local Administrators. The worker verifies the LocalSystem SID before writing HKLM. If SYSTEM registration is still denied, the BAT records the failure and only then falls back to HKCU for the signed-in user.
- Registers the built-in Windows Imaging Component image extensions supported by Photo Viewer, and the Microsoft-documented Windows Media Player video/container and video-playlist extensions. The same machine registrations feed the default-associations XML.
- Creates `%ProgramData%\FLASH\WindowsLegacyMedia\DefaultAssociations.xml` for successfully machine-registered apps and imports it with DISM for new user profiles. On editions that support the ApplicationDefaults policy, it also configures the machine policy.
- Downloads and installs Microsoft's **DirectX End-User Runtimes (June 2010)** automatically. The installer verifies the package against the published SHA-512 digest for the SHA-256-signed redist, extracts it to a protected temporary directory, runs `DXSETUP.exe /silent`, and retains the verified download in the FLASH package cache. The hash is documented by DirectX SDK maintainer Chuck Walbourn. Use `--skip-directx` to omit it. The package supplies legacy side-by-side D3DX, XInput, XAudio and related libraries; it does not upgrade the DirectX version built into Windows.
- Downloads and installs **Visual C++ Redistributable AIO** from [abbodi1406/vcredist](https://github.com/abbodi1406/vcredist/releases). The architecture-specific release executable is verified against its published SHA-256 digest and run with the documented unattended `/ai /gm2` switches. It installs all packages applicable to the detected Windows architecture. Use `--skip-vcredist` to omit it. The pinned release is `v0.107.0` so the URL and checksums remain deterministic until deliberately updated.
- Downloads use Windows `curl.exe`, falling back to inbox `BITSAdmin.exe`; SHA-2 checks use `certutil.exe`. No PowerShell dependency is added. FLASH does not add Defender exclusions, disable security controls, or bypass Defender detections.

### Run

Double-click `Set-Windows-Legacy-Media.bat` and approve the Windows administrator prompt. From Command Prompt:

~~~bat
Set-Windows-Legacy-Media.bat
Set-Windows-Legacy-Media.bat --validate
Set-Windows-Legacy-Media.bat --netfx-source "D:\sources\sxs"
Set-Windows-Legacy-Media.bat --skip-directx
Set-Windows-Legacy-Media.bat --skip-vcredist
~~~

DirectX June 2010 and VC++ AIO are installed by default. Use `--skip-directx` or `--skip-vcredist` when a deployment intentionally omits either package. The legacy `--install-directx` switch remains accepted as an explicit way to keep the default DirectX installation enabled. Review Windows Security results normally; do not exclude packages from Defender merely to force execution.

The source directory must come from installation media matching the installed Windows version, edition and architecture. Microsoft warns that using a mismatched `sources\sxs` payload can cause installation failure or leave Windows unserviceable.

Run `Set-Windows-Legacy-Media.bat --validate` to check the required inbox tools and exercise Windows build detection in read-only mode; it does not change registry values or Windows features. The installer logs to `%ProgramData%\FLASH\Logs`, including a separate SYSTEM registration log when the privileged retry is needed. DISM writes its detailed servicing log alongside it. DISM return codes 3010 and 1641 are treated as restart-required outcomes. A failed operation returns a nonzero exit code. Windows build detection reads `CurrentBuildNumber` first, falls back to `CurrentBuild`, then falls back to the leading build number in `BuildLabEx`; if those registry values are unavailable, it parses the build from native `cmd.exe ver`.

### Default-app behavior across Windows editions

Photo Viewer and WMP are registered machine-wide independently of the Windows edition. The installer writes the complete supported extension list into the machine registry and imports the association XML into the running Windows image. DISM-imported XML is used as the initial default set for **new user profiles**.

Microsoft's documented machine policy for enforcing file associations at sign-in is available on Windows 10 version 1703 and later for **Pro, Enterprise, Education and IoT Enterprise**. It is not listed for Home editions. On Home, the installer does not write an unsupported policy or pretend that it can force existing profiles. It opens **Settings > Apps > Default apps** so the signed-in user can confirm Photo Viewer for image formats and Windows Media Player Legacy for video formats.

The installer does not edit protected per-user `UserChoice` hashes. Registering ProgIDs or running a registration worker as SYSTEM does not make an unsupported forced-default mechanism safe or supported. New-profile XML defaults and per-edition policy behavior are kept separate from app registration.

### Media and image format coverage

Windows Media Player registration covers the documented video/container and playlist extensions: `.asf`, `.asx`, `.avi`, `.dvr-ms`, `.m1v`, `.m2ts`, `.mpv2`, `.m4v`, `.mov`, `.mp4`, `.mp4v`, `.mpg`, `.mpeg`, `.mpe`, `.wm`, `.wmv`, `.wmx`, `.m3u`, `.wmd`, `.wax`, `.wvx`, `.wpl`, `.3g2`, `.3gp`, `.3gp2`, `.3gpp` and `.ivf`. Playlist formats are included so they open in WMP; audio-only formats are not reassigned as video. Windows Media Player may need additional codecs to decode particular streams.

Windows Photo Viewer registration covers the built-in Windows Imaging Component formats: `.bmp`, `.dib`, `.gif`, `.ico`, `.jfif`, `.jpe`, `.jpeg`, `.jpg`, `.jxr`, `.png`, `.tif`, `.tiff` and `.wdp`. This does not claim that Windows Photo Viewer can decode HEIC, WebP, AVIF or camera RAW files without an appropriate codec.

A custom or debloated image may not contain `PhotoViewer.dll`. In that case the BAT reports that Windows Photo Viewer is unavailable and does not download an unofficial copy. Windows N media installation may require a restart before `wmplayer.exe` appears.

### DirectX and Visual C++ runtime scope

The installer downloads Microsoft's [DirectX End-User Runtimes (June 2010)](https://www.microsoft.com/en-us/download/details.aspx?id=8109), verifies it against the SHA-512 digest documented by DirectX SDK maintainer [Chuck Walbourn](https://walbourn.github.io/dxsetup-update/), extracts it, and executes the included `DXSETUP.exe /silent`. This is the end-user redistributable containing the optional side-by-side components from the legacy June 2010 DirectX SDK. It does **not** upgrade or replace the DirectX runtime built into Windows. The separate `DXSDK_Jun10.exe` developer SDK is not installed: Microsoft marks that SDK end-of-life and recommends it only for maintaining older software. Runtime support for older games and applications is provided by the End-User Runtimes package.

The installer also downloads abbodi1406's [Visual C++ Redistributable AIO](https://github.com/abbodi1406/vcredist/releases/tag/v0.107.0), verifies its architecture-specific SHA-256 digest, and runs its documented `/ai /gm2` all-packages unattended mode. The AIO includes Visual C++ 2005, 2008, 2010, 2012, 2013, current v14 runtimes, the Visual Studio 2010 Tools for Office Runtime, and legacy supporting runtimes as listed by its upstream project. The upstream release is pinned at `v0.107.0` in this script; update the tag and all three architecture hashes together when refreshing it.

The redist and VC++ installers are idempotent maintenance installers and can be run again. Verified downloads are cached below `%ProgramData%\FLASH\Packages`. Use `--skip-directx` and/or `--skip-vcredist` to omit either dependency stage.

### Microsoft references

- [Install .NET Framework 3.5 on Windows 11](https://learn.microsoft.com/dotnet/framework/install/dotnet-35-windows-11) — standalone installer required for Windows 11 26H1/build 28000 and later; the official installer is version-specific.
- [Install .NET Framework 3.5 on Windows 10](https://learn.microsoft.com/dotnet/framework/install/dotnet-35-windows) — DISM and matching installation-media guidance for NetFx3.
- [Windows Media Feature Pack for N editions](https://support.microsoft.com/en-us/windows/experience/platform-variants/media-feature-pack-for-windows-10-11-n-february-2023) — optional media components on Windows N editions and restart requirement.
- [Media Feature Pack list for Windows N editions](https://support.microsoft.com/en-us/windows/experience/platform-variants/media-feature-pack-list-for-windows-n-editions) — confirms Windows 10 version 1909 and later uses the Optional Features interface.
- [ApplicationDefaults Policy CSP](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-applicationdefaults) — policy applicability is limited to Pro, Enterprise, Education and IoT Enterprise on Windows 10 version 1703 and later.
- [DISM default application association commands](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/export-or-import-default-application-associations) — default associations are imported into the Windows image for deployment.
- [File types supported by Windows Media Player](https://support.microsoft.com/en-us/windows/apps/windowsmediaplayer/file-types-supported-by-windows-media-player) — supported containers and codec caveats.
- [DirectX End-User Runtimes (June 2010)](https://www.microsoft.com/en-us/download/details.aspx?id=8109) — official Microsoft runtime download, version 9.29.1974.1. Its side-by-side legacy libraries do not change the Windows DirectX runtime.
- [DXSETUP Update](https://walbourn.github.io/dxsetup-update/) — DirectX SDK maintainer's SHA-512 validation value for the SHA-256-signed June 2010 redist.
- [DirectX SDK (June 2010)](https://www.microsoft.com/en-us/download/details.aspx?id=6812) — separate, end-of-life developer SDK; intentionally not installed by this runtime setup.
- [Visual C++ Redistributable AIO](https://github.com/abbodi1406/vcredist) — upstream package contents and documented unattended switches.

### Validation

The Windows CI workflow runs the batch file's non-mutating `--validate` mode and the legacy-media contract tests:

~~~bat
Set-Windows-Legacy-Media.bat --validate
~~~

Run the full repository test suite from the repository root:

~~~powershell
python -m unittest discover -s tests -v
~~~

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

### Network configuration

- [IPv6 and automatic DHCP network repair](Enable-IPv6-Automatic-Network.bat) and [PowerShell engine](Enable-IPv6-Automatic-Network.ps1) — enable native IPv6 bindings, restore automatic IPv4/IPv6 addressing and DNS across present adapters, and log per-adapter results.

### Other Windows utilities

- [Mr. Robot-inspired Windows desktop preset](MrRobotDesktop.bat) and [PowerShell engine](MrRobotDesktop.ps1) — native grayscale icons, a custom Windows cursor scheme, Hack Regular console settings for classic CMD/Windows PowerShell, and reversible per-user registry changes.
- [Windows telemetry and privacy hardening](Disable-Windows-Telemetry.ps1) — Windows 10/11 diagnostic policies, CEIP/AIT, feedback/WER, advertising ID/activity/typing diagnostics, and selected service/task controls. No backups, restore points, or logs are created.
- [Experimental 70% display DPI override and restore utility](Set-Windows-Display-DPI-70.bat) — current-user only; includes a scoped original-value snapshot.
- [Windows legacy media, Photo Viewer and DirectX setup](Set-Windows-Legacy-Media.bat) — native batch installer for NetFx3, DirectPlay, Windows Media Player Legacy, N-edition Media Feature Pack, image/video ProgIDs and optional Microsoft DirectX June 2010 runtime.
- [Disable Windows event sounds and pointer schemes](Windows_None_Sounds_Cursors.bat) — selects No Sounds and the blank (None) pointer scheme; removes other registered schemes.
The repository also contains Windows installer/configuration scripts for Python, Helium, Node/FFmpeg, Intel Graphics Command Center, Notepad++, shell defaults and power-plan restoration. The [Flash 7-Zip lean installer](Flash-7Zip-Installer.bat) downloads the latest stable architecture-matched release, verifies its SHA-256 digest before execution, installs quietly, and includes an uninstall option.

### Tests

Run the static contract suites from the repository root:

```powershell
python -m unittest discover -s tests -v
```
