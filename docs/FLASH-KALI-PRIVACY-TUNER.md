# FLASH Kali Privacy & Debloat Tuner

`flash-kali-privacy-tuner` applies root-managed, reversible privacy settings on Kali Linux and Debian-family systems. The installer downloads its source over HTTPS, verifies a pinned SHA-256 digest, validates the Python engine, installs the root-owned CLI, applies the strict profile, and reads the resulting configuration back.

This is a set of supported application and operating-system controls, not a universal telemetry firewall or anonymity system. Applications can still make network requests that are necessary for their operation, updates, or security.

## Automated root install

The default installation is fully automatic. It runs under `sudo`, applies the strict profile, disables supported browser and desktop reporting settings, enables Firefox's stronger anti-fingerprinting preference, requests uBlock Origin installation in managed Firefox, and removes only allowlisted reporting packages after an APT simulation confirms that no unrelated packages would be removed.

```bash
set -o pipefail
curl --fail --silent --show-error --location --retry 3 --retry-all-errors \
  https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner/install-flash-kali-privacy-tuner.sh \
  | sudo bash
```

The installer checks that it is running as root. It bootstraps only required installer dependencies, including `dconf-cli` when a GNOME privacy schema is present. It does not run a system upgrade. Package cleanup uses `apt-get remove`, never `purge` or `autoremove`.

Options for the installer:

```bash
# Install without applying configuration
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner/install-flash-kali-privacy-tuner.sh \
  | sudo bash -s -- --install-only

# Leave the stronger Firefox fingerprinting setting off
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner/install-flash-kali-privacy-tuner.sh \
  | sudo bash -s -- --no-resist-fingerprinting

# Keep telemetry reporter packages installed
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner/install-flash-kali-privacy-tuner.sh \
  | sudo bash -s -- --keep-reporters

# Do not force-install uBlock Origin in Firefox
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner/install-flash-kali-privacy-tuner.sh \
  | sudo bash -s -- --no-ublock
```

## What the strict installer applies

### Debian/Kali and Ubuntu-derived reporting

- Set `PARTICIPATE="no"` in an existing `/etc/popularity-contest.conf` before removing the package, if installed. Debian Popularity Contest periodically submits installed-package and usage statistics. The tuner does not create this configuration if the feature is absent.
- Remove only these packages when installed: `popularity-contest`, `ubuntu-report`, and `whoopsie`.
- Before package removal, run an APT simulation. The operation proceeds only when the simulated removal set exactly matches the installed members of the three-package allowlist. If APT proposes removing any other package, the operation aborts without performing package removal.
- Use `apt-get remove`, preserving package configuration files. The recovery journal records package names and exact versions; `restore` attempts to reinstall those exact versions.
- If `/etc/default/motd-news` exists, set `ENABLED=0` to stop Ubuntu MOTD news fetches while preserving the other file settings.

`apport` is deliberately not removed or disabled. It can provide local crash diagnostics; `whoopsie` is the separate Ubuntu error-report uploader. The tuner also leaves APT repositories, software/security updates, `systemd-journald`, crash diagnostics, certificates, and security services enabled.

### GNOME desktop

When the installed GNOME privacy schema exposes these keys, write system-wide dconf settings and locks to disable:

- `report-technical-problems`
- `send-software-usage-stats`
- `remember-app-usage`
- `remember-recent-files`
- `recent-files-max-age=0`, preventing the GNOME recent-files database from retaining entries

The implementation checks the installed schema before writing any key, backs up both dconf files, and runs `dconf update`. Other desktop environments are not modified by this GNOME-specific step.

### Firefox / Firefox ESR

Stage system-wide Firefox enterprise policies in `/etc/firefox/policies/policies.json`, even when Firefox is not currently installed. The strict profile:

- Disables Firefox telemetry uploads and Firefox Studies.
- Enables Enhanced Tracking Protection in its strict category, blocking known/suspected fingerprinting, cryptomining, and email-tracking categories.
- Disables sponsored suggestions, sponsored new-tab content, snippets, and promotional/recommendation messaging.
- The default installer additionally enables `privacy.resistFingerprinting` and force-installs uBlock Origin through Firefox enterprise extension policy.

`privacy.resistFingerprinting` can change time-zone, canvas, font, and window behavior, and some sites may break. The installer accepts `--no-resist-fingerprinting` to leave it off. uBlock Origin is staged through browser policy; it is installed when Firefox processes the policy. Firefox itself is not installed automatically.

