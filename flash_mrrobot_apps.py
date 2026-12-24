#!/usr/bin/env python3
"""FLASH Mr. Robot app catalog and per-user XDG menu manager for Kali Linux."""
from __future__ import annotations

import argparse
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "1.0.0"
GROUPS = {
    "recon": "Reconnaissance and OSINT",
    "web": "Web application testing",
    "network": "Network analysis",
    "wireless": "Wireless assessment",
    "credentials": "Password auditing",
    "forensics": "Digital forensics",
    "reverse": "Reverse engineering",
    "defense": "System and malware defense",
    "android": "Android analysis",
    "frameworks": "Security frameworks",
}

# Launchers never supply a target, wordlist, credentials, payload or scan flags.
# CLI entries open help first; interactive entries open an idle local console.
CATALOG = [
    {"id": "nmap", "name": "Nmap", "group": "recon", "package": "nmap", "command": "nmap", "mode": "help", "args": ["--help"], "icon": "network-workgroup", "desc": "Network discovery and security auditing; opens help only."},
    {"id": "dnsrecon", "name": "DNSRecon", "group": "recon", "package": "dnsrecon", "command": "dnsrecon", "mode": "help", "args": ["-h"], "icon": "network-server", "desc": "DNS reconnaissance utility; opens help only."},
    {"id": "theharvester", "name": "theHarvester", "group": "recon", "package": "theharvester", "command": "theHarvester", "mode": "help", "args": ["-h"], "icon": "system-search", "desc": "Public-source OSINT collection; opens help only."},
    {"id": "amass", "name": "OWASP Amass", "group": "recon", "package": "amass", "command": "amass", "mode": "help", "args": ["-h"], "icon": "system-search", "desc": "Attack-surface mapping; opens help only."},
    {"id": "recon-ng", "name": "Recon-ng", "group": "recon", "package": "recon-ng", "command": "recon-ng", "mode": "interactive", "args": [], "icon": "utilities-terminal", "desc": "Modular reconnaissance framework; starts an empty local console."},
    {"id": "whois", "name": "WHOIS", "group": "recon", "package": "whois", "command": "whois", "mode": "help", "args": ["--help"], "icon": "network-server", "desc": "Domain and registration lookup; opens command help."},
    {"id": "arp-scan", "name": "ARP-Scan", "group": "recon", "package": "arp-scan", "command": "arp-scan", "mode": "help", "args": ["--help"], "icon": "network-workgroup", "desc": "Local-link host discovery; opens help only."},
    {"id": "netdiscover", "name": "Netdiscover", "group": "recon", "package": "netdiscover", "command": "netdiscover", "mode": "help", "args": ["-h"], "icon": "network-workgroup", "desc": "Local-network discovery; opens help only."},
    {"id": "masscan", "name": "MASSCAN", "group": "recon", "package": "masscan", "command": "masscan", "mode": "help", "args": ["--help"], "icon": "network-workgroup", "desc": "High-speed port scanner; opens help only."},
    {"id": "enum4linux-ng", "name": "enum4linux-ng", "group": "recon", "package": "enum4linux-ng", "command": "enum4linux-ng", "mode": "help", "args": ["-h"], "icon": "network-server", "desc": "SMB and Windows service enumeration; opens help only."},
    {"id": "smbmap", "name": "SMBMap", "group": "recon", "package": "smbmap", "command": "smbmap", "mode": "help", "args": ["-h"], "icon": "network-server", "desc": "SMB share assessment; opens help only."},
    {"id": "burpsuite", "name": "Burp Suite", "group": "web", "package": "burpsuite", "command": "burpsuite", "mode": "gui", "args": [], "icon": "applications-internet", "desc": "Web application security testing workbench."},
    {"id": "zaproxy", "name": "OWASP ZAP", "group": "web", "package": "zaproxy", "command": "zaproxy", "mode": "gui", "args": [], "icon": "applications-internet", "desc": "Web application testing proxy and scanner."},
    {"id": "ffuf", "name": "FFUF", "group": "web", "package": "ffuf", "command": "ffuf", "mode": "help", "args": ["-h"], "icon": "utilities-terminal", "desc": "Web fuzzer; opens help only."},
    {"id": "gobuster", "name": "Gobuster", "group": "web", "package": "gobuster", "command": "gobuster", "mode": "help", "args": ["-h"], "icon": "utilities-terminal", "desc": "Content and DNS discovery utility; opens help only."},
    {"id": "nikto", "name": "Nikto", "group": "web", "package": "nikto", "command": "nikto", "mode": "help", "args": ["-Help"], "icon": "utilities-terminal", "desc": "Web server assessment utility; opens help only."},
    {"id": "sqlmap", "name": "sqlmap", "group": "web", "package": "sqlmap", "command": "sqlmap", "mode": "help", "args": ["-h"], "icon": "utilities-terminal", "desc": "SQL injection testing utility; opens help only."},
    {"id": "dirb", "name": "DIRB", "group": "web", "package": "dirb", "command": "dirb", "mode": "help", "args": [], "icon": "utilities-terminal", "desc": "Web content scanner; opens usage information without a target."},
    {"id": "whatweb", "name": "WhatWeb", "group": "web", "package": "whatweb", "command": "whatweb", "mode": "help", "args": ["--help"], "icon": "applications-internet", "desc": "Web technology fingerprinting; opens help only."},
    {"id": "wpscan", "name": "WPScan", "group": "web", "package": "wpscan", "command": "wpscan", "mode": "help", "args": ["--help"], "icon": "applications-internet", "desc": "WordPress security assessment; opens help only."},
    {"id": "mitmproxy", "name": "mitmproxy", "group": "web", "package": "mitmproxy", "command": "mitmproxy", "mode": "help", "args": ["--help"], "icon": "applications-internet", "desc": "HTTP(S) inspection proxy; opens help only."},
    {"id": "wireshark", "name": "Wireshark", "group": "network", "package": "wireshark", "command": "wireshark", "mode": "gui", "args": [], "icon": "wireshark", "desc": "Graphical packet analysis."},
    {"id": "tshark", "name": "TShark", "group": "network", "package": "tshark", "command": "tshark", "mode": "help", "args": ["-h"], "icon": "utilities-terminal", "desc": "Terminal packet analysis; opens help only."},
    {"id": "tcpdump", "name": "tcpdump", "group": "network", "package": "tcpdump", "command": "tcpdump", "mode": "help", "args": ["--help"], "icon": "utilities-terminal", "desc": "Packet capture utility; opens help only."},
    {"id": "bettercap", "name": "Bettercap", "group": "network", "package": "bettercap", "command": "bettercap", "mode": "help", "args": ["-h"], "icon": "network-workgroup", "desc": "Network analysis and MITM framework; opens help only."},
    {"id": "aircrack-ng", "name": "Aircrack-ng", "group": "wireless", "package": "aircrack-ng", "command": "aircrack-ng", "mode": "help", "args": ["--help"], "icon": "network-wireless", "desc": "Wireless security auditing suite; opens help only."},
    {"id": "kismet", "name": "Kismet", "group": "wireless", "package": "kismet", "command": "kismet", "mode": "help", "args": ["--help"], "icon": "network-wireless", "desc": "Wireless discovery and monitoring; opens help only."},
    {"id": "wifite", "name": "Wifite", "group": "wireless", "package": "wifite", "command": "wifite", "mode": "help", "args": ["--help"], "icon": "network-wireless", "desc": "Wireless assessment automation; opens help only."},
    {"id": "john", "name": "John the Ripper", "group": "credentials", "package": "john", "command": "john", "mode": "help", "args": ["--help"], "icon": "dialog-password", "desc": "Offline password hash auditing; opens help only."},
    {"id": "hashcat", "name": "Hashcat", "group": "credentials", "package": "hashcat", "command": "hashcat", "mode": "help", "args": ["-h"], "icon": "dialog-password", "desc": "Password recovery and hash auditing; opens help only."},
    {"id": "hashid", "name": "HashID", "group": "credentials", "package": "hashid", "command": "hashid", "mode": "help", "args": ["-h"], "icon": "dialog-password", "desc": "Hash format identification; opens help only."},
    {"id": "hydra", "name": "THC Hydra", "group": "credentials", "package": "hydra", "command": "hydra", "mode": "help", "args": ["-h"], "icon": "dialog-password", "desc": "Authentication testing utility; opens help only."},
    {"id": "crunch", "name": "Crunch", "group": "credentials", "package": "crunch", "command": "crunch", "mode": "help", "args": ["-h"], "icon": "dialog-password", "desc": "Wordlist generator; opens help only."},
    {"id": "autopsy", "name": "Autopsy", "group": "forensics", "package": "autopsy", "command": "autopsy", "mode": "help", "args": ["-h"], "icon": "folder-open", "desc": "Digital forensics case-management interface; opens help only."},
    {"id": "sleuthkit", "name": "The Sleuth Kit (fls)", "group": "forensics", "package": "sleuthkit", "command": "fls", "mode": "help", "args": ["-h"], "icon": "drive-harddisk", "desc": "Filesystem and disk-image forensics; opens help only."},
    {"id": "binwalk", "name": "Binwalk", "group": "forensics", "package": "binwalk", "command": "binwalk", "mode": "help", "args": ["--help"], "icon": "drive-harddisk", "desc": "Firmware and binary analysis; opens help only."},
    {"id": "exiftool", "name": "ExifTool", "group": "forensics", "package": "libimage-exiftool-perl", "command": "exiftool", "mode": "help", "args": ["-h"], "icon": "image-x-generic", "desc": "Metadata inspection; opens help only."},
    {"id": "yara", "name": "YARA", "group": "forensics", "package": "yara", "command": "yara", "mode": "help", "args": ["-h"], "icon": "applications-system", "desc": "Rule-based file and malware analysis; opens help only."},
    {"id": "volatility3", "name": "Volatility 3", "group": "forensics", "package": "volatility3", "command": "vol", "mode": "help", "args": ["-h"], "icon": "applications-system", "desc": "Memory forensics framework; opens help only."},
    {"id": "foremost", "name": "Foremost", "group": "forensics", "package": "foremost", "command": "foremost", "mode": "help", "args": ["-h"], "icon": "drive-harddisk", "desc": "File carving utility; opens help only."},
    {"id": "testdisk", "name": "TestDisk / PhotoRec", "group": "forensics", "package": "testdisk", "command": "testdisk", "mode": "interactive", "args": [], "icon": "drive-harddisk", "desc": "Disk recovery and partition analysis; opens interactive interface."},
    {"id": "ghidra", "name": "Ghidra", "group": "reverse", "package": "ghidra", "command": "ghidra", "mode": "gui", "args": [], "icon": "applications-development", "desc": "Software reverse-engineering workbench."},
    {"id": "radare2", "name": "radare2", "group": "reverse", "package": "radare2", "command": "r2", "mode": "help", "args": ["-h"], "icon": "applications-development", "desc": "Binary analysis and reverse-engineering framework; opens help only."},
    {"id": "gdb", "name": "GDB", "group": "reverse", "package": "gdb", "command": "gdb", "mode": "help", "args": ["--help"], "icon": "applications-development", "desc": "GNU debugger; opens help only."},
    {"id": "apktool", "name": "Apktool", "group": "android", "package": "apktool", "command": "apktool", "mode": "help", "args": ["--help"], "icon": "phone", "desc": "Android package reverse engineering; opens help only."},
    {"id": "jadx", "name": "JADX GUI", "group": "android", "package": "jadx", "command": "jadx-gui", "mode": "gui", "args": [], "icon": "phone", "desc": "Android DEX/APK decompiler GUI."},
    {"id": "lynis", "name": "Lynis", "group": "defense", "package": "lynis", "command": "lynis", "mode": "help", "args": ["show", "help"], "icon": "security-high", "desc": "System security auditing; opens help only."},
    {"id": "rkhunter", "name": "Rootkit Hunter", "group": "defense", "package": "rkhunter", "command": "rkhunter", "mode": "help", "args": ["--help"], "icon": "security-high", "desc": "Rootkit and compromise indicators; opens help only."},
    {"id": "chkrootkit", "name": "chkrootkit", "group": "defense", "package": "chkrootkit", "command": "chkrootkit", "mode": "help", "args": ["-h"], "icon": "security-high", "desc": "Rootkit checks; opens help only."},
    {"id": "clamav", "name": "ClamAV Scanner", "group": "defense", "package": "clamav", "command": "clamscan", "mode": "help", "args": ["--help"], "icon": "security-high", "desc": "Antivirus scanning; opens help only."},
    {"id": "metasploit", "name": "Metasploit Framework", "group": "frameworks", "package": "metasploit-framework", "command": "msfconsole", "mode": "interactive", "args": ["-q"], "icon": "utilities-terminal", "desc": "Metasploit console; starts an idle local console without a target or module."},
]


