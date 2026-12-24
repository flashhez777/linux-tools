# CPU technology mapping

| Technology | Kernel interface | FLASH behavior |
|---|---|---|
| Intel Turbo Boost 2.0 | CPUFreq boost or intel_pstate/no_turbo | Reversible boost permission |
| Intel Turbo Boost Max 3.0 | HWP/favored-core scheduler support | No separate userspace toggle; unknown unless reliably exposed |
| Intel Speed Shift / HWP | intel_pstate, CPUFreq EPP | Detect and tune exposed EPP/governor hints |
| Intel Thread Director / HFI | CPU flags and kernel support | Report capability; kernel scheduler remains owner |
| P/E/LP-E topology | CPU topology core_type, cpu_capacity | Capacity-aware placement hints |
| AMD Precision Boost 2 | CPUFreq boost / amd-pstate | Reversible boost permission |
| AMD CPPC | amd-pstate policy attributes | Discover driver and performance interfaces |
| AMD preferred cores | amd_pstate_hw_prefcore, amd_pstate_prefcore_ranking | Use ranking or kernel CPU-capacity fallback |
| PBO / Curve Optimizer | Firmware-specific; no universal writable ABI | Not written |
| SMT / HTT | /sys/devices/system/cpu/smt/control | Explicit opt-in toggle with restore point |
| NUMA | /sys/devices/system/node/node*/cpulist | CPU-to-node mapping |
| Thermal / power telemetry | thermal and powercap sysfs | Read-only telemetry |

Linux CPUFreq drivers, scheduler, ACPI/CPPC and firmware retain ownership of frequency selection, voltage, thermal protection and boost algorithms. FLASH changes only documented writable controls and never promises a target frequency.
