#!/usr/bin/env python3
"""Regression tests for the FLASH Kali Windows 10 Light OLED desktop."""
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-windows10-light-oled-legacy.sh"


class OledDarkModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_script_exposes_a_stable_installer_identity(self):
        self.assertIn("# FLASH_OLED_DARK_MODE_KALI_V1", self.source)

    def test_script_exists_and_parses(self):
        self.assertTrue(SCRIPT.is_file())
        result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_exposes_apply_restore_and_status(self):
        result = subprocess.run(["bash", str(SCRIPT), "help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for value in ("install", "apply", "status", "restore", "uninstall", "GTK 2", "GTK 3", "GTK 4"):
            self.assertIn(value, result.stdout)

    def test_contains_light_oled_styles_for_supported_gtk_versions(self):
        for value in ("#FFFFFF", "write_gtk2_theme", "write_gtk3_css", "write_gtk4_css",
                      "gtk-application-prefer-dark-theme 0", "ColorBackground"):
            self.assertIn(value, self.source)

    def test_only_targets_user_configuration_and_has_no_privileged_installer(self):
        for forbidden in ("/etc/gtk", "sudo apt", "apt-get install",
                          "systemctl enable", "chmod 777", "rm -rf /home"):
            self.assertNotIn(forbidden, self.source)
        self.assertIn("Run as your normal desktop user", self.source)
        self.assertIn("No sudo", self.source)

    def test_animation_profiles_support_full_balanced_and_reduced_motion(self):
        for value in (
            'MOTION_PROFILE="${FLASH_MOTION:-full}"',
            'set_motion_profile',
            '--motion full|balanced|reduced',
            'GTK_ANIMATIONS=1',
            'CSS_TRANSITION_DURATION=220ms',
            '@keyframes flash-windows10-spin',
            'animation-name: flash-windows10-spin',
            'transition-property: background-color, border-color, color',
            'transition-duration: ${CSS_TRANSITION_DURATION}',
            '/Gtk/EnableAnimations',
            '/Gtk/CursorBlink',
            'apply_motion_profile',
            'restore_gsettings_key',
        ):
            self.assertIn(value, self.source)
        self.assertNotIn('transition-property: none', self.source)
        self.assertNotIn('animation-name: none', self.source)

    def test_generated_windows10_gtk_metatheme_is_complete_and_selectable(self):
        self.assertIn('candidates=("FLASH-Windows10-Light-OLED"', self.source)
        self.assertIn("write_windows10_xfce_gtk_theme() {", self.source)
        for value in (
            "gtk-3.0/gtk.css",
            "gtk-4.0/gtk.css",
            "FLASH_WINDOWS10_LIGHT_OLED_GTK3_BEGIN",
            "FLASH_WINDOWS10_LIGHT_OLED_GTK4_BEGIN",
            "Type=X-GNOME-Metatheme",
            "Name=FLASH Windows 10 Light OLED",
        ):
            self.assertIn(value, self.source)
        self.assertIn('gsettings_set_if_available org.cinnamon.theme name "\'FLASH-Windows10-Light-OLED\'"', self.source)
        self.assertNotIn('gsettings_set_if_available org.cinnamon.desktop.interface gtk-theme "\'FLASH-Windows10-Light-OLED\'"', self.source)

    def test_autostart_preserves_the_selected_motion_profile(self):
        self.assertIn('FLASH_MOTION="$MOTION_PROFILE"', self.source)
        self.assertIn('--motion "\\$FLASH_MOTION"', self.source)
        self.assertIn('if [[ "\\$FLASH_MOTION" == "reduced" ]]', self.source)

    def test_mousepad_light_oled_scheme_is_installed_and_selected(self):
        for value in ("write_mousepad_colorscheme", "flash-windows10-light-oled",
                      "gtksourceview-3.0/styles", "gtksourceview-4/styles",
                      "gtksourceview-5/styles", "org.xfce.mousepad.preferences.view",
                      "show-line-numbers", "highlight-current-line"):
            self.assertIn(value, self.source)

    def test_installer_creates_user_desktop_autostart(self):
        for value in ("install_autostart", "AUTOSTART_FILE", "AUTOSTART_WRAPPER",
                      "FLASH_OLED_AUTOSTART", "remove_autostart"):
            self.assertIn(value, self.source)

    def test_windows10_light_oled_desktop_appearance_is_linux_native(self):
        for value in ("#FFFFFF", ".xfce4-panel.background", ".tasklist button",
                      "xfconf-query", "/Gtk/FontName", "/Gtk/MonospaceFontName",
                      "FLASH Windows 10 Light OLED — Cinnamon desktop shell",
                      "navigation-sidebar row:selected", "popup-menu",
                      "suggested-action"):
            self.assertIn(value, self.source)
        self.assertNotIn("PowerShell", self.source)
        self.assertNotIn(".ps1", self.source)

    def test_windows10_light_oled_profile_includes_wallpaper_palette_and_desktop_backends(self):
        for value in ("WALLPAPER_FILE=", "create_windows10_light_oled_wallpaper",
                      "apply_xfce_wallpaper", "apply_gsettings_appearance",
                      "xfce4-desktop", "/last-image", "picture-uri-dark",
                      "#FFFFFF", "#CDE8FF", "#FFFFFF"):
            self.assertIn(value, self.source)

    def test_windows10_light_oled_tokens_are_square_and_use_classic_blue(self):
        for value in (
            'WINDOWS10_RELEASE="22H2"',
            '#FFFFFF',
            '#F6F6F6',
            '#EEEEEE',
            '#1F1F1F',
            '#0078D7',
            '#CDE8FF',
            '#1F1F1F',
            'prefer-light',
            'gtk-application-prefer-dark-theme 0',
            'background-color: #0078D7;',
            'color: #FFFFFF;',
            'border-radius: 0;',
            'Segoe UI',
            'write_windows10_light_oled_kde_colorscheme',
            'create_windows10_light_oled_wallpaper',
        ):
            self.assertIn(value, self.source)

    def test_windows10_light_oled_shell_and_explorer_overhaul_is_native(self):
        for value in (
            "WINDOWS10_RELEASE=\"22H2\"",
            "FLASH Windows 10 Light OLED",
            "write_windows10_light_oled_shell",
            "FLASH_WINDOWS10_LIGHT_OLED_GTK3_BEGIN",
            "FLASH_WINDOWS10_LIGHT_OLED_GTK4_BEGIN",
            "#FFFFFF",
            "#0078D7",
            "ThunarWindow",
            "NautilusWindow",
            "DolphinView",
            "DWM-equivalent",
            "Explorer-equivalent",
            "/general/use_compositing",
            "/general/show_frame_shadow",
            "apply_thunar_explorer_preferences",
        ):
            self.assertIn(value, self.source)

    def test_windows10_light_oled_file_manager_preferences_are_reversible(self):
        for value in (
            "thunar|/last-view",
            "thunar|/last-location-bar",
            "thunar|/last-side-pane",
            "apply_thunar_explorer_preferences",
            "restore_xfconf",
            ".config/dolphinrc",
            "FLASH_WINDOWS10_LIGHT_OLED",
        ):
            self.assertIn(value, self.source)

    def test_backup_manifest_extension_writes_real_newline_delimiters(self):
        self.assertIn(r"printf 'PRESENT|%s\n'", self.source)
        self.assertIn(r"printf 'ABSENT|%s\n'", self.source)

    def test_windows10_light_oled_wallpaper_is_a_reversible_user_file(self):
        self.assertIn(".local/share/backgrounds/flash-windows10-light-oled-wallpaper.svg", self.source)
        self.assertIn("WALLPAPER_FILE", self.source)
        self.assertIn("data-flash-windows10-light-oled-release", self.source)
        self.assertIn("restore_xfconf", self.source)

    def test_xfconf_array_restore_uses_supported_force_array_option(self):
        start = self.source.index("restore_xfconf_arrays() {")
        end = self.source.index("\n}\n", start)
        restore_function = self.source[start:end]
        self.assertIn("--create --force-array", restore_function)
        self.assertNotIn("--array", restore_function)

    def test_tint2_taskbar_replaces_visible_panel_and_keeps_xfce_config_rollback_safe(self):
        start = self.source.index("apply_xfce_windows10_taskbar() {")
        end = self.source.index("\n}\n", start)
        panel_function = self.source[start:end]
        self.assertIn("write_windows10_tint2_taskbar", panel_function)
        for forbidden in (
            "xfconf_set xfce4-panel",
            "xfconf_array_set",
            "plugin-ids",
            "xfce4-panel --add",
        ):
            self.assertNotIn(forbidden, panel_function)
        tint2_start = self.source.index("write_windows10_tint2_taskbar() {")
        tint2_end = self.source.index("\n}\n", tint2_start)
        tint2_function = self.source[tint2_start:tint2_end]
        for value in (
            "panel_items = LTSC",
            "panel_position = bottom center horizontal",
            "panel_size = 100% 40",
            "Exec=flash-start-menu",
        ):
            self.assertIn(value, tint2_function)

        wrapper_start = self.source.index("cat > \"$wrapper_tmp\" <<'FLASH_TASKBAR_WRAPPER'")
        wrapper_end = self.source.index("\nFLASH_TASKBAR_WRAPPER", wrapper_start)
        wrapper_source = self.source[wrapper_start:wrapper_end]
        for value in (
            "nohup tint2 -c \"$config\"",
            "valid_owned_pid",
            "xfce4-panel --quit",
            "kill -USR1",
        ):
            self.assertIn(value, wrapper_source)
        self.assertIn("stop_windows10_tint2_taskbar", self.source)
        for value in ("save_xfconf_array_backup", "restore_xfconf_arrays",
                      "xfce4-panel|/panels", "xfce4-panel|/panels/panel-1/plugin-ids",
                      "xfce_panel_ids", "/panels/panel-%s/%s"):
            self.assertIn(value, self.source)
        self.assertIn("XDG_SESSION_DESKTOP", self.source)
        self.assertIn("pgrep -x xfdesktop", self.source)
        self.assertIn('info "Existing first-run backup preserved; installation will not restore or reset user settings."', self.source)

    def test_windows10_desktop_entries_provide_explorer_task_manager_and_shortcut(self):
        for value in (
            "apply_xfce_windows10_taskbar",
            "Name=File Explorer", "Name=Task Manager",
            "flash-task-manager",
            "flash-windows10-media-player.desktop",
            "flash-windows10-photo-viewer.desktop",
            "commands/custom/<Primary><Shift>Escape",
            "flash-windows10-file-manager.desktop",
            "flash-windows10-task-manager.desktop",
            "Icon=system-file-manager", "Icon=utilities-system-monitor",
        ):
            self.assertIn(value, self.source)

    @unittest.skipIf(os.geteuid() == 0, "Installer intentionally refuses to run as root")
    def test_restore_repairs_escaped_manifest_and_skips_missing_or_stale_backups(self):
        with tempfile.TemporaryDirectory(prefix="flash-oled-restore-manifest-") as temp:
            home = Path(temp) / "home"
            xdg_state = Path(temp) / "state"
            state_dir = xdg_state / "flash-oled-dark-mode"
            profile = home / ".config/powershell/Microsoft.PowerShell_profile.ps1"
            active_css = home / ".config/gtk-3.0/gtk.css"
            wallpaper = home / ".local/share/backgrounds/flash-windows10-light-oled-wallpaper.svg"
            profile.parent.mkdir(parents=True)
            active_css.parent.mkdir(parents=True)
            wallpaper.parent.mkdir(parents=True)
            state_dir.mkdir(parents=True)

            profile.write_text("# preserve this existing PowerShell profile\n", encoding="utf-8")
            active_css.write_text("/* keep active CSS until its backup is recovered */\n", encoding="utf-8")
            wallpaper.write_text("<svg>FLASH wallpaper</svg>\n", encoding="utf-8")
            manifest = state_dir / "manifest"
            # Simulate the legacy/corrupt form: records separated by literal
            # backslash-n text instead of real newline characters.
            manifest.write_text(
                "PRESENT|.config/powershell/Microsoft.PowerShell_profile.ps1\\n"
                "PRESENT|.config/gtk-3.0/gtk.css\\n"
                "ABSENT|.local/share/backgrounds/flash-windows10-light-oled-wallpaper.svg\\n",
                encoding="utf-8",
            )

            env = os.environ.copy()
            env.update({
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(home / ".config"),
                "XDG_STATE_HOME": str(xdg_state),
            })
            first = subprocess.run(
                ["bash", str(SCRIPT), "restore"],
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            self.assertIn("Repaired legacy escaped-newline delimiters", first.stderr)
            self.assertIn("Ignoring stale legacy manifest entry", first.stderr)
            self.assertIn("Original backup is missing for managed file", first.stderr)
            self.assertEqual(profile.read_text(encoding="utf-8"), "# preserve this existing PowerShell profile\n")
            self.assertEqual(active_css.read_text(encoding="utf-8"), "/* keep active CSS until its backup is recovered */\n")
            self.assertFalse(wallpaper.exists())
            self.assertTrue(state_dir.is_dir())
            self.assertEqual(len(manifest.read_text(encoding="utf-8").splitlines()), 3)

            # A later retry can complete once the missing original snapshot is recovered.
            gtk_backup = state_dir / "original/.config/gtk-3.0/gtk.css"
            gtk_backup.parent.mkdir(parents=True)
            gtk_backup.write_text("/* original GTK CSS */\n", encoding="utf-8")
            second = subprocess.run(
                ["bash", str(SCRIPT), "restore"],
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertEqual(active_css.read_text(encoding="utf-8"), "/* original GTK CSS */\n")
            self.assertEqual(profile.read_text(encoding="utf-8"), "# preserve this existing PowerShell profile\n")
            self.assertFalse(state_dir.exists())

    @unittest.skipIf(os.geteuid() == 0, "Installer intentionally refuses to run as root")
    def test_install_preserves_and_restore_recovers_original_user_files(self):
        with tempfile.TemporaryDirectory(prefix="flash-oled-test-") as temp:
            home = Path(temp) / "home"
            state = Path(temp) / "state"
            (home / ".config/gtk-3.0").mkdir(parents=True)
            (home / ".config/xfce4/terminal").mkdir(parents=True)
            original_css = "/* user's original GTK CSS */\n"
            original_settings = "[Settings]\ngtk-font-name=Sans 10\ncustom-setting=keep-me\n"
            original_terminal = "[Configuration]\nMiscAlwaysShowTabs=TRUE\n"
            (home / ".config/gtk-3.0/gtk.css").write_text(original_css, encoding="utf-8")
            (home / ".config/gtk-3.0/settings.ini").write_text(original_settings, encoding="utf-8")
            (home / ".config/xfce4/terminal/terminalrc").write_text(original_terminal, encoding="utf-8")
            powershell_dir = home / ".config/powershell"
            powershell_dir.mkdir(parents=True)
            original_ps_profile = "# original PowerShell profile\n"
            ps_profile = powershell_dir / "Microsoft.PowerShell_profile.ps1"
            ps_profile.write_text(original_ps_profile, encoding="utf-8")
            fake_bin = Path(temp) / "bin"
            fake_bin.mkdir()
            fake_pwsh = fake_bin / "pwsh"
            fake_pwsh.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_pwsh.chmod(0o755)
            fake_xfconf = fake_bin / "xfconf-query"
            fake_xfconf.write_text("""#!/usr/bin/env python3
import os
import sys
from pathlib import Path

args = sys.argv[1:]
def option(*names, default=None):
    for name in names:
        if name in args:
            i = args.index(name)
            if i + 1 < len(args):
                return args[i + 1]
    return default

channel = option("-c", "--channel")
prop = option("-p", "--property")
store = Path(os.environ["HOME"]) / "xfconf-state"
entries = {}
if store.exists():
    for line in store.read_text(encoding="utf-8").splitlines():
        bits = line.split("|", 3)
        if len(bits) == 4:
            entries[(bits[0], bits[1])] = (bits[2], bits[3])

key = (channel, prop)
if "-l" in args or "--list" in args:
    for (entry_channel, entry_prop) in sorted(entries):
        if entry_channel == channel:
            print(entry_prop)
elif "--reset" in args or "-r" in args:
    entries.pop(key, None)
elif "--force-array" in args or "-a" in args:
    if key not in entries and "--create" not in args and "-n" not in args:
        sys.exit(1)
    values = []
    for index, token in enumerate(args[:-1]):
        if token in ("--set", "-s"):
            values.append(args[index + 1])
    kind = option("--type", "-t", default="string")
    entries[key] = ("array:" + kind, "\\x1f".join(values))
elif "--set" in args or "-s" in args:
    value = option("--set", "-s")
    if key not in entries and "--create" not in args and "-n" not in args:
        sys.exit(1)
    kind = option("--type", "-t", default=entries.get(key, ("string", ""))[0])
    entries[key] = (kind, value)
else:
    if key not in entries:
        sys.exit(1)
    kind, value = entries[key]
    if kind.startswith("array:"):
        values = value.split("\\x1f") if value else []
        print("Value is an array with %d items:" % len(values))
        for index, item in enumerate(values):
            print("  %d = %s" % (index, item))
    else:
        print(value)

if "--reset" in args or "-r" in args or "--set" in args or "-s" in args or "--force-array" in args or "-a" in args:
    store.write_text("".join(
        f"{c}|{p}|{kind}|{value}\\n"
        for (c, p), (kind, value) in sorted(entries.items())
    ), encoding="utf-8")
""", encoding="utf-8")
            fake_xfconf.chmod(0o755)
            fake_panel = fake_bin / "xfce4-panel"
            fake_panel.write_text("""#!/usr/bin/env python3
import os
import sys
from pathlib import Path
log = Path(os.environ["HOME"]) / "panel-actions.log"
with log.open("a", encoding="utf-8") as handle:
    handle.write(" ".join(sys.argv[1:]) + "\n")
""", encoding="utf-8")
            fake_panel.chmod(0o755)
            fake_xdg_dir = fake_bin / "xdg-user-dir"
            fake_xdg_dir.write_text("#!/bin/sh\nprintf '%s/Desktop\\n' \"$HOME\"\n", encoding="utf-8")
            fake_xdg_dir.chmod(0o755)
            for executable in ("thunar", "xfce4-taskmanager", "xfce4-terminal",
                               "xfce4-appfinder", "xfce4-popup-whiskermenu", "exo-open",
                               "wmctrl", "pkill"):
                fake = fake_bin / executable
                fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                fake.chmod(0o755)
            fake_tint2 = fake_bin / "tint2"
            fake_tint2.write_text(
                "#!/usr/bin/env python3\n"
                "import signal, time\n"
                "signal.signal(signal.SIGUSR1, lambda *_: None)\n"
                "while True: time.sleep(1)\n",
                encoding="utf-8",
            )
            fake_tint2.chmod(0o755)
            fake_curl = fake_bin / "curl"
            fake_curl.write_text("""#!/usr/bin/env python3
import sys
from pathlib import Path
args = sys.argv[1:]
if "-o" not in args:
    sys.exit(2)
output_index = args.index("-o")
target = Path(args[output_index + 1])
url = args[output_index - 1]
markers = {
    "flash_explorer.py": "FLASH_WINDOWS10_EXPLORER_V1",
    "flash_task_manager.py": "FLASH_WINDOWS10_TASK_MANAGER_V1",
    "flash_winver.py": "FLASH_WINDOWS10_WINVER_V1",
    "flash_dwm.py": "FLASH_WINDOWS10_DWM_CONTROL_V1",
    "flash_media_player.py": "FLASH_WINDOWS10_MEDIA_PLAYER_V1",
    "flash_photo_viewer.py": "FLASH_WINDOWS10_PHOTO_VIEWER_V1",
    "flash_windows10_settings.py": "FLASH_WINDOWS10_SETTINGS_CENTER_V1",
    "flash_windows10_run.py": "FLASH_WINDOWS10_RUN_DIALOG_V1",
    "flash_windows10_snipping_tool.py": "FLASH_WINDOWS10_SNIPPING_TOOL_V1",
    "flash_windows10_shortcuts.py": "FLASH_WINDOWS10_SHORTCUT_MANAGER_V1",
    "flash_windows10_task_view.py": "FLASH_WINDOWS10_TASK_VIEW_V1",
    "flash_windows10_start.py": "FLASH_WINDOWS10_START_MENU_V1",
}
filename = url.split("?", 1)[0].rsplit("/", 1)[-1]
if filename in markers:
    target.write_text(
        "#!/usr/bin/env python3\\n# " + markers[filename] + "\\nprint('FLASH test stub')\\n",
        encoding="utf-8",
    )
else:
    target.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3840 2160" data-flash-windows10-version="1" data-flash-windows10-light-oled-release="22H2"><title>FLASH Windows 10 Light OLED</title></svg>',
        encoding="utf-8",
    )
""", encoding="utf-8")
            fake_curl.chmod(0o755)
            fake_gsettings = fake_bin / "gsettings"
            fake_gsettings.write_text("""#!/usr/bin/env python3
import os
import sys
from pathlib import Path

args = sys.argv[1:]
store = Path(os.environ["HOME"]) / "gsettings-set.log"
schemas = {
    "org.gnome.desktop.interface": ["color-scheme", "enable-animations", "gtk-theme", "icon-theme", "cursor-theme", "font-name", "monospace-font-name"],
    "org.gnome.desktop.background": ["picture-uri", "picture-uri-dark", "picture-options", "primary-color", "secondary-color", "color-shading-type"],
    "org.mate.interface": ["gtk-enable-animations", "gtk-theme", "icon-theme", "cursor-theme", "font-name", "monospace-font-name"],
    "org.mate.background": ["picture-filename", "picture-options", "primary-color", "secondary-color", "color-shading-type"],
    "org.xfce.mousepad.preferences.view": [
        "color-scheme", "show-line-numbers", "highlight-current-line"
    ],
}
def initial(schema, key):
    if schema == "org.xfce.mousepad.preferences.view":
        if key == "color-scheme":
            return "'classic'"
        return "false"
    if key == "color-scheme":
        return "'prefer-light'"
    return "true"

if args[0] == "list-schemas":
    print("\\n".join(schemas))
elif args[0] == "list-keys":
    print("\\n".join(schemas.get(args[1], [])))
elif args[0] == "get":
    print(initial(args[1], args[2]))
elif args[0] == "set":
    with store.open("a", encoding="utf-8") as handle:
        handle.write(args[1] + "\\t" + args[2] + "\\t" + args[3] + "\\n")
else:
    sys.exit(2)
""", encoding="utf-8")
            fake_gsettings.chmod(0o755)
            xfconf_store = home / "xfconf-state"
            xfconf_store.write_text(
                "xfce4-desktop|/backdrop/screen0/monitor0/workspace0/last-image|string|/home/original-wallpaper.svg\n"
                "xfce4-desktop|/backdrop/screen0/monitor0/workspace0/image-style|int|4\n"
                "xfce4-panel|/panels|array:int|0\n"
                "xfce4-panel|/panels/panel-1/plugin-ids|array:int|10\x1f11\n"
                "xfce4-panel|/panels/panel-1/position|string|p=6;x=0;y=0\n"
                "xfce4-panel|/panels/panel-1/length|int|82\n"
                "xfce4-panel|/panels/panel-1/size|int|30\n"
                "xfce4-panel|/panels/panel-1/autohide-behavior|int|1\n"
                "xfce4-panel|/panels/panel-2/plugin-ids|array:int|12\n"
                "xfce4-panel|/panels/panel-2/autohide-behavior|int|1\n"
                "xfce4-panel|/plugins/plugin-12|string|clock\n"
                "xfce4-panel|/plugins/plugin-10|string|whiskermenu\n"
                "xfce4-panel|/plugins/plugin-10/button-icon|string|xfce4-whiskermenu\n"
                "xfce4-panel|/plugins/plugin-10/button-title|string|Applications\n"
                "xfce4-panel|/plugins/plugin-10/show-button-icon|bool|true\n"
                "xfce4-panel|/plugins/plugin-10/show-button-title|bool|true\n"
                "xfce4-panel|/plugins/plugin-11|string|applicationsmenu\n"
                "xfce4-panel|/plugins/plugin-11/button-icon|string|xfce4-panel-menu\n"
                "xfce4-panel|/plugins/plugin-11/button-title|string|Applications\n"
                "xfce4-panel|/plugins/plugin-11/show-button-title|bool|true\n"
                "xfce4-panel|/plugins/plugin-11/show-menu-icons|bool|true\n"
                "xfce4-panel|/plugins/plugin-11/show-tooltips|bool|false\n"
                "xfce4-panel|/plugins/plugin-2/items|array:string|/usr/share/applications/old-launcher.desktop\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            runtime_dir = home / ".runtime"
            runtime_dir.mkdir()
            env.update({"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"),
                        "XDG_STATE_HOME": str(state), "XDG_RUNTIME_DIR": str(runtime_dir),
                        "XDG_CURRENT_DESKTOP": "XFCE",
                        "GH_TOKEN": "test-token-with-contents-read",
                        "PATH": str(fake_bin) + os.pathsep + os.environ.get("PATH", "")})

            taskbar_pid_file = runtime_dir / "flash-windows10-tint2.pid"
            def cleanup_live_taskbar():
                if taskbar_pid_file.is_file():
                    try:
                        os.kill(int(taskbar_pid_file.read_text(encoding="utf-8").strip()), 15)
                    except (OSError, ValueError):
                        pass
            self.addCleanup(cleanup_live_taskbar)

            installed = subprocess.run([ "bash", str(SCRIPT), "install", "--motion", "full"], env=env,
                                       capture_output=True, text=True)
            self.assertEqual(installed.returncode, 0, installed.stdout + installed.stderr)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not taskbar_pid_file.is_file():
                time.sleep(0.05)
            self.assertTrue(taskbar_pid_file.is_file(), installed.stdout + installed.stderr)
            taskbar_pid = int(taskbar_pid_file.read_text(encoding="utf-8").strip())
            os.kill(taskbar_pid, 0)
            taskbar_cmdline = Path(f"/proc/{taskbar_pid}/cmdline").read_bytes().replace(b"\\0", b" ").decode(errors="replace")
            self.assertIn("flash-windows10.tint2rc", taskbar_cmdline)
            installed_apps = home / ".local/lib/flash-windows10/apps"
            installed_launchers = home / ".local/bin"
            for filename, marker, launcher in (
                ("flash_photo_viewer.py", "FLASH_WINDOWS10_PHOTO_VIEWER_V1", "flash-photo-viewer"),
                ("flash_windows10_settings.py", "FLASH_WINDOWS10_SETTINGS_CENTER_V1", "flash-settings"),
                ("flash_windows10_run.py", "FLASH_WINDOWS10_RUN_DIALOG_V1", "flash-run"),
                ("flash_windows10_snipping_tool.py", "FLASH_WINDOWS10_SNIPPING_TOOL_V1", "flash-snipping-tool"),
                ("flash_windows10_shortcuts.py", "FLASH_WINDOWS10_SHORTCUT_MANAGER_V1", "flash-windows10-experience"),
            ):
                source_file = installed_apps / filename
                self.assertTrue(source_file.is_file(), f"missing installed app source: {filename}")
                self.assertIn(marker, source_file.read_text(encoding="utf-8"))
                self.assertTrue((installed_launchers / launcher).is_file(), f"missing launcher: {launcher}")
            self.assertIn("#FFFFFF", (home / ".config/gtk-3.0/gtk.css").read_text(encoding="utf-8"))
            self.assertFalse((home / ".themes/FLASH-Windows10-Light-OLED/cinnamon/cinnamon.css").exists())
            gtk3_theme_css = home / ".themes/FLASH-Windows10-Light-OLED/gtk-3.0/gtk.css"
            gtk4_theme_css = home / ".themes/FLASH-Windows10-Light-OLED/gtk-4.0/gtk.css"
            gtk_theme_index = home / ".themes/FLASH-Windows10-Light-OLED/index.theme"
            self.assertTrue(gtk3_theme_css.is_file())
            self.assertTrue(gtk4_theme_css.is_file())
            self.assertIn("FLASH_WINDOWS10_LIGHT_OLED_GTK3_BEGIN", gtk3_theme_css.read_text(encoding="utf-8"))
            self.assertIn("FLASH_WINDOWS10_LIGHT_OLED_GTK4_BEGIN", gtk4_theme_css.read_text(encoding="utf-8"))
            self.assertIn("Name=FLASH Windows 10 Light OLED", gtk_theme_index.read_text(encoding="utf-8"))
            gtk_settings = (home / ".config/gtk-3.0/settings.ini").read_text(encoding="utf-8")
            self.assertIn("gtk-enable-animations=1", gtk_settings)
            self.assertIn("gtk-application-prefer-dark-theme=0", gtk_settings)
            self.assertNotIn("gtk-theme-name=FLASH-Windows10-Light-OLED", gtk_settings)
            self.assertIn("gtk-cursor-blink=1", gtk_settings)
            gtk4_settings = (home / ".config/gtk-4.0/settings.ini").read_text(encoding="utf-8")
            self.assertIn("gtk-enable-animations=1", gtk4_settings)
            self.assertNotIn("gtk-theme-name=FLASH-Windows10-Light-OLED", gtk4_settings)
            self.assertIn("gtk-cursor-blink=1", gtk4_settings)
            font_setting = next((line for line in gtk_settings.splitlines()
                                 if line.startswith("gtk-font-name=")), "")
            self.assertTrue(font_setting.endswith(" 10"), font_setting)
            self.assertIn("custom-setting=keep-me", gtk_settings)
            terminal_config = (home / ".config/xfce4/terminal/terminalrc").read_text(encoding="utf-8")
            self.assertIn("ColorBackground=#FFFFFF", terminal_config)
            self.assertIn("ColorCursor=#0078D7", terminal_config)
            self.assertIn("ColorSelection=#CDE8FF", terminal_config)
            self.assertIn("FontName=", terminal_config)
            wallpaper = home / ".local/share/backgrounds/flash-windows10-light-oled-wallpaper.svg"
            self.assertTrue(wallpaper.is_file(), installed.stdout + installed.stderr)
            self.assertIn('data-flash-windows10-light-oled-release="22H2"', wallpaper.read_text(encoding="utf-8"))
            xfconf_entries = xfconf_store.read_text(encoding="utf-8").splitlines()
            self.assertTrue(any(line.startswith("xfce4-terminal") and "/color-background" in line for line in xfconf_entries))
            self.assertTrue(any(line.startswith("xfce4-terminal") and "/font-name" in line for line in xfconf_entries))
            self.assertTrue(any(line.startswith("xsettings") and "/Gtk/FontName" in line for line in xfconf_entries))
            xfconf_rows = [line.split("|") for line in xfconf_entries]
            self.assertIn(["xsettings", "/Gtk/EnableAnimations", "bool", "true"], xfconf_rows)
            self.assertIn(["xsettings", "/Gtk/CursorBlink", "bool", "true"], xfconf_rows)
            self.assertTrue(
                any(row[0] == "xfce4-desktop" and row[1].endswith("/last-image") and wallpaper.as_posix() in row[3] for row in xfconf_rows),
                "Xfce wallpaper was not applied. Installer output:\\n" + installed.stdout + installed.stderr + "\\nXfconf rows: " + repr(xfconf_rows),
            )
            self.assertTrue(any(row[0] == "xfce4-desktop" and row[1].endswith("/image-style") and row[3] == "5" for row in xfconf_rows))
            gtk_css = (home / ".config/gtk-3.0/gtk.css").read_text(encoding="utf-8")
            self.assertIn("transition-property: background-color, border-color, color", gtk_css)
            self.assertIn("@keyframes flash-windows10-spin", gtk_css)
            gsettings_log = (home / "gsettings-set.log").read_text(encoding="utf-8")
            gsettings_rows = [line.split("\t") for line in gsettings_log.splitlines()]
            self.assertIn(["org.gnome.desktop.interface", "color-scheme", "prefer-light"], gsettings_rows)
            self.assertTrue(any(row[0] == "org.gnome.desktop.background" and row[1] == "picture-uri-dark" for row in gsettings_rows))
            self.assertTrue(any(row[0] == "org.mate.background" and row[1] == "picture-filename" for row in gsettings_rows))
            self.assertIn(["org.gnome.desktop.interface", "enable-animations", "true"], gsettings_rows)
            self.assertIn(["org.mate.interface", "gtk-enable-animations", "true"], gsettings_rows)
            self.assertIn(["org.xfce.mousepad.preferences.view", "color-scheme", "flash-windows10-light-oled"], gsettings_rows)
            self.assertIn(["org.xfce.mousepad.preferences.view", "show-line-numbers", "true"], gsettings_rows)
            self.assertIn(["org.xfce.mousepad.preferences.view", "highlight-current-line", "true"], gsettings_rows)
            mousepad_scheme = home / ".local/share/gtksourceview-4/styles/flash-windows10-light-oled.xml"
            self.assertTrue(mousepad_scheme.is_file())
            mousepad_xml = mousepad_scheme.read_text(encoding="utf-8")
            self.assertIn('id="flash-windows10-light-oled"', mousepad_xml)
            self.assertIn('<color name="paper" value="#FFFFFF"/>', mousepad_xml)
            self.assertIn('<color name="ink" value="#1F1F1F"/>', mousepad_xml)
            self.assertIn('<color name="blue" value="#0078D7"/>', mousepad_xml)
            self.assertIn('<style name="text" foreground="ink" background="paper"/>', mousepad_xml)
            parsed_scheme = ET.fromstring(mousepad_xml)
            self.assertEqual(parsed_scheme.attrib.get("id"), "flash-windows10-light-oled")
            self.assertTrue((home / ".local/share/gtksourceview-3.0/styles/flash-windows10-light-oled.xml").is_file())
            self.assertTrue((home / ".local/share/gtksourceview-5/styles/flash-windows10-light-oled.xml").is_file())
            self.assertIn("#0078D7", gtk_css)
            self.assertIn("#CDE8FF", gtk_css)
            self.assertIn("FLASH_WINDOWS10_LIGHT_OLED_GTK3_BEGIN", gtk_css)
            self.assertNotIn("#60A5FA", gtk_css)
            self.assertIn("FLASH_WINDOWS10_LIGHT_OLED_EDITOR_GTK3_BEGIN", gtk_css)
            self.assertIn(original_css.strip(), gtk_css)
            self.assertIn(".xfce4-panel.background", gtk_css)
            self.assertIn(".tasklist button", gtk_css)
            self.assertTrue((home / ".local/bin/flash-oled-dark-mode-kali.sh").is_file())
            file_manager_launcher = home / ".local/share/applications/flash-windows10-file-manager.desktop"
            task_manager_launcher = home / ".local/share/applications/flash-windows10-task-manager.desktop"
            self.assertIn("Name=File Explorer", file_manager_launcher.read_text(encoding="utf-8"))
            self.assertIn("Name=Task Manager", task_manager_launcher.read_text(encoding="utf-8"))
            self.assertIn("flash-task-manager", task_manager_launcher.read_text(encoding="utf-8"))
            self.assertNotIn("xfce4-taskmanager", task_manager_launcher.read_text(encoding="utf-8"))
            xfconf_after_install = xfconf_store.read_text(encoding="utf-8")
            self.assertIn("xsettings|/Net/ThemeName|string|FLASH-Windows10-Light-OLED", xfconf_after_install)
            self.assertIn("xsettings|/Gtk/DecorationLayout|string|icon:minimize,maximize,close", xfconf_after_install)
            self.assertIn("xfwm4|/general/theme|string|FLASH-Windows10", xfconf_after_install)
            # Tint2 replaces the visible panel. XFCE panel geometry, plug-in ID
            # arrays and their order remain unchanged until explicit restore.
            self.assertIn("xfce4-panel|/panels|array:int|0", xfconf_after_install)
            self.assertIn("xfce4-panel|/panels/panel-1/plugin-ids|array:int|10" + chr(31) + "11", xfconf_after_install)
            self.assertIn("xfce4-panel|/panels/panel-1/position|string|p=6;x=0;y=0", xfconf_after_install)
            self.assertIn("xfce4-panel|/panels/panel-1/length|int|82", xfconf_after_install)
            self.assertIn("xfce4-panel|/panels/panel-1/size|int|30", xfconf_after_install)
            self.assertIn("xfce4-panel|/panels/panel-1/autohide-behavior|int|1", xfconf_after_install)
            self.assertIn("xfce4-panel|/panels/panel-2/autohide-behavior|int|1", xfconf_after_install)
            self.assertIn("old-launcher.desktop", xfconf_after_install)
            this_pc = home / "Desktop/This PC.desktop"
            recycle_bin = home / "Desktop/Recycle Bin.desktop"
            self.assertTrue(this_pc.is_file())
            self.assertTrue(recycle_bin.is_file())
            self.assertIn("Name=This PC", this_pc.read_text(encoding="utf-8"))
            self.assertIn(f"Exec={home / '.local/bin/flash-explorer'} /", this_pc.read_text(encoding="utf-8"))
            self.assertIn("Name=Recycle Bin", recycle_bin.read_text(encoding="utf-8"))
            self.assertIn("Exec=thunar trash:///", recycle_bin.read_text(encoding="utf-8"))
            # Existing menu plugins retain their IDs/order; only their menu
            # appearance/preferences are changed to the Windows 10 Start style.
            self.assertIn("xfce4-panel|/plugins/plugin-10/button-icon|string|start-here", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/button-title|string|Start", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/show-button-icon|bool|true", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/show-button-title|bool|false", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/launcher-show-name|bool|true", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/launcher-show-description|bool|false", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/launcher-show-tooltip|bool|true", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/recent-items-max|int|8", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/default-category|int|0", xfconf_after_install)
            self.assertNotIn("xfce4-panel|/plugins/plugin-10/display-recent-default", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/menu-width|int|520", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/menu-height|int|580", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-10/menu-opacity|int|100", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-11/button-icon|string|start-here", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-11/button-title|string|Start", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-11/show-button-title|bool|false", xfconf_after_install)
            self.assertIn("xfce4-panel|/plugins/plugin-11/show-menu-icons|bool|true", xfconf_after_install)
            # The panel's item-ID array remains byte-for-byte unchanged.
            self.assertIn("xfce4-panel|/panels/panel-1/plugin-ids|array:int|10" + chr(31) + "11", xfconf_after_install)
            # This Kali/Linux appearance profile must not modify PowerShell files.
            self.assertEqual(ps_profile.read_text(encoding="utf-8"), original_ps_profile)
            autostart = home / ".config/autostart/flash-oled-dark-mode.desktop"
            wrapper = home / ".local/bin/flash-oled-dark-mode-autostart.sh"
            tint2_config = home / ".config/tint2/flash-windows10.tint2rc"
            tint2_autostart = home / ".config/autostart/flash-windows10-taskbar.desktop"
            tint2_wrapper = home / ".local/bin/flash-windows10-taskbar"
            start_menu_app = home / ".local/lib/flash-windows10/apps/flash_windows10_start.py"
            start_menu_wrapper = home / ".local/bin/flash-start-menu"
            start_launcher = home / ".local/share/applications/flash-windows10-start.desktop"
            search_launcher = home / ".local/share/applications/flash-windows10-search.desktop"
            task_view_launcher = home / ".local/share/applications/flash-windows10-task-view.desktop"
            task_view_app = home / ".local/lib/flash-windows10/apps/flash_windows10_task_view.py"
            self.assertTrue(autostart.is_file())
            self.assertTrue(wrapper.is_file())
            self.assertTrue(tint2_config.is_file())
            self.assertTrue(tint2_autostart.is_file())
            self.assertTrue(tint2_wrapper.is_file())
            self.assertTrue(start_menu_app.is_file())
            self.assertTrue(start_menu_wrapper.is_file())
            self.assertIn("FLASH_WINDOWS10_START_MENU_V1", start_menu_app.read_text(encoding="utf-8"))
            self.assertTrue(start_launcher.is_file())
            self.assertTrue(search_launcher.is_file())
            self.assertTrue(task_view_launcher.is_file())
            self.assertTrue(task_view_app.is_file())
            tint2_text = tint2_config.read_text(encoding="utf-8")
            self.assertIn("panel_items = LTSC", tint2_text)
            self.assertIn("panel_size = 100% 40", tint2_text)
            self.assertIn("launcher_item_app =", tint2_text)
            self.assertIn("Exec=flash-start-menu", start_launcher.read_text(encoding="utf-8"))
            self.assertIn("Exec=flash-start-menu --search", search_launcher.read_text(encoding="utf-8"))
            self.assertIn("flash-task-view", task_view_launcher.read_text(encoding="utf-8"))
            self.assertIn("tint2 -c", tint2_wrapper.read_text(encoding="utf-8"))
            self.assertIn("FLASH Windows 10 Light OLED", autostart.read_text(encoding="utf-8"))
            self.assertIn("apply", wrapper.read_text(encoding="utf-8"))

            reinstalled = subprocess.run(
                ["bash", str(SCRIPT), "install", "--motion", "full"],
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(reinstalled.returncode, 0, reinstalled.stdout + reinstalled.stderr)
            self.assertIn("Existing first-run backup preserved", reinstalled.stdout)
            self.assertNotIn("Original user settings restored", reinstalled.stdout)
            current_taskbar_pid = int(taskbar_pid_file.read_text(encoding="utf-8").strip())
            self.assertEqual(current_taskbar_pid, taskbar_pid)
            os.kill(current_taskbar_pid, 0)
            self.assertNotIn("restoring the saved first-run settings", reinstalled.stderr)
            current_css = (home / ".config/gtk-3.0/gtk.css").read_text(encoding="utf-8")
            self.assertIn("FLASH_WINDOWS10_LIGHT_OLED_GTK3_BEGIN", current_css)
            current_xfconf = xfconf_store.read_text(encoding="utf-8")
            self.assertIn("xfce4-panel|/panels|array:int|0", current_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-1/plugin-ids|array:int|10" + chr(31) + "11", current_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-1/position|string|p=6;x=0;y=0", current_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-1/size|int|30", current_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-2/autohide-behavior|int|1", current_xfconf)

            repaired = subprocess.run(["bash", str(SCRIPT), "repair"], env=env,
                                      capture_output=True, text=True)
            self.assertEqual(repaired.returncode, 0, repaired.stdout + repaired.stderr)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not taskbar_pid_file.is_file():
                time.sleep(0.05)
            self.assertTrue(taskbar_pid_file.is_file(), repaired.stdout + repaired.stderr)
            repaired_taskbar_pid = int(taskbar_pid_file.read_text(encoding="utf-8").strip())
            os.kill(repaired_taskbar_pid, 0)
            repaired_css = (home / ".config/gtk-3.0/gtk.css").read_text(encoding="utf-8")
            self.assertIn("FLASH_WINDOWS10_LIGHT_OLED_EDITOR_GTK3_BEGIN", repaired_css)
            self.assertIn(original_css.strip(), repaired_css)
            self.assertTrue(autostart.is_file())

            restored = subprocess.run(["bash", str(SCRIPT), "restore"], env=env,
                                      capture_output=True, text=True)
            self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
            self.assertFalse(taskbar_pid_file.exists())
            with self.assertRaises(ProcessLookupError):
                os.kill(repaired_taskbar_pid, 0)
            self.assertNotIn("Unknown option --array", restored.stderr)
            self.assertNotIn("Could not restore Xfconf array", restored.stderr)
            self.assertEqual((home / ".config/gtk-3.0/gtk.css").read_text(encoding="utf-8"), original_css)
            self.assertEqual((home / ".config/gtk-3.0/settings.ini").read_text(encoding="utf-8"), original_settings)
            self.assertEqual((home / ".config/xfce4/terminal/terminalrc").read_text(encoding="utf-8"), original_terminal)
            self.assertEqual(ps_profile.read_text(encoding="utf-8"), original_ps_profile)
            restored_xfconf = xfconf_store.read_text(encoding="utf-8")
            self.assertIn("/home/original-wallpaper.svg", restored_xfconf)
            self.assertIn("|int|4", restored_xfconf)
            self.assertIn("xfce4-panel|/panels|array:int|0", restored_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-1/plugin-ids|array:int|10", restored_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-1/position|string|p=6;x=0;y=0", restored_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-1/length|int|82", restored_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-1/size|int|30", restored_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-1/autohide-behavior|int|1", restored_xfconf)
            self.assertIn("xfce4-panel|/panels/panel-2/autohide-behavior|int|1", restored_xfconf)
            self.assertIn("old-launcher.desktop", restored_xfconf)
            # Restore rolls menu button settings back to the original values.
            self.assertIn("xfce4-panel|/plugins/plugin-10/button-icon|string|xfce4-whiskermenu", restored_xfconf)
            self.assertIn("xfce4-panel|/plugins/plugin-10/button-title|string|Applications", restored_xfconf)
            self.assertIn("xfce4-panel|/plugins/plugin-10/show-button-title|bool|true", restored_xfconf)
            self.assertNotIn("xfce4-panel|/plugins/plugin-10/default-category", restored_xfconf)
            self.assertIn("xfce4-panel|/plugins/plugin-11/button-icon|string|xfce4-panel-menu", restored_xfconf)
            self.assertIn("xfce4-panel|/plugins/plugin-11/button-title|string|Applications", restored_xfconf)
            self.assertIn("xfce4-panel|/plugins/plugin-11/show-button-title|bool|true", restored_xfconf)
            self.assertFalse(file_manager_launcher.exists())
            self.assertFalse(task_manager_launcher.exists())
            self.assertFalse(tint2_config.exists())
            self.assertFalse(tint2_autostart.exists())
            self.assertFalse(tint2_wrapper.exists())
            self.assertFalse(start_menu_app.exists())
            self.assertFalse(start_menu_wrapper.exists())
            self.assertFalse(start_launcher.exists())
            self.assertFalse(search_launcher.exists())
            self.assertFalse(task_view_launcher.exists())
            self.assertFalse(task_view_app.exists())
            self.assertFalse(this_pc.exists())
            self.assertFalse(recycle_bin.exists())
            self.assertFalse(wallpaper.exists())
            restored_gsettings = (home / "gsettings-set.log").read_text(encoding="utf-8")
            restored_rows = [line.split("\t") for line in restored_gsettings.splitlines()]
            self.assertIn(["org.gnome.desktop.interface", "color-scheme", "'prefer-light'"], restored_rows)
            self.assertIn(["org.gnome.desktop.interface", "gtk-theme", "true"], restored_rows)
            self.assertIn(["org.gnome.desktop.background", "picture-uri-dark", "true"], restored_rows)
            self.assertIn(["org.mate.interface", "icon-theme", "true"], restored_rows)
            self.assertIn(["org.mate.background", "picture-filename", "true"], restored_rows)
            self.assertIn(["org.gnome.desktop.interface", "enable-animations", "true"], restored_rows)
            self.assertIn(["org.mate.interface", "gtk-enable-animations", "true"], restored_rows)
            self.assertIn(["org.xfce.mousepad.preferences.view", "color-scheme", "'classic'"], restored_rows)
            self.assertIn(["org.xfce.mousepad.preferences.view", "show-line-numbers", "false"], restored_rows)
            self.assertIn(["org.xfce.mousepad.preferences.view", "highlight-current-line", "false"], restored_rows)
            self.assertFalse((home / ".local/share/gtksourceview-4/styles/flash-windows10-light-oled.xml").exists())
            self.assertFalse((home / ".local/share/gtksourceview-3.0/styles/flash-windows10-light-oled.xml").exists())
            self.assertFalse((home / ".local/share/gtksourceview-5/styles/flash-windows10-light-oled.xml").exists())
            self.assertFalse((home / ".themes/FLASH-Windows10-Light-OLED/gtk-3.0/gtk.css").exists())
            self.assertFalse((home / ".themes/FLASH-Windows10-Light-OLED/gtk-4.0/gtk.css").exists())
            self.assertFalse((home / ".themes/FLASH-Windows10-Light-OLED/index.theme").exists())
            self.assertFalse((home / ".themes/FLASH-Windows10/index.theme").exists())
            self.assertNotIn("xsettings|/Gtk/DecorationLayout", restored_xfconf)
            self.assertFalse((home / ".gtkrc-2.0").exists())
            self.assertFalse((home / ".config/gtk-4.0/gtk.css").exists())
            self.assertFalse((state / "flash-oled-dark-mode").exists())
            self.assertFalse((home / ".config/autostart/flash-oled-dark-mode.desktop").exists())
            self.assertFalse((home / ".local/bin/flash-oled-dark-mode-autostart.sh").exists())

            installed_command = home / ".local/bin/flash-oled-dark-mode-kali.sh"
            uninstalled = subprocess.run([str(installed_command), "uninstall"], env=env,
                                         capture_output=True, text=True)
            self.assertEqual(uninstalled.returncode, 0, uninstalled.stdout + uninstalled.stderr)
            self.assertFalse(installed_command.exists())


    def test_installer_profile_skips_copy_when_source_is_already_install_path(self):
        start = self.source.index("install_self() {")
        end = self.source.index(chr(10) + "}" + chr(10), start)
        function = self.source[start:end]
        self.assertIn('source_real="$(readlink -f "$source")"', function)
        self.assertIn('install_real="$(readlink -m "$INSTALL_PATH")"', function)
        self.assertIn('if [[ "$source_real" == "$install_real" ]]; then', function)
        self.assertIn("Installed command is already running from its target path", function)


if __name__ == "__main__":
    unittest.main()
