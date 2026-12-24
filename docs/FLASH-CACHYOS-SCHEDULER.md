# FLASH CachyOS Scheduler Integration

FLASH integrates the parts of the CachyOS scheduler stack that can be managed safely from Kali/Debian userspace. It does not claim that a userspace tool can add missing kernel code.

## Scheduler layers

There are three different mechanisms:

1. **The normal Linux kernel scheduler.** Modern kernels use EEVDF for fair-class tasks. Some kernels include BORE or other scheduler patches in the kernel itself.
2. **BORE controls.** BORE is kernel code. The FLASH manager detects /proc/sys/kernel/sched_bore and its related sysctls, then applies the referenced CachyOS defaults only when the running kernel exposes those controls.
3. **sched-ext (SCX).** With CONFIG_SCHED_CLASS_EXT enabled, Linux can temporarily delegate scheduling to a BPF scheduler such as scx_lavd, scx_bpfland, or scx_p2dq. scx_loader and scxctl manage scheduler selection and modes. Stopping sched-ext returns scheduling to the kernel's normal scheduler.

An installed scx_* executable is not enough on its own: the running kernel must expose sched-ext, and a compatible loader/controller must be installed. FLASH detects these prerequisites and skips unsupported operations. It does not download unverified sched-ext BPF binaries or inject BORE/sched-ext into a running kernel.

## Automatic setup

The combined FLASH installer installs:

- flash-cachyos-scheduler.py as /usr/local/bin/flash-cachyos-scheduler
- flash-cachyos-scheduler.service, a root-owned boot-time oneshot that runs flash-cachyos-scheduler auto
- the existing FLASH CPU/hybrid scheduler

The automatic setup:
- Applies BORE defaults only when the kernel exposes BORE sysctls.
- Detects sched-ext and scx_loader.service.
- Refuses to run the legacy scx.service alongside scx_loader.service.
- Preserves an existing installed scheduler/profile in scx_loader configuration.
- If no default is configured, selects the first installed stable scheduler in this order: LAVD, BPFland, P2DQ, Rusty, FLASH, Cosmos, Beerland.
- Skips sched-ext when the kernel, loader or compatible scheduler binaries are missing.
- Leaves experimental schedulers out of automatic selection.

The service runs with root because BORE sysctls and BPF scheduler loading require system privileges. The userspace FLASH hardware/noise watcher remains a normal user service.

## Commands

~~~bash
# Detect kernel support, current scheduler, loader and installed binaries
sudo flash-performance-tuner cachyos status

# List installed schedulers and the reference catalog
sudo flash-performance-tuner cachyos list

# Show named modes and their documented flag references
sudo flash-performance-tuner cachyos profiles

# Apply BORE defaults and configure only available scheduler components
sudo flash-performance-tuner cachyos auto

# Explicitly select a scheduler/profile (requires root and sched-ext support)
sudo flash-performance-tuner cachyos switch --sched lavd --profile gaming
sudo flash-performance-tuner cachyos switch --sched bpfland --profile lowlatency
sudo flash-performance-tuner cachyos switch --sched p2dq --profile powersave

# Stop sched-ext and return to the kernel scheduler
sudo flash-performance-tuner cachyos stop

# Restore the configured scx_loader default
sudo flash-performance-tuner cachyos restore

# Inspect and manage BORE sysctls exposed by this running kernel
sudo flash-performance-tuner cachyos bore status
sudo flash-performance-tuner cachyos bore defaults
sudo flash-performance-tuner cachyos bore apply-defaults
sudo flash-performance-tuner cachyos bore restore
~~~

scx_loader is the owner of the named modes (Auto, Gaming, LowLatency, PowerSave, Server). FLASH passes the selected mode to scxctl; it does not guess scheduler-specific flags or overwrite custom mode arrays. The reference flag list is informational and for review.

## BORE values and rollback

The referenced CachyOS BORE 6.18 patch defines these default values:

| Sysctl | Reference value |
|---|---:|
| sched_bore | 1 |
| sched_burst_inherit_type | 2 |
| sched_burst_smoothness | 1 |
| sched_burst_penalty_offset | 24 |
| sched_burst_penalty_scale | 1536 |
| sched_burst_cache_lifetime | 75000000 |
| sched_burst_protect_slice_lv | 1 |
| sched_credit_cap_us | 16000 |

Only files actually exposed by the running kernel are used. Values are range-checked and read back after writing. Original values and FLASH-applied values are saved in /var/lib/flash-cachyos-scheduler/bore-state.json.

