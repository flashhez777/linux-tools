# FLASH GRUB Performance Tuner

The tuner manages the visible GRUB menu and offers hardware-aware kernel boot profiles for Kali Linux and Debian-family systems. It edits only `/etc/default/grub`, keeps a first-install snapshot, validates shell syntax, runs `update-grub`, and can restore the original file.

## Profiles

| Profile | Boot-time behavior | Trade-off |
|---|---|---|
| `balanced` | Leaves kernel boot arguments unchanged. | Use when you want the distribution's existing defaults. |
| `gaming` | Requests full kernel preemption when `CONFIG_PREEMPT_DYNAMIC=y`; selects Intel/AMD P-State active mode only when the corresponding passive driver is already exposed and no explicit user setting exists. | Favors interactive scheduling; a small throughput cost is possible. |
| `latency` | Includes the gaming preemption selection and adds `threadirqs`, except on PREEMPT_RT kernels. | IRQ threading may need device-specific IRQ affinity tuning and is not universally faster. |
| `throughput` | Selects `preempt=none` only when dynamic preemption is supported; considers the same supported vendor P-State mode selection. | Favors kernel throughput over responsiveness under load. |

The planner reads the active CPUFreq driver, AMD P-State status, the running kernel command line and the current kernel config from `/boot/config-$(uname -r)` or `/proc/config.gz`. It does not guess capabilities. Existing user-specified values such as `amd_pstate=passive` or `preempt=voluntary` are preserved rather than silently replaced. If a capability cannot be confirmed, the corresponding parameter is skipped. The GRUB editor preserves double-quoted shell variable references and command substitutions verbatim, appending its parameters inside the existing quotes without evaluating the expression. It checks literal arguments around those expressions for conflicting settings. Single-quoted dollar signs are treated as literal text. Unquoted dynamic expressions and unsupported shell syntax are rejected with a specific diagnostic rather than executed.

## Commands

Preview before writing:

```bash
sudo flash-grub-performance-tuner --dry-run --profile gaming
sudo flash-grub-performance-tuner --hardware
```

Apply a profile:

```bash
sudo flash-grub-performance-tuner --apply --profile gaming
```

Restore the original GRUB file and regenerate the menu:

```bash
sudo flash-grub-performance-tuner --rollback
```

The standalone CLI defaults to `balanced`. The one-command installer defaults to `gaming`, and accepts `--profile balanced|gaming|latency|throughput` to choose another profile. Reboot after applying to activate boot-time changes. The installer does not reboot automatically.

## GPU and VRAM boundaries

GRUB cannot create dedicated VRAM, alter physical GPU memory capacity, or safely reserve arbitrary system RAM for every graphics driver. Intel integrated graphics generally use shared system RAM/GTT; the firmware's preallocated/stolen-memory setting, when the platform exposes one, belongs in BIOS/UEFI. AMD and NVIDIA dedicated VRAM is fixed by the physical device.

The AMDGPU `vramlimit` parameter restricts VRAM for testing, while `gttsize` is deprecated in current kernel documentation. Neither is used as a VRAM upgrade. Do not treat `memmap=`, driver test limits, or undocumented module parameters as a way to increase usable graphics memory.

The tuner also avoids generic flags that can compromise security, thermal protection, stability or power management, including `mitigations=off`, disabling IOMMU, forcing shallow CPU C-states, disabling PCIe ASPM, and undocumented GPU overclock/unlock flags. CPU frequency, EPP, turbo permission, GPU clocks, power limits and fan behavior are handled at runtime by supported kernel/vendor interfaces or by firmware, not invented as GRUB settings.

## Verification

After reboot:

```bash
cat /proc/cmdline
cat /sys/devices/system/cpu/cpufreq/policy0/scaling_driver 2>/dev/null
cat /sys/devices/system/cpu/amd_pstate/status 2>/dev/null
sudo flash-grub-performance-tuner --hardware
```

Actual performance depends on the CPU, kernel build, firmware, cooling, power source and active driver. A boot parameter selects a kernel policy; it cannot bypass sustained power or thermal limits.
