# FLASH Hardware-Aware Scheduler

FLASH Hardware Scheduler is an opt-in Linux process-placement tool for Kali/Debian. It complements the existing CPU performance tuner; it does not replace the Linux kernel scheduler.

## Hardware discovery

The inventory reads the running kernel's exposed data rather than attempting to infer unsupported hardware:

- Intel and AMD CPU vendor/model/family/stepping/microcode, online CPUs, SMT siblings, hybrid CPU capacity and Intel Core/Atom CPU-type groups when available.
- CPU instruction features exposed in /proc/cpuinfo: SSE, AVX/AVX10, AVX2, AVX-512 subsets, VNNI, AMX, ARM NEON/SVE/SVE2/SME and other listed features. FLASH retains the complete raw kernel flag set (including extensions unknown to its curated vector-tier labels) and exports it to workloads.
- AMD P-State preferred-core enablement and per-core ranking, plus Intel ITMT status, where the kernel exposes them. These remain kernel scheduler inputs; FLASH reads rather than replaces them.
- Intel NPU (intel_vpu) and Intel GNA (intel_gna/gna driver plus exposed PCI device node), AMD XDNA NPU (amdxdna), AMD ROCm KFD, Intel/AMD/NVIDIA GPU-compute device indicators, Coral Edge TPU and TPU runtime-library indicators. GNA is detected only if a driver is actually bound; it may require a platform-specific or out-of-tree driver.
- Linux cpuidle states, per-CPU idle/iowait/IRQ/softirq counters, hard-IRQ/softirq counters, IRQ affinity, and IRQ NUMA-node locality.

A detected runtime library is not proof that a physical accelerator is attached. NPU/TPU discovery is metadata-only. The vendor driver/runtime owns device queues, memory placement, synchronization and inference dispatch; there is no generic Linux userspace API that lets FLASH globally schedule every vendor's accelerator queue.

## CPU profiles

| Profile | CPU placement | Priority behavior |
|---|---|---|
| balanced | All CPUs in the caller's existing cpuset | Preserve normal scheduling |
| interactive | Kernel-reported performance cores, or AMD preferred-core-ranked cores where available | Normal non-real-time scheduling |
| compute | All allowed CPUs | Spread OpenMP/BLAS worker hints |
| background | Efficiency cluster when exposed, otherwise all allowed CPUs | Nice 10 and best-effort idle I/O priority |
| ai | All allowed CPUs for CPU preprocessing/postprocessing | Export detected accelerator metadata; runtime owns accelerator queues |
| idle | All allowed CPUs | Linux SCHED_IDLE for the launched workload; idle I/O priority where available |

Every CPU mask is intersected with the process's existing affinity/cpuset. FLASH never expands container or administrator restrictions. Existing application thread-count environment variables are preserved.

## Windows 11-inspired QoS policy

The `windows11` command translates Windows workload QoS intent into Linux-native hints. It does not import the Windows scheduler or replace Linux scheduling. Roles are High, Game, Multimedia, Medium, Low and Utility; High/Game/Multimedia prefer kernel-reported high-capacity or AMD preferred-core CPUs, while Low/Utility prefer exposed efficiency CPUs and use conservative utilization caps. A homogeneous CPU falls back to all allowed CPUs rather than inventing P/E classes.

```bash
flash-performance-tuner windows11 status
flash-performance-tuner windows11 plan --role game
flash-performance-tuner windows11 plan --role utility
flash-performance-tuner windows11 run --role game -- steam
flash-performance-tuner windows11 run --role multimedia -- ardour
flash-performance-tuner windows11 run --role utility -- updatedb
```

The scheduler reports Intel HFI/ITMT and AMD P-State preferred-core data only when the kernel exposes them. UCLAMP is applied through the Linux per-task `sched_setattr()` interface when accepted by the kernel. These are hints, not fixed clock rates or real-time scheduling. See [FLASH Windows 11-Inspired QoS Scheduler](FLASH-WINDOWS11-SCHEDULER.md) for the role mapping, compatibility limits and references.

## Physical cores, SMT and per-thread placement

The topology report separates physical cores from online logical CPUs. It reads each CPU's `thread_siblings_list`, kernel CPU-capacity value, Intel CPU-type group (when exported), and the kernel's `/sys/devices/system/cpu/smt/{active,control}` status when available. It reports per-core P/performance, E/efficiency or general classification, each core's primary logical CPU and SMT siblings. Missing kernel interfaces are reported as unavailable; FLASH does not guess.

The `auto` placement defaults are intentionally workload-aware:

| Workload | Cluster | SMT selection |
|---|---|---|
| interactive | P/performance cores on hybrid CPUs | One logical CPU per physical core |
| background | E/efficiency cores when exposed | One logical CPU per physical core |
| balanced | All allowed CPUs | All online siblings |
| compute / AI | All allowed CPUs | All online siblings |
| idle | All allowed CPUs | All online siblings |

Override these choices per process. `--threads N` limits the logical CPU set and sets matching OpenMP/BLAS worker-count hints; an explicit value overrides inherited worker-count variables for the launched workload. `--smt-mode off` selects one allowed logical CPU from each physical core; `--smt-mode on` includes all allowed siblings. This is process/thread affinity only. It does not turn hardware SMT on or off globally, offline CPUs, or modify the kernel's SMT controls.

The integrated AIO commands are:

~~~~bash
# Physical and logical CPU topology, SMT status and P/E core map:
flash-performance-tuner scheduler topology

# Preview P-core-only placement with SMT siblings disabled for this workload:
flash-performance-tuner scheduler plan --profile compute --cluster performance --smt-mode off

