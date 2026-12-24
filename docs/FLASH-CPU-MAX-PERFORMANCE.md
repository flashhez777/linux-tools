# FLASH CPU Maximum-Performance and Architecture Engine

FLASH now uses a **maximum-performance policy** for every CPUFreq policy it owns:

- Prefer the kernel's `performance` governor.
- If the driver does not expose it, use the strongest available non-`powersave` fallback (`schedutil`, then `ondemand`, then `conservative`).
- Request EPP `performance` only. Do not select `balance_power`, `power`, or a balanced EPP.
- The installer takes exclusive policy ownership by masking and stopping detected competing services (`tlp`, `power-profiles-daemon`, `auto-cpufreq`, `tuned`, `tuned-ppd`, `intel-lpmd`, `laptop-mode`, and `system76-power`). It records their prior enabled/active states and restores them on uninstall.
- Set a supported `intel_pstate/max_perf_pct` control to `100`; raise each per-policy `scaling_max_freq` to the driver-reported `cpuinfo_max_freq`.
- The installer's requested `FLASH_CPU_MAX_FREQUENCY_LOCK=1` mode also sets `intel_pstate/min_perf_pct=100` and each writable `scaling_min_freq=cpuinfo_max_freq`. This pins the software performance floor at the highest operating point exposed by the active driver, so ordinary idle/governor downclocking is prevented. All writes are recorded and restored only while their values remain FLASH-owned.
- The kernel-managed hardware turbo/boost permission is enabled whenever exposed. On Intel systems where active HWP exposes `hwp_dynamic_boost`, FLASH also enables the kernel's short I/O-wakeup P-state floor boost and restores its previous value on stop. Physical thermal/current/firmware limits still throttle the CPU when necessary.
- NUMA nodes, per-node online CPU lists, memory capacity and distance tables are discovered from sysfs. These are exported as `FLASH_NUMA_*` environment hints alongside CPU/core/cache/ISA data; FLASH does not force a global memory policy or bind every application to one NUMA node.
- The service runs as the root systemd unit `flash-performance-tuner.service`, is enabled for boot, is independent of terminal/login sessions, reports to the journal, and is supervised by systemd's watchdog/restart policy.
- Reapply the policy on each daemon cycle. The system service currently polls every 15 seconds.
- `throughput` is now the default process profile, selecting all online logical CPUs rather than pinning general work to P-cores only.

## CPU execution architecture

The CPU-side engine borrows high-level software design goals associated with accelerator architectures, but it does not pretend a CPU can become a Blackwell GPU.

It discovers only capabilities the running kernel exposes:

- Hybrid core topology from CPU capacity, core-type, and Intel CPU-type sysfs data.
- SIMD instruction tiers such as SSE4.2, AVX, AVX2, AVX-512, ARM NEON/SVE/SVE2.
- Matrix instruction engines such as Intel AMX or ARM SME when present in `/proc/cpuinfo`.
- Shared CPU cache domains and last-level cache size from CPU sysfs.
- Physical/logical core counts and SMT topology.

The generated workload environment exports these facts as `FLASH_CPU_*` hints. OpenMP and MKL receive a fixed thread count, core placement, and spread binding (`OMP_DYNAMIC=FALSE`, `MKL_DYNAMIC=FALSE`). These are workload hints: an application must use a compatible compiler/runtime/library to benefit from AVX/AMX/SVE instructions. FLASH does not patch binaries, execute unsupported instructions, force reduced precision, or fabricate Tensor Cores, CUDA, NVLink, or GPU hardware.

## Linux-native boot, session and service-host compatibility

The combined installer also deploys a Linux-native compatibility runtime:

- **flash-wininit** is a subordinate boot coordinator. It runs under systemd and checks that PID 1 remains the existing Linux init system. It does not replace /sbin/init, take PID 1, or start a competing init system.
- **flash-csrss** maintains a read-only inventory of logind sessions (user, seat, TTY, session type and active/remote state). It is not a replacement for the Linux kernel console, terminal emulator, desktop compositor, or systemd-logind.
- **flash-svchost** selects a memory-aware service-host layout for the two FLASH-owned system services. At or below **3.5 GiB (3,670,016 KiB)**, their systemd units share flash-hosts-shared.slice. Above that threshold, the CPU tuner and session runtime use separate systemd slices.
- The split operates on **systemd cgroups and resource-accounting groups**. Linux daemons remain separate executable processes; FLASH does not combine unrelated daemons into one process, inject Windows processes into /proc, or manage services outside its explicit allowlist.

The hardware-aware process scheduler is installed alongside the tuner. Use the integrated entry points:

```bash
flash-performance-tuner scheduler hardware
flash-performance-tuner scheduler system status
flash-performance-tuner scheduler idle
flash-performance-tuner scheduler interrupts status
flash-performance-tuner runtime wininit status
flash-performance-tuner runtime csrss sessions
flash-performance-tuner runtime svchost status
```

