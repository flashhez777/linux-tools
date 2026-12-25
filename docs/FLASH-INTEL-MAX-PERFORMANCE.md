# FLASH Intel iGPU Maximum-Performance Profile

## Installation

The existing FLASH Intel graphics installer installs the i915/Xe kernel-facing
service, stores the selected profile in the current user's private configuration,
and enables the root-owned systemd instance at boot. The installer selects
`max-performance` by default; re-running the installer reapplies that profile
without discarding saved per-GPU power-cap entries.

```bash
curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-igpu-control-panel.sh | bash
```

To select it without reinstalling:

```bash
~/.local/bin/flash-intel-color.sh autotune set-profile max-performance
~/.local/bin/flash-intel-color.sh autotune show
sudo systemctl status "flash-intel-autotune@$(id -un).service" --no-pager
```

## What the profile enforces

- Requests the driver-advertised RP0 frequency as both GT minimum and maximum.
  The kernel/firmware may still reject or throttle that request; every write is
  bounded by the active driver's RPn/RP0 values and read-back checked.
- Selects the system `performance` power profile when
  `power-profiles-daemon` advertises it and no competing TLP/auto-cpufreq manager
  is detected.
- Writes the Intel PCI device's documented `power/control=on`, which forbids
  PCI runtime power management for the GPU.
- On `i915`, writes `gt_rc6_enable=0` only when the running driver exports that
  attribute as writable.
- On `xe`, reports RC6 as unsupported. The Xe driver does not expose a
  supported RC6-disable switch. FLASH deliberately does not use debugfs
  forcewake, raw MMIO, MSRs, firmware modification, or kernel-memory writes.

The service runs as root at boot and reconciles the saved profile every 30
seconds. It is not a replacement kernel module; it controls documented sysfs
interfaces exported by the active upstream i915/Xe driver.

## Reverting

Select another profile through the CLI:

```bash
~/.local/bin/flash-intel-color.sh autotune set-profile balanced
```

The service restores the first-observed PCI runtime-PM state and, on i915, the
first-observed RC6 bitmask. The root-owned baseline is stored in
`/var/lib/flash-intel-autotune/max-performance-state.json`; unresolved devices
remain in the baseline until they can be restored safely.

## Hardware limits

"Zero power saving" is not a valid universal hardware state. This profile
disables only documented runtime-saving controls exposed by the active driver.
It does not bypass thermal management, firmware/PCODE limits, electrical
limits, or platform safety controls. On Xe, internal GT power gating/RC6 remains
driver/firmware managed. On i915, BIOS settings may also affect RC6 behavior.
Holding an iGPU at RP0 and preventing runtime suspension can materially increase
idle power and heat, especially on battery-powered systems.
