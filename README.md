# windows-tools

Useful tools and configuration utilities for Windows.

## Windows Update and Insider Experimental

FLASH Windows Update enables Windows Update, Microsoft Update, Store auto-updates, and public Windows Update scan routing for Quality, Feature, Driver and Other updates. It also enables the legacy Canary preview policy (successor track: Experimental / Experimental Future Platforms), optional diagnostic data, and automatic update installation.

- [Enable launcher](Enable-Windows-Update-Policies.bat)
- [Registry policy settings](Enable-Windows-Update-Policies.reg)
- [PowerShell policy and backup engine](WindowsUpdatePolicyEngine.ps1)
- [Restore launcher](Restore-Windows-Update-Policies.bat)
- [Package instructions, Insider enrollment, privacy and limitations](README-Windows-Update-Policies.md)

Run the BAT launcher as administrator. It backs up registry settings and skips domain-, Entra-, or WSUS-managed devices. Finish linking your eligible Microsoft account and selecting Experimental / Future Platforms in Windows Settings. Leaving Future Platforms may require a clean Windows installation.

## Windows Update Disable Profile

A separate, reversible profile that disables Automatic Updates through `NoAutoUpdate=1` and restricts the supported Windows Update user interface. It also disables Store automatic app updates, removes a pre-existing Microsoft Update registration (with rollback), disables Delivery Optimization peer sharing, and applies driver-search and device-metadata restrictions. **Normal automatic security-update delivery is suspended while active.** This is not a service kill switch and does not guarantee every component-specific update path is blocked. It does not disable Windows Update services, scheduled tasks, or repair components.

- [Disable launcher](Disable-Windows-Update-Policies.bat)
- [Disable policy registry file](Disable.Automatic.Updates.reg)
- [PowerShell policy, backup, verification and rollback engine](WindowsUpdateDisablePolicyEngine.ps1)
- [Restore launcher](Restore-Windows-Update-Disable-Policies.bat)
- [Disable profile documentation, limitations and Microsoft references](README-Windows-Update-Disable-Policies.md)

Run the BAT launcher as administrator. It skips domain-, Entra-, and WSUS-managed devices, backs up affected registry trees, verifies the applied settings, and automatically attempts rollback on failure. Restore the snapshot before resuming Windows Update. Direct REG import bypasses these safety checks.


The Windows Update disable and restore launchers can recover a missing helper automatically using a pinned Git commit and SHA-256 verification. Downloading the complete repository ZIP is still recommended.


## Windows Update component audit

- [Read-only service, DLL, EXE, task and policy inventory](Audit-Windows-Update-Components.ps1)
- [Deep component scope and servicing limitations](README-Windows-Update-Disable-Policies.md#deep-component-boundary-and-audit)
