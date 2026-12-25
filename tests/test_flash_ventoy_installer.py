from __future__ import annotations

import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-ventoy-kali.sh"


class FlashVentoyInstallerTests(unittest.TestCase):
    def test_installer_has_valid_bash_syntax_and_help(self):
        syntax = subprocess.run(
            ["bash", "-n", str(INSTALLER)], capture_output=True, text=True
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)

        result = subprocess.run(
            ["bash", str(INSTALLER), "help"], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for expected in (
            "latest stable Ventoy release",
            "verify SHA-256",
            "/opt/flash-ventoy",
            "Desktop",
            "Applications menu",
            "normal desktop account",
            "root terminal",
            "flash-root-terminal user-shell",
            "does not select, partition, format, or write to any USB drive",
        ):
            self.assertIn(expected.lower(), result.stdout.lower())

    def test_embedded_python_helpers_compile(self):
        source = INSTALLER.read_text(encoding="utf-8")
        blocks = re.findall(r"<<'PY'\n(.*?)\nPY", source, re.S)
        self.assertEqual(
            len(blocks), 3, "expected release, archive and desktop Python helpers"
        )
        for index, block in enumerate(blocks, 1):
            compile(block, f"<ventoy-installer-python-{index}>", "exec")

    def test_root_default_terminal_hands_off_to_originating_desktop_user(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("run_as_desktop_user_if_root", source)
        self.assertIn('original_uid="${SUDO_UID:-}"', source)
        self.assertIn('original_user="${SUDO_USER:-}"', source)
        self.assertIn("getent passwd", source)
        self.assertIn("runuser --user", source)
        self.assertIn("flash-root-terminal user-shell", source)

    def test_release_source_and_checksum_are_upstream_verified(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn(
            "https://api.github.com/repos/ventoy/Ventoy/releases/latest", source
        )
        self.assertIn(
            "https://github.com/ventoy/Ventoy/releases/download/", source
        )
        self.assertIn("sha256sum --check", source)
        self.assertRegex(source, r"(?s)re\.search\(.*?\[0-9a-f\].*?64.*?filename")
        self.assertIn("No SHA-256 digest", source)

    def test_archive_is_validated_before_extraction(self):
        source = INSTALLER.read_text(encoding="utf-8")
        validate_at = source.index('validate_archive "$archive"')
        extract_at = source.index('tar -xzf "$archive"')
        self.assertLess(validate_at, extract_at)
        self.assertIn("path.is_absolute()", source)
        self.assertIn('".." in path.parts', source)
        self.assertIn("Unsupported special file", source)

    def test_installation_uses_versioned_managed_directory_and_keeps_old_releases(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("/opt/flash-ventoy/releases", source)
        self.assertIn("FLASH_VENTOY_RELEASE=", source)
        self.assertIn("Previous FLASH-managed releases are retained", source)
        self.assertNotRegex(source, r"sudo\s+rm\s+-rf\s+.*release_dir")

    def test_desktop_and_application_menu_shortcuts_are_created(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("Ventoy.desktop", source)
        self.assertIn("flash-ventoy.desktop", source)
        self.assertIn(".local/share/applications", source)
        self.assertIn("X-Flash-Managed=true", source)
        self.assertIn("gio set", source)

    def test_installer_never_executes_ventoy_against_a_usb_device(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertNotRegex(source, r"Ventoy2Disk\.sh\s+-(?:i|I|u)\b")
        self.assertNotRegex(source, r"\b(?:mkfs|wipefs|dd)\b")
        self.assertNotIn("/dev/sd", source)

    @unittest.skipUnless(os.geteuid() == 0, "root context required to test the root-terminal handoff")
    def test_root_default_terminal_hands_off_to_resolved_desktop_account(self):
        account = subprocess.run(["getent", "passwd", "nobody"], capture_output=True, text=True)
        if account.returncode != 0:
            self.skipTest("the nobody test account is unavailable")
        uid = account.stdout.split(":", 3)[2]
        env = os.environ.copy()
        env.update({"SUDO_UID": uid, "SUDO_USER": "nobody", "HOME": "/root"})
        result = subprocess.run(
            ["bash", str(INSTALLER), "status"], capture_output=True, text=True, env=env
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Root-default terminal detected; continuing as desktop user nobody.", result.stderr)
        self.assertIn("Ventoy: not installed", result.stdout)

    @unittest.skipUnless(os.geteuid() == 0, "root context required to test direct-root rejection")
    def test_direct_root_session_without_original_user_is_refused(self):
        env = os.environ.copy()
        env.pop("SUDO_UID", None)
        env.pop("SUDO_USER", None)
        env["HOME"] = "/root"
        result = subprocess.run(
            ["bash", str(INSTALLER), "status"], capture_output=True, text=True, env=env
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("A direct root session has no identifiable desktop user", result.stderr)

    @unittest.skipIf(os.geteuid() == 0, "status intentionally requires a normal desktop user")
    def test_status_is_read_only_when_ventoy_is_not_installed(self):
        result = subprocess.run(
            ["bash", str(INSTALLER), "status"], capture_output=True, text=True
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Ventoy: not installed", result.stdout)


if __name__ == "__main__":
    unittest.main()
