# FLASH CPU Maximum-Performance and Architecture Engine

FLASH now uses a **maximum-performance policy** for every CPUFreq policy it owns:

- Prefer the kernel's `performance` governor.
- If the driver does not expose it, use the strongest available non-`powersave` fallback (`schedutil`, then `ondemand`, then `conservative`).
- Request EPP `performance` only. Do not select `balance_power`, `power`, or a balanced EPP.
- When `power-profiles-daemon` owns the policy, request `performance` only. There is no balanced or power-saver fallback.
- Reapply the policy on each daemon cycle. The system service currently polls every 15 seconds.

## CPU execution architecture

The CPU-side engine borrows high-level software design goals associated with accelerator architectures, but it does not pretend a CPU can become a Blackwell GPU.

It discovers only capabilities the running kernel exposes:

- Hybrid core topology from CPU capacity, core-type, and Intel CPU-type sysfs data.
- SIMD instruction tiers such as SSE4.2, AVX, AVX2, AVX-512, ARM NEON/SVE/SVE2.
- Matrix instruction engines such as Intel AMX or ARM SME when present in `/proc/cpuinfo`.
- Shared CPU cache domains and last-level cache size from CPU sysfs.
- Physical/logical core counts and SMT topology.

The generated workload environment exports these facts as `FLASH_CPU_*` hints. OpenMP and MKL receive a fixed thread count, core placement, and spread binding (`OMP_DYNAMIC=FALSE`, `MKL_DYNAMIC=FALSE`). These are workload hints: an application must use a compatible compiler/runtime/library to benefit from AVX/AMX/SVE instructions. FLASH does not patch binaries, execute unsupported instructions, force reduced precision, or fabricate Tensor Cores, CUDA, NVLink, or GPU hardware.

## Thermal and firmware boundaries

The performance request does **not** disable thermal protection. Linux thermal governors, CPU hardware throttling, firmware limits, and platform current/power limits remain authoritative. At high temperature FLASH keeps the requested governor/EPP preference but does not bypass firmware protections. Hardware boost permission is still only enabled through a supported kernel control and is not changed when temperature telemetry is unavailable or the CPU is hot.

The request is best-effort, not a physical guarantee that every core will run at its rated maximum clock. Actual frequency depends on CPU model, workload, firmware, cooling, battery state, and kernel driver.

## Important driver and service-manager exceptions

- TLP, auto-cpufreq, tuned, Intel LPMD, laptop-mode, and system76-power remain authoritative when active. FLASH does not disable or fight these managers. Configure the external manager for performance before expecting FLASH to own CPUFreq.
- Some drivers expose no `performance` governor. FLASH will not write `powersave` just to make the policy file accept a value.
- Intel `intel_pstate` active mode has driver-specific governor semantics: its `powersave` algorithm is not the generic CPUFreq `powersave` governor. FLASH still will not select that label; use the exposed `performance` setting and EPP `performance` where available.

## Install / update

Run the existing installer to update the tuner and its systemd service:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-install.sh -o /tmp/flash-performance-tuner-install.sh && sudo bash /tmp/flash-performance-tuner-install.sh
```

Check the effective policy and detected CPU capabilities:

```bash
sudo flash-performance-tuner status
sudo flash-performance-tuner hardware
sudo journalctl -u flash-performance-tuner -f
```
