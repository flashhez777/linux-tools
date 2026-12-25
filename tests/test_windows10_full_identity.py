#!/usr/bin/env python3
"""Regression tests for the FLASH Windows 10 icon and sound identity."""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "flash-windows10-light-oled-legacy.sh"
SOUND_GENERATOR = ROOT / "assets" / "generate_flash_windows10_sounds.py"
THUNAR_MODULE = ROOT / "assets" / "flash_thunar_sound.c"

REQUIRED_SOUND_EVENTS = {
    "desktop-login",
    "system-bootup",
    "system-ready",
    "desktop-logout",
    "system-shutdown",
    "button-pressed",
    "button-released",
    "window-inactive-click",
    "window-new",
    "window-close",
    "window-minimized",
    "window-unminimized",
    "window-maximized",
    "window-unmaximized",
    "dialog-error",
    "dialog-warning",
    "dialog-information",
    "dialog-question",
    "dialog-ok",
    "dialog-cancel",
    "menu-popup",
    "menu-popdown",
    "menu-click",
    "button-toggle-on",
    "button-toggle-off",
    "notebook-tab-changed",
    "device-added",
    "device-removed",
    "trash-empty",
    "file-trash",
    "complete-copy",
    "complete",
    "message-new-instant",
    "message-new-email",
    "bell-window-system",
}


def function_body(source: str, function_name: str, next_function: str) -> str:
    start = source.index(function_name)
    end = source.index(next_function, start)
    return source[start:end]