def get_app(app_id: str) -> dict:
    for row in CATALOG:
        if row["id"] == app_id:
            return row
    raise SystemExit(f"Unknown application ID: {app_id}")


def packages_for_groups(groups: set[str]) -> list[str]:
    return sorted({row["package"] for row in CATALOG if row["group"] in groups})


def desktop_quote(value: str) -> str:
    """Quote one Exec argument according to the Desktop Entry specification."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$") + '"'


def atomic_write(path: Path, content: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".tmp-{os.getpid()}")
    temp.write_text(content, encoding="utf-8")
    temp.chmod(mode)
    temp.replace(path)


def write_menu(home: Path, launcher: Path, available_ids: set[str] | None = None) -> int:
    """Create menu entries only for installed commands, touching owned files only."""
    if available_ids is None:
        available_ids = {row["id"] for row in CATALOG if shutil.which(row["command"])}
    app_dir = home / ".local/share/applications"
    directory_file = home / ".local/share/desktop-directories/MrRobot.directory"
    menu_file = home / ".config/menus/applications-merged/mr-robot.menu"
    app_dir.mkdir(parents=True, exist_ok=True)

    for old in app_dir.glob("flash-mrrobot-*.desktop"):
        old.unlink(missing_ok=True)

    installed = 0
    for row in CATALOG:
        if row["id"] not in available_ids:
            continue
        exec_line = f"{desktop_quote(str(launcher))} launch {row['id']}"
        content = "\n".join([
            "[Desktop Entry]", "Version=1.0", "Type=Application",
            f"Name={row['name']}", f"Comment={row['desc']}",
            f"Exec={exec_line}", f"Icon={row['icon']}",
            "Terminal=false", "Categories=MrRobot;Security;",
            "StartupNotify=true", "",
        ])
        atomic_write(app_dir / f"flash-mrrobot-{row['id']}.desktop", content)
        installed += 1

    atomic_write(directory_file, "\n".join([
        "[Desktop Entry]", "Type=Directory", "Name=Mr. Robot",
        "Comment=FLASH security and forensics applications",
        "Icon=utilities-terminal", "",
    ]))
    menu_xml = """<!DOCTYPE Menu PUBLIC "-//freedesktop//DTD Menu 1.0//EN" "http://www.freedesktop.org/standards/menu-spec/1.0/menu.dtd">