### Chromium, Google Chrome, Brave, and Microsoft Edge

For detected installations, write machine-managed policy files disabling:

- Browser usage/crash metrics reporting (`MetricsReportingEnabled`).
- URL-keyed anonymized data collection (`UrlKeyedAnonymizedDataCollectionEnabled`).
- Address-bar search suggestions (`SearchSuggestEnabled`).
- Online spell-check service requests (`SpellCheckServiceEnabled`). Local spell-check dictionaries remain available.
- WebRTC event-log uploads to Google services (`WebRtcEventLogCollectionAllowed`); WebRTC calling, audio, and video remain enabled.

Brave receives additional product-specific telemetry opt-outs: `BraveP3AEnabled=false`, `BraveStatsPingEnabled=false`, and `BraveWebDiscoveryEnabled=false`.

Policy files are written only for browsers whose executable is detected. Existing unrelated settings are merged and preserved. If an existing managed policy conflicts with a FLASH value, the tuner reports the conflict instead of overriding that administrator setting. Browser component and security updates are not disabled.

### Optional Wi-Fi identity setting

`--randomize-wifi-mac` writes a NetworkManager drop-in that requests a random cloned Wi-Fi MAC address when connecting. This remains opt-in because it can interfere with captive portals, MAC allowlists, DHCP reservations, and enterprise networks. Wired Ethernet identity is not changed.

## CLI commands

```bash
sudo flash-kali-privacy-tuner status
sudo flash-kali-privacy-tuner audit
sudo flash-kali-privacy-tuner apply --profile strict --remove-reporters --resist-fingerprinting --install-ublock
sudo flash-kali-privacy-tuner apply --profile balanced
sudo flash-kali-privacy-tuner apply --profile strict --randomize-wifi-mac
sudo flash-kali-privacy-tuner restore
```

`--remove-reporters` is an explicit CLI option; it is enabled by the automatic installer. The CLI's ordinary `apply` command does not remove packages unless that option is supplied.

## Recovery and rollback

The root-only recovery journal is stored at `/var/lib/flash-kali-privacy-tuner/state.json`.

For managed files, FLASH saves the original bytes and mode and restores them only when their current contents still match what FLASH wrote. If an administrator or another utility changed a file after apply, restore reports a conflict and leaves that file and its recovery record untouched. The journal also records reporter package versions so `restore` can reinstall packages removed by FLASH; the exact version must still be available from configured APT repositories.

```bash
sudo flash-kali-privacy-tuner restore
```

The installer uninstaller restores settings and package state before removing the FLASH CLI. It refuses to delete its engine while recovery records remain unresolved.

## Explicit scope limits

The tuner does not:

- Disable APT, kernel, firmware, browser, or security updates.
- Disable `systemd-journald`, system crash capture, certificates, VPNs, firewalls, networking, or desktop components.
- Remove `apport`, security tools, arbitrary applications, or orphaned packages.
- Run `apt autoremove`, purge packages, rotate `/etc/machine-id`, or rewrite `/etc/resolv.conf`.
- Block every application's telemetry, hide the machine, or guarantee resistance to browser fingerprinting.

For broad traffic filtering, use a DNS resolver or firewall policy that you choose. This utility does not silently replace DNS, alter VPN routing, or block arbitrary endpoints.

## Upstream references

- [Debian Popularity Contest: what is submitted](https://popcon.debian.org/stable/)
- [Debian `popularity-contest` package](https://packages.debian.org/stable/popularity-contest)
- [GNOME `gsettings` privacy schema](https://browse.dgit.debian.org/gsettings-desktop-schemas.git/tree/schemas/org.gnome.desktop.privacy.gschema.xml.in)
- [Mozilla Firefox `DisableTelemetry` policy](https://firefox-admin-docs.mozilla.org/reference/policies/disabletelemetry/)
- [Mozilla Firefox `DisableFirefoxStudies` policy](https://firefox-admin-docs.mozilla.org/reference/policies/disablefirefoxstudies/)
- [Chromium Linux enterprise-policy locations](https://www.chromium.org/administrators/linux-quick-start/)
- [Chrome `MetricsReportingEnabled` policy](https://support.google.com/chrome/a/answer/9036555)
- [Brave group policies](https://support.brave.app/hc/en-us/articles/360039248271-Group-Policy)
- [NetworkManager Wi-Fi cloned-MAC settings](https://networkmanager.pages.freedesktop.org/NetworkManager/NetworkManager/nm-settings-nmcli.html)