class Windows10SoundGeneratorTests(unittest.TestCase):
    def test_generator_exists_and_emits_full_stereo_pcm_event_set(self):
        self.assertTrue(
            SOUND_GENERATOR.is_file(),
            "FLASH must ship its own Windows 10-inspired sound generator",
        )
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "stereo"
            result = subprocess.run(
                [sys.executable, str(SOUND_GENERATOR), "--output-dir", str(output)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            for event in REQUIRED_SOUND_EVENTS:
                path = output / f"{event}.wav"
                self.assertTrue(path.is_file(), f"missing event sound: {event}")
                with wave.open(str(path), "rb") as audio:
                    self.assertEqual(audio.getnchannels(), 2, event)
                    self.assertEqual(audio.getsampwidth(), 2, event)
                    self.assertEqual(audio.getframerate(), 48000, event)
                    self.assertGreater(audio.getnframes(), 0, event)
                    duration = audio.getnframes() / audio.getframerate()
                    self.assertGreaterEqual(duration, 0.025, event)
                    self.assertLessEqual(duration, 3.0, event)
                    self.assertEqual(audio.getcomptype(), "NONE", event)

    def test_startup_and_navigation_sounds_are_audible_and_distinct(self):
        self.assertTrue(SOUND_GENERATOR.is_file())
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            result = subprocess.run(
                [sys.executable, str(SOUND_GENERATOR), "--output-dir", str(output)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            startup = (output / "desktop-login.wav").read_bytes()
            navigation = (output / "window-inactive-click.wav").read_bytes()
            self.assertNotEqual(startup, navigation)
            self.assertGreater(len(startup), len(navigation) * 5)

    def test_generator_is_deterministic(self):
        self.assertTrue(SOUND_GENERATOR.is_file())
        with tempfile.TemporaryDirectory() as temporary:
            first = Path(temporary) / "first"
            second = Path(temporary) / "second"
            for output in (first, second):
                result = subprocess.run(
                    [sys.executable, str(SOUND_GENERATOR), "--output-dir", str(output)],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            first_hashes = {
                path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                for path in first.glob("*.wav")
            }
            second_hashes = {
                path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                for path in second.glob("*.wav")
            }
            self.assertEqual(first_hashes, second_hashes)

    def test_generator_preserves_existing_imported_windows_wav_files(self):
        self.assertTrue(SOUND_GENERATOR.is_file())
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            command = [sys.executable, str(SOUND_GENERATOR), "--output-dir", str(output)]
            first = subprocess.run(command, text=True, capture_output=True, check=False)
            self.assertEqual(first.returncode, 0, first.stderr)
            target = output / "desktop-login.wav"
            original = target.read_bytes()
            target.write_bytes(b"locally imported Windows WAV")
            second = subprocess.run(command, text=True, capture_output=True, check=False)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(target.read_bytes(), b"locally imported Windows WAV")
            self.assertNotEqual(target.read_bytes(), original)


class Windows10SoundIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = PROFILE.read_text(encoding="utf-8")
        cls.thunar = THUNAR_MODULE.read_text(encoding="utf-8")

    def test_profile_installs_pinned_local_generator_without_network_on_each_login(self):
        for value in (
            "WINDOWS10_SOUND_GENERATOR_SOURCE_COMMIT",
            "WINDOWS10_SOUND_GENERATOR=",
            ".local/lib/flash-windows10/generate_flash_windows10_sounds.py",
            'download_flash_repo_file "assets/generate_flash_windows10_sounds.py"',
            "generate_flash_windows10_sounds.py",
            "py_compile",
        ):
            self.assertIn(value, self.profile)
        self.assertIn(
            ".local/lib/flash-windows10/generate_flash_windows10_sounds.py",
            function_body(self.profile, "target_files() {", "normalize_file_backup_manifest() {"),
        )

    def test_sound_theme_generates_fallbacks_before_optional_original_windows_import(self):
        body = function_body(
            self.profile,
            "write_windows10_sound_theme() {",
            "write_windows10_thunar_sound_module() {",
        )
        generate_at = body.find('python3 "$generator" --output-dir "$root/stereo"')
        import_at = body.find('if media="$(find_windows_media_dir 2>/dev/null)"')
        self.assertGreaterEqual(generate_at, 0, "missing default sound generation")
        self.assertGreater(import_at, generate_at, "local Windows WAVs must override fallbacks")
        self.assertIn("Inherits=freedesktop", body)
        self.assertIn("desktop-login.wav", body)

    def test_original_windows_media_import_remains_optional_and_overrides_fallbacks(self):
        body = function_body(
            self.profile,
            "write_windows10_sound_theme() {",
            "write_windows10_thunar_sound_module() {",
        )
        self.assertIn("find_windows_media_dir", body)
        self.assertIn("Windows Navigation Start.wav|window-inactive-click", body)
        self.assertIn("Windows Logon.wav|desktop-login", body)
        self.assertIn("IMPORTED-SOUNDS.txt", body)

    def test_startup_autostart_no_longer_requires_a_mounted_windows_partition(self):
        body = function_body(
            self.profile,
            "apply_windows10_sound_settings() {",
            "write_windows10_cursor_theme() {",
        )
        self.assertIn('"$WINDOWS10_SOUND_THEME_DIR/stereo/desktop-login.wav"', body)
        self.assertIn("canberra-gtk-play -i desktop-login", body)
        self.assertNotIn("Original Windows startup WAV", body)

    def test_thunar_uses_a_separate_navigation_event_to_prevent_double_click_audio(self):
        self.assertIn('"window-inactive-click"', self.thunar)
        self.assertNotIn('CA_PROP_EVENT_ID, "button-pressed"', self.thunar)
        for signal in ('"row-activated"', '"item-activated"', '"button-press-event"', '"activate"'):
            self.assertIn(signal, self.thunar)
        self.assertNotIn('g_signal_lookup ("clicked", GTK_TYPE_BUTTON)', self.thunar)
        self.assertNotIn('g_signal_lookup ("clicked", GTK_TYPE_TOOL_BUTTON)', self.thunar)
        self.assertIn("flash_is_thunar_process", self.thunar)
        self.assertIn("FLASH_WINDOWS10_NAV_SOUNDS", self.thunar)

    def test_xfce_sound_theme_event_module_and_startup_preferences_are_enabled(self):
        body = function_body(
            self.profile,
            "apply_windows10_sound_settings() {",
            "write_windows10_cursor_theme() {",
        )
        for value in (
            "/Net/EnableEventSounds",
            "/Net/EnableInputFeedbackSounds",
            "/Net/SoundThemeName",
            "/Gtk/Modules",
            "canberra-gtk-module",
            "flash-thunar-sound",
            "desktop-login",
        ):
            self.assertIn(value, body + self.profile)

    def test_sound_assets_and_gtk_session_module_are_backed_up_for_restore(self):
        body = function_body(self.profile, "target_files() {", "normalize_file_backup_manifest() {")
        for value in (
            ".local/share/sounds/FLASH-Windows10",
            ".local/lib/gtk-3.0/modules/libflash-thunar-sound.so",
            ".xsessionrc",
        ):
            self.assertIn(value, body)
        self.assertIn("WINDOWS10_STARTUP_SOUND_AUTOSTART", body)

    def test_status_reports_generated_sound_and_navigation_module(self):
        self.assertIn("Windows 10 sound events:", self.profile)
        self.assertIn("Windows 10 startup sound:", self.profile)
        self.assertIn("Thunar navigation sound module:", self.profile)


class Windows10SystemIconCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = PROFILE.read_text(encoding="utf-8")
        cls.readme = (ROOT / "docs" / "FLASH-WINDOWS10-LEGACY.md").read_text(encoding="utf-8")

    def test_icon_theme_has_no_kali_adwaita_or_numix_parent(self):
        body = function_body(
            self.profile,
            "write_windows10_icon_theme() {",
            "find_windows_media_dir() {",
        )
        self.assertIn("Inherits=hicolor", body)
        self.assertNotIn("Inherits=Adwaita", body)
        self.assertNotIn("Inherits=Numix", body)
        self.assertIn('choose_existing_icon_theme()', self.profile)
        self.assertIn('"FLASH-Windows10-Light"', self.profile)
        self.assertIn('/Net/IconThemeName "$icon_theme"', self.profile)

    def test_common_kali_xfce_and_security_app_ids_have_windows_style_aliases(self):
        body = function_body(
            self.profile,
            "write_windows10_icon_theme() {",
            "find_windows_media_dir() {",
        )
        for icon in (
            "kali-menu|security|apps",
            "kali-linux|security|apps",
            "xfce4-appfinder|settings|apps",
            "xfce4-power-manager|battery|apps",
            "org.xfce.xfce4-panel|settings|apps",
            "burpsuite|security|apps",
            "wireshark|network|apps",
            "metasploit-framework|security|apps",
            "nmap|network|apps",
            "aircrack-ng|network|apps",
            "ghidra|settings|apps",
            "com.visualstudio.code|document|apps",
            "com.discordapp.Discord|mail|apps",
            "com.valvesoftware.Steam|store|apps",
        ):
            self.assertIn(icon, body)

    def test_common_actions_mime_types_and_device_icons_have_windows_style_aliases(self):
        body = function_body(
            self.profile,
            "write_windows10_icon_theme() {",
            "find_windows_media_dir() {",
        )
        for icon in (
            "edit-select-all|document|actions",
            "system-lock-screen|security|actions",
            "media-playback-start|video|actions",
            "view-list-details|document|actions",
            "application-x-7z-compressed|package|mimetypes",
            "application-x-deb|package|mimetypes",
            "text-x-shellscript|terminal|mimetypes",
            "text-x-markdown|document|mimetypes",
            "image-webp|image|mimetypes",
            "video-x-matroska|video|mimetypes",
            "audio-flac|audio|mimetypes",
            "drive-removable-media-sd|usb|devices",
            "computer-laptop|computer|devices",
            "network-cellular-5g|wifi|status",
        ):
            self.assertIn(icon, body)

    def test_readme_documents_generated_sounds_and_local_original_windows_import(self):
        for value in (
            "original FLASH-generated",
            "Windows Navigation Start.wav",
            "Windows Logon.wav",
            "Thunar",
            "window-inactive-click",
            "freedesktop",
            "local Windows",
        ):
            self.assertIn(value.lower(), self.readme.lower())


if __name__ == "__main__":
    unittest.main()
