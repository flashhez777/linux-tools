#!/usr/bin/env python3
"""Regression tests for the FLASH Windows 10 icon and sound asset integration."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "flash-oled-dark-mode-kali.sh"
INSTALLER = ROOT / "install-flash-windows10-xfce.sh"


class Windows10AssetIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = PROFILE.read_text(encoding="utf-8")
        cls.installer = INSTALLER.read_text(encoding="utf-8")

    def test_icon_theme_uses_pinned_gpl_windows_ten_x_style_source(self):
        self.assertIn("yeyushengfan258/We10X-icon-theme", self.profile)
        self.assertRegex(
            self.profile,
            r'WINDOWS10_ICON_SOURCE_COMMIT="0f52ff2dce554146f8f76ab2c7a5968fd773400d"',
        )
        self.assertIn("codeload.github.com", self.profile)
        self.assertIn('grep -Fq "GNU GENERAL PUBLIC LICENSE"', self.profile)
        self.assertIn('grep -Fq "Version 3"', self.profile)
        self.assertIn("COPYING", self.profile)
        self.assertNotIn('bash "$source_root/install.sh"', self.profile)

    def test_full_icon_theme_is_copied_and_named_for_flash_windows10(self):
        for directory in (
            "actions", "animations", "apps", "categories", "devices",
            "emblems", "emotes", "mimes", "places", "preferences", "status",
        ):
            self.assertIn(f'"{directory}"', self.profile)
        self.assertIn("FLASH Windows 10 Light", self.profile)
        self.assertIn("Inherits=hicolor", self.profile)
        self.assertIn("gtk-update-icon-cache", self.profile)
        self.assertIn("apply_windows10_start_menu", self.profile)

    def test_icon_theme_is_selected_for_xfce_and_backup_restore_covers_it(self):
        self.assertIn('".local/share/icons/FLASH-Windows10-Light"', self.profile)
        self.assertIn('xsettings /Net/IconThemeName "$icon_theme"', self.profile)
        self.assertIn('xsettings|/Net/IconThemeName', self.profile)
        self.assertIn('gtk-update-icon-cache', self.profile)

    def test_sound_theme_imports_original_wav_files_only_from_local_windows_media(self):
        self.assertIn('FLASH_WINDOWS_MEDIA_DIR', self.profile)
        self.assertIn('/Windows/Media', self.profile)
        self.assertIn('Windows Logon.wav', self.profile)
        self.assertIn('Windows Navigation Start.wav', self.profile)
        self.assertIn("RIFF", self.profile)
        self.assertIn("WAVE", self.profile)
        self.assertIn('Inherits=freedesktop', self.profile)
        self.assertNotIn("Windows Navigation Start.wav", self.installer)

    def test_sound_events_cover_startup_navigation_and_common_windows_events(self):
        for event in (
            "desktop-login", "system-bootup", "system-ready",
            "desktop-logout", "system-shutdown", "button-pressed",
            "window-inactive-click", "dialog-error", "dialog-warning",
            "dialog-information", "message-new-email", "trash-empty",
            "device-added", "device-removed",
        ):
            self.assertIn(event, self.profile)

    def test_xfce_event_sounds_and_canberra_module_are_backed_up(self):
        for prop in (
            "xsettings|/Net/EnableEventSounds",
            "xsettings|/Net/EnableInputFeedbackSounds",
            "xsettings|/Net/SoundThemeName",
            "xsettings|/Gtk/Modules",
        ):
            self.assertIn(prop, self.profile)
        self.assertIn("canberra-gtk-module", self.profile)
        self.assertIn("restore_xfconf", self.profile)

    def test_startup_sound_autostart_is_reversible(self):
        target = '".config/autostart/flash-windows10-startup-sound.desktop"'
        self.assertIn(target, self.profile)
        self.assertIn("canberra-gtk-play -i desktop-login", self.profile)
        self.assertIn("remove_autostart", self.profile)
        self.assertIn("flash-windows10-startup-sound.desktop", self.profile)

    def test_thunar_sound_support_is_detected_without_forcing_a_system_upgrade(self):
        self.assertIn("thunar --version", self.profile)
        self.assertIn("4.21.6", self.profile)
        self.assertIn("libcanberra", self.profile)
        self.assertNotIn("apt-get upgrade", self.profile)
        self.assertNotIn("apt-get install -y thunar", self.installer)

    def test_installer_installs_libcanberra_event_sound_stack(self):
        for package in (
            "libcanberra0", "libcanberra-gtk-module",
            "libcanberra-gtk3-module", "libcanberra-pulse",
            "gnome-session-canberra", "sound-theme-freedesktop",
        ):
            self.assertIn(package, self.installer)

    def test_profile_applies_icons_and_sound_theme_in_the_normal_install_flow(self):
        self.assertIn("write_windows10_icon_theme", self.profile)
        self.assertIn("write_windows10_sound_theme", self.profile)
        self.assertIn("apply_windows10_sound_settings", self.profile)
        apply = self.profile[self.profile.index("apply_theme() {"):]
        apply = apply[:apply.index("\n}\n")]
        self.assertIn("write_windows10_icon_theme", apply)
        self.assertIn("write_windows10_sound_theme", apply)
        self.assertIn("apply_windows10_sound_settings", apply)


if __name__ == "__main__":
    unittest.main()
