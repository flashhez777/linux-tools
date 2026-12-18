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

A separate, reversible hard-stop profile that disables Automatic Updates, adds service-scoped firewall blocks, and best-effort stops/disables Windows Update, Update Orchestrator, Medic, BITS, Delivery Optimization, and optional Update Health/Remediation services. It also disables matching Windows Update/Orchestrator/Medic/Assistant scheduled tasks, Store automatic app updates, and applies driver-search and metadata restrictions. Original service/task/firewall/policy state is saved for rollback. **Normal automatic security-update delivery is suspended while active.** Protected services or tasks may reject changes; review the log. It does not delete Windows binaries, service registrations, or the servicing stack.

- [Disable launcher](Disable-Windows-Update-Policies.bat)
- [Disable policy registry file](Disable.Automatic.Updates.reg)
- [PowerShell policy, backup, verification and rollback engine](WindowsUpdateDisablePolicyEngine.ps1)
- [Restore launcher](Restore-Windows-Update-Disable-Policies.bat)
- [Disable profile documentation, limitations and Microsoft references](README-Windows-Update-Disable-Policies.md)

Run the BAT launcher as administrator. It skips domain-, Entra-, and WSUS-managed devices; backs up policy, service, task and firewall state; applies policy restrictions; then attempts to stop/disable update services and matching scheduled tasks. Protected components can refuse changes, so inspect the log. Restore the snapshot before resuming Windows Update. Direct REG import applies policy values only and bypasses the full shutdown.


The Windows Update disable and restore launchers can recover a missing helper automatically using a pinned Git commit and SHA-256 verification. Downloading the complete repository ZIP is still recommended.


## Windows Update component audit

- [Read-only service, DLL, EXE, task and policy inventory](Audit-Windows-Update-Components.ps1)
- [Deep component scope and servicing limitations](README-Windows-Update-Disable-Policies.md#deep-component-boundary-and-audit)