At boot, procfs sysctls may have returned to their kernel defaults. FLASH recognizes its saved original value and reapplies the configured value. If a current value is neither the saved original nor the last FLASH-applied value, FLASH treats it as an administrator/external change and refuses to overwrite it. Restore only reverts values still owned by FLASH; values already back at their original defaults are treated as restored.

## Scheduler choices and safety

- **LAVD** is a latency-oriented option and is a sensible desktop/gaming candidate when installed.
- **BPFland** offers cache-aware interactive and latency modes.
- **P2DQ** provides LLC-aware scheduling modes, including performance and efficiency.
- **FLASH**, **Cosmos**, and **Beerland** are available where supplied by the installed scheduler package; their modes are delegated to scx_loader.
- **Cake**, **Forge**, **Pandemonium**, **Tickless**, and other experimental entries are not automatically selected.
- scx_tickless requires a deliberately planned nohz_full= CPU set. FLASH checks for that boot parameter and refuses to start tickless without it. It never edits GRUB, isolates CPUs, or disables periodic ticks automatically.
- FLASH refuses to manage sched-ext when both scx.service and scx_loader.service are active/enabled, because two managers must not compete.
- Scheduler switching requires root. Inspection and listing are read-only.

Changing the scheduling class can improve one workload and degrade another. Benchmark the same workload before/after, monitor audio latency and frame-time variance, and retain a way to boot the normal kernel scheduler.

## Windows tweak concepts adapted to Linux

The safe portable concepts from Falcon Tweaks / LuSlower are handled through Linux-native mechanisms rather than copied registry edits:

- Foreground/background CPU placement uses the existing FLASH hybrid CPU scheduler and per-process affinity tools.
- Timer wakeup coalescing uses per-thread timerslack_ns; it does **not** change Windows timer resolution, the Linux kernel tick rate, nohz_full, or global scheduler tick policy.
- Existing process-director nice/affinity controls remain available for user-selected applications.
- Windows-specific registry values, service names, driver removal, Windows Update/security changes, and device-specific registry tweaks are not applied to Linux.

## Automatic scheduler-noise manager

The hardware scheduler installs flash-hardware-scheduler-noise.service as a user-level systemd service. It polls the X11/EWMH active window and uses these targets for eligible processes:

| Role | Timer slack |
|---|---:|
| Foreground application | 5000 ns |
| Background application | 1000000 ns |

The manager protects audio, networking, desktop/session, input, accessibility, keyring, browser, communication, media and FLASH service processes. It only adjusts processes owned by the logged-in user. On Wayland, a missing display connection, an unidentified active window, or an active-window PID that is not a live process owned by the desktop user, it restores its prior values and skips that cycle.

Each changed thread is recorded with its process/thread start-time identity, UID, original timer slack, applied value and command name. Restore only writes back when the current value still matches FLASH's applied value; unrelated administrator/user changes are left untouched.

~~~bash
# Inspect support and currently detected active window
flash-performance-tuner scheduler noise status

# Read-only per-process/per-thread timer-slack report
flash-performance-tuner scheduler noise scan

# Manually apply to a chosen eligible process
flash-performance-tuner scheduler noise apply --pid 1234 --role background

# Restore all values still owned by FLASH
flash-performance-tuner scheduler noise restore

# View logs for the current desktop user
journalctl --user -u flash-hardware-scheduler-noise -f
~~~

## Startup application management

The companion Startup Manager provides a reversible XDG autostart layer:

~~~bash
flash-performance-tuner startup scan
flash-performance-tuner startup plan --profile gaming
flash-performance-tuner startup apply --profile gaming
flash-performance-tuner startup restore
flash-performance-tuner startup services
flash-performance-tuner startup processes --top 30
~~~

Profiles only defer recognized optional applications. Core desktop, network, audio, input and session services are protected; cloud-sync apps and unknown entries remain review-only. System services are never bulk-disabled.

## Recovery and uninstall

Restore individual scheduler settings before uninstalling:

~~~bash
sudo flash-performance-tuner cachyos restore-loader-service
sudo flash-performance-tuner cachyos restore-loader-config
sudo flash-performance-tuner cachyos bore restore
flash-performance-tuner scheduler noise restore
flash-performance-tuner startup restore
~~~

The dedicated FLASH uninstaller performs these restores before deleting the manager. If a file or setting has changed externally, restore reports a conflict and preserves recovery data instead of overwriting it.

## References

- CachyOS scheduler guide: https://wiki.cachyos.org/configuration/sched-ext/
- Linux sched-ext documentation: https://docs.kernel.org/scheduler/sched-ext.html
- sched-ext / scx project: https://github.com/sched-ext/scx
- scx-loader: https://github.com/sched-ext/scx-loader