Equivalent convenience commands are flash-wininit status, flash-csrss sessions, and flash-svchost status. The DWM watcher is a per-user systemd service and only tunes the dwm window manager's own process threads. IRQ affinity remains an explicit administrator action and is restored by the combined uninstaller when still FLASH-owned.
## Thermal and firmware boundaries

The performance request does **not** disable thermal protection. Linux thermal governors, CPU hardware throttling, firmware limits, and platform current/power limits remain authoritative. FLASH enables the existing kernel boost permission without bypassing those protections. `max_perf_pct=100` and `scaling_max_freq=cpuinfo_max_freq` remove software caps only; they do not increase the silicon frequency rating or sustained package power budget.

The frequency-floor lock is a best-effort request, not a physical guarantee that every core will remain at its advertised maximum clock. Firmware, thermal/current limits, VRM limits, package power limits and hardware protection may still throttle the CPU. Expect higher idle power, fan noise, heat and battery drain. Some drivers do not expose writable minimum-frequency controls; those policies are reported as unsupported rather than being modified through undocumented MSRs.

## Important driver and service-manager exceptions

- TLP, auto-cpufreq, tuned, Intel LPMD, laptop-mode, and system76-power remain authoritative when active. FLASH does not disable or fight these managers. Configure the external manager for performance before expecting FLASH to own CPUFreq.
- Some drivers expose no `performance` governor. FLASH will not write `powersave` just to make the policy file accept a value.
- Intel `intel_pstate` active mode has driver-specific governor semantics: its `powersave` algorithm is not the generic CPUFreq `powersave` governor. FLASH still will not select that label; use the exposed `performance` setting and EPP `performance` where available.

## Install / update

The service is a root-owned systemd background daemon. It starts at boot, runs without an open terminal or logged-in desktop, and systemd monitors it with a watchdog. Run the installer to install or update it:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-install.sh -o /tmp/flash-performance-tuner-install.sh && sudo bash /tmp/flash-performance-tuner-install.sh
```

Check the effective policy and detected CPU capabilities:

```bash
sudo flash-performance-tuner status
sudo flash-performance-tuner hardware
sudo systemctl status flash-performance-tuner
sudo journalctl -u flash-performance-tuner -f
```

## Power-manager takeover and recovery

The installer automatically runs the equivalent of:

```bash
sudo flash-performance-tuner takeover
```

FLASH masks/stops only the known CPU power-policy services listed above. It does not uninstall their packages, change BIOS settings, disable `thermald`, disable thermal cooling devices, change kernel thermal zones, write MSRs directly, or bypass CPU protections. By default the installer now requests a maximum-frequency floor lock; set `FLASH_CPU_MAX_FREQUENCY_LOCK=0` in `/etc/default/flash-performance-tuner` and restart the service to restore normal idle downclocking.

To restore the previous power-manager service states without uninstalling FLASH:

```bash
sudo flash-performance-tuner release-takeover
```

The dedicated `flash-performance-tuner-uninstall.sh` remover disables the session runtime and DWM watcher, restores FLASH-owned IRQ affinity, removes its generated service-host drop-ins/slices, restores CPU settings, and releases the saved power-manager takeover. Custom binaries and units are preserved. The installer itself is install/update-only and has no `--uninstall` mode. The recovery record is stored in `/var/lib/flash-performance-tuner/manager-takeover.json`. If an administrator changes a service after FLASH masks it, release leaves that service alone rather than overwriting the newer decision.

## Hardware identity and acceleration

FLASH reports the CPU's actual online CPU count, kernel-exported hybrid topology, and supported instruction features. It does not inject synthetic CPUs or alter kernel CPU accounting. A host with fewer than 192 physical cores cannot be transformed into a 192-core CPU by a kernel module or a sysfs write.

Intel's documented high-frequency favored-core feature is **Intel Turbo Boost Max Technology 3.0**, not a generic "Turbo Boost 4.0". It identifies favored cores and directs critical workloads to them when power and thermal headroom allow. The Linux kernel and CPU firmware own that hardware path; FLASH can expose telemetry and choose process affinity, but cannot create extra turbo bins or a proprietary new boost technology.

Likewise, AVX/AVX-512, AMX, NEON, SVE and SME are real CPU instruction paths, not fabricated Tensor Cores. FLASH may expose supported ISA paths to compatible CPU compute software. CPU ray tracing or image upscaling can be implemented as software workloads, but they are not NVIDIA RT/DLSS hardware or DLSS itself.


## Dedicated removal

The installer is install/update-only. Remove the tuner with the separate script; it stops the root system service, restores only still-FLASH-owned CPU settings, releases any saved power-manager takeover, and preserves recovery data if restoration fails:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-uninstall.sh -o /tmp/flash-performance-tuner-uninstall.sh && sudo bash /tmp/flash-performance-tuner-uninstall.sh
```
