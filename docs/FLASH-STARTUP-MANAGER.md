# FLASH Startup and Background Process Manager

The Startup Manager adds a reversible, user-scoped layer to the FLASH Performance Tuner. It inventories XDG desktop autostart entries, identifies known optional applications, protects session-critical components, and exposes a separate allowlist for a small set of optional system services.

## Safety model

- **Autostart profiles only defer recognized optional desktop apps.** They do not uninstall applications, remove packages, delete user data, or prevent manual launch.
- Desktop entries that control networking, authentication/polkit, the desktop panel/session, power management, audio, Bluetooth, input methods, keyboard/touchpad, accessibility, keyrings, or FLASH services are protected.
- Cloud synchronization clients and unknown entries are review-only. They are never bulk-disabled by a profile.
- Profile application writes a user-level XDG override under the selected user's configuration directory. System vendor files are not edited.
- The manager stores the original entry bytes and mode, plus a hash of the FLASH-applied version. Restore only replaces a file when it still matches FLASH's version; edits made after application are left untouched and reported as conflicts.
- System services are never part of bulk profile application. Only exact unit names on the optional-service allowlist can be disabled, one at a time, after an explicit confirmation. FLASH never masks these units.
- Running processes are inventoried read-only by resident memory. There is no automatic \`kill\`, \`pkill\`, \`systemctl stop\` sweep, package removal, or disabling of unknown services.

## Install / update

Use the combined installer:

\`\`\`bash
curl -fsSL --retry 3 \\
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-install.sh \\
  -o /tmp/flash-performance-tuner-install.sh &&
sudo bash /tmp/flash-performance-tuner-install.sh
\`\`\`

The installer stages and syntax-checks the manager, installs it as /usr/local/bin/flash-startup-manager, and exposes it through \`flash-performance-tuner startup\`.

## Recommended workflow

Run desktop inventory and the plan as the logged-in user (without \`sudo\`):

\`\`\`bash
flash-performance-tuner startup scan
flash-performance-tuner startup plan --profile gaming
\`\`\`

Profiles are intentionally tiered:

| Profile | Bulk-deferrable startup categories |
|---|---|
| \`performance\` | Recognized chat, communication, media and other optional background apps |
| \`gaming\` | \`performance\` plus recognized game launchers such as Steam, Lutris, Heroic and Epic launchers |
| \`lean\` | \`gaming\` plus recognized browsers and IDE launchers |

No profile changes cloud-sync clients, protected desktop/session components, or unknown entries.

Apply after reviewing the plan:

\`\`\`bash
flash-performance-tuner startup apply --profile gaming
\`\`\`

The command asks for the exact word APPLY. \`--yes\` is available for scripted use, but should only be used after inspecting the plan:

\`\`\`bash
flash-performance-tuner startup plan --profile lean --json
flash-performance-tuner startup apply --profile lean --yes
\`\`\`

Restore every autostart entry changed by FLASH:

\`\`\`bash
flash-performance-tuner startup restore
\`\`\`

A nonzero restore result means at least one entry changed after FLASH applied its override. The manager preserves the conflicting file and recovery record rather than overwriting the newer edit.

## Optional system services

Inventory the explicitly allowlisted candidates:

\`\`\`bash
flash-performance-tuner startup services
\`\`\`

Candidates include Bluetooth, printing (cups), local-network discovery (avahi-daemon), mobile broadband (ModemManager), geolocation, PackageKit, and Ubuntu crash reporting. These are optional only on systems that do not use the associated hardware or feature. They are not universally unnecessary.

Disable one service only after checking its purpose. This requires root and an exact-unit confirmation:

\`\`\`bash
sudo flash-performance-tuner startup service-disable cups.service
\`\`\`

Restore services changed by FLASH:

\`\`\`bash
sudo flash-performance-tuner startup service-restore
\`\`\`

Service changes are saved in /var/lib/flash-startup-manager/services.json. Units are disabled, not masked. Restore skips units that have been externally re-enabled or restarted since FLASH changed them.

## Background process inventory

Show the largest resident-memory processes belonging to the current user:

\`\`\`bash
flash-performance-tuner startup processes --top 30
\`\`\`

This is a read-only inventory. Close an application normally or use its own session controls. System daemons should be changed through their owning service manager, not by killing arbitrary PIDs.

## Uninstall

The combined FLASH uninstaller attempts to restore recorded optional-service and per-user autostart changes before removing the manager. If a post-change conflict prevents safe restore, uninstall stops and keeps the recovery data in place.