<Menu>
  <Name>Applications</Name>
  <Menu>
    <Name>MrRobot</Name>
    <Directory>MrRobot.directory</Directory>
    <Include><Category>MrRobot</Category></Include>
  </Menu>
</Menu>
"""
    atomic_write(menu_file, menu_xml)
    return installed


def remove_menu(home: Path) -> int:
    app_dir = home / ".local/share/applications"
    removed = 0
    if app_dir.exists():
        for entry in app_dir.glob("flash-mrrobot-*.desktop"):
            entry.unlink(missing_ok=True)
            removed += 1
    for path in (
        home / ".config/menus/applications-merged/mr-robot.menu",
        home / ".local/share/desktop-directories/MrRobot.directory",
    ):
        path.unlink(missing_ok=True)
    return removed


def available_ids() -> set[str]:
    return {row["id"] for row in CATALOG if shutil.which(row["command"])}


def print_status() -> int:
    installed = available_ids()
    print(f"FLASH Mr. Robot Application Suite {VERSION}")
    print(f"Applications available: {len(installed)}/{len(CATALOG)}")
    for group, label in GROUPS.items():
        rows = [row for row in CATALOG if row["group"] == group]
        count = sum(row["id"] in installed for row in rows)
        print(f"\n{label} ({count}/{len(rows)})")
        for row in rows:
            mark = "[OK]" if row["id"] in installed else "[--]"
            print(f"  {mark:4} {row['name']}  ({row['package']})")
    return 0


def _terminal_command(command: list[str], title: str) -> list[str]:
    shell_line = shlex.join(command)
    wrapped = (
        f"{shell_line}; rc=$?; printf '\\n\\n[{title} exited: %s]\\n' \"$rc\"; "
        "read -r -p 'Press Enter to close this window...' _"
    )
    # Prefer native terminal syntax before the generic Debian alternative;
    # x-terminal-emulator may itself point to xfce4-terminal.
    xfce = shutil.which("xfce4-terminal")
    if xfce:
        return [xfce, "--disable-server", "--command", f"bash -lc {shlex.quote(wrapped)}"]
    mate = shutil.which("mate-terminal")
    if mate:
        return [mate, "--", "bash", "-lc", wrapped]
    gnome = shutil.which("gnome-terminal")
    if gnome:
        return [gnome, "--", "bash", "-lc", wrapped]
    konsole = shutil.which("konsole")
    if konsole:
        return [konsole, "-e", "bash", "-lc", wrapped]
    terminal = shutil.which("x-terminal-emulator")
    if terminal:
        return [terminal, "-e", "bash", "-lc", wrapped]
    raise SystemExit("No supported terminal emulator found. Install xfce4-terminal or xterm.")


def launch(app_id: str) -> int:
    row = get_app(app_id)
    binary = shutil.which(row["command"])
    if not binary:
        raise SystemExit(f"{row['name']} is not installed (missing command: {row['command']}). Run the installer first.")
    command = [binary, *row["args"]]
    if row["mode"] == "gui":
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            raise SystemExit("A graphical desktop session is required to launch this application.")
        subprocess.Popen(command, start_new_session=True)
        return 0
    subprocess.Popen(_terminal_command(command, row["name"]), start_new_session=True)
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="FLASH Mr. Robot Kali application menu")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status", help="show installed tools")
    menu = sub.add_parser("menu", help="refresh the Mr. Robot application menu")
    menu.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    menu.add_argument("--launcher", type=Path, default=Path(sys.argv[0]).resolve(), help=argparse.SUPPRESS)
    launch_parser = sub.add_parser("launch", help="launch one installed application")
    launch_parser.add_argument("app_id")
    uninstall = sub.add_parser("uninstall", help="remove only the Mr. Robot menu and launchers")
    uninstall.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    packages = sub.add_parser("packages", help=argparse.SUPPRESS)
    packages.add_argument("--group", action="append", choices=[*GROUPS, "all"], default=[])
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if args.action == "status":
        return print_status()
    if args.action == "menu":
        count = write_menu(args.home, args.launcher)
        print(f"Created {count} Mr. Robot application launchers in {args.home}/.local/share/applications")
        return 0
    if args.action == "launch":
        return launch(args.app_id)
    if args.action == "uninstall":
        count = remove_menu(args.home)
        print(f"Removed {count} Mr. Robot launchers and the application-menu definition. Installed packages were left untouched.")
        return 0
    if args.action == "packages":
        selected = set(args.group or ["all"])
        if "all" in selected:
            selected = set(GROUPS)
        for package in packages_for_groups(selected):
            print(package)
        return 0
    raise SystemExit("Unsupported action")


if __name__ == "__main__":
    raise SystemExit(main())
