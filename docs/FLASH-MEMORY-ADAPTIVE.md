# FLASH Adaptive Memory Controller

The adaptive controller complements FLASH Memory Guardian's boot-time zram setup. It samples Linux memory pressure and adjusts a small, reversible set of kernel VM settings. A systemd timer starts a short-lived root-owned oneshot every 30 seconds; it does not keep a polling daemon resident.

## Signals

Each cycle reads:

- `MemAvailable` and `MemTotal` from `/proc/meminfo`.
- Memory PSI `some` and `full` `avg10` values from `/proc/pressure/memory`.
- The change in `pswpout` from `/proc/vmstat` between samples.
- Top process RSS and growth for the same PID/start-time identity across samples.
- Active swap devices and zram `mm_stat`/`mem_limit` data.

A process growing quickly can raise the policy one level when available memory is already constrained. The controller reports the largest RSS processes; it does not kill, renice, or impose per-process memory limits.

## Adaptive policy

The pressure levels are intentionally hysteretic:

| Level | Main signals | Swappiness with zram |
|---|---|---:|
| Normal | More than 18% available, low PSI and little swap-out | 100 |
| Moderate | 18% or less available, PSI/swap activity, fast process growth, or zram pool at least 80% used with constrained RAM | 120 |
| High | 10% or less available, PSI `some` at least 5%, PSI `full` at least 0.5%, heavy swap-out, or zram at least 95% used with low available RAM | 140 |
| Critical | 5% or less available, PSI `some` at least 15%, or PSI `full` at least 2% | 160 |

The values are offsets from the original swappiness policy; zram uses at least 100 as its normal baseline. Disk-swap-only systems use the system's original baseline plus smaller pressure increments. Values are clamped to Linux's supported 1–200 range. A higher swappiness is used only when swap is active.

Two consecutive samples are required to move to a higher non-critical level; three are required to step down. Critical pressure is acted on immediately. With zram active, `vm.page-cluster` is set to 0 to avoid swap-in readahead; without zram, its original value is preserved.

The controller saves the kernel values it first observes for the current boot. If an administrator or another tool changes a managed sysctl after FLASH has touched it, FLASH detects the difference and relinquishes control of that setting. On uninstall, only unchanged FLASH-owned values are restored.

## Root privilege and zram control

The adaptive systemd service runs as `User=root` and `Group=root`. It retains systemd's default capability set except module insertion, which remains blocked in this short-lived controller. The unit disables kernel-tunable write protection and grants writable paths only to `/proc/sys/vm`, `/sys/block`, and FLASH's state directory. It does not use a custom setuid helper or a separate privileged daemon.

The installer snapshots active zram devices before and after starting the FLASH Memory Guardian service. Only a single device that becomes newly active in that operation is added to the adaptive ownership allowlist. Pre-existing zram devices are not registered or modified. If ownership is ambiguous, the installer skips zram writes.

For a registered FLASH-owned zram device, the controller can adjust the runtime `mem_limit` sysfs setting:

| Pressure | Target relative to its original FLASH limit |
|---|---:|
| Normal | 100% |
| Moderate | 92% |
| High | 82% |
| Critical | 72% |

A lower limit is applied only when disk swap is active. The target is never set below current zram physical usage plus the larger of 64 MiB or 2% of physical RAM, and never above the original limit. An original limit of zero (unlimited) is left unchanged. If an administrator or another tool changes `mem_limit` after FLASH has applied a value, FLASH relinquishes control of that device. On uninstall, the original limit is restored only when the current value still matches FLASH's last applied value.

FLASH does not reset a zram device, resize its logical `disksize`, change its compression algorithm, or manipulate foreign zram devices. The Linux kernel documents `mem_limit` as runtime-changeable; these controls are intentionally narrower than reinitializing an active device.

## Disk-swap fallback

During installation, the controller provisions a fallback swapfile only when it finds no active or configured disk swap. It supports ext4 and XFS only, uses `fallocate`, sets mode 0600, runs `mkswap`, and adds a FLASH-marked `nofail` fstab entry at priority 10. The size is one quarter of detected RAM, clamped to 1–8 GiB. It requires the complete file size plus a free-space reserve of at least 2 GiB or 10% of the filesystem, whichever is larger.

Existing swap partitions and swapfiles are left alone. Btrfs, ZFS, overlay and unknown filesystems are not modified. FLASH never changes a zram device's logical disk size, resets it, or changes its compression algorithm while active. It can change only the runtime memory ceiling (`mem_limit`) for a device explicitly registered as FLASH-owned, and only when disk swap is active; current compressed allocation plus headroom is always preserved. Zram's physical allocation otherwise continues to grow and shrink under normal kernel swap management.

## What it deliberately does not do

- It does not clear page cache, dentries, or slab caches to manufacture a lower usage percentage.
- It does not kill processes, change OOM scores, or rewrite application/cgroup limits.
- It does not write arbitrary kernel memory, reset or resize active zram devices, change the zram compression algorithm while active, or tune unregistered zram devices.
- It does not claim that a lower "used RAM" percentage necessarily means better performance.

A reported 55% used is normally not a fault by itself. On Linux, `MemAvailable` and PSI are more useful than a single used-percentage number because reclaimable cache is counted differently by different monitors.

## Operations

Inspect the current snapshot:

```bash
sudo /usr/bin/python3 /usr/local/lib/flash-memory-guardian/flash_memory_adaptive.py --status
systemctl status flash-memory-adaptive.timer
journalctl -u flash-memory-adaptive.service -n 50 --no-pager
```

The controller runs automatically after installation and at boot. To remove FLASH-owned components, stop the timer and restore settings with the installer:

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-memory-guardian.sh \
  -o /tmp/install-flash-memory-guardian.sh
sudo bash /tmp/install-flash-memory-guardian.sh --uninstall
```

An unused FLASH-managed swapfile is removed on uninstall. If it still contains swapped pages or cannot be safely deactivated, it is retained rather than risking data loss. Foreign swap devices and administrator-owned sysctl changes are preserved.
