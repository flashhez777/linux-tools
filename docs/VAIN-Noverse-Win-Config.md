# VAIN standalone profile and Noverse win-config review

## Immutable upstream inputs

- VAIN Playbook repository: https://github.com/flashhez/Vain-Playbook
- Pinned source revision: \`df70492bafc522c6adbfa1f077ec2e26d43cb038\`
- Canonical power-plan asset: \`Executables/vain.pow\`
- Verified Git blob SHA-1: \`5956fa3ec20035ce3e1506f4ba93c86b8942ed7c\`

The finalizer downloads the power-plan file directly from that immutable Playbook revision, verifies the Git blob, and then imports it. It must not substitute a local \`windows-tools\` copy, any Vain v14 file, or any other repository's power plan. New imports are named \`VAIN Playbook\`. A pre-existing \`VAIN V14\` scheme name is accepted only as a migration-era identification alias for a previously installed scheme.

The complete set of 13 upstream YAML files is downloaded and integrity-verified. This standalone finalizer does not run AME Wizard, load an \`.apbx\` package, or execute arbitrary YAML command/script actions. Only behavior converted into reviewed native PowerShell/batch helpers is applied.

## VAIN OLED theme selectors

The pinned upstream \`Configuration/vain/12-finalize.yml\` contains these exact Vain UI values:

- \`HKCU\Software\VainTools\Theme\Palette = REG_DWORD 0\`
- \`HKCU\Software\VainGovernor\Settings\Theme = REG_DWORD 0\`

The profile also sets Windows dark mode in \`01-setup.yml\`. The standalone gaming helper retains the exact upstream numeric palette/theme selectors. The public YAML does not define a symbolic enum string named \`VAIN_OLED\`; therefore the implementation does not invent an alternate palette number or patch application binaries. If the VAIN team's enum mapping changes, update the pinned Playbook source and its tests together.

## Noverse win-config research

Primary source: https://noverse.dev/docs/win-config/

The review covered these areas:

- System: [MMCSS](https://noverse.dev/docs/win-config/system/mmcss-values/), [timer expiration](https://noverse.dev/docs/win-config/system/timer-expiration/), [DWM](https://noverse.dev/docs/win-config/system/dwm-values/), [kernel values](https://noverse.dev/docs/win-config/system/kernel-values/), [Game Mode](https://noverse.dev/docs/win-config/system/game-mode/), [DXG kernel](https://noverse.dev/docs/win-config/system/dxg-kernel-values/), [HAGS](https://noverse.dev/docs/win-config/system/hags/), [heap type](https://noverse.dev/docs/win-config/system/heap-type/), [memory compression](https://noverse.dev/docs/win-config/system/memory-compression/), [page combining](https://noverse.dev/docs/win-config/system/page-combining/), [services/drivers](https://noverse.dev/docs/win-config/system/services-drivers/), and [scheduled tasks](https://noverse.dev/docs/win-config/system/scheduled-tasks/).
- Power: [power values](https://noverse.dev/docs/win-config/power/power-values/), [power plan](https://noverse.dev/docs/win-config/power/power-plan/), [timer coalescing](https://noverse.dev/docs/win-config/power/timer-coalescing/), [xHCI IMOD](https://noverse.dev/docs/win-config/power/xhci-imod/), [PnP device values](https://noverse.dev/docs/win-config/power/pnp-device-values/), and [NIC power savings](https://noverse.dev/docs/win-config/power/nic-power-savings/).
- Network: [offloads](https://noverse.dev/docs/win-config/network/network-offloads/), [RSS](https://noverse.dev/docs/win-config/network/rss/), and [interrupt moderation](https://noverse.dev/docs/win-config/network/interrupt-moderation/).
- NVIDIA: [NVCPL settings](https://noverse.dev/docs/win-config/nvidia/nvcpl-settings/).
- CPU/IRQ: [interrupt handling and affinities](https://noverse.dev/docs/win-config/affinities/interrupt-handling-affinities/).

Noverse explicitly distinguishes observed behavior from speculation, and documents build, driver, hardware, and topology dependencies. The following settings are therefore handled conservatively:

| Area | Standalone behavior | Rationale |
|---|---|---|
| Game Mode | Enable the supported Windows Game Mode switches already present in the VAIN profile. | Supported OS-level setting; does not force a particular GPU scheduler path. |
| MMCSS | Preserve the OS's current/default profile values; do not set \`SystemResponsiveness=100\`. | Noverse documents that 100 disables MMCSS; \`SchedulerTimerResolution\` is an MMCSS yield/deadline clamp, not the system timer resolution. |
| Timer expiration | Do not force \`SerializeTimerExpiration\` or per-CPU tick-scheduling internals. | Behavior differs between 23H2 and 24H2+ and interacts with Modern Standby and clock ownership. |
| PPM QoS / \`PowerThrottlingOff\` | Do not globally disable QoS. | The Noverse analysis shows it can disable QoS differentiation on supported configurations, while it has no effect on others. It is not a universal FPS switch. |
| DWM / MPO / independent flip | Preserve Windows defaults and supported presentation paths. | Disabling MPO/overlay paths or lowering overlay thresholds can force additional composition and regress latency or compatibility. |
| HAGS / DXG | Preserve hardware/driver-controlled state. | Support and effect depend on GPU, driver and Windows build; no universal DWORD is forced. |
| Heap type, compression, page combining | Leave Windows-managed defaults. | Global changes can affect memory pressure, app compatibility and latency in opposite directions. |
| NIC offloads, RSS, interrupt moderation | Leave adapter-specific defaults; require adapter inventory and measured trace before a change. | Noverse and Microsoft describe CPU/latency trade-offs; one global value cannot optimize every NIC/driver. |
| Interrupt affinity | Do not write static affinity masks. | Requires topology and ISR/DPC trace validation (WPR/WPA/MXA), not a generic static preset. |
| NVIDIA profiles | Do not import a generic NVCPL profile without detecting the installed GPU and driver and preserving per-game settings. | Different graphics APIs and features use different NVIDIA settings. |

The calibrated VAIN timer watcher is the supported system-timer implementation: it queries the supported kernel range through \`ZwQueryTimerResolution\`, measures \`Sleep(1)\` jitter, caches calibration per Windows build/UBR and CPU, and requests the calibrated value only while a supported VAIN game is foregrounded on AC power. Task Scheduler runs it hidden at logon with \`RunLevel Highest\`; it releases the request when the game loses foreground or AC power is disconnected. This is not a hard-coded 5000/5070 hns setting and is separate from MMCSS \`SchedulerTimerResolution\`.

## YAML conversion scope and explicit exclusions

The finalizer verifies all 13 profile files and applies reviewed standalone conversions. It does not equate “downloaded and hash-verified” with “safe to execute.”

- \`01-setup.yml\`: dark theme, wallpaper/lock-screen, selected setup registry settings and the canonical Playbook power plan are converted.
- \`02-security.yml\`: Defender removal, SmartScreen/security disabling, task deletion and UAC shutdown are excluded.
- \`03-apps.yml\`: common runtimes, DirectX and 7-Zip are installed silently; browser-choice blocks remain unselected.
- \`04-debloat.yml\`: blanket AppX, Windows-feature and file removals are excluded to avoid removing user-installed capabilities.
- \`05-services.yml\`: broad service/driver/ELAM/Hyper-V and BCD changes are excluded.
- \`06-performance.yml\`: undocumented watchdog, private kernel, NDIS, timer and device/power-manager overrides are not blindly copied. Noverse-reviewed decisions above supersede these legacy guesses.
- \`07-scheduled-tasks.yml\`: mass disable/delete operations are excluded; only VAIN-owned timer and manual MemDrain tasks are registered.
- \`08-tweaks.yml\`, \`09-privacy.yml\`, and \`10-explorer.yml\`: only selected reversible, reviewed settings are converted.
- \`11-system.yml\`: CPU mitigation, VBS/HVCI, LSA protection, DMA-remapping and device-removal actions are excluded.
- \`12-finalize.yml\`: the standalone finalizer implements its reviewed application, file association, performance-counter, Vain Tools, Governor, theme, and cleanup operations.
- \`13-network.yml\`: destructive IP/Winsock resets and NIC removal/reinstallation are excluded; the separately implemented connectivity helper only changes its explicitly managed targets.

All downloads use pinned URLs and quiet curl output; supported application installers use their publisher's silent switches. UAC elevation remains visible because it is a Windows security consent boundary. A silent installer does not mean suppressing required UAC consent or hiding a failed integrity check.

## Task Scheduler behavior and error handling

The timer and manual MemDrain tasks are owned under \`\\VAIN\\\`. The helper snapshots existing task XML before changing them, stops/releases the old timer watcher, updates the two VAIN task definitions, verifies their action paths and highest run level, and starts the timer watcher. If the VAIN folder exists already, a failed create is followed by a fresh exact-path lookup so \`0x800700B7\` is treated as an idempotency race only when the folder can actually be opened. Unrelated task names are not removed.

Registry writes first use the writable RegistryKey API, then use the Registry provider fallback on a direct SetValue failure, and read values back. Failures for Vain Governor per-process rule values are treated as critical rather than silently accepting an incomplete Thread Director profile. The helper records whether provider fallback was needed and continues to support rollback from the state snapshot.
