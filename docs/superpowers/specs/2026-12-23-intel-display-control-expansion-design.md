# Intel Display Control Expansion — Design

**Date:** 2026-12-23

## Intent

Make FLASH's existing Intel-oriented Linux graphics control center more reliable and give custom XRandR modes a persistent, reusable profile so a kept mode reappears in the output's resolution list after later X11 logins. Provide CRU-inspired EDID override-file generation without writing monitor EEPROM or silently altering boot configuration.

## Goals

- Preflight display mode changes with XRandR's non-mutating `--dryrun` and report the driver's actual rejection reason.
- Restore the previous output mode, refresh, rotation and transform on timeout/failure; do not hard-code a CRTC index.
- Persist the exact CVT modeline in the per-user display profile and recreate/attach it at X11 login before applying it.
- Generate a checksum-correct EDID override binary by inserting one validated detailed timing into a genuinely unused base-block descriptor slot; preserve all other bytes and reject corrupt/full/unsupported EDIDs.
- Keep Intel/NVIDIA-inspired settings capability-aware and make every displayed active control call a real Linux API or clearly show why it is unavailable.

## Non-goals and safety boundaries

- Do not write a physical monitor's EDID EEPROM, panel firmware, GPU firmware, MMIO, MSRs or arbitrary kernel registers.
- Do not install a kernel EDID override, edit GRUB, rebuild initramfs or force a reboot automatically. An exported EDID binary is a user-reviewed artifact only.
- Do not invent NVIDIA-only driver settings, DLSS support on Intel iGPU, YCbCr format controls, or GPU/display-scaling switches not exposed by the active driver.
- Wayland display modes remain delegated to the compositor; this mode workflow is X11/XRandR-only.
- No mode is assumed safe solely because CVT generated it. Require EDID range validation when available, XRandR preflight, then explicit timed on-screen confirmation.

## Approaches considered

1. **User-session XRandR profile (selected):** save validated modeline data under the existing FLASH display profile, recreate it on X11 login, and apply it only after output/mode checks. This is reversible, scoped to the current user and does not change boot configuration.
2. **System Xorg configuration / kernel EDID firmware override:** can advertise modes earlier, but requires root-owned system files, connector-specific kernel behavior, initramfs/bootloader coordination and recovery planning. Not the default path.
3. **Physical EDID EEPROM modification:** not portable, is monitor-specific hardware programming, may be unsupported/locked and can brick monitor firmware. Explicitly excluded.

## Architecture and implementation calls

- Keep the existing Tk UI and Bash installer/launcher; put pure validation, XRandR command construction, parsing and EDID binary manipulation in `flash_intel_display_backend.py`.
- Use `xrandr --dryrun` before applying both standard and custom modes. Do not force a CRTC; let RandR allocate one based on the live topology.
- Snapshot the output's active transform from verbose XRandR state and restore the matrix exactly when the user reverts or the confirmation timer expires.
- Persist custom modeline values as individually validated fields; never `eval` or source a profile file.
- On login, only restore if the requested output is connected. Recreate the mode only if it is absent; attach it only if not already attached. Preflight restoration and skip with a diagnostic if the server rejects it.
- EDID export inserts a DTD only into an unused base descriptor slot, recalculates the base checksum, and validates the output. If no safe slot is available or the clock cannot be represented, reject export rather than overwrite existing descriptors.

## Acceptance criteria

- Regression tests cover invalid outputs/modes, dry-run command generation, transform parsing/restore arguments, custom mode persistence fields, EDID timing encoding/checksum, no-free-slot and invalid-EDID rejection.
- Repository CI passes all existing and new tests, Python compilation and Bash syntax checks.
- Documentation distinguishes persistent X11 profiles from kernel EDID firmware overrides and physical EEPROM writes.
