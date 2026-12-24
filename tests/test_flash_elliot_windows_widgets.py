from __future__ import annotations

import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS_DIR = ROOT / "windows" / "flash-elliot-desktop-widgets"
HUD = WINDOWS_DIR / "Flash-Elliot-Windows-HUD.ps1"
INSTALLER = WINDOWS_DIR / "Install.ps1"
UNINSTALLER = WINDOWS_DIR / "Uninstall.ps1"
README = WINDOWS_DIR / "README.md"

XAML_NS = "{http://schemas.microsoft.com/winfx/2006/xaml/presentation}"
X_NS = "{http://schemas.microsoft.com/winfx/2006/xaml}"


class FlashElliotWindowsHudTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hud = HUD.read_text(encoding="utf-8")
        cls.installer = INSTALLER.read_text(encoding="utf-8")
        cls.uninstaller = UNINSTALLER.read_text(encoding="utf-8")
        cls.readme = README.read_text(encoding="utf-8")

    def test_embedded_wpf_xaml_is_well_formed_and_has_one_window(self):
        match = re.search(r"\$xaml\s*=\s*@'\s*\n(.*?)\n'@", self.hud, re.DOTALL)
        self.assertIsNotNone(match, "The HUD must embed one self-contained WPF XAML layout.")
        root = ET.fromstring(match.group(1))
        self.assertEqual(root.tag, XAML_NS + "Window")
        self.assertEqual(root.attrib.get("Width"), "410")
        names = [
            element.attrib[X_NS + "Name"]
            for element in root.iter()
            if X_NS + "Name" in element.attrib
        ]
        self.assertEqual(len(names), len(set(names)), "WPF x:Name values must be unique.")
        self.assertIn("CpuValue", names)
        self.assertIn("MemoryValue", names)
        self.assertIn("RxValue", names)
        self.assertIn("TxValue", names)
        self.assertIn("ProcessList", names)
        self.assertEqual(sum(1 for element in root.iter() if element.tag == XAML_NS + "Window"), 1)

    def test_only_three_compact_widget_sections_are_rendered(self):
        match = re.search(r"\$xaml\s*=\s*@'\s*\n(.*?)\n'@", self.hud, re.DOTALL)
        root = ET.fromstring(match.group(1))
        text = " ".join(
            node.attrib.get("Text", "")
            for node in root.iter()
            if "Text" in node.attrib
        )
        self.assertIn("CPU LOAD", text)
        self.assertIn("MEMORY", text)
        self.assertIn("NETWORK THROUGHPUT", text)
        self.assertIn("TOP RESOURCE PROCESSES", text)
        self.assertNotIn("SECURITY EVENTS", text)
        self.assertNotIn("CRYPTO", text)
        self.assertNotIn("DEVELOPER TOOLS", text)
        self.assertIn('Topmost="False"', self.hud)

    def test_native_counter_apis_are_used_without_wmi_or_external_tools(self):
        for marker in ("GetSystemTimes", "GlobalMemoryStatusEx", "GetTickCount64", "NetworkInterface"):
            self.assertIn(marker, self.hud)
        for forbidden in ("Get-CimInstance", "Get-WmiObject", "Get-Counter", "tshark", "dumpcap",
                          "Invoke-WebRequest", "Invoke-RestMethod", "Start-Job"):
            self.assertNotIn(forbidden.lower(), self.hud.lower())

    def test_refresh_intervals_are_bounded_and_process_scan_is_throttled(self):
        normalised = re.sub(r"\\s+", "", self.hud)
        self.assertIn("$timer.Interval=[TimeSpan]::FromSeconds(5)", normalised)
        self.assertIn(").TotalSeconds -ge 30", self.hud)
        self.assertIn("Get-TopProcesses", self.hud)
        self.assertIn("::GetProcesses()", self.hud)
        self.assertIn("Every 30 seconds", self.readme)

    def test_network_monitor_only_tracks_active_ethernet_or_wifi_adapters(self):
        self.assertIn("NetworkInterfaceType]::Ethernet", self.hud)
        self.assertIn("NetworkInterfaceType]::Wireless80211", self.hud)
        self.assertIn("OperationalStatus]::Up", self.hud)
        self.assertIn("most active Ethernet or Wi-Fi interface", self.readme)

    def test_no_admin_elevation_service_or_startup_registration(self):
        for forbidden in ("#requires -RunAsAdministrator", "Start-Process -Verb RunAs",
                          "New-Service", "Register-ScheduledTask", "RunOnce",
                          "CurrentVersion\\Run", "schtasks.exe", "Set-ExecutionPolicy"):
            self.assertNotIn(forbidden.lower(), self.hud.lower())
        for forbidden in ("New-Service", "Register-ScheduledTask", "CurrentVersion\\Run",
                          "RunOnce", "Set-ExecutionPolicy", "Start-Process -Verb RunAs"):
            self.assertNotIn(forbidden.lower(), self.installer.lower())
        self.assertIn("No services", self.installer)
        self.assertIn("No automatic startup", self.readme)

    def test_installer_creates_only_user_scoped_shortcuts_and_app_files(self):
        self.assertIn("$env:LOCALAPPDATA", self.installer)
        self.assertIn("DesktopDirectory", self.installer)
        self.assertIn("SpecialFolder]::Programs", self.installer)
        self.assertIn("-STA", self.installer)
        self.assertIn("-WindowStyle Hidden", self.installer)
        self.assertNotIn("HKLM:", self.installer)
        self.assertNotIn("HKCU:", self.installer)

    def test_uninstaller_removes_only_the_two_shortcuts_and_app_directory(self):
        self.assertIn("FLASH Elliot HUD.lnk", self.uninstaller)
        self.assertIn("$appDirectory", self.uninstaller)
        for forbidden in ("Remove-ItemProperty", "Remove-Service", "sc.exe", "reg.exe",
                          "schtasks.exe", "HKLM:", "HKCU:"):
            self.assertNotIn(forbidden.lower(), self.uninstaller.lower())

    def test_documentation_describes_limitations_and_controls(self):
        for marker in ("Windows 10", "GetSystemTimes", "GlobalMemoryStatusEx",
                       "No automatic startup", "CPU/GPU temperature", "PAUSE", "PIN"):
            self.assertIn(marker.lower(), self.readme.lower())


if __name__ == "__main__":
    unittest.main()
