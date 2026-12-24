# FLASH Kali System Tuner — Native Hyyote/DARKSTAR Port

This is a Linux-native adaptation of the performance ideas in [Hyyote's in-depth Windows tweaking guide](https://github.com/Hyyote/In-depth-Windows-tweaking), [Hyyote's tweak collection](https://github.com/Hyyote/files-), and [DARKSTAR](https://github.com/Hyyote/DARKSTAR). It does not port Windows APIs, registry files, driver binaries, or kernel patches.

## Design

The Kali System Tuner remains the top-level orchestrator. It delegates CPU governor/EPP/turbo/swap and thermal-aware decisions to the existing FLASH Adaptive Performance Tuner, process/thread affinity to the FLASH hardware scheduler, audio to the audio tuner, network queue management to FLASH QoS, and vendor GPU controls to the AMD/NVIDIA/Intel tools already in this repository.

The added native hardware profile only writes standard kernel sysfs controls and ethtool EEE settings. It is an explicit user action; installation and a normal apply without --hardware-profile do not change device power settings.

## Native Hyyote/DARKSTAR mapping

| Hyyote/DARKSTAR concept | Kali/Linux-native implementation |
|---|---|
| Intelligent game thread detection | game inspect reads /proc/<pid>/task, thread comm, wchan, stat and schedstat. It returns confidence-scored main/render/audio/network/worker hints. |
| Main/render thread on P-cores; worker/network on E-cores | Use the existing FLASH CPU topology and hybrid scheduler. Analysis is diagnostic only; it does not pin threads based on names. |
| Process/thread priority and affinity | Existing FLASH Hardware Scheduler and Process Director. No real-time priority or critical system daemon boosts are applied by the Kali System Tuner. |
| Close background apps during a game | Do not kill processes. Use the existing process director's normal-priority/affinity policy and timer-slack coalescing; core desktop, audio, input and network components stay protected. |
| USB selective suspend | Per-device USB power/control=on for detected HID, audio and network peripherals only. Hubs, mass-storage and unknown devices are not bulk-modified. |
| PCIe ASPM | Select the kernel-exposed performance policy when the running kernel provides it. No PCI configuration-space writes or BAR guesses. |
| GPU/device runtime power management | Set power/control=on only for bound GPU, NIC, audio and USB-controller devices exposed under PCI sysfs. Vendor clocks, voltage and power limits remain with their driver control panel. |
| SATA link power management | Select max_performance only when the host advertises it in available_link_power_management_policy. |
| Ethernet Energy Efficient Ethernet | Disable EEE on active wired interfaces only when ethtool exposes an enabled EEE state; original state is recorded. |
| HPET / timer / clock tweaks | Read-only clocksource, clockevent, NO_HZ_FULL, CPU-idle and thermal inventory. No guessed HPET disabling or boot-parameter changes. |
| Core parking / CPU idle | Delegate CPU governor/EPP and adaptive policy to the existing CPU tuner; C-states and thermal protections are not disabled globally. |
| AMD/NVIDIA GPU P-states and display controls | Use the repository's driver-aware GPU control panels; no generic register writes or unsupported vendor control is guessed. |
| Network queue/QoS | Existing FLASH QoS Scheduler and IRQ-affinity tools; the Kali Tuner does not create a second network shaper or irqbalance controller. |
| Storage maintenance | Optional systemd weekly fstrim.timer; no cache/log deletion, write-cache disabling or filesystem policy rewrite. |
| Windows telemetry/service/driver removal | Not ported. Kali security, update, audit, logging, authentication and driver services remain intact. |

## Hardware inventory and low-latency profile

Run as the normal desktop user:

~~~bash
flash-kali-system-tuner hardware status
flash-kali-system-tuner hardware plan --profile gaming
flash-kali-system-tuner hardware plan --profile low-latency
~~~

The report includes PCIe ASPM policy and options, latency-sensitive USB peripherals, bound PCI runtime-power controls, SATA link-power policies, active wired EEE state, GPU driver inventory, clocksource/clockevents, CPU idle-state flags, NVMe APST parameter telemetry, thermal zones and NO_HZ_FULL boot configuration.

Apply the profile explicitly:

~~~bash
flash-kali-system-tuner hardware apply --profile gaming
# or combine with the normal user-level tuner:
flash-kali-system-tuner apply --hardware-profile gaming
~~~

The system helper requests sudo only for the kernel-exposed sysfs/ethtool writes. It refuses to compete with TLP, power-profiles-daemon, auto-cpufreq, tuned or intel-lpmd. It saves original/applied values under /var/lib/flash-kali-system-tuner/hardware-state.json before writes. The profile:
- Keeps selected HID, USB audio and USB network devices out of runtime autosuspend.
- Keeps bound GPU, NIC, audio and USB-controller PCI devices out of runtime autosuspend.
- Selects PCIe ASPM performance where available.
- Selects SATA max_performance where advertised.
- Disables EEE only on active wired interfaces where EEE is currently enabled and supported.

This increases idle power and may increase heat. It can reduce device wake latency but is not guaranteed to improve FPS or frame-time stability on every device. Apply on AC power and compare identical workloads before/after. Do not apply a profile while another power manager owns device policy.

Restore:

~~~bash
flash-kali-system-tuner hardware restore
flash-kali-system-tuner restore --hardware
~~~

Restore changes only values that still equal FLASH's last applied value. If a user, administrator, kernel or another tool has changed a setting, FLASH reports a conflict and leaves that value untouched. Missing devices are reported and their recovery records are retained; the Kali Tuner uninstaller stops until the missing device is reconnected and restored.

## DARKSTAR-inspired game-thread analysis

Inspect a running game process without changing it:

~~~bash
flash-kali-system-tuner game inspect --pid 1234
~~~

The report includes per-thread CPU ticks, current CPU, runtime, run-queue wait, wait channel, and a heuristic role. Main/render/audio are performance candidates; network/worker are efficiency candidates. This is diagnostic rather than authoritative: thread names and wait channels are application-defined and may be absent, misleading or reused. The Tuner never applies affinity or priority from a low-confidence classification.

For actual CPU placement, use the existing hardware-aware scheduler and review its plan before changing a process:

~~~bash
flash-performance-tuner scheduler topology
flash-performance-tuner scheduler plan --profile interactive
flash-performance-tuner scheduler threads list --pid 1234
flash-performance-tuner scheduler threads tune --pid 1234 --profile interactive --strategy spread
~~~

## Why some Windows tweaks are intentionally excluded

The Hyyote collection includes direct MSR/PCI/MMIO writes, power-limit removal, forced multipliers, thermal-throttle disabling, memory scrambler changes, Spectre/Meltdown mitigation removal, HPET/BCD changes, interrupt-affinity edits based on guessed PCI topology, driver deletion, and irreversible diagnostic/telemetry removal. These do not have a safe universal Linux equivalent. FLASH does not expose arbitrary /dev/mem, raw MSR, generic PCI config writes, or an unsigned/undocumented kernel driver to emulate them.

Linux already owns scheduling, frequency scaling, power states, interrupts, clocks and device runtime PM through kernel drivers and sysfs. FLASH uses those documented interfaces when available and reports an unsupported control instead of guessing register addresses or forcing firmware state.

## References

- Hyyote in-depth Windows guide: https://github.com/Hyyote/In-depth-Windows-tweaking
- Hyyote tweak collection: https://github.com/Hyyote/files-
- Hyyote DARKSTAR game optimizer: https://github.com/Hyyote/DARKSTAR
- Linux CPUFreq: https://docs.kernel.org/admin-guide/pm/cpufreq.html
- Linux PCIe ASPM: https://docs.kernel.org/PCI/pci.html
- Linux device power management: https://docs.kernel.org/driver-api/pm/devices.html
- Linux sched-ext: https://docs.kernel.org/scheduler/sched-ext.html
