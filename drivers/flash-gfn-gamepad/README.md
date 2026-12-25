# FLASH GeForce NOW kernel gamepad driver

This GPL-2.0-only Linux input-core module normalizes Xbox 360/xpad, DualShock 4, DualSense and DualSense Edge controls into a browser-facing Xbox 360-compatible virtual gamepad. It handles hot-plug in the kernel; no evdev/uinput polling daemon is used for the input path.

## What it implements

- Automatic family detection for known Microsoft Xbox 360/xpad IDs, the bound Linux `xpad` driver, Sony DualShock 4, DualSense and DualSense Edge, plus a capability-based generic fallback.
- Xbox xpad legacy face-button alias correction; Sony's spatial Cross/Circle/Square/Triangle positions are retained.
- Four normalized signed stick axes, two 0–255 analog triggers, D-pad hats and digital D-pad buttons.
- One synthetic Microsoft Xbox 360-compatible input device (`045e:028e`) per recognized physical controller.
- Startup-state priming and kernel input-handler hot-plug attach/detach.
- Per-device sysfs controls: `profile`, stable hashed `profile_id`, `deadzone`, `invert_axes`, and `button_map`.
- Exclusive physical-device grab by default so original and virtual controller events do not both drive a game.
- Steam's already-virtual `28de:11ff` gamepad is skipped rather than wrapped again.

This is a **Steam Input-compatible kernel input normalizer and per-controller remapper**. It is not Valve's Steam Input engine. Game-specific Steam action sets, layers, radial menus, gyro-to-mouse translation, overlay configuration and the Steam Controller configurator remain userspace functionality. The kernel module does not communicate with or require the Steam client.

## Build and installation

Build against the running kernel's headers:

~~~~bash
make KDIR=/lib/modules/$(uname -r)/build
~~~~

Install on Kali/Debian with DKMS:

~~~~bash
sudo bash install-flash-gfn-gamepad-kernel.sh
~~~~

Uninstall the module and its managed udev/module-load files:

~~~~bash
sudo bash install-flash-gfn-gamepad-kernel.sh --uninstall
~~~~

The installer does not disable Secure Boot or alter signing policy. If Secure Boot rejects the unsigned module, sign the DKMS module using an enrolled MOK; FLASH will not disable Secure Boot.

## Per-controller settings

Each virtual device exposes its own sysfs directory:

~~~~text
/sys/class/input/inputN/flash_gfn/
~~~~

Find connected controller IDs and family names:

~~~~bash
for path in /sys/class/input/input*/flash_gfn/profile_id; do
    [ -r "$path" ] || continue
    printf '%s  ' "$(cat "$path")"
    cat "${path%/profile_id}/profile"
done
~~~~

Read one controller's settings:

~~~~bash
cat /sys/class/input/input17/flash_gfn/profile
cat /sys/class/input/input17/flash_gfn/profile_id
cat /sys/class/input/input17/flash_gfn/deadzone
cat /sys/class/input/input17/flash_gfn/invert_axes
cat /sys/class/input/input17/flash_gfn/button_map
~~~~

- `deadzone`: integer from 0 to 8192 normalized stick units; default 1966 (about 6%).
- `invert_axes`: bitmask; bit 0 left X, bit 1 left Y, bit 2 right X, bit 3 right Y.
- `button_map`: decimal evdev `source:target` pairs. Example swaps South/East for this controller only:

~~~~bash
echo '304:305 305:304' | sudo tee /sys/class/input/input17/flash_gfn/button_map
~~~~

Write `default` to clear the custom map.

## Persistent profiles and automatic hot-plug

The kernel exports a stable, 16-character hexadecimal `profile_id` for each physical controller. It hashes the bus/vendor/product identity and a HID unique ID, physical path, or device name fallback; the controller serial itself is not printed.

Saved profiles live in:

~~~~text
/etc/flash-geforce-now-gamepad/profiles.json
~~~~

Example:

~~~~json
{
  "version": 1,
  "controllers": {
    "0123456789abcdef": {
      "deadzone": 1200,
      "invert_axes": 10,
      "button_map": {
        "304": 305,
        "305": 304
      }
    }
  }
}
~~~~

Edit the file as root, then validate and apply:

~~~~bash
sudo nano /etc/flash-geforce-now-gamepad/profiles.json
sudo python3 /usr/local/lib/flash-geforce-now-gamepad/flash_gfn_gamepad_profiles.py --validate
sudo python3 /usr/local/lib/flash-geforce-now-gamepad/flash_gfn_gamepad_profiles.py --apply-all
~~~~

The installer adds a udev rule for the synthetic controller. When a matching virtual input device appears, udev applies the saved profile using the stable profile ID. The JSON is preserved across upgrades and kernel-driver uninstall/reinstall. Profiles are per physical controller and apply system-wide; they are not per-game Steam action sets.

The udev rule also grants the active desktop seat access only to FLASH's synthetic gamepad event node via `TAG+="uaccess"`. It does not add the user to the broad `input` group or relax permissions on physical devices.

## Input ownership

With default `exclusive_grab=1`, the module grabs the physical input device and forwards input into the virtual pad. Other local applications that read the same physical evdev node will not receive events while the module owns it. If that is not desired, load with `exclusive_grab=0`; direct and virtual events may then both be visible.

The virtual device reports a synthetic Microsoft Xbox 360-compatible ID. This is intended to expose the standard Linux input and browser Gamepad API control layout. It does not alter GeForce NOW's service-side compatibility checks.

## Scope and limits

- This initial driver targets input devices that expose face buttons and `ABS_X/ABS_Y` through one input node. Controllers that split buttons and axes across multiple event nodes need a composite-input layer.
- It handles standard keys, sticks, triggers and D-pad. It does not currently forward force feedback/rumble, adaptive triggers, touchpads, gyro/IMU, battery telemetry or proprietary Sony auxiliary controls.
- It cannot implement Steam's proprietary userspace configurator in kernel space.
- CI compilation and mapping tests do not replace physical tests on Xbox 360, DualShock 4 and DualSense hardware.

License: GPL-2.0-only.
