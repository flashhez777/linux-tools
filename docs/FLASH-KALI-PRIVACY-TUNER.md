# FLASH Kali Privacy Tuner

`flash-kali-privacy-tuner` applies reversible system-wide privacy settings on Kali Linux and Debian-family systems. It uses Python's standard library and supported application/network configuration interfaces; it does not install a kernel driver or intercept all operating-system traffic.

## What it changes

### Debian/Kali reporting

- If `/etc/popularity-contest.conf` already exists, set `PARTICIPATE="no"` while preserving the other configuration lines. Debian's `popularity-contest` package periodically submits anonymous package-usage statistics when participation is enabled. If the package/configuration is absent, the tuner does not install it or invent a configuration file.
- `audit` lists a small set of known reporting packages (`popularity-contest`, `ubuntu-report`, `whoopsie`, and `apport`) when `dpkg-query` is available. The list is an inventory, not an instruction to remove packages. Ubuntu-specific crash-reporting packages are not forcibly disabled on Kali.
- APT repository metadata, software/security updates, `systemd-journald`, crash diagnostics, Safe Browsing, certificates, and security services remain enabled. Local logs and crash dumps are not telemetry uploads by themselves.

### Firefox / Firefox ESR

When Firefox is detected, the tuner merges managed settings into `/etc/firefox/policies/policies.json` and preserves unrelated policy entries. The baseline policy disables Firefox telemetry uploads and Firefox Studies, turns on Enhanced Tracking Protection, blocks known/suspected fingerprinters and cryptominers, and suppresses sponsored suggestions, sponsored new-tab content, and optional promotional messaging. The default CLI profile is `strict`; `--profile balanced` selects Firefox's Standard tracking-protection category.

The advanced `--resist-fingerprinting` option enables Firefox's `privacy.resistFingerprinting` preference. This has a broader compatibility cost than ordinary tracking protection: websites may display incorrect time zones, canvas/font behavior or window dimensions, and some sites may fail. It is not enabled by default. `--install-ublock` optionally asks Firefox policy management to install uBlock Origin from Mozilla Add-ons.

### NetworkManager Wi-Fi identity

`--randomize-wifi-mac` writes a dedicated NetworkManager drop-in that requests a random cloned Wi-Fi MAC address when connecting. It is opt-in because it can interfere with captive portals, MAC allowlists, DHCP reservations, enterprise networks, and devices that expect a stable hardware address. Wired Ethernet identity is not changed. NetworkManager's scan-time MAC randomization is generally already enabled by default and is not redundantly rewritten.

## Install

The installer is safe to run directly from a pipe (`curl | sudo bash`): it never depends on `BASH_SOURCE` or the current working directory. It bootstraps missing `curl`, `tar`, `xz`, Python 3, CA certificates, and SHA-256 utilities using APT (without performing a system upgrade), downloads the source bundle over HTTPS, verifies its pinned SHA-256, checks the engine identity and Python syntax, installs the launcher, applies the reversible strict profile, then reads the configuration back with `status`. It refuses to overwrite non-FLASH files.

```bash
curl --fail --silent --show-error --location \
  https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner/install-flash-kali-privacy-tuner.sh \
  | sudo bash
```

Install without changing current settings:

```bash
curl --fail --silent --show-error --location \
  https://raw.githubusercontent.com/flashhez777/linux-tools/feature/kali-privacy-tuner/install-flash-kali-privacy-tuner.sh \
  | sudo bash -s -- --install-only
```

## Commands

```bash
sudo flash-kali-privacy-tuner status
sudo flash-kali-privacy-tuner audit
sudo flash-kali-privacy-tuner apply --profile strict
sudo flash-kali-privacy-tuner apply --profile balanced
sudo flash-kali-privacy-tuner apply --profile strict --resist-fingerprinting
sudo flash-kali-privacy-tuner apply --profile strict --randomize-wifi-mac --install-ublock
sudo flash-kali-privacy-tuner restore
```

The first apply stores the original bytes and file mode in `/var/lib/flash-kali-privacy-tuner/state.json` (root-only). Restore writes the original file only if its current contents still match the exact bytes FLASH last wrote. If an administrator or another tool changed a managed file after apply, restore reports a conflict and leaves that file and the recovery journal intact rather than overwriting the external change.

Uninstall and restore:

```bash
sudo bash install-flash-kali-privacy-tuner.sh --uninstall
```

The uninstaller refuses to remove the engine while unresolved recovery state remains.

## Scope and limitations

There is no single Linux switch that disables telemetry or fingerprinting for every application. The tuner changes the known opt-in Debian package-usage reporter, applies Firefox's supported enterprise privacy policies, inventories a few known reporting packages, and offers NetworkManager Wi-Fi MAC randomization. It does not claim to block arbitrary application traffic, anonymize the machine, prevent browser fingerprinting completely, or replace a VPN/Tor/DNS filtering configuration. It intentionally does not rewrite `/etc/resolv.conf`, override VPN-provided DNS, install a system-wide blocklist, disable package updates, purge packages, disable system services, rotate `/etc/machine-id`, or weaken browser security features.

For broader network-level tracking reduction, use a DNS filtering resolver or firewall policy that you explicitly choose and understand. A system-wide DNS override can bypass a VPN's resolver, break split DNS, or disclose queries to a third party, so this tool leaves DNS routing unchanged.

## Upstream references

- [Mozilla Firefox policy configuration](https://support.mozilla.org/en-US/kb/customizing-firefox-using-policiesjson)
- [Firefox `DisableTelemetry` policy](https://firefox-admin-docs.mozilla.org/reference/policies/disabletelemetry/)
- [Firefox `DisableFirefoxStudies` policy](https://firefox-admin-docs.mozilla.org/reference/policies/disablefirefoxstudies/)
- [Mozilla guidance on Resist Fingerprinting](https://support.mozilla.org/en-US/kb/resist-fingerprinting)
- [Debian popularity-contest package](https://packages.debian.org/stable/popularity-contest)
- [NetworkManager Wi-Fi cloned-MAC settings](https://networkmanager.pages.freedesktop.org/NetworkManager/NetworkManager/nm-settings-nmcli.html)
