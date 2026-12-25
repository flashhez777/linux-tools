#!/usr/bin/env python3
"""Regression tests for the FLASH Windows 10 icon and sound asset integration."""
import re
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "flash-windows10-light-oled-legacy.sh"
INSTALLER = ROOT / "install-flash-windows10-xfce-legacy.sh"
THUNAR_MODULE = ROOT / "assets" / "flash_thunar_sound.c"


class Windows10AssetIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = PROFILE.read_text(encoding="utf-8")
        cls.installer = INSTALLER.read_text(encoding="utf-8")

    def test_icon_theme_is_flash_owned_and_avoids_kali_icon_theme_inheritance(self):
        self.assertIn("write_windows10_svg_icon() {", self.profile)
        self.assertIn("WINDOWS10ICONLIST", self.profile)
        self.assertIn("FLASH-authored Windows 10", self.profile)
        start = self.profile.index("write_windows10_icon_theme() {")
        end = self.profile.index("find_windows_media_dir() {", start)
        theme = self.profile[start:end]
        self.assertIn("Inherits=hicolor", theme)
        self.assertNotIn("Inherits=Adwaita", theme)
        self.assertNotIn("Inherits=Numix", theme)
        self.assertNotIn("We10X", self.profile)
        self.assertNotIn("codeload.github.com", theme)
        self.assertNotIn("WINDOWS10_ICON_SOURCE_COMMIT", self.profile)

    def test_full_icon_theme_overrides_all_standard_freedesktop_icon_contexts(self):
        start = self.profile.index("write_windows10_icon_theme() {")
        end = self.profile.index("find_windows_media_dir() {", start)
        theme = self.profile[start:end]
        groups = ("actions", "apps", "categories", "devices", "mimetypes", "places", "status")
        for group in groups:
            self.assertIn(f"[scalable/{group}]", theme)
            self.assertIn(f"scalable/{group}", theme)
        aliases = [
            line for line in theme.splitlines()
            if line.count("|") == 2 and line.rsplit("|", 1)[-1] in groups
        ]
        self.assertGreaterEqual(len(aliases), 150)
        for required_icon in (
            "start-here|start|apps",
            "system-file-manager|file-manager|apps",
            "xfce4-taskmanager|taskmgr|apps",
            "user-home|home|places",
            "drive-harddisk|drive|devices",
            "application-pdf|pdf|mimetypes",
            "network-wireless|wifi|status",
        ):
            self.assertIn(required_icon, theme)
        self.assertIn("gtk-update-icon-cache", theme)
        self.assertIn("apply_windows10_start_menu", self.profile)

    def test_icon_aliases_are_unique_and_every_artwork_kind_is_implemented(self):
        theme_start = self.profile.index("write_windows10_icon_theme() {")
        theme_end = self.profile.index("find_windows_media_dir() {", theme_start)
        theme = self.profile[theme_start:theme_end]
        match = re.search(
            r"<<'WINDOWS10ICONLIST'\n(.*?)\nWINDOWS10ICONLIST",
            theme,
            flags=re.DOTALL,
        )
        self.assertIsNotNone(match, "theme must define its complete icon alias table")
        aliases = [
            line.split("|")
            for line in match.group(1).splitlines()
            if line.count("|") == 2
        ]
        self.assertGreaterEqual(len(aliases), 175)
        self.assertTrue(all(len(item) == 3 for item in aliases))
        keys = [(name, group) for name, kind, group in aliases]
        self.assertEqual(len(keys), len(set(keys)), "icon alias names must be unique within each context")
        self.assertTrue(all(group in {
            "apps", "categories", "devices", "mimetypes",
            "places", "actions", "status",
        } for _, _, group in aliases))

        generator_start = self.profile.index("write_windows10_svg_icon() {")
        generator_end = self.profile.index("write_windows10_icon_theme() {", generator_start)
        generator = self.profile[generator_start:generator_end]
        artwork_kinds = set()
        for match in re.finditer(r"^\s{4}([a-z][a-z|-]*)\)$", generator, flags=re.MULTILINE):
            artwork_kinds.update(match.group(1).split("|"))
        requested_kinds = {kind for _, kind, _ in aliases}
        self.assertTrue(requested_kinds.issubset(artwork_kinds), (
            "missing SVG artwork cases for: " + ", ".join(sorted(requested_kinds - artwork_kinds))
        ))

    def test_every_valid_windows_media_wav_is_imported_even_without_a_standard_event_mapping(self):
        start = self.profile.index("write_windows10_sound_theme() {")
        end = self.profile.index("write_windows10_thunar_sound_module() {", start)
        sound_writer = self.profile[start:end]
        self.assertIn("find_windows_media_dir", sound_writer)
        self.assertIn("find \"$media\" -maxdepth 1 -type f -iname '*.wav' -print0", sound_writer)
        self.assertIn('windows_wave_is_valid "$all_wav"', sound_writer)
        self.assertIn("slug=", sound_writer)
        self.assertIn("tr '[:upper:]' '[:lower:]'", sound_writer)
        self.assertIn('install -m 0644 "$all_wav" "$root/stereo/$slug.wav"', sound_writer)
        self.assertIn("These original Microsoft WAV files are user-local copies", sound_writer)

    def test_profile_defines_each_shell_function_and_main_only_once(self):
        function_prefix = "([A-Za-z_][A-Za-z0-9_]*)"
        names = re.findall("^" + function_prefix + re.escape("() {"), self.profile, re.MULTILINE)
        self.assertEqual(len(names), len(set(names)), "profile contains duplicate function definitions")
        self.assertEqual(names.count("main"), 1)
        self.assertTrue(self.profile.endswith('main "$@"\n'))

    def test_icon_theme_is_selected_for_xfce_and_backup_restore_covers_it(self):
        self.assertIn('WINDOWS10_ICON_THEME="FLASH-Windows10-Light"', self.profile)
        self.assertIn('local root="$HOME/.local/share/icons/$WINDOWS10_ICON_THEME"', self.profile)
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
        self.assertIn('WINDOWS10_STARTUP_SOUND_AUTOSTART="$AUTOSTART_DIR/flash-windows10-startup-sound.desktop"', self.profile)
        self.assertIn('WINDOWS10_STARTUP_SOUND_AUTOSTART#"$HOME"/', self.profile)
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
            "libcanberra0", "libcanberra-gtk3-module",
            "libcanberra-pulse", "gnome-session-canberra",
            "sound-theme-freedesktop",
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
        xfce = self.profile[self.profile.index("apply_xfce_appearance() {"):]
        xfce = xfce[:xfce.index("\n}\n")]
        self.assertIn("write_windows10_thunar_sound_module", xfce)
        self.assertIn("apply_windows10_sound_settings", xfce)

    def test_generated_local_windows_wav_validation_checks_riff_and_wave_headers(self):
        match = re.search(
            r"^windows_wave_is_valid\(\) \{.*?^\}",
            self.profile,
            flags=re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(match, "profile must validate local Windows WAV files")

        with tempfile.TemporaryDirectory() as temporary:
            valid = Path(temporary) / "valid.wav"
            invalid = Path(temporary) / "not-a-wave.wav"
            with wave.open(str(valid), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b"\x00\x00" * 800)
            invalid.write_bytes(b"not a wave file")

            script = "set -Eeuo pipefail\n" + match.group(0) + '\nwindows_wave_is_valid "$1"'
            good = subprocess.run(
                ["bash", "-c", script, "wav-validation", str(valid)],
                text=True, capture_output=True, check=False,
            )
            bad = subprocess.run(
                ["bash", "-c", script, "wav-validation", str(invalid)],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertNotEqual(bad.returncode, 0)

    def test_thunar_gtk_module_only_hooks_file_manager_activation(self):
        source = THUNAR_MODULE.read_text(encoding="utf-8")
        self.assertIn("FLASH_THUNAR_EVENT_SOUND_MODULE_V2", source)
        self.assertIn("g_get_prgname", source)
        self.assertIn('"thunar"', source)
        self.assertIn('"row-activated"', source)
        self.assertIn('"item-activated"', source)
        self.assertIn('"button-press-event"', source)
        self.assertIn('"window-inactive-click"', source)
        self.assertIn('"FLASH-Windows10"', source)
        self.assertIn("GTK_TYPE_TREE_VIEW", source)
        self.assertIn("GTK_TYPE_ICON_VIEW", source)
        self.assertNotIn("GTK_TYPE_BUTTON", source)
        self.assertNotIn("GTK_TYPE_TOOL_BUTTON", source)

    def test_thunar_module_is_user_scoped_and_loaded_after_login(self):
        self.assertIn('THUNAR_SOUND_MODULE="$HOME/.local/lib/gtk-3.0/modules/libflash-thunar-sound.so"', self.profile)
        self.assertIn("FLASH_WINDOWS10_GTK_PATH", self.profile)
        self.assertIn("GTK_PATH=", self.profile)
        self.assertIn("flash-thunar-sound", self.profile)
        self.assertIn('THUNAR_SOUND_MODULE_SOURCE_COMMIT="ed22f92485ea55af08741a69ec7336c1b38a4572"', self.profile)
        self.assertIn('raw.githubusercontent.com/flashhez777/linux-tools/${THUNAR_SOUND_MODULE_SOURCE_COMMIT}/assets/flash_thunar_sound.c', self.profile)
        self.assertIn("'.local/lib/gtk-3.0/modules/libflash-thunar-sound.so'", self.profile)
        self.assertIn("'.xsessionrc'", self.profile)

    def test_thunar_upstream_sound_event_ids_are_mapped(self):
        for event in ("complete-copy", "trash-empty", "file-trash"):
            self.assertIn(event, self.profile)


if __name__ == "__main__":
    unittest.main()
