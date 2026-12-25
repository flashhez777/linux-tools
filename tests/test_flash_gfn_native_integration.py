import os
import tempfile
import unittest
from pathlib import Path

import flash_gfn_native_integration as integration


class NativeDesktopIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.data_home = self.home / ".local" / "share"
        self.state_home = self.home / ".local" / "state"
        self.exported = self.data_home / "flatpak" / "exports" / "share" / "applications"
        self.exported.mkdir(parents=True)
        self.launcher = self.home / ".local" / "bin" / "flash-geforce-now-kali"
        self.launcher.parent.mkdir(parents=True)
        self.launcher.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.launcher.chmod(0o755)
        self.environ = {
            "XDG_DATA_HOME": str(self.data_home),
            "XDG_STATE_HOME": str(self.state_home),
            "XDG_DATA_DIRS": "/usr/local/share:/usr/share",
        }

    def tearDown(self):
        self.temp.cleanup()

    @property
    def vendor_file(self):
        return self.exported / integration.DESKTOP_FILE_NAME

    @property
    def target_file(self):
        return self.data_home / "applications" / integration.DESKTOP_FILE_NAME

    @property
    def backup_file(self):
        return self.state_home / "flash-geforce-now-kali" / "native-desktop" / (integration.DESKTOP_FILE_NAME + ".backup")

    def write_vendor_entry(self, content=None):
        self.vendor_file.write_text(
            content or (
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=GeForce NOW\n"
                "Exec=/usr/bin/flatpak run --branch=stable --arch=x86_64 com.nvidia.geforcenow\n"
                "DBusActivatable=true\n"
                "Icon=com.nvidia.geforcenow\n"
            ),
            encoding="utf-8",
        )

    def install(self):
        return integration.install_native_desktop_integration(
            launcher=self.launcher,
            home=self.home,
            environ=self.environ,
        )

    def test_installs_user_override_that_routes_native_menu_entry_through_flash(self):
        self.write_vendor_entry()
        original_vendor = self.vendor_file.read_text(encoding="utf-8")

        result = self.install()
        installed = self.target_file.read_text(encoding="utf-8")

        self.assertIn("automatic network/direct native-launch", result.lower())
        self.assertIn(f'Exec="{self.launcher}" --launch', installed)
        self.assertIn("DBusActivatable=false", installed)
        self.assertIn("X-FLASH-GFN-Managed=true", installed)
        self.assertIn("X-FLASH-GFN-AutoNetworkFSR=true", installed)
        self.assertIn("Name=GeForce NOW", installed)
        self.assertEqual(self.vendor_file.read_text(encoding="utf-8"), original_vendor)
        self.assertFalse(self.backup_file.exists())
        self.assertIn("active", integration.native_desktop_integration_status(home=self.home, environ=self.environ).lower())

    def test_existing_user_override_is_backed_up_and_restored_exactly(self):
        self.write_vendor_entry()
        self.target_file.parent.mkdir(parents=True)
        original = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=My GeForce NOW shortcut\n"
            "Exec=/usr/bin/flatpak run com.nvidia.geforcenow\n"
            "DBusActivatable=true\n"
        )
        self.target_file.write_text(original, encoding="utf-8")
        self.target_file.chmod(0o640)

        self.install()
        self.assertTrue(self.backup_file.is_file())
        self.assertEqual(self.backup_file.read_text(encoding="utf-8"), original)
        self.assertIn("flash-geforce-now-kali", self.target_file.read_text(encoding="utf-8"))

        result = integration.remove_native_desktop_integration(home=self.home, environ=self.environ)

        self.assertIn("restored", result.lower())
        self.assertEqual(self.target_file.read_text(encoding="utf-8"), original)
        self.assertEqual(self.target_file.stat().st_mode & 0o777, 0o640)
        self.assertFalse(self.backup_file.exists())

    def test_removal_deletes_only_managed_override_when_there_was_no_user_override(self):
        self.write_vendor_entry()
        self.install()

        result = integration.remove_native_desktop_integration(home=self.home, environ=self.environ)

        self.assertIn("removed", result.lower())
        self.assertFalse(self.target_file.exists())
        self.assertTrue(self.vendor_file.exists())

    def test_removal_restores_saved_user_entry_even_if_managed_override_was_deleted(self):
        original = (
            "[Desktop Entry]\\n"
            "Type=Application\\n"
            "Name=My GeForce NOW shortcut\\n"
            "Exec=/usr/bin/flatpak run com.nvidia.geforcenow\\n"
        )
        self.backup_file.parent.mkdir(parents=True)
        self.backup_file.write_text(original, encoding="utf-8")
        self.backup_file.chmod(0o640)

        result = integration.remove_native_desktop_integration(home=self.home, environ=self.environ)

        self.assertIn("restored", result.lower())
        self.assertEqual(self.target_file.read_text(encoding="utf-8"), original)
        self.assertEqual(self.target_file.stat().st_mode & 0o777, 0o640)
        self.assertFalse(self.backup_file.exists())

    def test_install_is_idempotent_and_does_not_replace_the_original_backup(self):
        self.write_vendor_entry()
        self.install()
        original = self.target_file.read_text(encoding="utf-8")

        first_backup = self.backup_file.read_bytes() if self.backup_file.exists() else None
        result = self.install()

        self.assertIn("already", result.lower())
        self.assertEqual(self.target_file.read_text(encoding="utf-8"), original)
        self.assertEqual(self.backup_file.read_bytes() if self.backup_file.exists() else None, first_backup)

    def test_missing_native_desktop_entry_is_a_safe_skip(self):
        result = self.install()

        self.assertIn("not found", result.lower())
        self.assertFalse(self.target_file.exists())
        self.assertFalse(self.backup_file.exists())

    def test_refuses_to_replace_a_symlinked_user_desktop_entry(self):
        self.write_vendor_entry()
        self.target_file.parent.mkdir(parents=True)
        victim = self.home / "important.desktop"
        victim.write_text("keep this file", encoding="utf-8")
        self.target_file.symlink_to(victim)

        with self.assertRaisesRegex(RuntimeError, "symbolic link"):
            self.install()

        self.assertEqual(victim.read_text(encoding="utf-8"), "keep this file")
        self.assertTrue(self.target_file.is_symlink())

    def test_invalid_vendor_entry_without_primary_exec_is_rejected(self):
        self.write_vendor_entry("[Desktop Entry]\nType=Application\nName=GeForce NOW\n")
        with self.assertRaisesRegex(RuntimeError, "Exec"):
            self.install()

        self.assertFalse(self.target_file.exists())
        self.assertFalse(self.backup_file.exists())

    def test_main_menu_exec_is_wrapped_without_rewriting_nvidia_desktop_actions(self):
        self.write_vendor_entry(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=GeForce NOW\n"
            "Exec=/usr/bin/flatpak run com.nvidia.geforcenow\n"
            "Actions=NewWindow;\n"
            "[Desktop Action NewWindow]\n"
            "Name=New Window\n"
            "Exec=/usr/bin/flatpak run com.nvidia.geforcenow\n"
        )
        self.install()
        installed = self.target_file.read_text(encoding="utf-8")
        self.assertEqual(installed.count(f'Exec="{self.launcher}" --launch'), 1)
        self.assertIn("Exec=/usr/bin/flatpak run com.nvidia.geforcenow", installed)

    def test_removal_refuses_to_delete_an_unmanaged_desktop_entry(self):
        self.target_file.parent.mkdir(parents=True)
        self.target_file.write_text(
            "[Desktop Entry]\nName=User entry\nExec=/usr/bin/true\n",
            encoding="utf-8",
        )

        with self.assertRaisesRegex(RuntimeError, "not managed"):
            integration.remove_native_desktop_integration(home=self.home, environ=self.environ)

        self.assertTrue(self.target_file.exists())


if __name__ == "__main__":
    unittest.main()
