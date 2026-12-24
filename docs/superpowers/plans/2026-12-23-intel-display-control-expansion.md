# Intel Display Control Expansion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix CRTC/mode-application failures, persist accepted custom modes across X11 logins, and add safe CRU-style EDID override export alongside existing capability-gated Linux graphics controls.

**Architecture:** Keep the existing Bash/Tkinter application; add pure XRandR/EDID operations to `flash_intel_display_backend.py`, use the existing per-user `display.conf` profile for persistence, and preflight all display changes before applying them. Physical EDID EEPROM, arbitrary bootloader changes and unsupported proprietary controls are excluded.

**Tech Stack:** Python 3 standard library, Bash, Tkinter, XRandR, EDID base-block detailed timing descriptors, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-23-intel-display-control-expansion-design.md`

## Global Constraints

- Never force a CRTC ID; let RandR allocate a compatible CRTC.
- Run `xrandr --dryrun` before any display mode mutation.
- Preserve exact prior mode/refresh/rotation/transform for rollback.
- Store only validated mode data; never source/eval user profile content.
- Persist modes only in per-user X11 startup configuration by default.
- Never write monitor EEPROM, GPU/panel firmware, arbitrary MMIO/MSRs or bootloader/initramfs config.
- Wayland mode changes are compositor-managed.
- UI controls are enabled only when the active driver/API exposes a corresponding capability.

## Review Focus

- Output unplugged or renamed between selection and apply: re-query and fail without changing display.
- Custom mode already exists globally or is already attached: avoid duplicate creation/attachment.
- XRandR rejects a modeline/CRTC combination: dry-run, cleanup only FLASH-created objects, preserve diagnostic output.
- Existing transform is non-identity: rollback restores the original matrix rather than resetting to 1x1.
- EDID is corrupt, full, or clock cannot be encoded: reject export without overwriting existing descriptors.

---

### Task 1: XRandR mode safety and rollback

**Files:**
- Modify: `flash_intel_display_backend.py`
- Modify: `flash-intel-control-center.py`
- Test: `tests/test_flash_intel_display_backend.py`
- Test: `tests/test_flash_intel_control_center.py`

**Interfaces:**
- Add `build_xrandr_mode_command(output, mode_name, rotation, scale, rate=None, dry_run=False)`.
- Add `parse_xrandr_transform(output_block)` and `build_xrandr_transform_args(matrix)`.
- UI uses dry-run before applying, captures verbose transform and passes it into confirmation rollback.

- [ ] Add failing tests for command construction, validation, transform parsing and rollback behavior.
- [ ] Run those focused tests and verify expected failures.
- [ ] Implement the pure helpers and use them in both standard and custom mode paths.
- [ ] Re-run focused tests, then the full test suite.
- [ ] Commit this task.

### Task 2: Persistent custom X11 modeline profiles

**Files:**
- Modify: `flash-intel-control-center.py`
- Modify: `flash-intel-color.sh`
- Test: `tests/test_flash_intel_control_center.py`
- Test: `tests/test_flash_intel_color.py`

**Interfaces:**
- Extend `persist_display_profile(custom_modeline=None)` to pass validated custom mode name, clock, timing values and flags to `save-display`.
- Extend `save_display_config` to persist/clear the custom timing fields atomically.
- Extend `apply_saved_display` to recreate a missing custom mode, attach it to the saved connected output and apply it after a dry-run.
- Add a dedicated `restore-display` command for deterministic testing and manual profile restoration.

- [ ] Add failing tests for custom profile argument validation/storage and startup recreation.
- [ ] Run focused tests and verify expected failures.
- [ ] Implement validated save/restore without `eval` or sourcing profile files.
- [ ] Ensure ordinary saved modes clear stale custom modeline data.
- [ ] Run Bash syntax checks and the complete test suite.
- [ ] Commit this task.

### Task 3: CRU-style EDID override export

**Files:**
- Modify: `flash_intel_display_backend.py`
- Modify: `tests/test_flash_intel_display_backend.py`
- Modify: `flash-intel-control-center.py`
- Modify: `tests/test_flash_intel_control_center.py`
- Modify: `README.md`

**Interfaces:**
- Add `add_edid_detailed_timing(raw, modeline)` which returns a new EDID byte string or raises `ValueError`.
- Extend `parse_edid` to report every valid base-block detailed timing.
- Add a UI export action for an EDID override file when a currently selected custom modeline is available.

- [ ] Add failing tests for DTD encoding, checksum recalculation, descriptor preservation and invalid/full EDID rejection.
- [ ] Run focused tests and verify expected failures.
- [ ] Implement EDID export using only a free base-block DTD slot; preserve extensions and all other descriptors.
- [ ] Add UI export and document that the binary is a kernel EDID override input, not a physical EEPROM write or automatically installed boot change.
- [ ] Run the complete test suite and CI.
- [ ] Commit this task.

## Verification

Run the exact CI equivalents: Bash syntax checks, Python compilation, OLED tests, and `python3 -m unittest discover -s tests -v`. Inspect the pushed commit and its workflow result before reporting completion.
