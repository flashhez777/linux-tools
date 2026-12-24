# FLASH Mr. Robot Application Suite

A Kali Linux application collection with a dedicated **Applications → Mr. Robot** menu. It complements flash-mrrobot-kali.sh (the desktop appearance setup) and does not replace it.

## Design for an existing full Kali installation

The installer is inventory-first:

1. It checks which application packages are already installed with dpkg-query.
2. If every selected package is present, it skips APT completely.
3. If packages are missing, it refreshes APT metadata and installs only the missing packages from the user's configured Kali repositories.
4. It checks which application commands are actually available and creates menu entries only for those commands.

It does not install kali-linux-everything or another metapackage, reinstall Kali, run apt upgrade / apt full-upgrade, change APT sources, remove packages, or silently download vendor binaries. Kali's documentation describes metapackages as groups of packages; the suite uses a curated application catalogue instead of making a large metapackage installation its default.

## Install

Run as the normal desktop user, without sudo on the script itself:

~~~bash
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-mrrobot-app-suite.sh \
  -o /tmp/install-flash-mrrobot-app-suite.sh &&
bash /tmp/install-flash-mrrobot-app-suite.sh install
~~~

The installer downloads flash_mrrobot_apps.py from the same repository, verifies its pinned Git blob SHA-1, installs it under ~/.local/lib/flash-mrrobot-apps/, and creates the user launcher at ~/.local/bin/flash-mrrobot-apps. It requests administrator authorization only when APT must install missing packages.

To install one application group rather than the complete catalogue:

~~~bash
bash /tmp/install-flash-mrrobot-app-suite.sh install --group web
bash /tmp/install-flash-mrrobot-app-suite.sh install --group forensics
~~~

Supported groups: recon, web, network, wireless, credentials, forensics, reverse, defense, android, and frameworks. all is the default.

## Applications

| Group | Included applications |
|---|---|
| Reconnaissance / OSINT | Nmap, DNSRecon, theHarvester, OWASP Amass, Recon-ng, WHOIS, ARP-Scan, Netdiscover, MASSCAN, enum4linux-ng, SMBMap |
| Web application testing | Burp Suite, OWASP ZAP, FFUF, Gobuster, Nikto, sqlmap, DIRB, WhatWeb, WPScan, mitmproxy |
| Network analysis | Wireshark, TShark, tcpdump, Bettercap |
| Wireless assessment | Aircrack-ng, Kismet, Wifite |
| Password auditing | John the Ripper, Hashcat, HashID, THC Hydra, Crunch |
| Digital forensics | Autopsy, The Sleuth Kit, Binwalk, ExifTool, YARA, Volatility 3, Foremost, TestDisk / PhotoRec |
| Reverse engineering | Ghidra, radare2, GDB |
| Android analysis | Apktool, JADX GUI |
| System / malware defense | Lynis, Rootkit Hunter, chkrootkit, ClamAV |
| Frameworks | Metasploit Framework |

Availability depends on the Kali repository configuration and CPU architecture. If a package is unavailable in the configured repositories, the installer reports it and continues with available packages. The menu is generated from installed executable commands, not from assumptions about package names.

## Menu and commands

After installation, open **Applications → Mr. Robot**. Depending on the desktop environment, log out and back in once if the menu does not refresh immediately.

~~~bash
# Inventory tools and launcher availability
~/.local/bin/flash-mrrobot-apps status

# Rebuild the desktop menu after manually installing more Kali tools
~/.local/bin/flash-mrrobot-apps menu

# Example launchers
~/.local/bin/flash-mrrobot-apps launch nmap
~/.local/bin/flash-mrrobot-apps launch wireshark
~~~

GUI applications open their normal windows. Terminal applications open in the detected terminal emulator. Command-line entries display help/usage first; interactive framework entries open an idle console. No target, scan range, wordlist, credentials, exploit module, capture interface, or payload is supplied by the launcher.

## Safety and operational boundaries

These tools are dual-use. Use them only on systems, applications, accounts, wireless networks, and data that you own or are explicitly authorized to assess. This is an application menu and package installer, not an unattended scanner or exploitation orchestrator.

- Installation does not run reconnaissance, packet capture, password auditing, recovery, or exploit operations.
- GUI applications open in their normal state; they are not pointed at a target automatically.
- CLI launchers use help flags or open an idle console. Interactive tools such as TestDisk and Metasploit wait for user input.
- Wireshark capture permissions are not broadened automatically. Existing group and capability policy is left intact.
- No services are explicitly enabled by this project. A package's own APT maintainer scripts may perform normal package setup.
- No firewall, kernel, network interface, wireless, systemd, boot, or desktop security policy is changed by the menu manager.
- The installer does not change APT repositories or trust keys and verifies the downloaded Python catalogue before installing it.

## Uninstall

~~~bash
bash /tmp/install-flash-mrrobot-app-suite.sh uninstall
~~~

Uninstall removes only this suite's desktop launchers, XDG menu definition, per-user Python catalogue, and ~/.local/bin/flash-mrrobot-apps link. It deliberately leaves installed Kali packages untouched. Remove unwanted packages separately using APT after reviewing their reverse dependencies.

## Upstream references

- [Kali Linux metapackages](https://www.kali.org/docs/general-use/metapackages/)
- [Nmap](https://www.kali.org/tools/nmap/)
- [Burp Suite](https://www.kali.org/tools/burpsuite/)
- [OWASP ZAP](https://www.kali.org/tools/zaproxy/)
- [sqlmap](https://www.kali.org/tools/sqlmap/)
- [Wireshark](https://www.kali.org/tools/wireshark/)
- [Ghidra](https://www.kali.org/tools/ghidra/)
- [Gobuster](https://www.kali.org/tools/gobuster/)
- [Hydra](https://www.kali.org/tools/hydra/)
- [enum4linux-ng](https://www.kali.org/tools/enum4linux-ng/)
- [Netdiscover](https://www.kali.org/tools/netdiscover/)
- [MASSCAN](https://www.kali.org/tools/masscan/)
- [Bettercap](https://www.kali.org/tools/bettercap/)
- [Autopsy](https://www.kali.org/tools/autopsy/)
- [The Sleuth Kit](https://www.kali.org/tools/sleuthkit/)
- [YARA](https://www.kali.org/tools/yara/)
- [Rootkit Hunter](https://www.kali.org/tools/rkhunter/)
