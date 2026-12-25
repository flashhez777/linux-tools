# FLASH GeForce NOW kernel gamepad driver

This is a kernel input-core translation module for Xbox 360, DualShock 4 and DualSense controller inputs. It registers one browser-facing Xbox 360-compatible virtual input device for each recognized physical controller and handles hot-plug through the Linux input subsystem.

## What it implements

- Automatic family detection for known Microsoft Xbox 360/xpad IDs, Sony DualShock 4, DualSense and DualSense Edge IDs, plus a capability-based generic fallback.
- Xbox xpad face-button alias correction; Sony's spatial Cross/Circle/Square/Triangle positions are retained.
- Four normalized signed stick axes, two 0–255 analog triggers, D-pad hats and digital D-pad buttons.
- Per-device runtime controls exposed beneath the virtual input device's sysfs directory: profile, deadzone, invert_axes, and button_map.
- Kernel input-handler hot-plug attach/detach and one virtual device per recognized source device.
- An exclusive source grab by default so the original and virtual controller do not both drive the same game.
- Steam's already-virtual 28de:11ff gamepad is skipped to avoid wrapping an already-normalized gamepad a second time.

This is a kernel input normalizer with Steam Input-style per-controller remapping. It is NOT Valve's Steam Input engine. Game-specific Steam action sets, layers, radial menus, gyro-to-mouse translation, overlay configuration and the Steam Controller configurator remain userspace functionality. The kernel module does not communicate with or require the Steam client.

## Build

~~~~bash
make KDIR=/lib/modules/$(uname -r)/build
~~~~

The module is DKMS-ready. Install on Kali/Debian using:

~~~~bash
sudo bash install-flash-gfn-gamepad-kernel.sh
~~~~

Uninstall:

~~~~bash
sudo bash install-flash-gfn-gamepad-kernel.sh --uninstall
~~~~

The installer does not disable Secure Boot or alter signing policy. If Secure Boot rejects the module, sign it with an enrolled MOK or use a kernel that accepts the module.

## Per-controller controls

Find the virtual device:

~~~~bash
grep -l 'FLASH Steam Input Compatible Xbox 360 Gamepad' /sys/class/input/input*/name
~~~~

For the matching input number (for example input17), its controls live at:

~~~~text
/sys/class/input/input17/flash_gfn/
~~~~

Read its profile and settings:

~~~~bash
cat /sys/class/input/input17/flash_gfn/profile
cat /sys/class/input/input17/flash_gfn/deadzone
cat /sys/class/input/input17/flash_gfn/invert_axes
cat /sys/class/input/input17/flash_gfn/button_map
~~~~

Deadzone accepts 0..8192 normalized axis units; default is 1966 (about 6%). invert_axes is a bitmask: bit 0 = left X, bit 1 = left Y, bit 2 = right X, bit 3 = right Y. Example value 10 inverts left Y and right Y.

Button remaps use decimal Linux evdev codes in source:target pairs separated by spaces or commas. Example:

~~~~bash
echo '304:305 305:304' | sudo tee /sys/class/input/input17/flash_gfn/button_map
~~~~

This swaps South/East for that controller only. Write `default` to clear the custom map. The FLASH profile manager persists settings in `/etc/flash-geforce-now-gamepad/profiles.json` keyed by the driver's stable hashed `profile_id` and reapplies them automatically on hot-plug. The original controller serial is not exposed. Profiles are per physical controller, not per game/process.

## Input ownership

With the default exclusive_grab=1, the module grabs the physical input device and forwards input into the virtual pad. This avoids duplicate controller events. Other applications that read the same physical evdev device will not receive events while the module owns it. If that is not desired, load with exclusive_grab=0; direct and virtual events may then both be visible.

The virtual device reports a synthetic Microsoft Xbox 360-compatible 045e:028e ID. It uses the Linux input subsystem, not a userspace uinput process. This helps browser gamepad mapping but does not change GeForce NOW's service-side compatibility checks.

## Scope and limits

- This initial driver targets input devices that expose one input node with face buttons and ABS_X/ABS_Y. Controllers that split buttons and axes across multiple event nodes need an additional composite-device layer.
- It handles standard keys, sticks, triggers and D-pad. It does not currently forward force feedback/rumble, adaptive triggers, touchpads, gyro/IMU, battery telemetry or proprietary Sony touch/PS-button features.
- It cannot implement Steam's proprietary userspace configuration engine in kernel space. It exports a standard gamepad plus kernel-owned per-device mapping controls.
- CI compilation and pure mapping tests do not replace testing on physical Xbox 360, DualShock 4 and DualSense devices.

License: GPL-2.0-only.