# Use all P-core logical siblings, capped to eight CPUs:
flash-performance-tuner scheduler run --profile compute --cluster performance --smt-mode on --threads 8 -- python3 workload.py

# Inspect one process and each thread's current CPU mask:
flash-performance-tuner scheduler threads list --pid 1234

# Apply one shared allowed mask to each thread:
flash-performance-tuner scheduler threads tune --pid 1234 --profile interactive --strategy shared

# Pin each thread to one CPU, spread across the selected mask:
flash-performance-tuner scheduler threads tune --pid 1234 --profile compute --cluster performance --smt-mode on --strategy spread
~~~~

Thread tuning is limited to the selected process. An unprivileged user can tune only processes owned by that UID; root can administer other user processes. Kernel threads are refused. Each new thread mask is intersected with that TID's existing allowed CPU mask, so FLASH never expands a container or administrator cpuset. `shared` gives each thread the same allowed mask; `spread` gives each thread one logical CPU in round-robin order. Neither mode changes scheduling class to real-time.

## Virtual topology laboratory (simulation only)

`flash-performance-tuner scheduler simulate --p-cores 6 --e-cores 8 --p-smt-threads 2` emits a clearly marked synthetic 6P+8E topology. It is intended for validating planner behavior and demonstrations. It does not spoof or modify CPUID, firmware, kernel CPU topology, `/proc/cpuinfo`, sysfs, or what other applications detect. Linux cannot gain additional real hardware threads through a userspace spoofer; only the kernel and actual processor topology determine which logical CPUs exist.


Optional uclamp values use the per-task Linux sched_setattr() interface (range 0–1024). They are not applied unless explicitly requested. Unsupported kernels return a warning rather than falling back to global scheduler changes.

## System, idle and the Windows comparison

The read-only `system status` view separates user, nice, kernel/system, idle, iowait, hard-IRQ and softirq CPU-time percentages; it also groups per-CPU idle and C-state data, hardware IRQ/softirq counters, and recognized kernel-thread groups such as `ksoftirqd`, threaded IRQ handlers, `kworker`, RCU, migration and watchdog threads. It is a diagnostic inventory: FLASH does not change the scheduling class or affinity of these kernel-managed threads.

Windows' System Idle Process is a task-manager accounting representation of unused CPU capacity. Linux does not expose a normal user process with that role. Its per-CPU idle task enters the kernel idle loop when no runnable task is available. The System / System Interrupts / System Idle Process names in the report are analogies, not real Linux process identities.

`flash-hardware-scheduler idle` reports per-CPU and aggregate idle, iowait, hard-IRQ and softirq percentages from `/proc/stat`, plus exposed cpuidle C-state names, latency, residency and counters. It is read-only. `run --profile idle` is different: it launches a selected user workload with Linux `SCHED_IDLE` so normal runnable work takes precedence. It cannot change the kernel's idle threads or force hardware C-state selection.

## Interrupts

- interrupts status reads /proc/interrupts, /proc/softirqs, IRQ affinity and NUMA metadata.
- interrupts plan previews a round-robin CPU-affinity map, favoring a device's local NUMA node when that information is exposed.
- interrupts apply is an explicit root-only operation. It refuses to compete with an active irqbalance service/process, saves original values first, verifies writes, and records FLASH ownership in /var/lib/flash-hardware-scheduler/irq-affinity.json.
- interrupts restore restores only affinities that still equal FLASH's recorded value. An administrator's later change is preserved.

Some MSI-X/device-managed/kernel-managed IRQs do not permit userspace affinity writes. The kernel may reject these writes; FLASH skips/reports them. irqbalance should normally remain the owner. The proposed one-CPU-per-IRQ mapping is a starting point, not a universal optimum; inspect the plan and workload before applying it.

## DWM user service

The optional flash-hardware-scheduler-dwm.service runs in the logged-in user session. It watches only dwm processes owned by that UID and applies the interactive CPU mask to their threads, intersected with each thread's current allowed mask. It does not change other users' processes, arbitrary desktop applications, Picom, global scheduler policy, or real-time priority. If DWM is not running, it waits and retries.

## Install

~~~~bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-hardware-scheduler.sh -o /tmp/install-flash-hardware-scheduler.sh && sudo bash /tmp/install-flash-hardware-scheduler.sh
~~~~

## Inspect and run

~~~~bash
flash-hardware-scheduler hardware
flash-hardware-scheduler plan --profile interactive
flash-hardware-scheduler plan --profile ai
flash-hardware-scheduler system status
flash-hardware-scheduler idle
flash-hardware-scheduler interrupts status
flash-hardware-scheduler interrupts plan

# Start an application under a process-local profile:
flash-hardware-scheduler run --profile compute -- python3 workload.py
flash-hardware-scheduler run --profile idle -- ./maintenance-task

# Optional DWM watcher:
systemctl --user enable --now flash-hardware-scheduler-dwm.service

# Apply IRQ affinity only after reviewing the plan:
sudo flash-hardware-scheduler interrupts apply
sudo flash-hardware-scheduler interrupts restore
~~~~

## Uninstall

~~~~bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/uninstall-flash-hardware-scheduler.sh -o /tmp/uninstall-flash-hardware-scheduler.sh && sudo bash /tmp/uninstall-flash-hardware-scheduler.sh
~~~~

The scheduler does not set real-time priorities, write global kernel scheduler tunables, load an unreviewed kernel module, disable thermal/current protections, change CPU voltage or firmware power limits, overclock, fabricate core/ISA/accelerator capabilities, or force NPU/TPU execution.
